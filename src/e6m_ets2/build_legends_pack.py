"""Build, compile, package, validate, and optionally install companion HK bus packs.

Supports both `HK_Legends_ETS2_v0.1.scs` (101 AI-source, Coaster, and heritage HK
buses) and `--pack variants` for `HK_Variants_ETS2_v0.1.scs` (22 extra door,
livery, and sub-variant models) while keeping the main 40-bus pack
(`ADL_E6M_ETS2_Test_v0.1.scs`) clean and unmodified.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import struct
import subprocess
import zipfile

from settings import ROOT, GAME_HOME, OMSI_VEHICLES
from legends_settings import LEGENDS_VERSION, LEGENDS_MODNAME, LEGENDS_MOUNT, LEGENDS_BUSES
from variants_settings import VARIANTS_VERSION, VARIANTS_MODNAME, VARIANTS_MOUNT, VARIANTS_BUSES
from inspect_bus import model_cfg_for_bus
import build_bus_geometry as bg
from validate_e6m_defs import Parser, check_model_variant, compiled_locators
from realism_profiles import (
    coach_base_profile,
    chassis_realism,
    build_rhd_interior_camera,
    build_lht_headlight,
    read_pmg_headlights,
)

SRC_ROOT = ROOT / "work/scs_legends"
TOOLS_DIR = ROOT / "work/tools/conversion"
CACHE_DIR = TOOLS_DIR / "rsrc" / LEGENDS_MOUNT / "@cache"
OUT_DIR = ROOT / "outputs/E6M_ETS2"
STOCK_DEF = ROOT / "work/ets2_def"
BUS_DLC = ROOT / "work/coach_dlc_extract"
MAIN_PACK = OUT_DIR / "ADL_E6M_ETS2_Test_v0.1.scs"
REPORT_DIR = ROOT / "work/legends_models"
ACTIVE_MOUNT = LEGENDS_MOUNT
ACTIVE_VERSION = LEGENDS_VERSION
ACTIVE_MODNAME = LEGENDS_MODNAME
ACTIVE_BUSES = LEGENDS_BUSES
ACTIVE_PREFIX = "hkleg"
ACTIVE_MODEL_PREFIX = "leg"
ACTIVE_TITLE = "Hong Kong Legends Bus Pack (AI-source prototypes)"
ACTIVE_REPORT_FILE = "LEGENDS_BUILD_REPORT.json"
SIBLING_PACKS: list[Path] = [MAIN_PACK]


def configure_pack(pack: str) -> None:
    global SRC_ROOT, CACHE_DIR, REPORT_DIR, ACTIVE_MOUNT, ACTIVE_VERSION, ACTIVE_MODNAME
    global ACTIVE_BUSES, ACTIVE_PREFIX, ACTIVE_MODEL_PREFIX, ACTIVE_TITLE, ACTIVE_REPORT_FILE, SIBLING_PACKS
    if pack == "variants":
        SRC_ROOT = ROOT / "work/scs_variants"
        ACTIVE_MOUNT = VARIANTS_MOUNT
        CACHE_DIR = TOOLS_DIR / "rsrc" / VARIANTS_MOUNT / "@cache"
        REPORT_DIR = ROOT / "work/variants_models"
        ACTIVE_VERSION = VARIANTS_VERSION
        ACTIVE_MODNAME = VARIANTS_MODNAME
        ACTIVE_BUSES = VARIANTS_BUSES
        ACTIVE_PREFIX = "hkvar"
        ACTIVE_MODEL_PREFIX = "var"
        ACTIVE_TITLE = "Hong Kong Bus Variants Pack (Doors & Liveries)"
        ACTIVE_REPORT_FILE = "VARIANTS_BUILD_REPORT.json"
        SIBLING_PACKS = [MAIN_PACK, OUT_DIR / LEGENDS_MODNAME]


def ensure_mount() -> None:
    junction = TOOLS_DIR / ACTIVE_MOUNT
    SRC_ROOT.mkdir(parents=True, exist_ok=True)
    if not junction.exists():
        subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(junction), str(SRC_ROOT)],
            check=True,
        )
    mount_file = TOOLS_DIR / "extra_mount.txt"
    lines = [ln.strip() for ln in mount_file.read_text(encoding="utf-8").splitlines() if ln.strip()]
    if ACTIVE_MOUNT not in lines:
        lines.append(ACTIVE_MOUNT)
        mount_file.write_text("\n".join(lines) + "\n", encoding="utf-8")


def export_legend(key: str, spec: dict, skip_existing: bool = False) -> dict:
    report_path = REPORT_DIR / f"{key}.json"
    model_key = f"{ACTIVE_MODEL_PREFIX}_{key}"
    dest = SRC_ROOT / "vehicle/truck" / model_key
    pim_path = dest / "coach.pim"
    if skip_existing and report_path.is_file() and pim_path.is_file():
        return json.loads(report_path.read_text(encoding="utf-8"))

    bus_file = (OMSI_VEHICLES / spec["src"]).resolve()
    cfg = bus_file if bus_file.suffix.lower() == ".cfg" else model_cfg_for_bus(bus_file)
    builder, _cfg_blocks = bg.make_builder(bus_file, cfg, model_key)
    builder.DEST = dest
    builder.TEXT = dest / "textures"
    builder.TEXT.mkdir(parents=True, exist_ok=True)

    # Ensure .tobj references point at /vehicle/truck/leg_<key>/textures/... (make_builder already uses model_key).
    builder.read_meshes()
    wheels = [m for m in builder.MESHES if m["wheel"]]
    body = [m for m in builder.MESHES if not m["wheel"]]
    if not body or not wheels:
        raise ValueError(f"{key}: missing body ({len(body)}) or wheel ({len(wheels)}) meshes")

    axles, drive_axle = bg.axle_points(wheels)
    envelope = [m for m in body if bg.mesh_box(m)[0][1] >= -1.0 and bg.mesh_box(m)[1][1] <= 6.0] or body
    body_bounds = bg.bounds(envelope)
    collision_body = [m for m in envelope if not re.search(r"mirror|spiegel|shadow", m["name"], re.IGNORECASE)] or envelope
    cb = bg.bounds(collision_body)
    front_z, rear_z = body_bounds[2][0], body_bounds[2][1]
    bottom, top = body_bounds[1]
    x_extent = max(abs(body_bounds[0][0]), abs(body_bounds[0][1]))
    # Use exact steering-wheel center when present (player-grade heritage models); otherwise envelope fallback.
    try:
        steering = bg.find_steering_wheel(_cfg_blocks, builder.MESHES)
        wc = bg.center(steering)
        eye = (wc[0], wc[1] + 0.45, wc[2])
    except ValueError:
        eye = (0.68, 2.05 if top > 3.6 else 1.92, front_z + 1.15)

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
        group_indices = {"a": (0, 1), "b": (2,)}
    else:
        group_indices = {"a": (0, 2), "b": (1,)}
    for group, indices in group_indices.items():
        for gi, ai in enumerate(indices):
            for si, side in enumerate(("left", "right")):
                locators.append({
                    "name": f"wheel_{group}_{gi * 2 + si}",
                    "pos": axles[ai][side],
                    "part": "chs",
                    "rot": (1, 0, 0, 0),
                })
    for side, x in enumerate((-x_extent * 0.7, x_extent * 0.7)):
        for stem, hook in (("lh", "headl"), ("lhi", "high_beam"), ("lp", "parkl")):
            locators.append({"name": f"{stem}_{side}", "pos": (x, bottom + 0.85, front_z),
                             "part": "cab", "rot": (1, 0, 0, 0), "hookup": f"flare.vehicle.{hook}"})
        for stem, hook in (("lr", "rearl"), ("lb", "brakel"), ("lv", "reversel")):
            locators.append({"name": f"{stem}_{side}", "pos": (x, bottom + 0.8, rear_z),
                             "part": "cab", "rot": (0, 0, 1, 0), "hookup": f"flare.vehicle.{hook}"})

    chs_var = "chs_4x2" if len(axles) == 2 else "chs_6x2"
    builder.write_model("coach", body, locators=locators,
                        variants={chs_var: {"cab": 0, "chs": 1}, "bus_cab": {"cab": 1, "chs": 0}})
    builder.write_model("interior", body, part="base", offset=eye)
    cw = min(cb[0][1] - cb[0][0], bg.max_legal_collision_width(model_key))
    ch, cl = cb[1][1] - cb[1][0], cb[2][1] - cb[2][0]
    cz = (cb[2][0] + cb[2][1]) / 2.0
    collision = (
        builder.header("Collision", "coach", 2)
        + "Global {\n VertexCount: 0\n TriangleCount: 0\n MaterialCount: 0\n PieceCount: 0\n PartCount: 2\n LocatorCount: 1\n}\n"
        + 'Part {\n Name: "cab"\n PieceCount: 0\n LocatorCount: 0\n Pieces:\n Locators:\n}\n'
        + 'Part {\n Name: "chs"\n PieceCount: 0\n LocatorCount: 1\n Pieces:\n Locators: 0\n}\n'
        + f'Locator {{\n Name: "collision"\n Index: 0\n Position: {builder.vec((0, cb[1][0] + ch / 2.0, cz))}\n'
        + f'Rotation: {builder.vec((1, 0, 0, 0))}\n Alias: ""\n Weight: 1\n Type: "Box"\n Parameters: {builder.vec((cw, ch, cl, 0))}\n}}\n'
    )
    (dest / "coach.pic").write_text(collision, encoding="utf-8")

    report = {
        "key": key,
        "model_key": model_key,
        "source_bus": str(bus_file),
        "axles": len(axles),
        "drive_axle": drive_axle,
        "body_meshes": len(body),
        "wheel_meshes": len(wheels),
        "eye": list(eye),
        "dims": [cw, ch, cl],
        "body_bounds_scs": body_bounds,
        "missing_textures": sorted(set(builder.REPORT["missing_textures"])),
    }
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Exported {model_key:22s} axles={len(axles)} drive={drive_axle} dims={[round(v,2) for v in report['dims']]} miss={len(report['missing_textures'])}")
    return report


def _put(rel: str, text: str) -> None:
    p = SRC_ROOT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def write_definitions(reports: dict[str, dict]) -> None:
    by_dealer = {"scania": [], "volvo": [], "man": []}
    for key, spec in ACTIVE_BUSES.items():
        rep = reports[key]
        axles = rep["axles"]
        drive_axle = rep["drive_axle"]
        model_key = f"{ACTIVE_MODEL_PREFIX}_{key}"
        slug = key.replace("_", "")
        unit_id = f"{ACTIVE_PREFIX}.{slug}"
        chs_id = "4x2" if axles == 2 else "6x2"
        dealer = spec["dealer"]
        by_dealer[dealer].append(spec["series"])
        folder = f"def/vehicle/bus/{unit_id}.coach"
        mass = spec["mass"]
        eng = spec["eng"]
        trn = spec["trn"]
        prof = coach_base_profile(spec["make"], key, spec["series"])
        dims = rep.get("dims") or [2.55, 4.0, 12.0]
        rspec = chassis_realism(key, spec["series"], axles, float(dims[2]), trn["name"], eng["id"])
        tank_l = int(rspec["fuel_tank_l"])
        eng_icon = rspec["engine_icon"] or prof["engine_icon"]
        trans_icon = rspec["trans_icon"] or "transmission/ecolife_2"

        pmg_path = CACHE_DIR / "vehicle/truck" / model_key / "coach.pmg"
        measured_hl = read_pmg_headlights(pmg_path)
        if measured_hl is not None:
            hl_y, hl_z, hl_dist = measured_hl
        elif rep.get("body_bounds_scs"):
            bb = rep["body_bounds_scs"]
            hl_y = round(max(0.55, min(1.18, bb[1][0] + 0.85)), 3)
            hl_z = round(bb[2][0] - 0.03, 3)
            hl_dist = round(max(1.30, min(2.25, (bb[0][1] - bb[0][0]) * 0.70)), 3)
        else:
            # Estimate front bumper Z from length when legacy report lacks body_bounds_scs.
            hl_y = 0.82 if dims[1] > 3.2 else 0.72
            hl_z = round(-(float(dims[2]) * 0.45), 3)
            hl_dist = round(max(1.30, min(2.25, float(dims[0]) * 0.70)), 3)

        if axles == 2:
            w = (int(mass * 0.38), int(mass * 0.62))
            res_block = "".join(f" residual_travel[]: {v:.2f}\n" for v in rspec["residual_travel"][:2])
            pow_block = " powered_axle[]: false\n powered_axle[]: true\n"
            str_block = " steerable_axle[]: true\n steerable_axle[]: false\n"
            lft_block = " liftable_axle[]: false\n liftable_axle[]: false\n"
            kw_block = f" kerb_weight[0]: {w[0]}\n kerb_weight[1]: {w[1]}\n"
            icon = "bus/share/chassis/chassis_4x2"
        else:
            if drive_axle == 2:
                w = (int(mass * 0.34), int(mass * 0.22), int(mass * 0.44))
                pow_block = " powered_axle[]: false\n powered_axle[]: false\n powered_axle[]: true\n"
                str_block = " steerable_axle[]: true\n steerable_axle[]: false\n steerable_axle[]: false\n"
            else:
                w = (int(mass * 0.34), int(mass * 0.44), int(mass * 0.22))
                pow_block = " powered_axle[]: false\n powered_axle[]: true\n powered_axle[]: false\n"
                str_block = " steerable_axle[]: true\n steerable_axle[]: false\n steerable_axle[]: true\n"
            res_block = "".join(f" residual_travel[]: {v:.2f}\n" for v in rspec["residual_travel"][:3])
            lft_block = " liftable_axle[]: false\n liftable_axle[]: false\n liftable_axle[]: false\n"
            kw_block = f" kerb_weight[0]: {w[0]}\n kerb_weight[1]: {w[1]}\n kerb_weight[2]: {w[2]}\n"
            icon = "bus/share/chassis/chassis_6x24"

        # RHD-adapted Coach DLC interior camera matching bus make.
        cam_src = (BUS_DLC / prof["camera_sui"]).read_text(encoding="utf-8-sig")
        cam_oc_src = (BUS_DLC / prof["camera_oculus_sui"]).read_text(encoding="utf-8-sig")
        for suffix, base_txt in (("", cam_src), ("_oculus", cam_oc_src)):
            txt = build_rhd_interior_camera(base_txt, prof["template_id"], unit_id, fov=68)
            _put(f"def/camera/units/interior_{model_key}{suffix}.sui", txt)
            _put(f"def/camera/camera_storage{'.oculus' if suffix else ''}.{model_key}.sii",
                 f'SiiNunit\n{{\n@include "units/interior_{model_key}{suffix}.sui"\n}}\n')

        _put(f"{folder}/data.sii", f'''SiiNunit
{{
accessory_truck_data : vehicle.{unit_id}.coach
{{
 info[]: "{spec['make']}"
 info[]: "{spec['series']}"
 driver_model: "/asset/character/human/driver_bus/$driver_type$/driver.pmd"
 driver_animation: "{prof['driver_animation']}"
 behind_camera: camera.behind.bus
 interior_camera: camera.interior.{unit_id}
 interior_camera_oculus: camera.interior.{unit_id}.oculus
 bumper_camera: {prof['bumper_camera']}
 window_camera: camera.window.basic
 cabin_camera: camera.cabin.basic
 wheel_camera: camera.wheel.basic
 top_camera: camera.top.basic
 tv_camera: camera.tv.basic
 wander_camera: camera.wander
 debug_camera: camera.debug
 fallback[]: "chassis|{chs_id}.sii"
 fallback[]: "cabin|{slug}.sii"
 fallback[]: "interior|rhd.sii"
 fallback[]: "engine|{eng['id']}.sii"
 fallback[]: "transmission|{trn['id']}.sii"
 fallback[]: "paint_job|livery.sii"
 fallback[]: "head_light|standard.sii"
 fallback[]: "a_tire|1.sii"
 fallback[]: "a_disc|front_disc_02_matt_gray.sii"
 fallback[]: "a_hub|front_hub_01.sii"
 fallback[]: "a_nuts|front_nuts_01_steel.sii"
 fallback[]: "b_tire|1.sii"
 fallback[]: "b_disc|rear_disc_01_matt_gray.sii"
 fallback[]: "b_hub|rear_hub_01.sii"
 fallback[]: "b_nuts|rear_nuts_01_steel.sii"
@include "/def/vehicle/bus/common_bus_data.sui"
}}
}}
''')
        _put(f"{folder}/chassis/{chs_id}.sii", f'''SiiNunit
{{
accessory_chassis_data : {chs_id}.{unit_id}.coach.chassis
{{
 name: "{spec['series']} {chs_id} Chassis"
 price: 35000
 unlock: 0
 icon: "{icon}"
 part_type: factory
 model: "/vehicle/truck/{model_key}/coach.pmd"
 collision: "/vehicle/truck/{model_key}/coach.pmc"
 variant: chs_{chs_id}
 look: default
 adblue_tank_size: {rspec['adblue_tank_l']:.1f}
{res_block}{pow_block}{str_block}{lft_block} suspension_class: bus
 passenger_capacity: {spec['cap']}
 max_steering_angle: {rspec['max_steering_angle']}
{kw_block} cog_height: {rspec['cog_height']}
 lamp_setup: "{prof['lamp_setup']}"
 defaults[]: "/{folder}/accessory/tank/350l.sii"
 suitable_for[]: "{slug}.{unit_id}.coach.cabin"
@include "{prof['chassis_sound']}"
}}
}}
''')
        _put(f"{folder}/cabin/{slug}.sii", f'''SiiNunit
{{
accessory_cabin_data : {slug}.{unit_id}.coach.cabin
{{
 name: "{spec['series']}"
 price: 80000
 unlock: 0
 part_type: factory
 model: "/vehicle/truck/{model_key}/coach.pmd"
 variant: bus_cab
 look: default
 doors: {spec['doors']}
 suspension: false
 defaults[]: "/{folder}/chassis/{chs_id}.sii"
 defaults[]: "/{folder}/interior/rhd.sii"
 suitable_for[]: "{chs_id}.{unit_id}.coach.chassis"
@include "{prof['cabin_sound']}"
}}
}}
''')
        _put(f"{folder}/interior/rhd.sii", f'''SiiNunit
{{
accessory_interior_data : rhd.{unit_id}.coach.interior
{{
 name: "{spec['series']} RHD interior"
 price: 8000
 unlock: 0
 part_type: factory
 model: "/vehicle/truck/{model_key}/interior.pmd"
 look: default
 variant: default
 suitable_for[]: "{slug}.{unit_id}.coach.cabin"
 left_hand_traffic: true
 speed_limiter_value: {rspec['speed_limiter_kmh']}
 seat_left_limit: -0.15
 seat_right_limit: 0.15
 seat_up_limit: 0.15
 seat_down_limit: -0.15
 seat_front_limit: -0.15
 seat_back_limit: 0.3
@include "{prof['interior_sound']}"
}}
}}
''')
        curve = "".join(f" torque_curve[]: ({r}, {t:.6f})\n" for r, t in eng["curve"])
        extra_eng = f" rpm_range_power: {rspec['rpm_range_power']}\n"
        if rspec["rpm_range_engine_brake"] is not None:
            extra_eng += f" rpm_range_engine_brake: {rspec['rpm_range_engine_brake']}\n"
        if rspec["adblue_consumption"] > 0:
            extra_eng += f" adblue_consumption: {rspec['adblue_consumption']:.2f}\n no_adblue_power_limit: 0.5\n"
        _put(f"{folder}/engine/{eng['id']}.sii", f'''SiiNunit
{{
accessory_engine_data : {eng['id']}.{unit_id}.coach.engine
{{
 name: "{eng['name']}"
 price: 8000
 unlock: 0
 info[]: "{eng['info'][0]}"
 info[]: "{eng['info'][1]}"
 icon: "{eng_icon}"
 part_type: factory
 torque: {eng['torque']}
 volume: {eng['volume']}
 rpm_idle: {eng['rpm_idle']}
 rpm_limit: {eng['rpm_limit']}
 rpm_range_low_gear: {rspec['rpm_range_low']}
 rpm_range_high_gear: {rspec['rpm_range_high']}
{extra_eng}{curve}@include "{prof['engine_sound']}"
}}
}}
''')
        ratios = "".join(f" ratios_reverse[{i}]: {r}\n" for i, r in enumerate(trn["ratios_reverse"]))
        ratios += "".join(f" ratios_forward[{i}]: {r}\n" for i, r in enumerate(trn["ratios_forward"]))
        _put(f"{folder}/transmission/{trn['id']}.sii", f'''SiiNunit
{{
accessory_transmission_data : {trn['id']}.{unit_id}.coach.transmission
{{
 name: "{trn['name']}"
 price: 4000
 unlock: 0
 icon: "{trans_icon}"
 part_type: factory
 differential_ratio: {trn['diff_ratio']}
 shift_time: {rspec['shift_time']:.2f}
 retarder: {rspec['retarder']}
{ratios}@include "{prof['transmission_sound']}"
}}
}}
''')
        _put(f"{folder}/paint_job/livery.sii", f'''SiiNunit
{{
accessory_paint_job_data : livery.{unit_id}.coach.paint_job
{{
 name: "{spec['series']} original livery"
 price: 1000
 unlock: 0
 base_color: (1.0, 1.0, 1.0)
 base_color_locked: true
 stock: true
 part_type: factory
 suitable_for[]: "{slug}.{unit_id}.coach.cabin"
}}
}}
''')
        light = build_lht_headlight(STOCK_DEF, BUS_DLC, unit_id, rspec["lamp_kind"], hl_y, hl_z, hl_dist, unit_prefix="std")
        _put(f"{folder}/head_light/standard.sii", light)
        _put(f"{folder}/accessory/tank/350l.sii", f'''SiiNunit
{{
accessory_addon_tank_data : 350l.{unit_id}.coach.tank
{{
 name: "{tank_l} L fuel tank"
 price: 1000
 unlock: 0
 part_type: factory
 exterior_model: "/vehicle/share/models/accessory/generic/empty.pmd"
 fuel_tank_size: {rspec['fuel_tank_l']:.1f}
}}
}}
''')
        acc = [
            ("data", "vehicle_accessory", f"/{folder}/data.sii", None),
            ("chassis", "vehicle_accessory", f"/{folder}/chassis/{chs_id}.sii", None),
            ("cabin", "vehicle_accessory", f"/{folder}/cabin/{slug}.sii", None),
            ("engine", "vehicle_accessory", f"/{folder}/engine/{eng['id']}.sii", None),
            ("transm", "vehicle_accessory", f"/{folder}/transmission/{trn['id']}.sii", None),
            ("interior", "vehicle_accessory", f"/{folder}/interior/rhd.sii", None),
            ("headl", "vehicle_accessory", f"/{folder}/head_light/standard.sii", None),
            ("paint", "vehicle_paint_job_accessory", f"/{folder}/paint_job/livery.sii", None),
            ("tank", "vehicle_addon_accessory", f"/{folder}/accessory/tank/350l.sii", None),
            ("a_tire", "vehicle_wheel_accessory", "/def/vehicle/a_tire/1.sii", 0),
            ("a_disc", "vehicle_wheel_accessory", "/def/vehicle/a_disc/front_disc_02_matt_gray.sii", 0),
            ("a_hub", "vehicle_wheel_accessory", "/def/vehicle/a_hub/front_hub_01.sii", 0),
            ("a_nuts", "vehicle_wheel_accessory", "/def/vehicle/a_nuts/front_nuts_01_steel.sii", 0),
            ("b_tire", "vehicle_wheel_accessory", "/def/vehicle/b_tire/1.sii", 0),
            ("b_disc", "vehicle_wheel_accessory", "/def/vehicle/b_disc/rear_disc_01_matt_gray.sii", 0),
            ("b_hub", "vehicle_wheel_accessory", "/def/vehicle/b_hub/rear_hub_01.sii", 0),
            ("b_nuts", "vehicle_wheel_accessory", "/def/vehicle/b_nuts/rear_nuts_01_steel.sii", 0),
        ]
        if axles == 3:
            acc.extend([
                ("a_tire2", "vehicle_wheel_accessory", "/def/vehicle/a_tire/1.sii", 2),
                ("a_disc2", "vehicle_wheel_accessory", "/def/vehicle/a_disc/front_disc_02_matt_gray.sii", 2),
                ("a_hub2", "vehicle_wheel_accessory", "/def/vehicle/a_hub/front_hub_01.sii", 2),
                ("a_nuts2", "vehicle_wheel_accessory", "/def/vehicle/a_nuts/front_nuts_01_steel.sii", 2),
            ])
        preset = "SiiNunit\n{\nvehicle : .bus {\n" + "".join(f" accessories[]: .{n}\n" for n, _, _, _ in acc) + "}\n"
        for n, typ, pth, off in acc:
            preset += f'{typ} : .{n} {{\n data_path: "{pth}"\n' + (f" offset: {off}\n" if off is not None else "") + "}\n"
        preset += "}\n"
        _put(f"def/vehicle/bus_dealer/{dealer}/{model_key}.sii", preset)
        _put(f"def/vehicle/bus_desktop/{model_key}.sii", preset)

    _put("manifest.sii", f'''SiiNunit
{{
mod_package : .{ACTIVE_PREFIX}_package {{
 package_version: "{ACTIVE_VERSION}"
 display_name: "{ACTIVE_TITLE}"
 author: "Original OMSI asset authors; local ETS2 conversion"
 category[]: "truck"
 description_file: "mod_description.txt"
}}
}}
''')
    _put("mod_description.txt",
         f"Companion pack with {len(ACTIVE_BUSES)} Hong Kong bus models for ETS2 Coach Mode.\n"
         f"Scania dealer: {len(by_dealer['scania'])} models | Volvo dealer: {len(by_dealer['volvo'])} models | MAN dealer: {len(by_dealer['man'])} models.\n"
         "In-game testing pending.\n")
    print(f"Wrote definitions for {len(ACTIVE_BUSES)} models (Scania={len(by_dealer['scania'])}, Volvo={len(by_dealer['volvo'])}, MAN={len(by_dealer['man'])})")


def compile_pack() -> None:
    tools_bin = TOOLS_DIR / "bin/win_x64/tools"
    res = subprocess.run([str(tools_bin / "resconvert.exe"), "-update", "-root", ACTIVE_MOUNT], cwd=tools_bin)
    log_path = ROOT / f"work/compile_{ACTIVE_MOUNT}.log"
    shutil.copy2(tools_bin / "mass_convert.log", log_path)
    if res.returncode != 0:
        raise RuntimeError(f"resconvert failed for {ACTIVE_MOUNT} (exit {res.returncode}); inspect {log_path}")


def package_and_validate(reports: dict[str, dict]) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for key in ACTIVE_BUSES:
        for name in ("coach.pmd", "coach.pmg", "coach.pmc", "interior.pmd", "interior.pmg"):
            p = CACHE_DIR / "vehicle/truck" / f"{ACTIVE_MODEL_PREFIX}_{key}" / name
            minimum = 100 if name.endswith(".pmc") else (200 if name.endswith(".pmd") else 500)
            assert p.is_file() and p.stat().st_size > minimum, f"Missing/tiny compiled file: {p}"
    log = (ROOT / f"work/compile_{ACTIVE_MOUNT}.log").read_text(errors="replace")
    assert "*** ERROR ***" not in log, f"Compiler reported errors in compile_{ACTIVE_MOUNT}.log"
    assert "Conversion finished" in log, "Compiler did not finish"

    files = sorted(p for p in CACHE_DIR.rglob("*") if p.is_file())
    out_scs = OUT_DIR / ACTIVE_MODNAME
    with zipfile.ZipFile(out_scs, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=1) as z:
        for p in files:
            z.write(p, p.relative_to(CACHE_DIR).as_posix())

    # Collect global unit IDs from all sibling packs to prove ZERO cross-mod collisions.
    sibling_units: set[str] = set()
    for sib in SIBLING_PACKS:
        if sib.is_file():
            with zipfile.ZipFile(sib) as mz:
                for nm in mz.namelist():
                    if not nm.endswith(".sii") or nm == "manifest.sii":
                        continue
                    txt = mz.read(nm).decode("utf-8-sig")
                    for m in re.finditer(r"(?m)^[A-Za-z_0-9]+\s*:\s*([A-Za-z_0-9.]+)\s*\{", txt):
                        if not m[1].startswith("."):
                            sibling_units.add(m[1])

    with zipfile.ZipFile(out_scs) as z:
        assert z.testzip() is None
        names = set(z.namelist())
        def read(path):
            if path in names: return z.read(path).decode("utf-8-sig")
            if (STOCK_DEF / path).is_file(): return (STOCK_DEF / path).read_text(encoding="utf-8-sig")
            return (BUS_DLC / path).read_text(encoding="utf-8-sig")
        def expand(path, stack=()):
            assert path not in stack, f"Cyclic include: {path}"
            out = []
            for line in read(path).splitlines():
                if line.lstrip().startswith("@include"):
                    assert line.startswith("@include"), f"Indented include in {path}"
                    target = re.fullmatch(r'@include\s+"([^"]+)"\s*(?:#.*)?', line)[1]
                    rel = target.lstrip("/") if target.startswith("/") else str(PurePosixPath(path).parent / target)
                    out.append(expand(rel, stack + (path,)))
                else:
                    out.append(line)
            return "\n".join(out)
        parsed = {p: Parser(expand(p), p).units() for p in sorted(names) if p.endswith(".sii")}
        owners = {}
        for p, defs in parsed.items():
            for name in defs:
                if name.startswith("."): continue
                assert name not in owners, f"Duplicate unit {name} in {p} and {owners[name]}"
                assert name not in sibling_units, f"Cross-mod unit collision with sibling pack: {name}"
                owners[name] = p
        dds_count = 0
        for p in sorted(names):
            if not p.endswith(".dds"): continue
            blob = z.read(p)
            assert blob[:4] == b"DDS ", f"{p}: bad magic"
            h, w = struct.unpack_from("<II", blob, 12)
            mips = struct.unpack_from("<I", blob, 28)[0] or 1
            assert w >= 4 and h >= 4 and w % 4 == 0 and h % 4 == 0 and (w & (w - 1)) == 0 and (h & (h - 1)) == 0
            assert blob[84:88] == b"DX10"
            size = sum(max(1, (max(1, w >> i) + 3) // 4) * max(1, (max(1, h >> i) + 3) // 4) * 16 for i in range(mips))
            assert len(blob) == 148 + size
            dds_count += 1
        for key, spec in ACTIVE_BUSES.items():
            rep = reports[key]
            axles = rep["axles"]
            model_key = f"{ACTIVE_MODEL_PREFIX}_{key}"
            chs_id = "4x2" if axles == 2 else "6x2"
            expected = {"wheel_a_0", "wheel_a_1", "wheel_b_0", "wheel_b_1"} | ({"wheel_a_2", "wheel_a_3"} if axles == 3 else set())
            locs = compiled_locators(z.read(f"vehicle/truck/{model_key}/coach.pmg"))
            actual = {n for n in locs if n.startswith("wheel_")}
            assert actual == expected, f"{model_key}: wheel locators {actual} != {expected}"
            pos = [locs[n] for n in sorted(actual)]
            assert len({round(pt[2], 3) for pt in pos}) == axles, f"{model_key}: axle Z mismatch"
            assert sum(pt[0] < 0 for pt in pos) == axles and sum(pt[0] > 0 for pt in pos) == axles
            check_model_variant(z.read(f"vehicle/truck/{model_key}/coach.pmd"), f"chs_{chs_id}", model_key)
            check_model_variant(z.read(f"vehicle/truck/{model_key}/coach.pmd"), "bus_cab", model_key)
            slug = key.replace("_", "")
            unit_id = f"{ACTIVE_PREFIX}.{slug}"
            int_attrs = next(iter(parsed[f"def/vehicle/bus/{unit_id}.coach/interior/rhd.sii"].values()))["attrs"]
            assert int_attrs.get("left_hand_traffic") == ["true"], f"{model_key}: missing left_hand_traffic: true"
            hl_attrs = next(iter(parsed[f"def/vehicle/bus/{unit_id}.coach/head_light/standard.sii"].values()))["attrs"]
            hl_z = float(hl_attrs["reflectors_offset"][0][2])
            assert -6.5 <= hl_z <= -2.5, f"{model_key}: implausible headlight Z {hl_z}"

    report = {
        "package": ACTIVE_MODNAME,
        "version": ACTIVE_VERSION,
        "models": len(ACTIVE_BUSES),
        "files": len(files),
        "bytes": out_scs.stat().st_size,
        "sha256": hashlib.sha256(out_scs.read_bytes()).hexdigest(),
        "sii_files": len(parsed),
        "dds_textures": dds_count,
        "cross_mod_unit_collisions": 0,
        "compiler_errors": 0,
        "rhd_lht_realism_checks": "passed",
        "game_runtime_verified": False,
    }
    (OUT_DIR / ACTIVE_REPORT_FILE).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


def install_pack() -> None:
    running = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command",
         "if (Get-Process eurotrucks2 -ErrorAction SilentlyContinue) { exit 10 }"],
        check=False,
    )
    assert running.returncode == 0, "Close ETS2 before installing"
    src = OUT_DIR / ACTIVE_MODNAME
    dst = GAME_HOME / "mod" / ACTIVE_MODNAME
    if dst.exists():
        bk = ROOT / "work/install_backups" / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + f"_{ACTIVE_MOUNT}")
        bk.mkdir(parents=True, exist_ok=True)
        shutil.copy2(dst, bk / dst.name)
    tmp = dst.with_suffix(".installing")
    shutil.copy2(src, tmp)
    os.replace(tmp, dst)
    print(f"Installed {dst} ({dst.stat().st_size} bytes)")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", choices=("legends", "variants"), default="legends")
    parser.add_argument("--skip-existing", action="store_true")
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    configure_pack(args.pack)
    ensure_mount()
    reports = {key: export_legend(key, spec, skip_existing=args.skip_existing)
               for key, spec in ACTIVE_BUSES.items()}
    write_definitions(reports)
    compile_pack()
    package_and_validate(reports)
    if args.install:
        install_pack()


if __name__ == "__main__":
    main()
