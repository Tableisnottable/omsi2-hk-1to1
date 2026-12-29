#!/usr/bin/env python3
"""Split Hong Kong OSM road network into 1 km x 1 km EPSG:2326 (HK1980 Grid) DXF tiles.

Mirrors the QGIS workflow (EPSG:2326 -> Translate -835000/-819000 -> 1000 m Create Grid
-> Intersection -> Split Vector Layer to DXF) directly in Python without requiring QGIS.
Each DXF uses minimal ASCII R12/R2000 POLYLINE/LINE entities shifted by (-835000, -819000)
for jitter-free import into Blender.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import osmium

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from hk_dtm import wgs84_to_hk80_grid

ROAD_TYPES = {
    "motorway", "motorway_link", "trunk", "trunk_link",
    "primary", "primary_link", "secondary", "secondary_link",
    "tertiary", "tertiary_link", "residential", "unclassified",
    "living_street", "service",
}
LAYER_COLORS = {
    "motorway": 1, "motorway_link": 1,
    "trunk": 30, "trunk_link": 30,
    "primary": 2, "primary_link": 2,
    "secondary": 3, "secondary_link": 3,
    "tertiary": 4, "tertiary_link": 4,
    "residential": 7, "unclassified": 7,
    "living_street": 8, "service": 9,
}


def clip_to_grid(p0: tuple[float, float], p1: tuple[float, float], cell: float = 1000.0):
    """Yield ((x0,y0), (x1,y1), (gx, gy)) pieces split cleanly on cell-metre borders."""
    cuts = {0.0, 1.0}
    for u, v in zip(p0, p1):
        if abs(v - u) < 1e-9:
            continue
        i0 = math.floor(min(u, v) / cell) + 1
        i1 = math.ceil(max(u, v) / cell)
        for i in range(i0, i1):
            t = (i * cell - u) / (v - u)
            if 0.0 < t < 1.0:
                cuts.add(t)
    ts = sorted(cuts)
    for ta, tb in zip(ts, ts[1:]):
        if tb - ta < 1e-9:
            continue
        ax = p0[0] + (p1[0] - p0[0]) * ta
        ay = p0[1] + (p1[1] - p0[1]) * ta
        bx = p0[0] + (p1[0] - p0[0]) * tb
        by = p0[1] + (p1[1] - p0[1]) * tb
        mx, my = (ax + bx) * 0.5, (ay + by) * 0.5
        yield (ax, ay), (bx, by), (math.floor(mx / cell), math.floor(my / cell))


def write_dxf_tile(path: Path, segments: list[tuple[str, tuple[float, float], tuple[float, float]]]) -> None:
    """Write minimal valid AC1009 (R12) DXF with one LINE per road segment grouped by highway layer."""
    layers = sorted({hw for hw, _, _ in segments})
    out = [
        "0", "SECTION", "2", "HEADER",
        "9", "$ACADVER", "1", "AC1009",
        "0", "ENDSEC",
        "0", "SECTION", "2", "TABLES",
        "0", "TABLE", "2", "LAYER", "70", str(len(layers)),
    ]
    for hw in layers:
        out += ["0", "LAYER", "2", hw, "70", "0", "62", str(LAYER_COLORS.get(hw, 7)), "6", "CONTINUOUS"]
    out += ["0", "ENDTAB", "0", "ENDSEC", "0", "SECTION", "2", "ENTITIES"]
    for hw, a, b in segments:
        out += [
            "0", "LINE", "8", hw,
            "10", f"{a[0]:.3f}", "20", f"{a[1]:.3f}", "30", "0.0",
            "11", f"{b[0]:.3f}", "21", f"{b[1]:.3f}", "31", "0.0",
        ]
    out += ["0", "ENDSEC", "0", "EOF"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n", encoding="ascii")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pbf", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cell", type=float, default=1000.0)
    ap.add_argument("--origin-e", type=float, default=835000.0)
    ap.add_argument("--origin-n", type=float, default=819000.0)
    args = ap.parse_args()

    tiles: dict[tuple[int, int], list] = defaultdict(list)
    way_count = 0
    seg_count = 0

    class Handler(osmium.SimpleHandler):
        def way(self, w):
            nonlocal way_count, seg_count
            hw = w.tags.get("highway")
            if hw not in ROAD_TYPES or not all(n.location.valid() for n in w.nodes):
                return
            way_count += 1
            pts = [wgs84_to_hk80_grid(n.lat, n.lon) for n in w.nodes]
            for a, b in zip(pts, pts[1:]):
                for p0, p1, tk in clip_to_grid(a, b, args.cell):
                    tiles[tk].append((
                        hw,
                        (p0[0] - args.origin_e, p0[1] - args.origin_n),
                        (p1[0] - args.origin_e, p1[1] - args.origin_n),
                    ))
                    seg_count += 1

    Handler().apply_file(str(args.pbf), locations=True, idx="flex_mem")
    args.out.mkdir(parents=True, exist_ok=True)
    for (gx, gy), segs in sorted(tiles.items()):
        write_dxf_tile(args.out / f"hk_road_{gx}_{gy}.dxf", segs)

    index = {
        "crs": "EPSG:2326 (HK1980 Grid)",
        "cell_metres": args.cell,
        "origin_subtracted": [args.origin_e, args.origin_n],
        "ways": way_count,
        "segments": seg_count,
        "tiles": len(tiles),
        "sample_tile_ids": [f"{gx}_{gy}" for gx, gy in sorted(tiles)[:10]],
        "note": "Ready for Blender 5.1 DXF import without floating-point jitter.",
    }
    (args.out / "grid_index.json").write_text(json.dumps(index, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(index, indent=2))


if __name__ == "__main__":
    main()
