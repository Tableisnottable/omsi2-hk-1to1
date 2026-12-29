#!/usr/bin/env python3
"""Generate real-world Hong Kong 1:1 PBR texture sets (Diffuse + Normal + ORM + Nightmap).

Uses CC0 Poly Haven photographs cached under work/pbr-sources/ (see ATTRIBUTION.md)
layered with project-authored architectural details, weathered stains, recessed window
normals, glass roughness/metalness, and night-lit window masks. All assets are safe for
openOMSI 0.3.52 PBR Enhanced and remain compatible with classic OMSI 2.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

DEFAULT_PBR_SOURCES = Path(__file__).resolve().parents[2] / "work" / "pbr-sources"


def _load_rgb(path: Path, size: int) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    if img.size != (size, size):
        img = img.resize((size, size), Image.Resampling.LANCZOS)
    return np.asarray(img, dtype=np.float32)


def _save_bmp(path: Path, arr: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").save(path, "BMP")


def _save_png(path: Path, arr: np.ndarray, mode: str = "RGB") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode).save(path, "PNG", optimize=False)


def _height_to_normal_gl(height: np.ndarray, strength: float = 2.0) -> np.ndarray:
    """Convert a 0..1 float heightfield (H, W) into OpenGL tangent-space normal RGB uint8."""
    dx = (np.roll(height, -1, axis=1) - np.roll(height, 1, axis=1)) * 0.5 * strength
    dy = (np.roll(height, -1, axis=0) - np.roll(height, 1, axis=0)) * 0.5 * strength
    # OpenGL green-up: dy is inverted because image row index increases downward.
    nx = -dx
    ny = dy
    nz = np.ones_like(height)
    norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
    rgb = np.stack([(nx / norm) * 0.5 + 0.5, (ny / norm) * 0.5 + 0.5, (nz / norm) * 0.5 + 0.5], axis=-1)
    return np.clip(rgb * 255.0, 0, 255).astype(np.float32)


def _blend_normal_gl(base_rgb: np.ndarray, detail_rgb: np.ndarray, weight: float = 0.65) -> np.ndarray:
    """Reoriented-like blend of two OpenGL tangent-space normal maps (0..255 float arrays)."""
    b = (base_rgb / 255.0) * 2.0 - 1.0
    d = (detail_rgb / 255.0) * 2.0 - 1.0
    out = b + np.stack([d[..., 0] * weight, d[..., 1] * weight, np.zeros_like(d[..., 2])], axis=-1)
    n = np.linalg.norm(out, axis=-1, keepdims=True) + 1e-6
    return np.clip(((out / n) * 0.5 + 0.5) * 255.0, 0, 255).astype(np.float32)


def _load_source_set(sources: Path, role: str, size: int = 1024) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Load (diff, nor_gl, arm) float32 0..255 arrays for a cached Poly Haven role."""
    rdir = sources / role
    diff_path = rdir / "diff.jpg"
    if not diff_path.is_file():
        diff_path = rdir / "diff.png"
    nor_path = rdir / "nor_gl.png"
    arm_path = rdir / "arm.png"
    if not (diff_path.is_file() and nor_path.is_file() and arm_path.is_file()):
        raise FileNotFoundError(f"Missing CC0 PBR source files under {rdir}")
    return _load_rgb(diff_path, size), _load_rgb(nor_path, size), _load_rgb(arm_path, size)


def _weathering_streaks(size: int, seed: int, strength: float = 0.14) -> np.ndarray:
    """Tileable vertical subtropical Hong Kong rain-streak / grime multiplier (0.75..1.0)."""
    rng = np.random.default_rng(seed)
    coarse = rng.normal(0.0, 1.0, (16, 128)).astype(np.float32)
    img = Image.fromarray(np.clip(coarse * 40 + 128, 0, 255).astype(np.uint8), "L")
    img = img.resize((size, size), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(radius=3))
    s = (np.asarray(img, dtype=np.float32) / 255.0 - 0.5) * 2.0
    fine = rng.normal(0.0, 1.0, (64, 256)).astype(np.float32)
    fimg = Image.fromarray(np.clip(fine * 45 + 128, 0, 255).astype(np.uint8), "L")
    fimg = fimg.resize((size, size), Image.Resampling.BILINEAR)
    sf = (np.asarray(fimg, dtype=np.float32) / 255.0 - 0.5) * 2.0
    streak = np.clip(1.0 - strength * (0.65 * np.maximum(0.0, s) + 0.35 * np.maximum(0.0, sf)), 0.65, 1.0)
    # Slight darkening near base and cornice for grounded look
    y = np.linspace(0.0, 1.0, size, dtype=np.float32)[:, None]
    ao_band = 1.0 - 0.12 * np.exp(-((y - 0.0) / 0.08) ** 2) - 0.16 * np.exp(-((y - 1.0) / 0.10) ** 2)
    return (streak * ao_band)[:, :, None]


def _subtle_tint(diff: np.ndarray, target_rgb: tuple[int, int, int], mix: float = 0.72) -> np.ndarray:
    """Apply paint/tile color onto a greyscale-normalized concrete/plaster texture keeping grain."""
    lum = (0.299 * diff[..., 0] + 0.587 * diff[..., 1] + 0.114 * diff[..., 2])
    mean_lum = float(np.mean(lum)) + 1e-5
    rel = np.clip(lum / mean_lum, 0.55, 1.38)[:, :, None]
    painted = np.asarray(target_rgb, dtype=np.float32)[None, None, :] * rel
    return np.clip(diff * (1.0 - mix) + painted * mix, 0, 255)


def _save_pbr_set(folder: Path, stem: str, diff: np.ndarray, nor_gl: np.ndarray, orm: np.ndarray,
                  night: np.ndarray | None = None, *, ext: str = ".bmp") -> None:
    if ext == ".bmp":
        _save_bmp(folder / f"{stem}.bmp", diff)
    else:
        _save_png(folder / f"{stem}{ext}", diff)
    _save_png(folder / f"{stem}_normal_gl.png", nor_gl)
    _save_png(folder / f"{stem}_orm.png", orm)
    if night is not None:
        _save_bmp(folder / "night" / f"{stem}.bmp", night)


def _copy_env_material(sources: Path, role: str, folder: Path, stem: str, *,
                       size: int = 1024, tint: tuple[int, int, int] | None = None,
                       tint_mix: float = 0.0, rough_scale: float = 1.0,
                       rough_bias: float = 0.0, bright: float = 1.0) -> None:
    diff, nor, arm = _load_source_set(sources, role, size)
    if bright != 1.0:
        diff = np.clip(diff * bright, 0, 255)
    if tint is not None and tint_mix > 0.0:
        diff = _subtle_tint(diff, tint, tint_mix)
    arm_out = arm.copy()
    arm_out[..., 1] = np.clip(arm[..., 1] * rough_scale + rough_bias * 255.0, 20, 252)
    _save_pbr_set(folder, stem, diff, nor, arm_out)


def _window_palette(rng: np.random.Generator, style: str) -> tuple[np.ndarray, float, float]:
    """Return subtle dark daytime window interior RGB, glass roughness, glass metalness."""
    if style == "glass_blue":
        c = np.array([34, 62, 84], dtype=np.float32) + rng.uniform(-10, 12, 3)
        return np.clip(c, 16, 130), float(rng.uniform(0.06, 0.13)), 0.35
    if style == "glass_silver":
        c = np.array([58, 70, 78], dtype=np.float32) + rng.uniform(-10, 12, 3)
        return np.clip(c, 28, 135), float(rng.uniform(0.07, 0.14)), 0.48
    if style == "office_strip":
        c = np.array([42, 54, 60], dtype=np.float32) + rng.uniform(-8, 10, 3)
        return np.clip(c, 20, 110), float(rng.uniform(0.12, 0.22)), 0.18
    # Residential dark reflective glass with faint blinds/curtains tint
    roll = rng.random()
    if roll < 0.22:
        c = np.array([78, 74, 66], dtype=np.float32) + rng.uniform(-8, 8, 3)  # light curtains
    elif roll < 0.40:
        c = np.array([46, 56, 62], dtype=np.float32) + rng.uniform(-6, 6, 3)
    else:
        c = np.array([30, 42, 50], dtype=np.float32) + rng.uniform(-6, 8, 3)
    return np.clip(c, 18, 115), float(rng.uniform(0.09, 0.18)), 0.20


def _night_lit_color(rng: np.random.Generator, kind: str) -> np.ndarray:
    """Return realistic warm/cool Hong Kong interior lit-window RGB."""
    roll = rng.random()
    if kind in ("glass_blue", "glass_silver"):
        if roll < 0.55:
            return np.array([235, 224, 195], dtype=np.float32) * rng.uniform(0.75, 1.0)
        if roll < 0.85:
            return np.array([205, 222, 238], dtype=np.float32) * rng.uniform(0.7, 0.95)
        return np.array([255, 205, 138], dtype=np.float32) * rng.uniform(0.7, 0.95)
    # Residential HK mix: warm tungsten, cool fluorescent tubes, faint cyan TV glow
    if roll < 0.45:
        return np.array([255, 202, 128], dtype=np.float32) * rng.uniform(0.65, 1.0)
    if roll < 0.80:
        return np.array([232, 238, 226], dtype=np.float32) * rng.uniform(0.60, 0.92)
    return np.array([150, 200, 235], dtype=np.float32) * rng.uniform(0.45, 0.72)


def _generate_tiled_facade(
    sources: Path,
    out_dir: Path,
    stem: str,
    *,
    base_role: str,
    wall_tint: tuple[int, int, int],
    trim_rgb: tuple[int, int, int],
    rows: int,
    cols: int,
    win_w_frac: float,
    win_h_frac: float,
    win_style: str,
    lit_prob: float,
    ac_prob: float,
    seed: int,
    size: int = 1024,
    tile_grid: tuple[int, int] | None = None,
    tint_mix: float = 0.76,
    weather: float = 0.16,
    spandrel_rgb: tuple[int, int, int] | None = None,
    balcony: bool = False,
    fins: bool = False,
    window_band: bool = False,
    frame_rgb: tuple[int, int, int] = (92, 96, 100),
    mullions: tuple[int, int] = (2, 1),
) -> None:
    """Build a crisp 1024x1024 HK architectural facade PBR + nightmap set."""
    rng = np.random.default_rng(seed)
    base_d, base_n, base_arm = _load_source_set(sources, base_role, size)
    wall = _subtle_tint(base_d, wall_tint, tint_mix)
    height_map = np.full((size, size), 0.78, dtype=np.float32)
    orm = base_arm.copy()
    orm[..., 1] = np.clip(orm[..., 1] * 0.95 + 18.0, 145, 245)  # matte/satin concrete/tile
    orm[..., 2] = 0.0  # dielectric wall
    night = np.zeros((size, size, 3), dtype=np.float32)

    # Optional mosaic / ceramic exterior wall tile lines (classic HK towers)
    if tile_grid is not None:
        tx, ty = tile_grid
        gx = (np.arange(size) % max(2, size // tx)) == 0
        gy = (np.arange(size) % max(2, size // ty)) == 0
        grout = gx[None, :] | gy[:, None]
        wall[grout] *= 0.86
        height_map[grout] -= 0.12

    # Horizontal floor slab seams / spandrel bands
    cell_h = size / rows
    cell_w = size / cols
    for r in range(rows):
        y0 = int(round(r * cell_h))
        y1 = int(round((r + 1) * cell_h))
        # Subtle colour drift per floor for realistic concrete panels
        wall[y0:y1] *= rng.uniform(0.95, 1.04)
        slab_h = max(3, int(cell_h * 0.07))
        if spandrel_rgb is not None:
            band_h = max(8, int(cell_h * (1.0 - win_h_frac) * 0.85))
            wall[y0:y0 + band_h] = _subtle_tint(base_d[y0:y0 + band_h], spandrel_rgb, 0.82)
            orm[y0:y0 + band_h, :, 1] = 108.0
            orm[y0:y0 + band_h, :, 2] = 42.0
            height_map[y0:y0 + band_h] = 0.84
        else:
            wall[y0:y0 + slab_h] = wall[y0:y0 + slab_h] * 0.88 + np.asarray(trim_rgb, np.float32) * 0.12
            height_map[y0:y0 + slab_h] = 0.86
        # Vertical expansion joints / fins
        for c in range(cols):
            x0 = int(round(c * cell_w))
            x1 = int(round((c + 1) * cell_w))
            wall[y0:y1, x0:min(size, x0 + 2)] *= 0.84
            height_map[y0:y1, x0:min(size, x0 + 2)] -= 0.08
            if fins:
                fw = max(4, int(cell_w * 0.06))
                wall[y0:y1, x0:min(size, x0 + fw)] = np.asarray(trim_rgb, np.float32) * rng.uniform(0.92, 1.04)
                height_map[y0:y1, x0:min(size, x0 + fw)] = 0.96
                orm[y0:y1, x0:min(size, x0 + fw), 1] = 95.0
                orm[y0:y1, x0:min(size, x0 + fw), 2] = 140.0

            # Window rectangle
            ww = cell_w if window_band else cell_w * win_w_frac
            wh = cell_h * win_h_frac
            wx0 = int(round(x0 + (cell_w - ww) * 0.5))
            wx1 = int(round(wx0 + ww))
            wy0 = int(round(y0 + cell_h * (0.20 if not spandrel_rgb else 0.24)))
            wy1 = min(y1 - 4, int(round(wy0 + wh)))
            if wx1 - wx0 < 8 or wy1 - wy0 < 8:
                continue

            # Outer recessed surround & sill (real HK window shadow/drip edge)
            if not window_band and win_style not in ("glass_blue", "glass_silver"):
                pad = max(3, int(cell_w * 0.025))
                sx0, sx1 = max(0, wx0 - pad), min(size, wx1 + pad)
                sy0, sy1 = max(0, wy0 - pad), min(size, wy1 + pad)
                wall[sy0:sy1, sx0:sx1] = np.asarray(trim_rgb, np.float32) * 0.96
                height_map[sy0:sy1, sx0:sx1] = 0.88
                # Projecting sill below window
                sill_y1 = min(y1, wy1 + max(4, int(cell_h * 0.045)))
                wall[wy1:sill_y1, max(0, wx0 - pad - 2):min(size, wx1 + pad + 2)] = np.asarray(trim_rgb, np.float32) * 1.02
                height_map[wy1:sill_y1, max(0, wx0 - pad - 2):min(size, wx1 + pad + 2)] = 0.95
                # Subtle rust/rain drip below sill corners
                drip_y1 = min(y1, sill_y1 + int(cell_h * 0.16))
                if drip_y1 > sill_y1 and weather > 0.08:
                    grad = np.linspace(0.84, 1.0, drip_y1 - sill_y1, dtype=np.float32)[:, None, None]
                    wall[sill_y1:drip_y1, wx0:wx1] *= (1.0 - weather * 0.5) + weather * 0.5 * grad

            # Glass pane base + vertical sky reflection gradient
            pane_col, g_rough, g_metal = _window_palette(rng, win_style)
            pane_h = wy1 - wy0
            pane_w = wx1 - wx0
            vgrad = np.linspace(1.22, 0.72, pane_h, dtype=np.float32)[:, None, None]
            sky_hint = np.array([115, 148, 178], dtype=np.float32) if win_style.startswith("glass") else np.array([92, 118, 138], dtype=np.float32)
            glass_img = np.clip(pane_col[None, None, :] * vgrad + sky_hint[None, None, :] * np.linspace(0.28, 0.04, pane_h, dtype=np.float32)[:, None, None], 0, 255)
            # Subtle interior Venetian blinds / curtain texture
            if rng.random() < 0.45:
                blind_h = int(pane_h * rng.uniform(0.25, 0.65))
                stripe = (np.arange(blind_h) % 4 < 2).astype(np.float32)[:, None, None]
                glass_img[:blind_h] = glass_img[:blind_h] * 0.62 + np.array([145, 140, 128], np.float32) * (0.28 + 0.10 * stripe)
            wall[wy0:wy1, wx0:wx1] = glass_img
            height_map[wy0:wy1, wx0:wx1] = 0.25  # recessed behind facade plane!
            orm[wy0:wy1, wx0:wx1, 0] = 175.0  # AO inside recess
            orm[wy0:wy1, wx0:wx1, 1] = g_rough * 255.0
            orm[wy0:wy1, wx0:wx1, 2] = g_metal * 255.0

            # Night lit window (skip dark curtain/frame pixels realistically)
            if rng.random() < lit_prob:
                lit_c = _night_lit_color(rng, win_style)
                # Subtle interior vertical gradient (brighter ceiling lamp / soft floor falloff)
                ng = np.linspace(1.05, 0.65, pane_h, dtype=np.float32)[:, None, None]
                if win_style.startswith("glass"):
                    # Office fluorescent ceiling bands
                    band = (0.72 + 0.28 * np.sin(np.linspace(0, 3 * math.pi, pane_h)))[:, None, None]
                    night[wy0:wy1, wx0:wx1] = np.clip(lit_c[None, None, :] * ng * band, 0, 255)
                else:
                    # Partial room lighting or curtains
                    lit_tile = lit_c[None, None, :] * ng
                    if rng.random() < 0.35:
                        lx0 = int(pane_w * rng.uniform(0.0, 0.35))
                        lx1 = int(pane_w * rng.uniform(0.65, 1.0))
                        night[wy0:wy1, wx0 + lx0:wx0 + lx1] = np.clip(lit_tile, 0, 255)
                    else:
                        night[wy0:wy1, wx0:wx1] = np.clip(lit_tile, 0, 255)

            # Frame perimeter & mullions (opaque, unlit at night!)
            fcol = np.asarray(frame_rgb, dtype=np.float32)
            ft = max(2, int(min(pane_w, pane_h) * 0.045))
            for sl in (
                (slice(wy0, wy0 + ft), slice(wx0, wx1)),
                (slice(wy1 - ft, wy1), slice(wx0, wx1)),
                (slice(wy0, wy1), slice(wx0, wx0 + ft)),
                (slice(wy0, wy1), slice(wx1 - ft, wx1)),
            ):
                wall[sl] = fcol
                height_map[sl] = 0.56
                orm[sl[0], sl[1], 1] = 105.0
                orm[sl[0], sl[1], 2] = 170.0
                night[sl] = 0.0
            mx, my = mullions
            for k in range(1, mx):
                px = int(wx0 + pane_w * k / mx)
                sl = (slice(wy0, wy1), slice(max(0, px - ft // 2), min(size, px + max(1, ft // 2))))
                wall[sl] = fcol
                height_map[sl] = 0.56
                orm[sl[0], sl[1], 1] = 105.0
                orm[sl[0], sl[1], 2] = 170.0
                night[sl] = 0.0
            for k in range(1, my):
                py = int(wy0 + pane_h * k / my)
                sl = (slice(max(0, py - ft // 2), min(size, py + max(1, ft // 2))), slice(wx0, wx1))
                wall[sl] = fcol
                height_map[sl] = 0.56
                orm[sl[0], sl[1], 1] = 105.0
                orm[sl[0], sl[1], 2] = 170.0
                night[sl] = 0.0

            # Optional HK projecting balcony slab + glass/metal rail
            if balcony and wy1 + 16 < y1:
                by0 = wy1 - int(pane_h * 0.16)
                by1 = min(y1 - 2, wy1 + int(cell_h * 0.08))
                wall[by0:by0 + 3, wx0:wx1] = np.array([175, 182, 186], np.float32)
                wall[by0 + 3:by1, wx0:wx1] = wall[by0 + 3:by1, wx0:wx1] * 0.55 + np.array([120, 140, 152], np.float32) * 0.45
                wall[by1 - 5:by1, wx0:wx1] = np.asarray(trim_rgb, np.float32) * 0.90
                height_map[by0:by1, wx0:wx1] = 0.98
                orm[by0:by1, wx0:wx1, 1] = 58.0
                orm[by0:by1, wx0:wx1, 2] = 45.0
                night[by0:by1, wx0:wx1] *= 0.45

            # Optional HK iconic window-type AC unit tucked beside/below window
            if ac_prob > 0.0 and rng.random() < ac_prob:
                ac_w = max(12, int(cell_w * 0.22))
                ac_h = max(8, int(cell_h * 0.14))
                ac_x0 = wx0 + 4 if rng.random() < 0.5 else max(wx0, wx1 - ac_w - 4)
                ac_y0 = min(y1 - ac_h - 3, wy1 - ac_h // 2)
                ac_x1, ac_y1 = min(size, ac_x0 + ac_w), min(size, ac_y0 + ac_h)
                if ac_x1 > ac_x0 + 4 and ac_y1 > ac_y0 + 4:
                    wall[ac_y0:ac_y1, ac_x0:ac_x1] = np.array([204, 200, 188], np.float32) * rng.uniform(0.84, 1.02)
                    # Vent grille
                    gx_split = ac_x0 + (ac_x1 - ac_x0) // 2
                    wall[ac_y0 + 2:ac_y1 - 2, ac_x0 + 2:gx_split] = np.array([58, 60, 62], np.float32)
                    wall[ac_y0 + 3:ac_y1 - 3:2, ac_x0 + 2:gx_split] = np.array([105, 106, 102], np.float32)
                    height_map[ac_y0:ac_y1, ac_x0:ac_x1] = 1.0
                    orm[ac_y0:ac_y1, ac_x0:ac_x1, 1] = 148.0
                    orm[ac_y0:ac_y1, ac_x0:ac_x1, 2] = 65.0
                    night[ac_y0:ac_y1, ac_x0:ac_x1] = 0.0

    # Apply realistic subtropical rain streaks / ambient weathering across opaque facade
    if weather > 0.0:
        wmask = _weathering_streaks(size, seed + 17, strength=weather)
        is_glass = orm[..., 2] > 28
        wall = np.where(is_glass[..., None], wall, wall * wmask)

    nor_arch = _height_to_normal_gl(height_map, strength=7.0)
    # Keep concrete micro-detail on walls, smooth normal on glass panes!
    is_glass = orm[..., 1] < 52
    nor_mix = _blend_normal_gl(base_n, nor_arch, weight=0.92)
    nor_final = np.where(is_glass[..., None], nor_arch, nor_mix)
    _save_pbr_set(out_dir, stem, wall, nor_final, orm, night=night)


def _generate_shopfront_podium(sources: Path, out_dir: Path, size: int = 1024) -> None:
    """HK street-level commercial podium / retail facade with awnings, shutters & generic signs."""
    rng = np.random.default_rng(707)
    base_d, base_n, base_arm = _load_source_set(sources, "concrete", size)
    wall = _subtle_tint(base_d, (176, 170, 160), 0.72)
    height_map = np.full((size, size), 0.80, dtype=np.float32)
    orm = base_arm.copy()
    orm[..., 1] = np.clip(orm[..., 1] * 0.9 + 20.0, 140, 240)
    orm[..., 2] = 0.0
    night = np.zeros((size, size, 3), dtype=np.float32)

    # Upper two floors (0..580px): podium offices/restaurants with ribbon windows
    for floor_y0, floor_y1 in ((28, 250), (295, 515)):
        wy0, wy1 = floor_y0 + 36, floor_y1 - 30
        for c in range(4):
            wx0, wx1 = c * 256 + 18, (c + 1) * 256 - 18
            col, gr, gm = _window_palette(rng, "office_strip")
            wall[wy0:wy1, wx0:wx1] = col[None, None, :] * np.linspace(1.2, 0.78, wy1 - wy0)[:, None, None]
            height_map[wy0:wy1, wx0:wx1] = 0.30
            orm[wy0:wy1, wx0:wx1, 1] = gr * 255.0
            orm[wy0:wy1, wx0:wx1, 2] = gm * 255.0
            if rng.random() < 0.65:
                night[wy0:wy1, wx0:wx1] = _night_lit_color(rng, "glass_blue") * 0.88
            # Mullions
            for mx in (wx0, wx1 - 5, (wx0 + wx1) // 2 - 2):
                wall[wy0:wy1, mx:mx + 5] = (64, 68, 72)
                height_map[wy0:wy1, mx:mx + 5] = 0.62
                night[wy0:wy1, mx:mx + 5] = 0.0

    # Cornice canopy + fascia lightbox sign strip (540..645px) — generic colors, no trademarks!
    wall[535:560, :] = _subtle_tint(base_d[535:560, :], (96, 102, 106), 0.85)
    height_map[535:560, :] = 1.0
    shop_palettes = [
        ((158, 36, 38), (244, 232, 200)),   # classic HK red/cream diner
        ((24, 92, 74), (240, 246, 238)),    # teal-green pharmacy/mart style
        ((28, 74, 134), (240, 242, 248)),   # deep blue retail/bank style
        ((212, 148, 38), (52, 34, 24)),     # warm amber bakery/cafe style
    ]
    for c, (bg, fg) in enumerate(shop_palettes):
        sx0, sx1 = c * 256 + 10, (c + 1) * 256 - 10
        sy0, sy1 = 568, 646
        wall[sy0:sy1, sx0:sx1] = bg
        height_map[sy0:sy1, sx0:sx1] = 0.94
        orm[sy0:sy1, sx0:sx1, 1] = 68.0
        # Glowing fascia lightbox at night!
        night[sy0 + 4:sy1 - 4, sx0 + 4:sx1 - 4] = np.asarray(bg, np.float32) * 0.65 + np.asarray(fg, np.float32) * 0.35
        # Subtle geometric bar motif (no trademarked text/logos!)
        wall[sy0 + 22:sy0 + 38, sx0 + 28:sx0 + 118] = fg
        wall[sy0 + 44:sy0 + 54, sx0 + 28:sx0 + 178] = fg
        night[sy0 + 22:sy0 + 38, sx0 + 28:sx0 + 118] = fg
        night[sy0 + 44:sy0 + 54, sx0 + 28:sx0 + 178] = fg

    # Ground-floor dark granite piers + glazed shopfronts + one metal roller shutter bay
    wall[646:1024, :] = _subtle_tint(base_d[646:1024, :], (96, 94, 90), 0.78)
    for c in range(4):
        bx0, bx1 = c * 256 + 22, (c + 1) * 256 - 22
        by0, by1 = 686, 1008
        if c == 2:
            # Corrugated security roller shutter (iconic HK side-street detail)
            slats = (np.arange(by1 - by0) % 10 < 5).astype(np.float32)[:, None, None]
            wall[by0:by1, bx0:bx1] = 108.0 + 28.0 * slats + rng.normal(0, 3, (by1 - by0, bx1 - bx0, 1))
            height_map[by0:by1, bx0:bx1] = 0.55 + 0.14 * slats[..., 0]
            orm[by0:by1, bx0:bx1, 1] = 128.0
            orm[by0:by1, bx0:bx1, 2] = 190.0
        else:
            # Bright welcoming HK shop interior glow visible through glass
            interior = np.array([175, 162, 138], np.float32) if c != 1 else np.array([162, 184, 178], np.float32)
            vgrad = np.linspace(1.05, 0.55, by1 - by0, np.float32)[:, None, None]
            wall[by0:by1, bx0:bx1] = interior[None, None, :] * 0.42 * vgrad + np.array([34, 48, 56], np.float32) * 0.58
            height_map[by0:by1, bx0:bx1] = 0.20
            orm[by0:by1, bx0:bx1, 1] = 28.0
            orm[by0:by1, bx0:bx1, 2] = 25.0
            night[by0:by1, bx0:bx1] = np.clip(interior[None, None, :] * 0.68 * np.linspace(1.08, 0.62, by1 - by0)[:, None, None], 0, 255)
            # Stainless steel shopfront frame
            for px in (bx0, bx1 - 6, (bx0 + bx1) // 2 - 3):
                wall[by0:by1, px:px + 6] = (150, 154, 158)
                orm[by0:by1, px:px + 6, 1] = 65.0
                orm[by0:by1, px:px + 6, 2] = 220.0
                night[by0:by1, px:px + 6] = 0.0
        # Sidewalk base kickplate
        wall[1008:1024, :] = _subtle_tint(base_d[1008:1024, :], (72, 70, 66), 0.85)
        height_map[1008:1024, :] = 0.90

    wall *= _weathering_streaks(size, 719, strength=0.12)
    nor_arch = _height_to_normal_gl(height_map, strength=7.5)
    nor_final = _blend_normal_gl(base_n, nor_arch, weight=0.90)
    _save_pbr_set(out_dir, "facade_shopfront_podium", wall, nor_final, orm, night=night)


def _generate_rooftop(sources: Path, out_dir: Path, size: int = 1024) -> None:
    """Weathered HK concrete/bitumen rooftop membrane with parapet grid and AC chiller patches."""
    diff, nor, arm = _load_source_set(sources, "urban_ground", size)
    roof = _subtle_tint(diff, (124, 122, 116), 0.62)
    height = np.full((size, size), 0.60, dtype=np.float32)
    # Expansion grid seams (waterproofed flat HK roof panels)
    step = size // 8
    for i in range(0, size, step):
        roof[i:i + 3, :] *= 0.72
        roof[:, i:i + 3] *= 0.72
        height[i:i + 3, :] = 0.42
        height[:, i:i + 3] = 0.42
    # Two subtle HVAC equipment pads / skylight grates
    for (x0, y0, x1, y1) in ((160, 180, 340, 310), (620, 580, 810, 740)):
        roof[y0:y1, x0:x1] = np.array([148, 150, 146], np.float32)
        roof[y0 + 18:y1 - 18, x0 + 22:x1 - 22] = np.array([80, 84, 86], np.float32)
        roof[y0 + 18:y1 - 18:8, x0 + 22:x1 - 22] = np.array([118, 120, 120], np.float32)
        height[y0:y1, x0:x1] = 0.90
    nor_final = _blend_normal_gl(nor, _height_to_normal_gl(height, 5.0), weight=0.75)
    orm = arm.copy()
    orm[..., 1] = np.clip(orm[..., 1] * 1.0 + 35.0, 165, 250)
    orm[..., 2] = 10.0
    _save_pbr_set(out_dir, "facade_roof", roof, nor_final, orm)


def _generate_tunnel_wall(sources: Path, out_dir: Path, size: int = 1024) -> None:
    """HK cross-harbour/expressway ceramic-tiled tunnel interior wall with glowing LED light strip."""
    base_d, base_n, base_arm = _load_source_set(sources, "concrete", size)
    # Upper ceramic off-white tiles (rows 0..640)
    wall = np.full((size, size, 3), 192.0, dtype=np.float32)
    wall[:640] = _subtle_tint(base_d[:640], (202, 204, 198), 0.78)
    height = np.full((size, size), 0.72, dtype=np.float32)
    orm = base_arm.copy()
    orm[:640, :, 1] = 74.0   # glossy ceramic tiles catch headlights!
    orm[:640, :, 2] = 12.0
    night = np.zeros((size, size, 3), dtype=np.float32)

    # Ceramic tile grout grid
    tw, th = 64, 32
    gx = (np.arange(size) % tw) < 2
    gy = (np.arange(640) % th) < 2
    grout = gx[None, :] | gy[:, None]
    wall[:640][grout] *= 0.72
    height[:640][grout] = 0.42
    # Iconic HK teal/yellow stripe + emergency niche reflection bar
    wall[580:622, :] = np.array([218, 174, 42], np.float32)  # HK hazard amber/yellow line
    wall[622:640, :] = np.array([42, 46, 48], np.float32)
    # Lower concrete Jersey dado wall (640..1024)
    wall[640:] = _subtle_tint(base_d[640:], (118, 120, 118), 0.65)
    orm[640:, :, 1] = 205.0
    orm[640:, :, 2] = 0.0
    # Soffit steel tray & bright continuous white LED tunnel light strip at top (rows 20..76)
    wall[:92] = np.array([62, 66, 70], np.float32)
    wall[26:62, :] = np.array([248, 244, 228], np.float32)
    night[26:62, :] = np.array([255, 248, 226], np.float32)
    # Recessed LED fixture dividers
    wall[26:62, ::128] = (72, 74, 76)
    night[26:62, ::128] = (0, 0, 0)
    # Lower exhaust grime darkening
    y = np.linspace(0.0, 1.0, 384, dtype=np.float32)[:, None, None]
    wall[640:] *= (0.72 + 0.28 * (1.0 - y * 0.55))
    # Subtle cat-eye reflector dashes along dado wall
    for cx in range(64, size, 256):
        wall[740:756, cx:cx + 28] = (242, 232, 168)
        night[740:756, cx:cx + 28] = (255, 235, 145)

    nor_arch = _height_to_normal_gl(height, strength=6.0)
    nor_final = _blend_normal_gl(base_n, nor_arch, weight=0.75)
    _save_pbr_set(out_dir, "tunnel_panels", wall, nor_final, orm, night=night)


def _generate_road_materials(sources: Path, splines_tex: Path, objects_tex: Path,
                             used_profiles: set[str], road_re: str, size: int = 1024) -> set[str]:
    """Copy full 1K CC0 asphalt, paving & concrete PBR maps + full-1K HK marked asphalt."""
    import re
    pat = re.compile(road_re)
    # Full 1K CC0 asphalt (fixing broken 1.3KB flat rough map with real Poly Haven ARM!)
    a_diff, a_nor, a_arm = _load_source_set(sources, "asphalt", size)
    # Lift Poly Haven dark-brown asphalt to authentic sun-weathered HK charcoal tarmac (~RGB 58-72)
    a_lum = np.mean(a_diff, axis=-1, keepdims=True)
    a_grey = a_diff * 0.35 + a_lum * 0.65
    a_diff_hk = np.clip(a_grey * np.array([1.22, 1.24, 1.28], np.float32) + np.array([22, 23, 26], np.float32), 0, 255)
    a_orm = a_arm.copy()
    a_orm[..., 1] = np.clip(a_arm[..., 1] * 0.88 + 8.0, 122, 232)
    for folder in (splines_tex, objects_tex):
        _save_pbr_set(folder, "asphalt", a_diff_hk, a_nor, a_orm)

    # HK sidewalk brick paving & concrete kerb/viaduct materials on splines + objects
    _copy_env_material(sources, "paving", splines_tex, "hk_sidewalk", size=size,
                       tint=(172, 146, 132), tint_mix=0.22, rough_scale=0.95, bright=0.95)
    _copy_env_material(sources, "concrete", splines_tex, "hk_concrete", size=size,
                       tint=(172, 170, 162), tint_mix=0.35, rough_scale=1.0, bright=0.96)
    _copy_env_material(sources, "concrete", objects_tex, "hk_concrete", size=size,
                       tint=(172, 170, 162), tint_mix=0.35, rough_scale=1.0, bright=0.96)

    road_period = 8.0
    marked: set[str] = set()
    written_stems: set[str] = set()
    for name in sorted(used_profiles):
        # Accept optional _br.sli / _ex.sli / _sv.sli suffixes as well
        base_name = name.replace("_br.sli", ".sli").replace("_ex.sli", ".sli").replace("_sv.sli", ".sli")
        m = pat.fullmatch(base_name)
        if not m:
            continue
        width, lanes = float(m[1]), int(m[2])
        is_highway = width >= 9.5 and lanes >= 2
        if lanes < 2 and not is_highway:
            continue
        if width / max(1, lanes) < 2.4:
            continue
        stem = Path(base_name).stem + "_marked"
        if stem in written_stems:
            marked.add(name)
            continue
        written_stems.add(stem)
        repeats = max(1, round(width / road_period))
        u = (np.arange(size, dtype=np.float32) + 0.5) / size
        v = (np.arange(size, dtype=np.float32) + 0.5) / size * road_period

        # Subtle worn tyre tracks down each lane centre for instant photographic realism!
        lane_centres = (np.arange(lanes, dtype=np.float32) + 0.5) / lanes
        wear = np.zeros(size, dtype=np.float32)
        for lc in lane_centres:
            for off in (-0.85 / width, 0.85 / width):
                wear += np.exp(-((u - (lc + off)) * width / 0.38) ** 2)
        wear = np.clip(wear, 0.0, 1.0)

        # Dashed white lane dividers (HK crisp 0.14m wide, 2.2m dash / 5.8m gap)
        dividers = np.arange(1, lanes, dtype=np.float32) / lanes
        across = np.min(np.abs(u[:, None] - dividers[None, :]), axis=1) * width if len(dividers) else np.full(size, 99.0)
        stripe_lane = np.clip((0.075 + width / (2 * size) - across) * size / width, 0, 1)
        dash = np.clip((1.15 + road_period / (2 * size) - np.abs(v - road_period * 0.5)) * size / road_period, 0, 1)
        paint_alpha = dash[:, None] * stripe_lane[None, :]

        # Crisp solid edge lines on wider roads (>= 6.8m)
        if width >= 6.8:
            edge_dist = np.minimum(np.abs(u * width - 0.24), np.abs((1.0 - u) * width - 0.24))
            edge_stripe = np.clip((0.075 + width / (2 * size) - edge_dist) * size / width, 0, 1)
            paint_alpha = np.maximum(paint_alpha, edge_stripe[None, :] * (0.95 if is_highway else 0.78))

        alpha3 = paint_alpha[:, :, None]
        idx_x = (np.arange(size) * repeats) % size

        d_tile = a_diff_hk[:, idx_x, :].copy()
        # Slightly darken tyre wear bands and polish them (lower roughness!)
        d_tile *= (1.0 - 0.14 * wear[None, :, None])
        paint_col = np.array([228, 226, 214], dtype=np.float32)
        d_out = d_tile * (1.0 - alpha3 * 0.88) + paint_col * (alpha3 * 0.88)

        n_tile = a_nor[:, idx_x, :].copy()
        n_out = n_tile * (1.0 - alpha3 * 0.55) + np.array([128, 128, 255], np.float32) * (alpha3 * 0.55)

        o_tile = a_orm[:, idx_x, :].copy()
        o_tile[..., 1] = np.clip(o_tile[..., 1] * (1.0 - 0.20 * wear[None, :]), 95, 238)
        # Road paint is slightly glossier (thermoplastic resin!)
        o_tile[..., 1] = o_tile[..., 1] * (1.0 - paint_alpha * 0.42) + 108.0 * (paint_alpha * 0.42)

        _save_pbr_set(splines_tex, stem, d_out, n_out, o_tile)
        marked.add(name)
    return marked


def _generate_foliage_texture(out_dir: Path, name: str, palette: list[tuple[int, int, int]], seed: int, size: int = 512) -> None:
    """Organic alpha-cutout subtropical leaf cluster texture for crossed-plane HK trees."""
    rng = np.random.default_rng(seed)
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = size * 0.5, size * 0.50

    # Organic forked branches reaching into the canopy
    for b_idx in range(9):
        ang = -math.pi * 0.92 + (b_idx / 8.0) * math.pi * 0.84 + rng.uniform(-0.08, 0.08)
        r = rng.uniform(size * 0.22, size * 0.36)
        x1, y1 = cx + math.cos(ang) * r * 0.55, cy + size * 0.22 + math.sin(ang) * r * 0.55
        x2, y2 = cx + math.cos(ang + rng.uniform(-0.22, 0.22)) * r, cy + size * 0.14 + math.sin(ang) * r
        draw.line((cx, cy + size * 0.36, x1, y1, x2, y2), fill=(58, 44, 34, 255), width=max(3, size // 64))

    # Build 38 organic sub-clusters around the crown with natural sky gaps between boughs
    clusters = []
    for _ in range(38):
        ang = rng.uniform(0, math.tau)
        rad = (rng.random() ** 0.58) * size * 0.34
        kx = cx + math.cos(ang) * rad * 1.08
        ky = cy + math.sin(ang) * rad * 0.84
        if ky < size * 0.86:
            clusters.append((kx, ky))

    # Paint dark recessed inner leaves first, then brighter sunlit outer leaves
    for layer in range(3):
        n_leaves = 460 if layer < 2 else 280
        layer_shade = (0.56, 0.86, 1.12)[layer]
        for _ in range(n_leaves):
            kx, ky = clusters[int(rng.integers(0, len(clusters)))]
            lx = kx + rng.normal(0.0, size * 0.048)
            ly = ky + rng.normal(0.0, size * 0.040)
            if not (8 < lx < size - 8 and 8 < ly < size * 0.90):
                continue
            r_leaf = rng.uniform(size * 0.011, size * 0.025)
            base_c = palette[int(rng.integers(0, len(palette)))]
            sun = 0.72 + 0.44 * (1.0 - ly / size) + rng.uniform(-0.08, 0.08)
            col = tuple(int(max(12, min(255, v * sun * layer_shade))) for v in base_c) + (255,)
            rx = r_leaf * rng.uniform(0.85, 1.45)
            ry = r_leaf * rng.uniform(0.60, 1.05)
            draw.ellipse((lx - rx, ly - ry, lx + rx, ly + ry), fill=col)

    img.save(out_dir / f"{name}.png", "PNG")


def _generate_bus_stop_texture(out_dir: Path) -> None:
    """Crisp generic Hong Kong bus stop pole plate & shelter timetable lightbox texture."""
    img = Image.new("RGB", (512, 512), (218, 220, 218))
    draw = ImageDraw.Draw(img)
    # Top half: classic red/white/charcoal generic HK BUS STOP plate
    draw.rectangle((16, 16, 495, 232), fill=(36, 44, 52))
    draw.rectangle((26, 26, 485, 222), fill=(248, 245, 232))
    draw.rectangle((26, 26, 485, 98), fill=(172, 34, 38))
    draw.text((256, 62), "BUS STOP", fill="white", anchor="mm", font=ImageFont.load_default(size=44))
    # Minimalist double-deck HK bus icon
    draw.rounded_rectangle((204, 114, 308, 194), radius=10, fill=(36, 44, 52))
    draw.rectangle((216, 126, 296, 148), fill=(248, 245, 232))
    draw.rectangle((216, 156, 296, 174), fill=(248, 245, 232))
    draw.ellipse((214, 186, 234, 206), fill=(36, 44, 52))
    draw.ellipse((278, 186, 298, 206), fill=(36, 44, 52))
    # Bottom-left: timetable route strip box
    draw.rectangle((16, 256, 248, 496), fill=(242, 240, 230), outline=(48, 54, 58), width=4)
    draw.rectangle((24, 264, 240, 298), fill=(172, 34, 38))
    draw.text((132, 281), "ROUTE INFO", fill="white", anchor="mm", font=ImageFont.load_default(size=18))
    for i in range(6):
        ry = 316 + i * 28
        draw.rectangle((36, ry, 228, ry + 18), fill=(214, 218, 218) if i % 2 == 0 else (232, 234, 232))
        draw.rectangle((36, ry, 76, ry + 18), fill=(52, 68, 84))
    # Bottom-right: brushed stainless steel & dark granite base swatches
    draw.rectangle((264, 256, 380, 496), fill=(154, 158, 162))
    draw.rectangle((388, 256, 496, 496), fill=(64, 68, 72))
    img.save(out_dir / "bus_stop_detail.bmp", "BMP")

    # Night map lights up the sign and timetable lightbox warmly!
    night = Image.new("RGB", (512, 512), (0, 0, 0))
    nd = ImageDraw.Draw(night)
    nd.rectangle((26, 26, 485, 222), fill=(195, 190, 175))
    nd.rectangle((24, 264, 240, 488), fill=(220, 212, 185))
    (out_dir / "night").mkdir(parents=True, exist_ok=True)
    night.save(out_dir / "night" / "bus_stop_detail.bmp", "BMP")


def _generate_gantry_sign(out_dir: Path) -> None:
    """HK green-and-white expressway direction gantry face (generic, properly proportioned text)."""
    img = Image.new("RGB", (1024, 256), (16, 98, 60))
    draw = ImageDraw.Draw(img)
    draw.rectangle((10, 10, 1014, 246), outline=(244, 246, 242), width=10)
    draw.line((512, 24, 512, 232), fill=(244, 246, 242), width=7)
    try:
        f_big = ImageFont.truetype("arialbd.ttf", 38)
        f_sub = ImageFont.truetype("arial.ttf", 24)
    except OSError:
        f_big = ImageFont.load_default(size=36)
        f_sub = ImageFont.load_default(size=22)
    panels = [(256, "CITY CENTRE", "EXPRESSWAY"), (768, "THROUGH ROAD", "ALL LANES")]
    for cx, title, sub in panels:
        draw.text((cx, 66), title, fill=(246, 248, 244), anchor="mm", font=f_big)
        draw.text((cx, 114), sub, fill=(230, 238, 232), anchor="mm", font=f_sub)
        for ax in (cx - 96, cx + 96):
            draw.polygon([(ax, 220), (ax - 24, 180), (ax - 8, 180), (ax - 8, 148),
                          (ax + 8, 148), (ax + 8, 180), (ax + 24, 180)], fill=(244, 246, 242))
    img.save(out_dir / "hk_gantry_sign.bmp", "BMP")
    night = Image.fromarray((np.asarray(img, np.float32) * 0.48).astype(np.uint8), "RGB")
    (out_dir / "night").mkdir(parents=True, exist_ok=True)
    night.save(out_dir / "night" / "hk_gantry_sign.bmp", "BMP")


def _generate_water_textures(map_dir: Path) -> None:
    """Create native openOMSI water tint (Victoria Harbour jade) & subtle sky reflection sphere map."""
    wdir = map_dir / "texture"
    wdir.mkdir(parents=True, exist_ok=True)
    # 64x64 deep emerald-slate harbour water with subtle organic tint variance
    rng = np.random.default_rng(88)
    base = np.array([34, 62, 70, 212], dtype=np.float32)
    noise = rng.normal(0.0, 2.5, (64, 64, 3))
    rgba = np.empty((64, 64, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(base[:3] + noise, 18, 120).astype(np.uint8)
    rgba[..., 3] = 212
    # Write uncompressed 32-bit TGA (top-down origin)
    img = Image.fromarray(rgba, "RGBA")
    img.save(wdir / "water.tga", "TGA")

    # Subtle coastal HK sky-to-harbour gradient sphere map for water reflections
    s = 256
    y = np.linspace(-1.0, 1.0, s, dtype=np.float32)[:, None]
    x = np.linspace(-1.0, 1.0, s, dtype=np.float32)[None, :]
    r = np.clip(np.sqrt(x * x + y * y), 0.0, 1.0)
    zenith = np.array([112, 152, 198], dtype=np.float32)
    horizon = np.array([218, 224, 228], dtype=np.float32)
    sea = np.array([48, 72, 82], dtype=np.float32)
    t = np.clip((y + 1.0) * 0.5, 0.0, 1.0)[..., None]
    env = np.where(t < 0.52,
                   zenith * (1.0 - t / 0.52) + horizon * (t / 0.52),
                   horizon * (1.0 - (t - 0.52) / 0.48) + sea * ((t - 0.52) / 0.48))
    env = np.clip(env * (1.0 - 0.10 * r[..., None]), 0, 255)
    _save_bmp(wdir / "water_envmap.bmp", env)


def build_all_materials(
    stage: Path,
    asset: str,
    used_profiles: set[str],
    road_re: str,
    sources: Path = DEFAULT_PBR_SOURCES,
    *,
    facade_size: int = 1024,
) -> dict:
    """Populate all CC0-backed PBR textures for terrain, roads, buildings, tunnels & streetscape."""
    objects_tex = stage / "Sceneryobjects" / asset / "texture"
    splines_tex = stage / "Splines" / asset / "texture"
    map_dir = stage / "maps" / asset
    for d in (objects_tex, objects_tex / "night", splines_tex, map_dir / "texture"):
        d.mkdir(parents=True, exist_ok=True)

    # 1. Terrain groundtex PBR sets (Layers 0..4)
    _copy_env_material(sources, "grass", objects_tex, "hk_grass", size=1024,
                       tint=(62, 102, 46), tint_mix=0.46, bright=0.96)
    _copy_env_material(sources, "urban_ground", objects_tex, "hk_urban", size=1024,
                       tint=(152, 150, 146), tint_mix=0.25, bright=0.92)
    _copy_env_material(sources, "rock", objects_tex, "hk_rock", size=1024,
                       tint=(118, 114, 108), tint_mix=0.68, bright=0.92)
    _copy_env_material(sources, "forest", objects_tex, "hk_forest", size=1024,
                       tint=(40, 72, 34), tint_mix=0.52, bright=0.90)
    _copy_env_material(sources, "sand", objects_tex, "hk_sand", size=1024, bright=0.94)
    # Keep legacy grass.bmp / grass_detail.bmp upgraded in case any validator/tool checks them
    _copy_env_material(sources, "grass", objects_tex, "grass", size=1024,
                       tint=(62, 102, 46), tint_mix=0.46, bright=0.96)
    _copy_env_material(sources, "grass", objects_tex, "grass_detail", size=512,
                       tint=(66, 106, 50), tint_mix=0.40, bright=1.04)

    # 2. Structural materials (bark, metal, corrugated, seawall/pier concrete)
    _copy_env_material(sources, "bark", objects_tex, "hk_bark", size=512, bright=0.92)
    _copy_env_material(sources, "metal", objects_tex, "hk_metal", size=512,
                       tint=(146, 152, 158), tint_mix=0.45, rough_scale=0.65)
    _copy_env_material(sources, "corrugated", objects_tex, "hk_corrugated", size=512, bright=0.92)

    # 3. Road & sidewalk materials (+ full 1K marked road profiles!)
    marked = _generate_road_materials(sources, splines_tex, objects_tex, used_profiles, road_re, size=1024)

    # 4. Twelve authentic Hong Kong architectural facade PBR + nightmap sets!
    _generate_tiled_facade(
        sources, objects_tex, "facade_estate_harmony",
        base_role="concrete", wall_tint=(214, 198, 178), trim_rgb=(228, 222, 208),
        rows=4, cols=4, win_w_frac=0.58, win_h_frac=0.54, win_style="res",
        lit_prob=0.38, ac_prob=0.72, seed=101, size=facade_size,
        tile_grid=(64, 64), weather=0.16, frame_rgb=(190, 186, 176), mullions=(2, 1),
    )
    _generate_tiled_facade(
        sources, objects_tex, "facade_estate_blue",
        base_role="concrete", wall_tint=(186, 202, 210), trim_rgb=(218, 226, 230),
        rows=4, cols=4, win_w_frac=0.56, win_h_frac=0.52, win_style="res",
        lit_prob=0.36, ac_prob=0.68, seed=202, size=facade_size,
        tile_grid=(64, 64), weather=0.15, frame_rgb=(162, 174, 182), mullions=(2, 1),
    )
    _generate_tiled_facade(
        sources, objects_tex, "facade_private_res",
        base_role="concrete", wall_tint=(198, 182, 166), trim_rgb=(212, 204, 190),
        rows=4, cols=3, win_w_frac=0.68, win_h_frac=0.56, win_style="res",
        lit_prob=0.40, ac_prob=0.30, seed=303, size=facade_size,
        tile_grid=(96, 48), weather=0.11, balcony=True, frame_rgb=(74, 70, 64), mullions=(3, 1),
    )
    _generate_tiled_facade(
        sources, objects_tex, "facade_tong_lau",
        base_role="concrete", wall_tint=(186, 162, 144), trim_rgb=(168, 152, 134),
        rows=4, cols=4, win_w_frac=0.54, win_h_frac=0.58, win_style="res",
        lit_prob=0.42, ac_prob=0.82, seed=404, size=facade_size,
        tile_grid=(64, 64), weather=0.24, frame_rgb=(82, 74, 68), mullions=(2, 2),
    )
    _generate_tiled_facade(
        sources, objects_tex, "facade_glass_blue",
        base_role="metal", wall_tint=(58, 92, 118), trim_rgb=(110, 128, 142),
        rows=4, cols=5, win_w_frac=0.92, win_h_frac=0.76, win_style="glass_blue",
        lit_prob=0.30, ac_prob=0.0, seed=505, size=facade_size,
        tint_mix=0.65, weather=0.04, spandrel_rgb=(36, 56, 74), fins=True,
        frame_rgb=(98, 114, 128), mullions=(2, 1),
    )
    _generate_tiled_facade(
        sources, objects_tex, "facade_glass_silver",
        base_role="metal", wall_tint=(126, 138, 146), trim_rgb=(176, 184, 190),
        rows=4, cols=4, win_w_frac=0.90, win_h_frac=0.74, win_style="glass_silver",
        lit_prob=0.28, ac_prob=0.0, seed=606, size=facade_size,
        tint_mix=0.62, weather=0.04, spandrel_rgb=(66, 74, 82), fins=True,
        frame_rgb=(132, 142, 150), mullions=(2, 1),
    )
    _generate_tiled_facade(
        sources, objects_tex, "facade_industrial",
        base_role="concrete", wall_tint=(152, 150, 144), trim_rgb=(134, 132, 126),
        rows=3, cols=2, win_w_frac=0.96, win_h_frac=0.38, win_style="office_strip",
        lit_prob=0.22, ac_prob=0.42, seed=707, size=facade_size,
        weather=0.26, window_band=True, frame_rgb=(76, 78, 76), mullions=(4, 1),
    )
    _generate_tiled_facade(
        sources, objects_tex, "facade_civic",
        base_role="concrete", wall_tint=(214, 212, 204), trim_rgb=(188, 186, 178),
        rows=3, cols=4, win_w_frac=0.68, win_h_frac=0.52, win_style="office_strip",
        lit_prob=0.30, ac_prob=0.18, seed=808, size=facade_size,
        weather=0.12, fins=True, frame_rgb=(88, 92, 96), mullions=(3, 1),
    )
    _generate_tiled_facade(
        sources, objects_tex, "facade_village",
        base_role="concrete", wall_tint=(224, 212, 194), trim_rgb=(208, 196, 176),
        rows=3, cols=3, win_w_frac=0.46, win_h_frac=0.50, win_style="res",
        lit_prob=0.34, ac_prob=0.48, seed=909, size=facade_size,
        tile_grid=(64, 64), weather=0.10, balcony=True, frame_rgb=(102, 86, 70), mullions=(2, 1),
    )
    _generate_shopfront_podium(sources, objects_tex, size=facade_size)
    _generate_rooftop(sources, objects_tex, size=facade_size)
    _generate_tunnel_wall(sources, objects_tex, size=facade_size)

    # 5. Foliage alpha-cutout textures (3 distinct subtropical HK species)
    _generate_foliage_texture(objects_tex, "hk_foliage_banyan",
                              [(42, 78, 36), (56, 98, 44), (34, 64, 30), (68, 112, 48)], seed=11)
    _generate_foliage_texture(objects_tex, "hk_foliage_hill",
                              [(48, 82, 34), (66, 96, 42), (38, 66, 28), (78, 108, 46)], seed=22)
    _generate_foliage_texture(objects_tex, "hk_foliage_bauhinia",
                              [(52, 94, 42), (68, 110, 50), (186, 86, 126), (156, 62, 108)], seed=33)

    # 6. Streetscape graphic textures + water shader textures
    _generate_bus_stop_texture(objects_tex)
    _generate_gantry_sign(objects_tex)
    _generate_water_textures(map_dir)

    return {
        "cc0_source_manifest": str(sources / "manifest.json"),
        "marked_profiles": len(marked),
        "facade_sets": 12,
        "nightmaps": 11,
        "groundtex_layers": 5,
        "foliage_textures": 3,
        "resolution": facade_size,
    }


if __name__ == "__main__":
    # Quick standalone preview contact-sheet build into scratch directory
    import sys
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("work/material-preview")
    res = build_all_materials(out, "HK_Preview", {"road_10.2_3_3_1.sli", "road_7.0_2_1_0.sli"},
                              r"road_([\d.]+)_(\d+)_(\d+)_[01]\.sli")
    print(json.dumps(res, indent=2))
