#!/usr/bin/env python3
"""Extract a 1:1 territory-wide Hong Kong road backbone (motorway/trunk/primary/secondary) for ETS2 TruckLib."""
from __future__ import annotations

import argparse
import gzip
import json
import math
import struct
import sys
from collections import Counter
from pathlib import Path

import osmium

_SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

# Hong Kong territory origin (Victoria Harbour center) -> ETS2 +X East, -Z North
ORIGIN_LAT = 22.3193
ORIGIN_LON = 114.1694
METRES_PER_DEG_LAT = 110574.0
METRES_PER_DEG_LON = 111320.0 * math.cos(math.radians(ORIGIN_LAT))

HK_BOUNDS = (113.82, 22.15, 114.45, 22.57)

BACKBONE_CLASSES = {
    "motorway",
    "motorway_link",
    "trunk",
    "trunk_link",
    "primary",
    "primary_link",
    "secondary",
    "secondary_link",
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
}

# Major Hong Kong district city anchors for ETS2 UI map & garage/dealer hubs
HK_CITIES = [
    ("central", "Central", 22.2830, 114.1580, 260000),
    ("tsimshatsui", "Tsim Sha Tsui", 22.2975, 114.1722, 220000),
    ("tsingyi", "Tsing Yi", 22.3586, 114.1074, 190000),
    ("tsuenwan", "Tsuen Wan", 22.3710, 114.1140, 320000),
    ("shatin", "Sha Tin", 22.3830, 114.1880, 690000),
    ("kwuntong", "Kwun Tong", 22.3130, 114.2250, 670000),
    ("taipo", "Tai Po", 22.4520, 114.1670, 310000),
    ("fanling", "Fanling", 22.4940, 114.1400, 300000),
    ("yuenlong", "Yuen Long", 22.4450, 114.0330, 670000),
    ("tuenmun", "Tuen Mun", 22.3910, 113.9760, 500000),
    ("tseungkwano", "Tseung Kwan O", 22.3070, 114.2580, 410000),
    ("tungchung", "Tung Chung", 22.2890, 113.9400, 120000),
    ("airport", "HK Airport", 22.3120, 113.9360, 50000),
    ("chaiwan", "Chai Wan", 22.2640, 114.2390, 180000),
    ("aberdeen", "Aberdeen", 22.2480, 114.1530, 140000),
]


def project_ets2(lat: float, lon: float) -> tuple[float, float]:
    x = (lon - ORIGIN_LON) * METRES_PER_DEG_LON
    z = -(lat - ORIGIN_LAT) * METRES_PER_DEG_LAT
    return x, z


class MultiTileSkadiDem:
    def __init__(self, tile_paths: list[Path]):
        self.tiles: dict[tuple[int, int], tuple[int, bytes]] = {}
        for p in tile_paths:
            data = gzip.decompress(p.read_bytes())
            count = len(data) // 2
            n = int(round(math.sqrt(count)))
            if n * n * 2 != len(data):
                raise ValueError(f"Unexpected HGT byte length: {len(data)} in {p}")
            stem = p.name.split(".")[0].upper()
            lat0 = (1 if stem[0] == "N" else -1) * int(stem[1:3])
            lon0 = (1 if stem[3] == "E" else -1) * int(stem[4:7])
            self.tiles[(lat0, lon0)] = (n, data)

    def _cell(self, lat0: int, lon0: int, row: int, col: int) -> float:
        tile = self.tiles.get((lat0, lon0))
        if tile is None:
            return 0.0
        n, data = tile
        row = max(0, min(n - 1, row))
        col = max(0, min(n - 1, col))
        val = struct.unpack_from(">h", data, (row * n + col) * 2)[0]
        return 0.0 if val == -32768 else float(val)

    def sample(self, lat: float, lon: float) -> float:
        lat0 = int(math.floor(lat))
        lon0 = int(math.floor(lon))
        tile = self.tiles.get((lat0, lon0))
        if tile is None and lat == float(lat0) and (lat0 - 1, lon0) in self.tiles:
            lat0 -= 1
            tile = self.tiles[(lat0, lon0)]
        if tile is None:
            return 0.0
        n, _ = tile
        r = (lat0 + 1.0 - lat) * (n - 1)
        c = (lon - lon0) * (n - 1)
        r0 = int(math.floor(r))
        c0 = int(math.floor(c))
        fr = r - r0
        fc = c - c0
        v00 = self._cell(lat0, lon0, r0, c0)
        v01 = self._cell(lat0, lon0, r0, c0 + 1)
        v10 = self._cell(lat0, lon0, r0 + 1, c0)
        v11 = self._cell(lat0, lon0, r0 + 1, c0 + 1)
        return (v00 * (1 - fc) + v01 * fc) * (1 - fr) + (v10 * (1 - fc) + v11 * fc) * fr


class CompositeDem:
    """Sample official LandsD 5m bare-earth DTM first, falling back to Skadi DEM."""

    def __init__(self, primary_dtm, fallback_dem: MultiTileSkadiDem):
        self.primary_dtm = primary_dtm
        self.fallback_dem = fallback_dem
        self.dtm_hits = 0
        self.fallback_hits = 0

    def sample(self, lat: float, lon: float) -> float:
        if self.primary_dtm is not None:
            val = self.primary_dtm.sample_latlon(lat, lon)
            if val is not None:
                self.dtm_hits += 1
                return float(val)
        self.fallback_hits += 1
        return self.fallback_dem.sample(lat, lon)


def load_landsd_dtm(dtm_dir: Path | None):
    if dtm_dir is None or not (dtm_dir / "hk_dtm_5m.npy").is_file() or not (dtm_dir / "hk_dtm_5m.json").is_file():
        return None
    try:
        from hk_dtm import LandsDDTM
    except ImportError:
        return None
    return LandsDDTM(dtm_dir)


def parse_int_tag(val: str | None) -> int | None:
    if not val:
        return None
    try:
        return int(val.split(";")[0].strip())
    except ValueError:
        return None


def parse_oneway(highway: str, tag: str | None) -> int:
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


class HkBackboneExtractor(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.ways: list[dict] = []
        self.west, self.south, self.east, self.north = HK_BOUNDS

    def _inside(self, lat: float, lon: float) -> bool:
        return self.south <= lat <= self.north and self.west <= lon <= self.east

    def way(self, way) -> None:
        tags = dict(way.tags)
        highway = tags.get("highway")
        if highway not in BACKBONE_CLASSES:
            return
        if tags.get("area") == "yes" or tags.get("access") == "private":
            return
        if tags.get("tunnel") in ("yes", "building_passage"):
            return
        if not way.nodes or not all(n.location.valid() for n in way.nodes):
            return
        pts = [(n.ref, n.lat, n.lon) for n in way.nodes]
        if len(pts) < 2:
            return
        if not all(self._inside(lat, lon) for _, lat, lon in pts):
            return
        oneway = parse_oneway(highway, tags.get("oneway"))
        lanes = max(1, min(6, parse_int_tag(tags.get("lanes")) or DEFAULT_LANES[highway]))
        bridge = tags.get("bridge") not in (None, "no")
        layer = parse_int_tag(tags.get("layer")) or (1 if bridge else 0)
        if oneway == -1:
            pts = list(reversed(pts))
            eff_oneway = True
        else:
            eff_oneway = oneway == 1
        self.ways.append({
            "osm_way_id": int(way.id),
            "highway": highway,
            "oneway": eff_oneway,
            "lanes": lanes,
            "bridge": bridge,
            "layer": layer,
            "name": tags.get("name:en") or tags.get("name") or "",
            "ref": tags.get("ref") or "",
            "pts": pts,
        })


def build_chain(pts, way, dem, min_seg_m=10.0, max_seg_m=150.0, max_grade=0.085) -> dict | None:
    if len(pts) < 2:
        return None
    kept = [pts[0]]
    lx, lz = project_ets2(pts[0][1], pts[0][2])
    for p in pts[1:-1]:
        px, pz = project_ets2(p[1], p[2])
        if math.hypot(px - lx, pz - lz) >= min_seg_m:
            kept.append(p)
            lx, lz = px, pz
    ex, ez = project_ets2(pts[-1][1], pts[-1][2])
    if len(kept) >= 2 and math.hypot(ex - lx, ez - lz) < 4.0:
        kept[-1] = pts[-1]
    else:
        kept.append(pts[-1])
    if len(kept) < 2:
        return None

    dense = []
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

    bridge_lift = max(8.0, float(way["layer"]) * 6.5) if way["bridge"] else 0.0
    ys = [max(3.0, dem.sample(lat, lon)) + bridge_lift for _, lat, lon, _, _ in dense]
    dists = [math.hypot(b[3] - a[3], b[4] - a[4]) for a, b in zip(dense, dense[1:])]
    for i in range(1, len(ys)):
        lim = dists[i - 1] * max_grade
        ys[i] = max(ys[i - 1] - lim, min(ys[i - 1] + lim, ys[i]))
    for i in range(len(ys) - 2, -1, -1):
        lim = dists[i] * max_grade
        ys[i] = max(ys[i + 1] - lim, min(ys[i + 1] + lim, ys[i]))

    total_len = sum(dists)
    if total_len < 6.0:
        return None
    return {
        "osm_way_id": way["osm_way_id"],
        "highway": way["highway"],
        "oneway": way["oneway"],
        "lanes": way["lanes"],
        "bridge": way["bridge"],
        "layer": way["layer"],
        "name": way["name"],
        "ref": way["ref"],
        "length_m": round(total_len, 2),
        "nodes": [
            {"osm_node": nid, "x": round(x, 2), "y": round(y, 2), "z": round(z, 2)}
            for (nid, _, _, x, z), y in zip(dense, ys)
        ],
    }


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--osm", type=Path, default=repo / "work/tsingyi-inputs/hong-kong-latest.osm.pbf")
    parser.add_argument("--dem-dir", type=Path, default=repo / "work/tsingyi-inputs")
    parser.add_argument("--dtm-dir", type=Path, default=repo / "work/landsd-dtm")
    parser.add_argument("--no-dtm", action="store_true", help="Disable LandsD 5m bare-earth DTM and use Skadi only.")
    parser.add_argument("--output", type=Path, default=repo / "work/ets2_hk_map/hk_backbone_data.json")
    args = parser.parse_args()

    dem_paths = [p for p in (args.dem_dir / "N22E113.hgt.gz", args.dem_dir / "N22E114.hgt.gz") if p.is_file()]
    skadi_dem = MultiTileSkadiDem(dem_paths)
    landsd_dtm = None if args.no_dtm else load_landsd_dtm(args.dtm_dir)
    dem = CompositeDem(landsd_dtm, skadi_dem)
    extractor = HkBackboneExtractor()
    extractor.apply_file(str(args.osm), locations=True)

    segments = []
    for way in extractor.ways:
        ch = build_chain(way["pts"], way, dem)
        if ch is not None:
            segments.append(ch)

    cities = []
    for unit, name, lat, lon, pop in HK_CITIES:
        x, z = project_ets2(lat, lon)
        # Estimate street-level Y using median nearby road nodes within 800m
        ys = [
            n["y"]
            for s in segments
            for n in s["nodes"]
            if math.hypot(n["x"] - x, n["z"] - z) <= 800.0
        ]
        y = sorted(ys)[len(ys) // 2] if ys else 15.0
        cities.append({
            "unit": unit,
            "name": name,
            "lat": lat,
            "lon": lon,
            "population": pop,
            "x": round(x, 2),
            "y": round(max(4.0, min(y, 40.0)), 2),
            "z": round(z, 2),
        })

    payload = {
        "map_name": "hk_full",
        "source_osm": args.osm.name,
        "source_dtm": "Whole_HK_DTM_5m" if landsd_dtm is not None else None,
        "source_dems": [p.name for p in dem_paths],
        "bounds_wgs84": list(HK_BOUNDS),
        "origin_wgs84": [ORIGIN_LAT, ORIGIN_LON],
        "scale": 1,
        "city_anchor": cities[2],  # Tsing Yi anchor
        "cities": cities,
        "stats": {
            "ways_in": len(extractor.ways),
            "road_chains": len(segments),
            "road_nodes": sum(len(s["nodes"]) for s in segments),
            "road_km": round(sum(s["length_m"] for s in segments) / 1000.0, 2),
            "cities": len(cities),
            "dtm_samples": dem.dtm_hits,
            "skadi_fallback_samples": dem.fallback_hits,
            "highway_counts": dict(Counter(s["highway"] for s in segments).most_common()),
        },
        "roads": segments,
        "bus_stops": [],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(payload["stats"], indent=2))


if __name__ == "__main__":
    main()
