"""Convert readable OMSI bus models to local SCS model source files."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import re
import struct
from pathlib import Path

import numpy as np
from PIL import Image

from settings import ROOT, OMSI_VEHICLES, COACH_SOURCES, COACH_METADATA
from inspect_bus import model_cfg_for_bus, read_text
import inspect_e6m

WHEEL_EXCLUDE_RE = re.compile(r"wheelchair|steering|strw|str_whl|lenkrad", re.IGNORECASE)
WHEEL_NAME_RE = re.compile(r"^(?:whl|wh\d)", re.IGNORECASE)
SHADOW_NAME_RE = re.compile(r"(?:^|[\\/])(?:shadow|invisible)[^\\/]*\.o3d$|_shadow_?\.o3d$", re.IGNORECASE)
STEER_EXCLUDE_RE = re.compile(r"column|supp|adjust|pedal|bat|wheelchair", re.IGNORECASE)
STEER_NAME_RE = re.compile(r"strw|lenkrad|steering_wheel|str_whl|dash_str|nino\s+nakano", re.IGNORECASE)

_SIBLING_TEX_INDEX: dict[str, Path] | None = None


def _sibling_texture_index() -> dict[str, Path]:
    """Lazily index texture files across installed OMSI 2 vehicle folders."""
    global _SIBLING_TEX_INDEX
    if _SIBLING_TEX_INDEX is not None:
        return _SIBLING_TEX_INDEX
    idx: dict[str, Path] = {}
    if OMSI_VEHICLES.is_dir():
        for veh in sorted(OMSI_VEHICLES.iterdir()):
            if not veh.is_dir():
                continue
            for sub in ("texture", "Texture", "model/texture"):
                tdir = veh / sub
                if not tdir.is_dir():
                    continue
                for f in sorted(tdir.rglob("*")):
                    if f.is_file() and f.suffix.lower() in (".tga", ".dds", ".bmp", ".png", ".jpg"):
                        idx.setdefault(f.name.lower(), f)
    _SIBLING_TEX_INDEX = idx
    return idx


def max_legal_collision_width(key: str) -> float:
    """HK legal body width ceiling to avoid wing-mirror phantom collisions."""
    return 2.15 if "coaster" in key.lower() else 2.58


def mesh_blocks(cfg: Path) -> list[dict]:
    lines = read_text(cfg).splitlines()
    starts = [index for index, line in enumerate(lines) if line.strip().lower() == "[mesh]"]
    blocks = []
    for start, stop in zip(starts, starts[1:] + [len(lines)]):
        block_lines = lines[start + 1:stop]
        if not block_lines:
            continue
        name = block_lines[0].strip().strip('"')
        if not name.lower().endswith(".o3d"):
            continue
        conditions = []
        for index, line in enumerate(block_lines):
            if line.strip().lower() == "[visible]" and index + 2 < len(block_lines):
                conditions.append((block_lines[index + 1].strip(), block_lines[index + 2].strip()))
        numeric = [(key, float(value)) for key, value in conditions
                   if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", value)]
        uncertain = len(numeric) != len(conditions)
        visible = not uncertain and all(value == (1.0 if key == "cp_lenkrad_visible" else 0.0)
                                        for key, value in numeric)
        text = "\n".join(block_lines)
        stem = Path(name.replace("\\", "/")).stem
        is_wheel = (
            not WHEEL_EXCLUDE_RE.search(stem)
            and (
                bool(re.search(r"(?i)Wheel_Rotation_", text))
                or bool(WHEEL_NAME_RE.match(stem))
            )
        )
        blocks.append({
            "name": name,
            "text": text,
            "conditions": conditions,
            "visible": visible,
            "visibility_uncertain": uncertain,
            "is_wheel": is_wheel,
        })
    return blocks


def bounds(meshes: list[dict]) -> list[list[float]]:
    points = [point for mesh in meshes for point in mesh["positions"]]
    return [[float(min(point[axis] for point in points)), float(max(point[axis] for point in points))]
            for axis in range(3)]


def mesh_box(mesh: dict) -> tuple[list[float], list[float]]:
    pos = mesh["positions"]
    mins = [float(pos[:, i].min()) for i in range(3)]
    maxs = [float(pos[:, i].max()) for i in range(3)]
    return mins, maxs


def center(mesh: dict) -> tuple[float, float, float]:
    mins, maxs = mesh_box(mesh)
    return tuple((mins[i] + maxs[i]) / 2.0 for i in range(3))


def axle_points(wheels: list[dict], expected_axles: int | None = None) -> tuple[list[dict], int]:
    """Cluster wheel meshes into axles, supporting dual-side combined rear meshes.

    Returns (axles sorted front->rear in SCS Z, drive_axle_index).
    """
    clusters: list[dict] = []
    for mesh in wheels:
        mins, maxs = mesh_box(mesh)
        pt = tuple((mins[i] + maxs[i]) / 2.0 for i in range(3))
        height = maxs[1] - mins[1]
        width_x = maxs[0] - mins[0]
        if height < 0.25:
            # Tiny bolt/ring/nut cap meshes can skew axle positions; skip for clustering.
            continue
        item = {"mesh": mesh, "mins": mins, "maxs": maxs, "center": pt,
                "height": height, "width_x": width_x,
                "combined": mins[0] < -0.5 and maxs[0] > 0.5}
        cluster = next((c for c in clusters if abs(c["z"] - pt[2]) < 0.25), None)
        if cluster is None:
            cluster = {"z": pt[2], "items": []}
            clusters.append(cluster)
        cluster["items"].append(item)
        cluster["z"] = sum(v["center"][2] for v in cluster["items"]) / len(cluster["items"])
    clusters.sort(key=lambda c: c["z"])

    # Compute a reference single-sided half-track |x| from non-combined wheel clusters.
    single_tracks = [
        abs(it["center"][0])
        for c in clusters for it in c["items"]
        if not it["combined"] and abs(it["center"][0]) > 0.5
    ]
    default_track = sum(single_tracks) / len(single_tracks) if single_tracks else 1.04

    axles = []
    for c in clusters:
        left_items = [it for it in c["items"] if not it["combined"] and it["center"][0] < 0]
        right_items = [it for it in c["items"] if not it["combined"] and it["center"][0] > 0]
        combined_items = [it for it in c["items"] if it["combined"]]
        if left_items and right_items:
            best_l = max(left_items, key=lambda it: (round(it["height"], 2), it["width_x"]))
            best_r = max(right_items, key=lambda it: (round(it["height"], 2), it["width_x"]))
            z_mid = (best_l["center"][2] + best_r["center"][2]) / 2.0
            y_mid = (best_l["center"][1] + best_r["center"][1]) / 2.0
            left_pt = (best_l["center"][0], y_mid, z_mid)
            right_pt = (best_r["center"][0], y_mid, z_mid)
            max_side_width = max(best_l["width_x"], best_r["width_x"])
        elif combined_items:
            best = max(combined_items, key=lambda it: it["height"])
            y_mid, z_mid = best["center"][1], best["center"][2]
            span = max(abs(best["mins"][0]), abs(best["maxs"][0]))
            track = min(default_track, max(0.75, span - 0.22))
            left_pt = (-track, y_mid, z_mid)
            right_pt = (track, y_mid, z_mid)
            max_side_width = 0.55
        else:
            raise ValueError(f"Could not find both wheel sides near axle Z={c['z']:.3f}")
        axles.append({
            "z": c["z"],
            "left": left_pt,
            "right": right_pt,
            "max_side_width": float(max_side_width),
        })

    if expected_axles is not None and len(axles) != expected_axles:
        raise ValueError(f"Expected {expected_axles} axles from metadata, found {len(axles)}: {[round(a['z'], 2) for a in axles]}")
    if len(axles) not in (2, 3):
        raise ValueError(f"Only 2- and 3-axle buses are supported; found {len(axles)}")
    if len(axles) == 2:
        drive_axle = 1
    else:
        # Pick the rear/middle axle with widest tyre mesh (dual drive tyres).
        drive_axle = max((1, 2), key=lambda idx: axles[idx]["max_side_width"])
    return axles, drive_axle


def find_steering_wheel(blocks: list[dict], meshes: list[dict]) -> dict:
    block_by_name = {b["name"]: b for b in blocks}
    candidates = [m for m in meshes if not m["wheel"]]
    # 1. Prefer Axle_Steering_0_L non-column/support meshes
    tier1 = [
        m for m in candidates
        if re.search(r"(?i)Axle_Steering_0_L", block_by_name.get(m["name"], {}).get("text", ""))
        and not STEER_EXCLUDE_RE.search(Path(m["name"].replace("\\", "/")).stem)
    ]
    if tier1:
        return tier1[0]
    # 2. Stem name match
    tier2 = [
        m for m in candidates
        if STEER_NAME_RE.search(Path(m["name"].replace("\\", "/")).stem)
        and not STEER_EXCLUDE_RE.search(Path(m["name"].replace("\\", "/")).stem)
    ]
    if tier2:
        return tier2[0]
    # 3. Any Axle_Steering_0_L mesh
    tier3 = [
        m for m in candidates
        if re.search(r"(?i)Axle_Steering_0_L", block_by_name.get(m["name"], {}).get("text", ""))
    ]
    if tier3:
        return tier3[0]
    raise ValueError("No steering-wheel mesh found; cabin locator needs manual setup")


def load_builder():
    path = Path(__file__).with_name("build_e6m.py")
    spec = importlib.util.spec_from_file_location("e6m_exporter", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load shared SCS geometry exporter: {path}")
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    builder.o3d = inspect_e6m.o3d
    return builder


def make_builder(bus_file: Path, cfg: Path, key: str):
    pkg_root = cfg.parent.parent if bus_file.suffix.lower() == ".cfg" else bus_file.parent
    builder = load_builder()
    builder.BUS = pkg_root
    builder.MODEL_KEY = key
    builder.DEST = ROOT / "work/scs_source/vehicle/truck" / key
    builder.TEXT = builder.DEST / "textures"
    builder.REPORT = {"missing_textures": [], "materials": [], "meshes": [], "excluded": []}
    builder.MAT = []
    builder.MAT_MAP = {}
    builder.TEX_MAP = {}
    builder.MESHES = []
    cfg_blocks = mesh_blocks(cfg)
    wheel_names = {b["name"] for b in cfg_blocks if b["is_wheel"]}

    def resolve_texture(name):
        key_tex = name.lower() if name else "_white"
        if key_tex in builder.TEX_MAP:
            return builder.TEX_MAP[key_tex]
        norm_name = str(name).replace("\\", "/") if name else ""
        alias = re.sub("[^a-z0-9_]", "_", Path(key_tex).stem)[:36] + "_" + hashlib.sha1(key_tex.encode()).hexdigest()[:6]
        src = None
        if norm_name:
            base_dirs = (pkg_root / "texture", cfg.parent / "texture", pkg_root / "Texture")
            stem_path = Path(norm_name)
            candidates = []
            for d in base_dirs:
                candidates.append(d / norm_name)
                for ext in (".tga", ".dds", ".bmp", ".png", ".jpg"):
                    candidates.append(d / stem_path.with_suffix(ext))
            src = next((p for p in candidates if p.is_file()), None)
            if src is None:
                # Fallback across sibling installed OMSI vehicle texture packs (case-insensitive).
                sib = _sibling_texture_index()
                leaf = Path(norm_name).name.lower()
                src = sib.get(leaf)
                if src is None:
                    leaf_stem = Path(leaf).stem
                    for ext in (".tga", ".dds", ".bmp", ".png", ".jpg"):
                        if leaf_stem + ext in sib:
                            src = sib[leaf_stem + ext]
                            break
        img = None
        if src:
            try:
                img = Image.open(src).convert("RGBA")
            except Exception as exc:
                builder.REPORT["missing_textures"].append(f"{name} ({type(exc).__name__})")
                img = None
        elif name:
            builder.REPORT["missing_textures"].append(name)
        if img is None:
            img = Image.new("RGBA", (4, 4), (255, 255, 255, 0 if name else 255))
        w, h = img.size
        nw, nh = max(4, 2 ** round(math.log2(w))), max(4, 2 ** round(math.log2(h)))
        if (w, h) != (nw, nh):
            img = img.resize((nw, nh), Image.Resampling.LANCZOS)
        alpha = img.getchannel("A").getextrema()
        img.save(builder.TEXT / (alias + ".tga"))
        (builder.TEXT / (alias + ".tobj")).write_text(
            f"map 2d\n /vehicle/truck/{key}/textures/{alias}.tga\naddr\n repeat\n repeat\n",
            encoding="utf-8",
        )
        out = {
            "path": f"/vehicle/truck/{key}/textures/{alias}",
            "file": str(builder.TEXT / (alias + ".tga")),
            "alpha": alpha,
            "source": str(src) if src else None,
        }
        builder.TEX_MAP[key_tex] = out
        return out

    def load(name: str):
        mesh_path = (cfg.parent / name.replace("\\", "/")).resolve()
        blob = mesh_path.read_bytes()
        if len(blob) < 8 or blob[:2] != b"\x84\x19":
            raise ValueError(f"Unsupported O3D header: {mesh_path}")
        if blob[2] > 3 and struct.unpack_from("<I", blob, 4)[0] != 0xffffffff:
            raise ValueError(f"Encrypted mesh; author source required: {mesh_path}")
        result = builder.o3d.import_o3d(blob)
        if not result[1] or not result[2] or result[-1]:
            raise ValueError(f"Invalid or encrypted mesh: {mesh_path}")
        return result

    def read_meshes():
        for block in cfg_blocks:
            name = block["name"]
            if not block["visible"]:
                builder.REPORT["excluded"].append({"name": name, "reason": "OMSI default visibility condition"})
                continue
            if SHADOW_NAME_RE.search(name):
                continue
            d = load(name)
            vertices = np.asarray([v[0] for v in d[1]], dtype=np.float32)
            normals = np.asarray([v[1] for v in d[1]], dtype=np.float32)
            uv = np.asarray([v[2] for v in d[1]], dtype=np.float32)
            positions = vertices * np.array([1, 1, -1], dtype=np.float32)
            normals = normals * np.array([1, 1, -1], dtype=np.float32)
            normals = np.nan_to_num(normals, nan=0.0, posinf=0.0, neginf=0.0)
            lengths = np.linalg.norm(normals, axis=1)
            normals[lengths > 1e-6] /= lengths[lengths > 1e-6, None]
            faces = np.asarray([t[0] for t in d[2]], dtype=np.int32)
            a, b, c = positions[faces[:, 0]], positions[faces[:, 1]], positions[faces[:, 2]]
            orientation = np.einsum("ij,ij->i", np.cross(b - a, c - a), normals[faces].mean(axis=1))
            if np.count_nonzero(orientation < 0) > np.count_nonzero(orientation > 0):
                faces = faces[:, ::-1]
            mat_indices = [builder.material(m, block) for m in d[3]]
            triangle_mats = np.asarray([mat_indices[t[1]] if mat_indices[t[1]] is not None else -1 for t in d[2]])
            keep = triangle_mats >= 0
            if not keep.any():
                continue
            mesh = {
                "name": name,
                "positions": positions,
                "normals": normals,
                "uv": uv,
                "faces": faces[keep],
                "mat_ids": triangle_mats[keep],
                "wheel": name in wheel_names,
            }
            builder.MESHES.append(mesh)
            builder.REPORT["meshes"].append({"name": name, "triangles": int(keep.sum()), "wheel": mesh["wheel"]})

    def pieces_for_split(meshes, offset=(0, 0, 0), max_verts=60000):
        pieces = []
        for mesh in meshes:
            for mi in np.unique(mesh["mat_ids"]):
                all_faces = mesh["faces"][mesh["mat_ids"] == mi]
                chunk_start = 0
                total_faces = len(all_faces)
                while chunk_start < total_faces:
                    # Estimate safe face chunk size (<= max_verts / 3 worst case if unshared, usually much denser).
                    step = max(1, min(total_faces - chunk_start, max_verts // 3))
                    while True:
                        faces = all_faces[chunk_start:chunk_start + step]
                        used, inv = np.unique(faces.reshape(-1), return_inverse=True)
                        if len(used) <= max_verts or step == 1:
                            break
                        step = max(1, step // 2)
                    pieces.append({
                        "mat": int(mi),
                        "pos": mesh["positions"][used] - offset,
                        "nrm": mesh["normals"][used],
                        "uv": mesh["uv"][used],
                        "faces": inv.reshape(-1, 3),
                    })
                    chunk_start += step
        return pieces

    builder.mesh_blocks = lambda: cfg_blocks
    builder.texture = resolve_texture
    builder.load = load
    builder.read_meshes = read_meshes
    builder.pieces_for = pieces_for_split
    return builder, cfg_blocks


def export(bus_file: Path, key: str) -> dict:
    meta = COACH_METADATA.get(key, {})
    cfg = bus_file if bus_file.suffix.lower() == ".cfg" else model_cfg_for_bus(bus_file)
    builder, cfg_blocks = make_builder(bus_file, cfg, key)
    builder.TEXT.mkdir(parents=True, exist_ok=True)
    builder.read_meshes()
    wheels = [mesh for mesh in builder.MESHES if mesh["wheel"]]
    body = [mesh for mesh in builder.MESHES if not mesh["wheel"]]
    if not body or not wheels:
        raise ValueError(f"{key}: model must contain visible body meshes ({len(body)}) and wheel meshes ({len(wheels)})")
    axles, detected_drive = axle_points(wheels, meta.get("axles"))
    drive_axle = meta.get("drive_axle", detected_drive) if len(axles) == 3 else 1
    # Ignore outlier/helper meshes (e.g. underground light pivots) when computing vehicle envelope.
    envelope_body = [mesh for mesh in body
                     if mesh_box(mesh)[0][1] >= -1.0 and mesh_box(mesh)[1][1] <= 6.0] or body
    body_bounds = bounds(envelope_body)
    collision_body = [mesh for mesh in envelope_body
                      if not re.search(r"mirror|spiegel|shadow", mesh["name"], re.IGNORECASE)] or envelope_body
    collision_bounds = bounds(collision_body)
    try:
        steering = find_steering_wheel(cfg_blocks, builder.MESHES)
        wheel_center = center(steering)
        eye = (wheel_center[0], wheel_center[1] + 0.45, wheel_center[2])
        steering_name = steering["name"]
    except ValueError:
        if "eye_scs" not in meta:
            raise
        eye = tuple(float(v) for v in meta["eye_scs"])
        steering_name = "(provisional metadata eye)"
    x_extent = max(abs(body_bounds[0][0]), abs(body_bounds[0][1]))
    front_z, rear_z = body_bounds[2][0], body_bounds[2][1]
    bottom, top = body_bounds[1]
    locators = [
        {"name": "cabin", "pos": (0, 0, 0), "part": "chs", "rot": (1, 0, 0, 0)},
        {"name": "interior", "pos": eye, "part": "cab", "rot": (1, 0, 0, 0)},
        {"name": "interior_uk", "pos": eye, "part": "cab", "rot": (1, 0, 0, 0)},
        {"name": "cam_cabin", "pos": (0, top + 0.3, front_z + 0.4), "part": "cab", "rot": (1, 0, 0, 0)},
        {"name": "cam_cabin2", "pos": (0, top + 0.3, rear_z - 0.4), "part": "cab", "rot": (1, 0, 0, 0)},
        {"name": "hook_t", "pos": (0, bottom + 0.8, rear_z - 0.3), "part": "chs", "rot": (1, 0, 0, 0)},
    ]
    if len(axles) == 2:
        group_indices = {"a": (0,), "b": (1,)}
    elif drive_axle == 2:
        # Rear-axle drive: front + middle tag use single wheel group 'a', rear drive uses dual 'b'.
        group_indices = {"a": (0, 1), "b": (2,)}
    else:
        # Mid-axle drive: front + rear tag use single wheel group 'a', middle drive uses dual 'b'.
        group_indices = {"a": (0, 2), "b": (1,)}
    for group, indices in group_indices.items():
        for group_axle, axle_index in enumerate(indices):
            axle = axles[axle_index]
            for side_index, side in enumerate(("left", "right")):
                position = axle[side]
                wheel_index = group_axle * 2 + side_index
                locators.append({"name": f"wheel_{group}_{wheel_index}", "pos": position,
                                 "part": "chs", "rot": (1, 0, 0, 0)})
    for side, x in enumerate((-x_extent * 0.7, x_extent * 0.7)):
        for stem, hook in (("lh", "headl"), ("lhi", "high_beam"), ("lp", "parkl")):
            locators.append({"name": f"{stem}_{side}", "pos": (x, bottom + 0.85, front_z),
                             "part": "cab", "rot": (1, 0, 0, 0), "hookup": f"flare.vehicle.{hook}"})
        for stem, hook in (("lr", "rearl"), ("lb", "brakel"), ("lv", "reversel")):
            locators.append({"name": f"{stem}_{side}", "pos": (x, bottom + 0.8, rear_z),
                             "part": "cab", "rot": (0, 0, 1, 0), "hookup": f"flare.vehicle.{hook}"})
    chassis_variant = "chs_4x2" if len(axles) == 2 else "chs_6x2"
    builder.write_model("coach", body, locators=locators,
                        variants={chassis_variant: {"cab": 0, "chs": 1}, "bus_cab": {"cab": 1, "chs": 0}})
    builder.write_model("interior", body, part="base", offset=eye)
    collision_width = min(collision_bounds[0][1] - collision_bounds[0][0], max_legal_collision_width(key))
    collision_bottom, collision_top = collision_bounds[1]
    collision_height = collision_top - collision_bottom
    collision_length = collision_bounds[2][1] - collision_bounds[2][0]
    collision_center_z = (collision_bounds[2][0] + collision_bounds[2][1]) / 2
    collision = (builder.header("Collision", "coach", 2)
                 + "Global {\n VertexCount: 0\n TriangleCount: 0\n MaterialCount: 0\n PieceCount: 0\n PartCount: 2\n LocatorCount: 1\n}\n"
                 + "Part {\n Name: \"cab\"\n PieceCount: 0\n LocatorCount: 0\n Pieces:\n Locators:\n}\n"
                 + "Part {\n Name: \"chs\"\n PieceCount: 0\n LocatorCount: 1\n Pieces:\n Locators: 0\n}\n"
                 + f"Locator {{\n Name: \"collision\"\n Index: 0\n Position: {builder.vec((0, collision_bottom + collision_height / 2, collision_center_z))}\n"
                 + f"Rotation: {builder.vec((1, 0, 0, 0))}\n Alias: \"\"\n Weight: 1\n Type: \"Box\"\n Parameters: {builder.vec((collision_width, collision_height, collision_length, 0))}\n}}\n")
    (builder.DEST / "coach.pic").write_text(collision, encoding="utf-8")
    builder.REPORT["materials"] = [{k: value for k, value in material.items() if k != "texture"}
                                   for material in builder.MAT]
    report = {
        "source_bus": str(bus_file),
        "model_config": str(cfg),
        "target_model_key": key,
        "output_dir": str(builder.DEST),
        "mesh_count": len(builder.MESHES),
        "body_mesh_count": len(body),
        "wheel_mesh_count": len(wheels),
        "axle_count": len(axles),
        "drive_axle_index": drive_axle,
        "detected_drive_axle_index": detected_drive,
        "steering_wheel_mesh": steering_name,
        "axle_centres_scs": axles,
        "body_bounds_scs": body_bounds,
        "collision_bounds_scs": collision_bounds,
        "dimensions_metres_xyz": [collision_width, collision_height, collision_length],
        "estimated_cabin_eye_scs": eye,
        "model_files": [str(builder.DEST / f"{name}.pim") for name in ("coach", "interior")]
                       + [str(builder.DEST / "coach.pic")],
        "missing_textures": sorted(set(builder.REPORT["missing_textures"])),
        "excluded_meshes": builder.REPORT["excluded"],
        "limitations": [
            "This generates SCS intermediate geometry only; it does not create an ETS2 vehicle definition or package.",
            "Wheel positions are measured from OMSI wheel meshes; lighting and camera locators are estimates.",
            "OMSI scripts, animation, doors, passenger paths, signs, and drivetrain behavior are not ported.",
            "The source assets remain local and are not added to Git.",
        ],
    }
    report_path = ROOT / "work/bus_models" / f"{key}.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({
        "key": key,
        "body_meshes": len(body),
        "wheel_meshes": len(wheels),
        "axles": len(axles),
        "drive_axle": drive_axle,
        "steering_mesh": steering_name,
        "eye": [round(v, 3) for v in eye],
        "dims": [round(v, 2) for v in report["dimensions_metres_xyz"]],
        "missing_textures": len(report["missing_textures"]),
    }, indent=2))
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bus_config", type=Path, nargs="?", help="Installed OMSI .bus file")
    parser.add_argument("--key", help="SCS model directory key; defaults to a stable package slug")
    parser.add_argument("--only", nargs="+", help="Only export the listed COACH_SOURCES keys")
    parser.add_argument("--skip-existing", action="store_true", help="Skip keys with existing coach.pim and report")
    args = parser.parse_args()
    if args.bus_config is None:
        if args.key:
            parser.error("--key requires a bus config")
        keys = args.only if args.only else list(COACH_SOURCES.keys())
        for model_key in keys:
            source = COACH_SOURCES[model_key]
            report_path = ROOT / "work/bus_models" / f"{model_key}.json"
            pim_path = ROOT / "work/scs_source/vehicle/truck" / model_key / "coach.pim"
            if args.skip_existing and report_path.is_file() and pim_path.is_file():
                print(f"Skipping existing {model_key}")
                continue
            export((OMSI_VEHICLES / source).resolve(), model_key)
        return
    bus_file = args.bus_config.resolve()
    if not bus_file.is_file():
        raise SystemExit(f"Bus config not found: {bus_file}")
    slug = re.sub(r"[^a-z0-9_]+", "_", bus_file.parent.name.lower()).strip("_")[:32]
    digest = hashlib.sha1(str(bus_file.parent).lower().encode("utf-8")).hexdigest()[:6]
    key = args.key or f"{slug}_{digest}"
    if not re.fullmatch(r"[a-z0-9_]+", key):
        parser.error("--key must contain only lowercase letters, digits, and underscores")
    export(bus_file, key)


if __name__ == "__main__":
    main()
