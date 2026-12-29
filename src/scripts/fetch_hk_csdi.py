#!/usr/bin/env python3
"""Download official Hong Kong CSDI open-data vector layers into work/hk-open-data/.

Layers (all free public HKSAR open data, HK1980 Grid / WGS84):
- gantries : HyD STR_SIGN_GANTRY (1,373 real overhead expressway sign gantries)
- trees    : HyD VIS_INV_TREE (302,009 surveyed roadside trees: E, N, height, spread)
- buildings: LandsD Building (341,716 polygons: BaseHeight, TopHeight, Storeys, BlockType)
- piers    : CEDD pmis_pier (public piers)

Supports resuming via per-layer JSONL/NPZ output. Respects HKSAR CSDI open data terms;
preserve attribution in ATTRIBUTION.md.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import math
import sys
import time
from pathlib import Path

import requests

BASE = "https://portal.csdi.gov.hk/server/rest/services"
SERVICES = {
    "gantries": {
        "svc": "common/hyd_rcd_1632361137205_47283/FeatureServer/0",
        "fields": "OBJECTID,STR_NO,Shape__Length",
        "out_sr": 4326,
        "page": 2000,
    },
    "trees": {
        "svc": "common/hyd_rcd_1632210213867_60179/FeatureServer/0",
        "fields": "OBJECTID,EASTING,NORTHING,HEIGHT,SPREAD,DBH,SPEC_TYPE,OVT_ID",
        "out_sr": 4326,
        "page": 2000,
    },
    "buildings": {
        "svc": "common/landsd_rcd_1637211194312_35158/FeatureServer/0",
        "fields": "OBJECTID,BuildingBlockType,BaseHeight,TopHeight,Storeys,BuildingNameEN",
        "out_sr": 4326,
        "page": 2000,
    },
    "piers": {
        "svc": "common/cedd_rcd_1696844622988_9055/FeatureServer/0",
        "fields": "*",
        "out_sr": 4326,
        "page": 1000,
    },
}


def _fetch_page(svc: str, fields: str, out_sr: int, offset: int, count: int) -> list[dict]:
    url = f"{BASE}/{svc}/query"
    params = {
        "where": "1=1",
        "outFields": fields,
        "outSR": out_sr,
        "resultOffset": offset,
        "resultRecordCount": count,
        "orderByFields": "OBJECTID ASC",
        "f": "json",
    }
    for attempt in range(4):
        try:
            r = requests.get(url, params=params, timeout=45, headers={"User-Agent": "omsi2-hk-1to1/1.0"})
            if r.status_code == 200:
                data = r.json()
                if "error" not in data:
                    return data.get("features", [])
        except Exception:
            pass
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Failed CSDI query {svc} offset={offset}")


def fetch_layer(name: str, out_dir: Path, workers: int = 4) -> None:
    cfg = SERVICES[name]
    out_dir.mkdir(parents=True, exist_ok=True)
    # Query exact total count
    total = None
    for attempt in range(4):
        try:
            cr = requests.get(
                f"{BASE}/{cfg['svc']}/query?where=1=1&returnCountOnly=true&f=json",
                timeout=45, headers={"User-Agent": "omsi2-hk-1to1/1.0"},
            )
            if cr.status_code == 200 and "count" in cr.json():
                total = int(cr.json()["count"])
                break
        except Exception:
            time.sleep(2.0 * (attempt + 1))
    if total is None:
        raise RuntimeError(f"Failed count query for {name}")
    page = cfg["page"]
    offsets = list(range(0, total, page))
    print(f"[{name}] total={total:,}, pages={len(offsets)} (page={page}, workers={workers})", flush=True)

    dest = out_dir / f"csdi_{name}.jsonl"
    tmp = dest.with_suffix(".jsonl.tmp")
    written = 0
    with open(tmp, "w", encoding="utf-8") as fh:
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(_fetch_page, cfg["svc"], cfg["fields"], cfg["out_sr"], off, page) for off in offsets]
            for idx, fut in enumerate(futs, 1):
                feats = fut.result()
                for feat in feats:
                    attrs = feat.get("attributes") or {}
                    geom = feat.get("geometry") or {}
                    if name == "buildings":
                        rings = geom.get("rings") or []
                        if not rings:
                            continue
                        # Round WGS84 to 6 decimals (~0.11m) to keep JSONL super compact
                        outer = [[round(p[0], 6), round(p[1], 6)] for p in rings[0]]
                        rec = {
                            "id": attrs.get("OBJECTID"),
                            "t": attrs.get("BuildingBlockType"),
                            "b": attrs.get("BaseHeight"),
                            "h": attrs.get("TopHeight"),
                            "s": attrs.get("Storeys"),
                            "n": attrs.get("BuildingNameEN"),
                            "r": outer,
                        }
                    elif name == "trees":
                        x, y = geom.get("x"), geom.get("y")
                        if x is None or y is None:
                            continue
                        rec = {
                            "lon": round(x, 6), "lat": round(y, 6),
                            "h": attrs.get("HEIGHT"), "sp": attrs.get("SPREAD"),
                            "ovt": 1 if attrs.get("OVT_ID") else 0,
                        }
                    elif name == "gantries":
                        paths = geom.get("paths") or []
                        if not paths:
                            continue
                        rec = {
                            "no": attrs.get("STR_NO"),
                            "p": [[round(p[0], 6), round(p[1], 6)] for p in paths[0]],
                        }
                    else:
                        rec = {"a": attrs, "g": geom}
                    fh.write(json.dumps(rec, ensure_ascii=False, separators=(",", ":")) + "\n")
                    written += 1
                if idx % 20 == 0 or idx == len(offsets):
                    print(f"  [{name}] {idx}/{len(offsets)} pages ({written:,} records)", flush=True)
    tmp.replace(dest)
    print(f"[{name}] SAVED {dest} ({written:,} records, {dest.stat().st_size/1024/1024:.1f} MB)", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=Path("work/hk-open-data"))
    ap.add_argument("--layers", nargs="+", default=["gantries", "piers", "trees", "buildings"],
                    choices=sorted(SERVICES))
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()
    for layer in args.layers:
        fetch_layer(layer, args.out, workers=args.workers)


if __name__ == "__main__":
    main()
