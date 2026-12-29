#!/usr/bin/env python3
"""Extract Tsing Yi road graph, DEM elevations, and bus stops into JSON for ETS2 TruckLib."""
from __future__ import annotations

import argparse
import gzip
import json
import math
import struct
from collections import Counter
from pathlib import Path

import osmium

# Tsing Yi Island bounds (WGS84: west, south, east, north) matching Build-TsingYi.py
TSING_YI_BOUNDS = (114.074, 22.315, 114.119, 22.368)
ORIGIN_LAT = (TSING_YI_BOUNDS[1] + TSING_YI_BOUNDS[3]) / 2.0
ORIGIN_LON = (TSING_YI_BOUNDS[0] + TSING_YI_BOUNDS[2]) / 2.0
METRES_PER_DEG_LAT = 110574.0
METRES_PER_DEG_LON = 111320.0 * math.cos(math.radians(ORIGIN_LAT))

ROAD_CLASSES = {
    "motorway",
    "motorway_link",
    "trunk",
    "trunk_link",
    "primary",
    "primary_link",
    "secondary",
    "secondary_link",
    "tertiary",
    "tertiary_link",
    "residential",
    "unclassified",
    "living_street",
}

DEFAULT_LANES = {
    "motorway": 3,
    "motorway_link": 1,
    "trunk": 3,
    "trunk_link": 1,
    "primary": 2,
    "primary_link": 1,
    "secondary": 2,
    "secondary_link": 1,
    "tertiary": 2,
    "tertiary_link": 1,
    "residential": 2,
    "unclassified": 2,
    "living_street": 1,
}

# Tsing Yi MTR / 248M Terminus anchor
CITY_ANCHOR_LAT = 22.3586
CITY_ANCHOR_LON = 114.1074


def project_ets2(lat: float, lon: float) -> tuple[float, float]:
    """Convert WGS84 to ETS2 horizontal coordinates: +X = East, -Z = North (+Z = South)."""
    x = (lon - ORIGIN_LON) * METRES_PER_DEG_LON
    z = -(lat - ORIGIN_LAT) * METRES_PER_DEG_LAT
    return x, z


class SkadiDem:
    def __init__(self, hgt_gz_path: Path):
        self.data = gzip.decompress(hgt_gz_path.read_bytes())
        count = len(self.data) // 2
        self.n = int(round(math.sqrt(count)))
        if self.n * self.n * 2 != len(self.data):
            raise ValueError(f"Unexpected HGT byte length: {len(self.data)}")
        stem = hgt_gz_path.name.split(".")[0].upper()
        # Expected name like N22E114
        lat_sign = 1 if stem[0] == "N" else -1
        lon_sign = 1 if stem[3] == "E" else -1
        self.lat0 = lat_sign * int(stem[1:3])
        self.lon0 = lon_sign * int(stem[4:7])

    def _cell(self, row: int, col: int) -> float:
        row = max(0, min(self.n - 1, row))
        col = max(0, min(self.n - 1, col))
        val = struct.unpack_from(">h", self.data, (row * self.n + col) * 2)[0]
        return 0.0 if val == -32768 else float(val)

    def sample(self, lat: float, lon: float) -> float:
        r = (self.lat0 + 1.0 - lat) * (self.n - 1)
        c = (lon - self.lon0) * (self.n - 1)
        r0 = int(math.floor(r))
        c0 = int(math.floor(c))
        fr = r - r0
        fc = c - c0
        v00 = self._cell(r0, c0)
        v01 = self._cell(r0, c0 + 1)
        v10 = self._cell(r0 + 1, c0)
        v11 = self._cell(r0 + 1, c0 + 1)
        top = v00 * (1.0 - fc) + v01 * fc
        bot = v10 * (1.0 - fc) + v11 * fc
        return top * (1.0 - fr) + bot * fr


def parse_int_tag(val: str | None) -> int | None:
    if not val:
        return None
    head = val.split(";")[0].strip()
    try:
        return int(head)
    except ValueError:
        return None


def parse_oneway(highway: str, tag: str | None) -> int:
    """Return +1 (forward one-way), -1 (reverse one-way), or 0 (two-way)."""
    if tag is not None:
        t = tag.strip().lower()
        if t in ("yes", "1", "true"):
            return 1
        if t == "-1":
            return -1
        if t in ("no", "0", "false"):
            return 0
    if highway in ("motorway", "motorway_link", "trunk_link"):
        return 1
    return 0


class TsingYiExtractor(osmium.SimpleHandler):
    def __init__(self, bounds: tuple[float, float, float, float]):
        super().__init__()
        self.west, self.south, self.east, self.north = bounds
        self.ways: list[dict] = []
        self.stops: list[dict] = []

    def _inside(self, lat: float, lon: float) -> bool:
        return self.south <= lat <= self.north and self.west <= lon <= self.east

    def node(self, node) -> None:
        if not node.location.valid() or not self._inside(node.lat, node.lon):
            return
        if node.tags.get("highway") == "bus_stop":
            x, z = project_ets2(node.lat, node.lon)
            self.stops.append({
                "osm_id": int(node.id),
                "name": node.tags.get("name:en") or node.tags.get("name") or f"Stop {node.id}",
                "lat": round(node.lat, 7),
                "lon": round(node.lon, 7),
                "x": round(x, 3),
                "z": round(z, 3),
            })

    def way(self, way) -> None:
        tags = dict(way.tags)
        highway = tags.get("highway")
        if highway not in ROAD_CLASSES:
            return
        if tags.get("area") == "yes" or tags.get("access") == "private":
            return
        if tags.get("tunnel") in ("yes", "building_passage"):
            return
        if not way.nodes or not all(n.location.valid() for n in way.nodes):
            return
        pts = [(n.ref, n.lat, n.lon) for n in way.nodes]
        if not any(self._inside(lat, lon) for _, lat, lon in pts):
            return
        # Clip to a small margin so boundary bridges/ramps stay well-formed
        margin = 0.002
        if not all(
            (self.south - margin) <= lat <= (self.north + margin)
            and (self.west - margin) <= lon <= (self.east + margin)
            for _, lat, lon in pts
        ):
            # Keep only the contiguous in-bounds sub-chains
            subchains = []
            cur = []
            for p in pts:
                if (self.south - margin) <= p[1] <= (self.north + margin) and (
                    self.west - margin
                ) <= p[2] <= (self.east + margin):
                    cur.append(p)
                else:
                    if len(cur) >= 2:
                        subchains.append(cur)
                    cur = []
            if len(cur) >= 2:
                subchains.append(cur)
        else:
            subchains = [pts]

        oneway = parse_oneway(highway, tags.get("oneway"))
        lanes = parse_int_tag(tags.get("lanes")) or DEFAULT_LANES[highway]
        lanes = max(1, min(6, lanes))
        bridge = tags.get("bridge") not in (None, "no")
        layer = parse_int_tag(tags.get("layer")) or (1 if bridge else 0)
        name = tags.get("name:en") or tags.get("name") or ""
        ref = tags.get("ref") or ""
        maxspeed = parse_int_tag(tags.get("maxspeed"))

        for idx, chain in enumerate(subchains):
            if oneway == -1:
                chain = list(reversed(chain))
                eff_oneway = True
            else:
                eff_oneway = oneway == 1
            self.ways.append({
                "osm_way_id": int(way.id),
                "part": idx,
                "highway": highway,
                "oneway": eff_oneway,
                "lanes": lanes,
                "bridge": bridge,
                "layer": layer,
                "name": name,
                "ref": ref,
                "maxspeed": maxspeed,
                "pts": chain,
            })


def resample_and_elevate(
    way: dict,
    dem: SkadiDem,
    junction_nodes: set[int],
    min_seg_m: float = 6.0,
    max_seg_m: float = 80.0,
    max_grade: float = 0.085,
) -> list[dict]:
    """Split a way at junction nodes and compute smooth ETS2 (x, y, z) polylines."""
    pts = way["pts"]
    # Split at interior junction nodes so intersecting roads share exact node IDs
    chains: list[list[tuple[int, float, float]]] = []
    cur = [pts[0]]
    for p in pts[1:-1]:
        cur.append(p)
        if p[0] in junction_nodes:
            chains.append(cur)
            cur = [p]
    cur.append(pts[-1])
    chains.append(cur)

    out_chains = []
    bridge_lift = max(8.0, float(way["layer"]) * 6.5) if way["bridge"] else 0.0
    for chain in chains:
        if len(chain) < 2:
            continue
        # Remove interior points closer than min_seg_m (always keep endpoints!)
        kept = [chain[0]]
        last_x, last_z = project_ets2(chain[0][1], chain[0][2])
        for p in chain[1:-1]:
            px, pz = project_ets2(p[1], p[2])
            if math.hypot(px - last_x, pz - last_z) >= min_seg_m:
                kept.append(p)
                last_x, last_z = px, pz
        end_x, end_z = project_ets2(chain[-1][1], chain[-1][2])
        if len(kept) >= 2 and math.hypot(end_x - last_x, end_z - last_z) < 2.0:
            kept[-1] = chain[-1]
        else:
            kept.append(chain[-1])
        if len(kept) < 2:
            continue
        sx, sz = project_ets2(kept[0][1], kept[0][2])
        ex, ez = project_ets2(kept[-1][1], kept[-1][2])
        if len(kept) == 2 and math.hypot(ex - sx, ez - sz) < 2.0:
            continue

        # Subdivide very long straight segments for smoother terrain tracking
        dense: list[tuple[int | None, float, float, float, float]] = []
        for a, b in zip(kept, kept[1:]):
            ax, az = project_ets2(a[1], a[2])
            bx, bz = project_ets2(b[1], b[2])
            dist = math.hypot(bx - ax, bz - az)
            if not dense:
                dense.append((a[0], a[1], a[2], ax, az))
            if dist > max_seg_m:
                steps = int(math.ceil(dist / max_seg_m))
                for s in range(1, steps):
                    t = s / steps
                    lat = a[1] + (b[1] - a[1]) * t
                    lon = a[2] + (b[2] - a[2]) * t
                    px, pz = project_ets2(lat, lon)
                    dense.append((None, lat, lon, px, pz))
            dense.append((b[0], b[1], b[2], bx, bz))

        # Sample DEM + minimum sea clearance (3.0 m) + estimated bridge lift
        raw_y = [max(3.0, dem.sample(lat, lon)) + bridge_lift for _, lat, lon, _, _ in dense]
        # Forward/backward grade clamp so roads don't spike sharply
        ys = list(raw_y)
        dists = [
            math.hypot(b[3] - a[3], b[4] - a[4])
            for a, b in zip(dense, dense[1:])
        ]
        for i in range(1, len(ys)):
            lim = dists[i - 1] * max_grade
            if ys[i] > ys[i - 1] + lim:
                ys[i] = ys[i - 1] + lim
            elif ys[i] < ys[i - 1] - lim:
                ys[i] = ys[i - 1] - lim
        for i in range(len(ys) - 2, -1, -1):
            lim = dists[i] * max_grade
            if ys[i] > ys[i + 1] + lim:
                ys[i] = ys[i + 1] + lim
            elif ys[i] < ys[i + 1] - lim:
                ys[i] = ys[i + 1] - lim

        total_len = sum(dists)
        if total_len < 4.0:
            continue
        nodes = [
            {
                "osm_node": nid,
                "x": round(x, 3),
                "y": round(y, 3),
                "z": round(z, 3),
            }
            for (nid, _, _, x, z), y in zip(dense, ys)
        ]
        out_chains.append({
            "osm_way_id": way["osm_way_id"],
            "highway": way["highway"],
            "oneway": way["oneway"],
            "lanes": way["lanes"],
            "bridge": way["bridge"],
            "layer": way["layer"],
            "name": way["name"],
            "ref": way["ref"],
            "maxspeed": way["maxspeed"],
            "length_m": round(total_len, 2),
            "nodes": nodes,
        })
    return out_chains


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--osm",
        type=Path,
        default=repo / "work/tsingyi-inputs/hong-kong-latest.osm.pbf",
    )
    parser.add_argument(
        "--dem",
        type=Path,
        default=repo / "work/tsingyi-inputs/N22E114.hgt.gz",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=repo / "work/ets2_hk_map/tsingyi_data.json",
    )
    parser.add_argument(
        "--major-only",
        action="store_true",
        help="Keep motorway/trunk/primary/secondary/tertiary (and links) for a cleaner MVP road graph",
    )
    args = parser.parse_args()

    dem = SkadiDem(args.dem)
    extractor = TsingYiExtractor(TSING_YI_BOUNDS)
    extractor.apply_file(str(args.osm), locations=True)

    keep_ways = extractor.ways
    if args.major_only:
        major = {
            "motorway",
            "motorway_link",
            "trunk",
            "trunk_link",
            "primary",
            "primary_link",
            "secondary",
            "secondary_link",
            "tertiary",
            "tertiary_link",
        }
        keep_ways = [w for w in keep_ways if w["highway"] in major]

    # Count node uses across retained ways to detect intersections
    node_uses: Counter[int] = Counter()
    for w in keep_ways:
        seen_in_way = set()
        for nid, _, _ in w["pts"]:
            if nid not in seen_in_way:
                node_uses[nid] += 1
                seen_in_way.add(nid)
    junctions = {nid for nid, count in node_uses.items() if count > 1}

    segments = []
    for w in keep_ways:
        segments.extend(resample_and_elevate(w, dem, junctions))

    # Snap shared OSM node elevations to the highest (avoid z-fighting / dips at junctions)
    node_y: dict[int, float] = {}
    for seg in segments:
        for n in seg["nodes"]:
            nid = n["osm_node"]
            if nid is not None and nid in junctions:
                prev = node_y.get(nid)
                if prev is None or n["y"] > prev:
                    node_y[nid] = n["y"]
    for seg in segments:
        for n in seg["nodes"]:
            nid = n["osm_node"]
            if nid is not None and nid in node_y:
                n["y"] = node_y[nid]

    ax, az = project_ets2(CITY_ANCHOR_LAT, CITY_ANCHOR_LON)
    anchor_y = max(3.0, dem.sample(CITY_ANCHOR_LAT, CITY_ANCHOR_LON))

    payload = {
        "map_name": "hk_tsingyi",
        "source_osm": args.osm.name,
        "source_dem": args.dem.name,
        "bounds_wgs84": list(TSING_YI_BOUNDS),
        "origin_wgs84": [ORIGIN_LAT, ORIGIN_LON],
        "scale": 1,
        "city_anchor": {
            "name": "Tsing Yi",
            "lat": CITY_ANCHOR_LAT,
            "lon": CITY_ANCHOR_LON,
            "x": round(ax, 3),
            "y": round(anchor_y, 3),
            "z": round(az, 3),
        },
        "stats": {
            "ways_in": len(keep_ways),
            "road_chains": len(segments),
            "road_nodes": sum(len(s["nodes"]) for s in segments),
            "road_km": round(sum(s["length_m"] for s in segments) / 1000.0, 3),
            "bus_stops": len(extractor.stops),
            "junction_nodes": len(junctions),
            "major_only": args.major_only,
            "highway_counts": dict(Counter(s["highway"] for s in segments).most_common()),
        },
        "roads": segments,
        "bus_stops": extractor.stops,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(payload["stats"], indent=2))


if __name__ == "__main__":
    main()
