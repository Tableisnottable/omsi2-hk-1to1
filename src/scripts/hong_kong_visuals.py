"""Author shared road, facade and bus-stop assets for the full Hong Kong map."""

from collections import Counter
import re
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


ROAD_PROFILE = re.compile(r"road_([\d.]+)_(\d+)_(\d+)_[01]\.sli")
ROAD_PERIOD = 8.0  # Existing spline profiles use 0.125 texture repeats per metre.
CATEGORIES = ("maps", "Splines", "Sceneryobjects")


def road_textures(splines, used_profiles):
    folder = splines / "texture"
    base = Image.open(folder / "asphalt.bmp").convert("RGB")
    companions = {}
    for suffix in ("_normal_gl.png", "_rough.png"):
        path = folder / ("asphalt" + suffix)
        if path.is_file():
            companions[suffix] = Image.open(path).convert("RGB")

    marked = set()
    for name in sorted(used_profiles):
        match = ROAD_PROFILE.fullmatch(name)
        if not match:
            raise ValueError(f"Unexpected HK_Full road profile {name}")
        width, lanes = float(match[1]), int(match[2])
        if lanes < 2 or width / lanes < 2.5:
            continue
        size = 512
        repeats = max(1, round(width / ROAD_PERIOD))
        lane_centres = np.arange(1, lanes) / lanes
        u = (np.arange(size) + 0.5) / size
        across = np.min(np.abs(u[:, None] - lane_centres), axis=1) * width
        stripe = np.clip((0.06 + width / (2 * size) - across) * size / width, 0, 1)
        v = (np.arange(size) + 0.5) / size * ROAD_PERIOD
        dash = np.clip((1.5 + ROAD_PERIOD / (2 * size) - abs(v - ROAD_PERIOD / 2)) * size / ROAD_PERIOD, 0, 1)
        alpha = (dash[:, None] * stripe[None, :])[:, :, None]

        def paint(source, colour, opacity):
            resized = source.resize((size, size), Image.Resampling.LANCZOS)
            pixels = np.asarray(resized, dtype=np.float32)
            pixels = pixels[:, np.arange(size) * repeats % size, :]
            blend = alpha * opacity
            return Image.fromarray(np.rint(pixels * (1 - blend) + np.asarray(colour) * blend).astype(np.uint8))

        stem = Path(name).stem + "_marked"
        paint(base, (218, 218, 205), 0.86).save(folder / (stem + ".bmp"))
        for suffix, source in companions.items():
            colour = (128, 128, 255) if suffix == "_normal_gl.png" else (158, 158, 158)
            paint(source, colour, 0.85).save(folder / (stem + suffix))
        sli = splines / name
        lines = sli.read_text(encoding="ascii").splitlines()
        slot = lines.index("[texture]") + 1
        if lines[slot] not in {"asphalt.bmp", stem + ".bmp"}:
            raise ValueError(f"Unexpected surface in {sli}")
        lines[slot] = stem + ".bmp"
        sli.write_bytes(("\r\n".join(lines) + "\r\n").encode("ascii"))
        marked.add(name)
    return marked


def road_texture_offsets(map_dir):
    """Follow reciprocal native spline links and accumulate texture phase in metres."""
    files_by_key = {}
    roads = {}
    for path in sorted(map_dir.glob("tile_*.map")):
        rows = path.read_text(encoding="utf-16").splitlines()
        found = []
        index = 0
        while index < len(rows):
            kind = rows[index]
            if kind == "[object]":
                index += 11 + int(rows[index + 10])
                continue
            if kind == "[spline]":
                fields = rows[index + 1:index + 19]
                if len(fields) != 18:
                    raise ValueError(f"Incomplete spline record in {path}")
                road_id = int(fields[2])
                if road_id in roads:
                    raise ValueError(f"Duplicate spline record {road_id} in {path}")
                roads[road_id] = (int(fields[3]), int(fields[4]), float(fields[9]),
                                  fields[1].rsplit("\\", 1)[-1])
                found.append((road_id, index + 18))
                index += 19
                continue
            index += 1
        if found:
            files_by_key[path] = found

    offsets = {}
    for road_id, (prev, _, _, _) in roads.items():
        if prev:
            continue
        phase = 0.0
        while road_id:
            if road_id in offsets:
                raise ValueError("A spline chain revisits an earlier road")
            offsets[road_id] = phase
            _, following, length, _ = roads[road_id]
            phase += length
            if following and (following not in roads or roads[following][0] != road_id):
                raise ValueError(f"Invalid link from spline {road_id} to {following}")
            road_id = following
    if len(offsets) != len(roads):
        raise ValueError("HK_Full has a cyclic or disconnected spline chain")

    for path, fields in files_by_key.items():
        if not any(offsets[road_id] for road_id, _ in fields):
            continue
        rows = path.read_text(encoding="utf-16").splitlines()
        for road_id, index in fields:
            rows[index] = f"{offsets[road_id]:.6f}"
        path.write_bytes(("\r\n".join(rows) + "\r\n").encode("utf-16"))
    return roads


def facade_textures(folder):
    palettes = {
        "residential": ((186, 170, 149), (61, 76, 82), (211, 201, 180)),
        "retail": ((170, 154, 139), (54, 74, 79), (198, 188, 171)),
        "glass": ((112, 125, 128), (55, 82, 100), (156, 165, 168)),
        "concrete": ((151, 147, 136), (114, 116, 111), (177, 173, 161)),
    }
    for kind, (wall, glass, trim) in palettes.items():
        image = Image.new("RGB", (256, 256), wall)
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 234, 255, 246), fill=trim)
        if kind == "concrete":
            draw.line((0, 15, 255, 15), fill=glass, width=2)
            draw.line((3, 0, 3, 255), fill=glass, width=2)
        else:
            x0, x1 = (25, 231) if kind in {"glass", "retail"} else (48, 208)
            draw.rectangle((x0 - 6, 39, x1 + 6, 208), fill=trim)
            draw.rectangle((x0, 44, x1, 200), fill=glass)
            for y in range(45, 200):
                tone = 15 - y // 10
                draw.line((x0 + 1, y, x1 - 1, y), fill=tuple(c + tone for c in glass))
            draw.line((128, 43, 128, 201), fill=trim, width=5)
            draw.line((x0, 111, x1, 111), fill=trim, width=4)
            draw.rectangle((x0 - 9, 202, x1 + 9, 209), fill=trim)
        rng = np.random.default_rng(471)
        grain = rng.normal(0, 1.6, (256, 256, 1))
        Image.fromarray(np.clip(np.asarray(image) + grain, 0, 255).astype(np.uint8)).save(folder / f"facade_{kind}.bmp")


def bus_stop_assets(objects, mesh, box):
    """Replace the shared render mesh while keeping each native stop object."""
    image = Image.new("RGB", (256, 256), (211, 212, 208))
    draw = ImageDraw.Draw(image)
    draw.rectangle((8, 8, 247, 126), fill=(39, 56, 65))
    draw.rectangle((13, 13, 242, 121), fill=(246, 244, 231))
    draw.rectangle((13, 13, 242, 55), fill=(155, 39, 45))
    draw.text((128, 34), "BUS STOP", fill="white", anchor="mm", font=ImageFont.load_default(size=25))
    draw.rounded_rectangle((102, 67, 153, 104), radius=5, fill=(39, 56, 65))
    draw.rectangle((107, 71, 148, 87), fill=(246, 244, 231))
    draw.ellipse((107, 97, 117, 109), fill=(39, 56, 65))
    draw.ellipse((138, 97, 148, 109), fill=(39, 56, 65))
    draw.rectangle((0, 144, 127, 254), fill=(121, 129, 131))
    draw.rectangle((128, 144, 255, 254), fill=(72, 79, 82))
    image.save(objects / "texture" / "bus_stop_detail.bmp")

    vertices, triangles = [], []
    for w, d, h, z0, colour_u in ((0.22, 0.22, 0.12, 0, 0.75),
                                  (0.078, 0.078, 2.65, 0, 0.25),
                                  (0.66, 0.085, 0.38, 2.30, 0.75)):
        points, faces, _ = box(w, d, h)
        for a, b, c in faces:
            face = [points[i] for i in (a, c, b)]
            sign_face = z0 > 2 and all(p[1] == face[0][1] for p in face)
            start = len(vertices)
            for x, y, z in face:
                if sign_face:
                    u = 0.03125 + (0.9375 * (0.5 + x / w * (-1 if y > 0 else 1)))
                    v = 0.03125 + (0.46875 * (1 - z / h))
                else:
                    u, v = colour_u, 0.75
                vertices.append((x, y, z + z0, 0, 0, 0, u, v))
            triangles.append((start, start + 1, start + 2))
    mesh(objects / "model" / "bus_stop.x", vertices, triangles, "bus_stop_detail.bmp")


def upgrade(root, mesh, box, *, skip_offsets=False, used_profiles=None, road_segments=None):
    map_dir, splines, objects = (root / folder / "HK_Full" for folder in CATEGORIES)
    if skip_offsets:
        profile_names = set(used_profiles or ())
        marked = road_textures(splines, profile_names)
        segments_by_profile = Counter(road["file"].rsplit("\\", 1)[-1] for road in (road_segments or ()))
        total_segments = len(road_segments or ())
    else:
        roads = road_texture_offsets(map_dir)
        marked = road_textures(splines, {road[3] for road in roads.values()})
        segments_by_profile = Counter(road[3] for road in roads.values())
        total_segments = len(roads)
    facade_textures(objects / "texture")
    bus_stop_assets(objects, mesh, box)
    return {
        "marked_profiles": len(marked),
        "marked_road_segments": sum(segments_by_profile[p] for p in marked),
        "texture_phase_segments": total_segments,
        "facade_materials": 4,
        "bus_stop_model": "bus_stop_detail.bmp",
        "marking_source": "Generated lane dividers from spline lane counts; exact traffic markings require survey",
    }
