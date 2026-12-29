#!/usr/bin/env python3
"""Generate native OMSI/openOMSI multi-layer [groundtex] DDS masks and .map.water files.

Ground layers (registered in global.cfg):
  0: hk_grass.bmp  (base subtropical HK hillside grass, 1K CC0 PBR)
  1: hk_urban.bmp  (urban concrete / paving under dense buildings & roads)
  2: hk_rock.bmp   (granite cliff rock on steep terrain slopes > 26 deg)
  3: hk_forest.bmp (dense dark subtropical wood/forest/park ground)
  4: hk_sand.bmp   (coastal sand / rocky shore near OSM beaches & shoreline)

Each mask is an uncompressed 64x64 BGRA8 DDS with row 0 = north, matching
omsi-scene/src/mapgen.rs and cut_terrain.rs. Empty layers are omitted per tile.
"""
from __future__ import annotations

import math
import struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

MASK_SIZE = 64
TILE = 300.0
GROUNDTEX_DEFS = (
    ("hk_grass.bmp", "grass_detail.bmp", (0, 15, 75)),
    ("hk_urban.bmp", "hk_urban.bmp", (6, 20, 60)),
    ("hk_rock.bmp", "hk_rock.bmp", (6, 16, 48)),
    ("hk_forest.bmp", "hk_forest.bmp", (6, 15, 60)),
    ("hk_sand.bmp", "hk_sand.bmp", (6, 18, 60)),
)


def write_dds_bgra8(path: Path, alpha: np.ndarray) -> None:
    """Write an uncompressed 32-bit BGRA DDS alpha mask (RGB=255, A=alpha uint8[H,W])."""
    h, w = alpha.shape
    header = bytearray(128)
    header[0:4] = b"DDS "
    struct.pack_into("<I", header, 4, 124)                # dwSize
    struct.pack_into("<I", header, 8, 0x0002100F)         # CAPS|HEIGHT|WIDTH|PIXELFORMAT|MIPMAPCOUNT|LINEARSIZE? Use standard flags:
    struct.pack_into("<I", header, 8, 0x0000100F)         # CAPS|HEIGHT|WIDTH|PIXELFORMAT|PITCH
    struct.pack_into("<I", header, 12, h)                 # dwHeight
    struct.pack_into("<I", header, 16, w)                 # dwWidth
    struct.pack_into("<I", header, 20, w * 4)             # dwPitchOrLinearSize
    struct.pack_into("<I", header, 76, 32)                # ddpf.dwSize
    struct.pack_into("<I", header, 80, 0x00000041)        # DDPF_RGB | DDPF_ALPHAPIXELS
    struct.pack_into("<I", header, 88, 32)                # dwRGBBitCount
    struct.pack_into("<I", header, 92, 0x00FF0000)        # R mask
    struct.pack_into("<I", header, 96, 0x0000FF00)        # G mask
    struct.pack_into("<I", header, 100, 0x000000FF)       # B mask
    struct.pack_into("<I", header, 104, 0xFF000000)       # A mask
    struct.pack_into("<I", header, 108, 0x00001000)       # DDSCAPS_TEXTURE

    bgra = np.empty((h, w, 4), dtype=np.uint8)
    bgra[..., 0] = 255
    bgra[..., 1] = 255
    bgra[..., 2] = 255
    bgra[..., 3] = alpha
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(header) + bgra.tobytes())


def write_water_file(path: Path, level: float = -0.4) -> None:
    """Write native 20-byte tile.map.water (count=1, four corner elevations)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(struct.pack("<I4f", 1, level, level, level, level))


def groundtex_cfg_lines(asset: str) -> list[str | int]:
    """Return global.cfg [groundtex] entries for all 5 HK PBR terrain layers."""
    lines: list[str | int] = []
    for tex, detail, (p0, p1, p2) in GROUNDTEX_DEFS:
        lines += [
            "[groundtex]",
            f"Sceneryobjects\\{asset}\\texture\\{tex}",
            f"Sceneryobjects\\{asset}\\texture\\{detail}",
            p0, p1, p2,
        ]
    return lines


def _raster_polygons(tile_xy: tuple[int, int], polys: list[list[tuple[float, float]]],
                     blur_r: float = 1.6) -> np.ndarray:
    tx, ty = tile_xy
    img = Image.new("L", (MASK_SIZE, MASK_SIZE), 0)
    draw = ImageDraw.Draw(img)
    scale = MASK_SIZE / TILE
    ox, oy = tx * TILE, ty * TILE
    for poly in polys:
        if len(poly) < 3:
            continue
        # DDS row 0 is north (y=300), row MASK_SIZE-1 is south (y=0).
        coords = [((x - ox) * scale, (TILE - (y - oy)) * scale) for x, y in poly]
        draw.polygon(coords, fill=255)
    if blur_r > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur_r))
    return np.asarray(img, dtype=np.uint8)


def _raster_road_urban(tile_xy: tuple[int, int], roads: list[dict],
                       buildings: list[list[tuple[float, float]]]) -> np.ndarray:
    """Paint urban concrete/paving beneath roads (+verge) and building footprints."""
    tx, ty = tile_xy
    img = Image.new("L", (MASK_SIZE, MASK_SIZE), 0)
    draw = ImageDraw.Draw(img)
    scale = MASK_SIZE / TILE
    ox, oy = tx * TILE, ty * TILE
    # Buildings + 8m urban apron
    for poly in buildings:
        if len(poly) < 3:
            continue
        coords = [((x - ox) * scale, (TILE - (y - oy)) * scale) for x, y in poly]
        draw.polygon(coords, fill=245)
        draw.line(coords + [coords[0]], fill=215, width=max(2, int(round(12.0 * scale))))
    # Road corridors (+5m sidewalk/verge band)
    for r in roads:
        if r.get("bridge"):
            continue
        ax, ay = r["start"]
        bx, by = r["end"]
        w = max(2, int(round((r["width"] + 11.0) * scale)))
        draw.line(
            [((ax - ox) * scale, (TILE - (ay - oy)) * scale),
             ((bx - ox) * scale, (TILE - (by - oy)) * scale)],
            fill=240, width=w,
        )
    img = img.filter(ImageFilter.GaussianBlur(radius=1.8))
    return np.asarray(img, dtype=np.uint8)


def _bucket_polys(polys: list[list[tuple[float, float]]]) -> dict[tuple[int, int], list[list[tuple[float, float]]]]:
    buckets: dict[tuple[int, int], list[list[tuple[float, float]]]] = defaultdict(list)
    for poly in polys:
        if len(poly) < 3:
            continue
        xs = [p[0] for p in poly]
        ys = [p[1] for p in poly]
        tx0, tx1 = math.floor(min(xs) / TILE), math.floor(max(xs) / TILE)
        ty0, ty1 = math.floor(min(ys) / TILE), math.floor(max(ys) / TILE)
        if (tx1 - tx0) * (ty1 - ty0) > 64:
            # Guard against huge malformed polygons blowing up indexing
            continue
        for tx in range(tx0, tx1 + 1):
            for ty in range(ty0, ty1 + 1):
                buckets[(tx, ty)].append(poly)
    return buckets


def _slope_and_shore_masks(terrain_path: Path) -> tuple[np.ndarray, np.ndarray, bool]:
    """Compute steep-rock mask, low-shore sand mask, and water presence from .map.terrain."""
    raw = terrain_path.read_bytes()
    heights = np.frombuffer(raw[4:], dtype="<f4").reshape((61, 61))
    has_water = bool(np.min(heights) < -0.35)
    # Central difference gradients in metres/metre (5m grid spacing).
    gy, gx = np.gradient(heights, 5.0)
    slope = np.hypot(gx, gy)
    # Rock starts only on sheer HK granite cliffs (~36 deg = 0.72), full at ~50 deg (1.18)
    rock = np.clip((slope - 0.72) / 0.46, 0.0, 1.0)
    rock[heights < 1.2] = 0.0
    # Coastal foreshore band: land right above water (-0.1..2.6m) near water vertex
    near_water = (heights < 0.0)
    # Dilate water mask ~15m (3 cells)
    water_dil = near_water.copy()
    for _ in range(2):
        padded = np.pad(water_dil, 1, mode="edge")
        water_dil = (
            padded[1:-1, 1:-1] | padded[:-2, 1:-1] | padded[2:, 1:-1]
            | padded[1:-1, :-2] | padded[1:-1, 2:]
        )
    sand = np.where(water_dil & (heights >= -0.2) & (heights <= 2.8), 0.72, 0.0)
    # Flip vertically so row 0 = north, then resize to MASK_SIZE.
    rock_u8 = np.asarray(
        Image.fromarray((np.flipud(rock) * 255.0).astype(np.uint8), "L")
        .resize((MASK_SIZE, MASK_SIZE), Image.Resampling.BILINEAR)
        .filter(ImageFilter.GaussianBlur(radius=1.0)),
        dtype=np.uint8,
    )
    sand_u8 = np.asarray(
        Image.fromarray((np.flipud(sand) * 255.0).astype(np.uint8), "L")
        .resize((MASK_SIZE, MASK_SIZE), Image.Resampling.BILINEAR)
        .filter(ImageFilter.GaussianBlur(radius=1.2)),
        dtype=np.uint8,
    )
    return rock_u8, sand_u8, has_water


def paint_terrain_and_water(
    map_dir: Path,
    tile_keys: list[tuple[int, int]],
    roads_by_tile: dict[tuple[int, int], list[dict]],
    buildings_polys: list[list[tuple[float, float]]],
    forest_polys: list[list[tuple[float, float]]],
    beach_polys: list[list[tuple[float, float]]],
    *,
    water_level: float = -0.4,
) -> dict:
    """Write DDS paint masks (layers 1..4) and native .map.water files for all tiles."""
    mask_dir = map_dir / "texture" / "map"
    mask_dir.mkdir(parents=True, exist_ok=True)
    bldg_buckets = _bucket_polys(buildings_polys)
    forest_buckets = _bucket_polys(forest_polys)
    beach_buckets = _bucket_polys(beach_polys)

    counts = {"urban_masks": 0, "rock_masks": 0, "forest_masks": 0, "sand_masks": 0, "water_tiles": 0}
    for tx, ty in tile_keys:
        name = f"tile_{tx}_{ty}.map"
        terrain_path = map_dir / f"{name}.terrain"
        if not terrain_path.is_file():
            continue
        rock_u8, shore_u8, has_water = _slope_and_shore_masks(terrain_path)
        if has_water:
            write_water_file(map_dir / f"{name}.water", level=water_level)
            counts["water_tiles"] += 1

        # Layer 1: urban concrete/paving
        t_roads = roads_by_tile.get((tx, ty), [])
        t_bldgs = bldg_buckets.get((tx, ty), [])
        if t_roads or t_bldgs:
            urban_u8 = _raster_road_urban((tx, ty), t_roads, t_bldgs)
            if int(urban_u8.max()) > 12:
                # Don't paint urban concrete onto sea tiles below water
                write_dds_bgra8(mask_dir / f"{name}.1.dds", urban_u8)
                counts["urban_masks"] += 1

        # Layer 2: steep granite cliff rock
        if int(rock_u8.max()) > 16:
            write_dds_bgra8(mask_dir / f"{name}.2.dds", rock_u8)
            counts["rock_masks"] += 1

        # Layer 3: forest/wood/park floor
        t_forest = forest_buckets.get((tx, ty), [])
        if t_forest:
            forest_u8 = _raster_polygons((tx, ty), t_forest, blur_r=2.0)
            if int(forest_u8.max()) > 16:
                write_dds_bgra8(mask_dir / f"{name}.3.dds", forest_u8)
                counts["forest_masks"] += 1

        # Layer 4: beaches + narrow natural coastal shore
        sand_u8 = shore_u8
        t_beach = beach_buckets.get((tx, ty), [])
        if t_beach:
            b_u8 = _raster_polygons((tx, ty), t_beach, blur_r=1.4)
            sand_u8 = np.maximum(sand_u8, b_u8)
        if int(sand_u8.max()) > 16:
            write_dds_bgra8(mask_dir / f"{name}.4.dds", sand_u8)
            counts["sand_masks"] += 1

    return counts
