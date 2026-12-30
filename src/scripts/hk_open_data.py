#!/usr/bin/env python3
"""Load official HKSAR CSDI & HyD open-data layers for HK_Full v4.

Datasets cached under work/hk-open-data/ (see ATTRIBUTION.md):
- csdi_buildings.jsonl : 341,716 LandsD Building polygons (Tower/Podium, BaseHeight, TopHeight)
- lamppost_en.csv      : 145,456 HyD numbered lamp posts (exact GPS)
- csdi_trees.jsonl     : 302,009 HyD VIS_INV_TREE surveyed roadside trees (HEIGHT, SPREAD, OVT)
- csdi_gantries.jsonl  : 1,373 HyD STR_SIGN_GANTRY overhead expressway sign gantries
- csdi_piers.jsonl     : 207 CEDD public piers

All loaders filter cleanly by the build Area bounds so regional prototypes stay fast.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import re
from pathlib import Path

DEFAULT_OPEN_DATA = Path(__file__).resolve().parents[2] / "work" / "hk-open-data"

_OFFICE_RE = re.compile(
    r"\b(tower|plaza|centre|center|exchange|bank|commercial|ifc|icc|hsbc|aia|citic|"
    r"landmark|office|hotel|financial|trade|lippo|cheung kong|pacific place|times square|"
    r"harbour city|sun hung kai|hopewell|one island|two island)\b",
    re.I,
)
_CIVIC_RE = re.compile(
    r"\b(school|college|university|hospital|clinic|library|station|hall|church|temple|"
    r"government|police|fire|market|community|sports|stadium|museum|court|prison|"
    r"terminal|post office|swimming|pavilion|monastery)\b",
    re.I,
)
_IND_RE = re.compile(
    r"\b(factory|industrial|godown|warehouse|workshop|logistics|data cent|power station|substation|depot|flatted)\b",
    re.I,
)
_ESTATE_RE = re.compile(
    r"\b(estate|block\s+\d+|house|court|garden|villa|mansion|residence|residences|terrace|heights|view)\b",
    re.I,
)


def classify_landsd_building(
    block_type: str | None,
    name_en: str | None,
    height: float,
    area: float,
    oid: int,
) -> tuple[str, bool]:
    """Classify a surveyed LandsD Tower/Podium polygon into a HK v4 PBR facade texture."""
    hval = int(hashlib.blake2b(str(oid).encode(), digest_size=2).hexdigest(), 16)
    if block_type == "Podium":
        return "facade_shopfront_podium.bmp", False

    nm = (name_en or "").strip()
    if nm:
        if _IND_RE.search(nm):
            return "facade_industrial.bmp", False
        if _CIVIC_RE.search(nm):
            return "facade_civic.bmp", False
        if _OFFICE_RE.search(nm) and not re.search(r"\b(garden|estate|house)\b", nm, re.I):
            tex = "facade_glass_blue.bmp" if (hval % 3 != 0) else "facade_glass_silver.bmp"
            return tex, (height >= 26.0 and area >= 180.0)
        if _ESTATE_RE.search(nm):
            if height >= 38.0:
                choices = ("facade_estate_harmony.bmp", "facade_estate_blue.bmp", "facade_private_res.bmp")
                return choices[hval % len(choices)], (area >= 220.0)
            if height <= 12.5 and area < 150.0:
                return "facade_village.bmp", False

    # Fallback by real surveyed height & footprint area
    if height >= 115.0:
        choices = ("facade_glass_blue.bmp", "facade_glass_silver.bmp", "facade_private_res.bmp", "facade_estate_blue.bmp")
        return choices[hval % len(choices)], (area >= 200.0)
    if height >= 42.0:
        choices = ("facade_estate_harmony.bmp", "facade_estate_blue.bmp", "facade_private_res.bmp", "facade_estate_harmony.bmp")
        return choices[hval % len(choices)], (area >= 220.0)
    if height >= 16.0:
        if area >= 650.0 and hval % 3 == 0:
            return "facade_industrial.bmp", False
        choices = ("facade_tong_lau.bmp", "facade_private_res.bmp", "facade_estate_harmony.bmp", "facade_civic.bmp")
        return choices[hval % len(choices)], (area >= 180.0)
    if height <= 12.0 and area < 150.0:
        return ("facade_village.bmp" if hval % 2 == 0 else "facade_tong_lau.bmp"), False
    if area >= 450.0:
        return ("facade_civic.bmp" if hval % 2 == 0 else "facade_industrial.bmp"), False
    return "facade_tong_lau.bmp", False


def load_landsd_buildings(data_dir: Path, area, *, min_area: float = 12.0) -> list[dict]:
    """Load permanent Tower & Podium polygons inside area bounds with real BaseHeight/TopHeight."""
    path = data_dir / "csdi_buildings.jsonl"
    if not path.is_file():
        return []
    out: list[dict] = []
    # Slight padding so footprints straddling border stay intact
    w, s, e, n = area.west - 0.002, area.south - 0.002, area.east + 0.002, area.north + 0.002
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            d = json.loads(line)
            btype = d.get("t")
            if btype not in ("Tower", "Podium"):
                continue
            ring = d.get("r")
            if not ring or len(ring) < 4:
                continue
            lon0, lat0 = ring[0]
            if not (w <= lon0 <= e and s <= lat0 <= n):
                continue
            bh = d.get("b")
            th = d.get("h")
            if bh is not None and th is not None and th > bh:
                height = float(th) - float(bh)
                base_h = float(bh)
            elif d.get("s"):
                height = float(d["s"]) * 3.1
                base_h = float(bh) if bh is not None else None
            else:
                # Surveyed polygon without height attribute: modest HK low-rise default
                height = 10.5 if btype == "Podium" else 9.6
                base_h = float(bh) if bh is not None else None
            height = max(2.8, min(520.0, height))
            pts = [area.project(lat, lon) for lon, lat in ring]
            # Fast shoelace area check
            area_m2 = 0.5 * abs(sum(pts[i][0] * pts[i + 1][1] - pts[i + 1][0] * pts[i][1]
                                      for i in range(len(pts) - 1)))
            if area_m2 < min_area:
                continue
            out.append({
                "id": int(d.get("id") or 0),
                "points": pts,
                "area": area_m2,
                "height": height,
                "base_h": base_h,
                "block_type": btype,
                "name_en": d.get("n") or "",
                "source": "landsd_csdi",
            })
    return out


def load_hyd_lampposts(data_dir: Path, area) -> list[tuple[float, float]]:
    """Load exact HyD numbered lamp post positions inside area bounds."""
    path = data_dir / "lamppost_en.csv"
    if not path.is_file():
        return []
    out: list[tuple[float, float]] = []
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rd = csv.DictReader(fh)
        for row in rd:
            try:
                lat = float(row["Latitude"])
                lon = float(row["Longitude"])
            except (KeyError, ValueError, TypeError):
                continue
            if area.contains(lat, lon):
                out.append(area.project(lat, lon))
    return out


def load_hyd_trees(data_dir: Path, area) -> list[tuple[float, float, float, int]]:
    """Load HyD VIS_INV_TREE surveyed roadside trees as (x, y, height_m, is_ovt)."""
    path = data_dir / "csdi_trees.jsonl"
    if not path.is_file():
        return []
    out: list[tuple[float, float, float, int]] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            d = json.loads(line)
            lat, lon = d.get("lat"), d.get("lon")
            if lat is None or lon is None or not area.contains(lat, lon):
                continue
            h = float(d.get("h") or 7.0)
            ovt = int(d.get("ovt") or 0)
            x, y = area.project(lat, lon)
            out.append((x, y, h, ovt))
    return out


def load_hyd_gantries(data_dir: Path, area) -> list[tuple[float, float, float]]:
    """Load HyD STR_SIGN_GANTRY as (mid_x, mid_y, heading_deg_across_road)."""
    path = data_dir / "csdi_gantries.jsonl"
    if not path.is_file():
        return []
    out: list[tuple[float, float, float]] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            d = json.loads(line)
            p = d.get("p") or []
            if len(p) < 2:
                continue
            pts = [area.project(lat, lon) for lon, lat in p]
            # Pick endpoints with max separation (span across carriageway)
            p0, p1 = pts[0], max(pts[1:], key=lambda q: math.dist(pts[0], q))
            if not area.contains(p[0][1], p[0][0]):
                continue
            mx, my = (p0[0] + p1[0]) * 0.5, (p0[1] + p1[1]) * 0.5
            # Gantry span is perpendicular to traffic direction; +90 deg aligns board facing traffic
            span_hdg = math.degrees(math.atan2(p1[0] - p0[0], p1[1] - p0[1]))
            out.append((mx, my, (span_hdg + 90.0) % 360.0))
    return out


def load_cedd_piers(data_dir: Path, area) -> list[tuple[float, float]]:
    """Load CEDD pmis_pier public pier coordinates inside area bounds."""
    path = data_dir / "csdi_piers.jsonl"
    if not path.is_file():
        return []
    out: list[tuple[float, float]] = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if not line.strip():
                continue
            d = json.loads(line)
            g = d.get("g") or {}
            pts = g.get("points") or []
            if not pts:
                if "x" in g and "y" in g:
                    pts = [[g["x"], g["y"]]]
                else:
                    continue
            lon, lat = pts[0][0], pts[0][1]
            if area.contains(lat, lon):
                out.append(area.project(lat, lon))
    return out
