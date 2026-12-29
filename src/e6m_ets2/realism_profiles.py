"""Shared real-world HK driving realism profiles for ETS2 Coach Mode packs.

Grounds all generated bus definitions in verified installed ETS2 1.62 / Coach DLC
assets (`scania.touring_23`, `volvo.9700_23`, `man.lions_24`) and measured per-model
geometry bounds rather than cloning one Scania Streamline template across all 163 buses.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

# Note: ETS2 Coach DLC ships three sound/animation/camera banks:
#   - scania.touring_23 (all 5 sound.sui + lamp_setup.sii + bumper cam + driver ani)
#   - volvo.9700_23     (all 5 sound.sui + lamp_setup.sii + bumper cam + driver ani)
#   - man.lions_24      (chassis/cabin/interior/trans sound.sui, engine/sound_lo.sui,
#                        bumper cam + driver ani; no lamp_setup.sii so falls back to Scania)
# ADL/Dennis/BYD/Toyota Coaster reuse Scania Touring banks until custom FMOD banks exist.

def coach_base_profile(make: str, key: str = "", series: str = "") -> dict[str, str]:
    """Return verified Coach DLC base asset paths matched to the bus make."""
    mk = (make or "").lower()
    text = f"{key} {series}".lower()
    if "volvo" in mk or text.startswith("volvo_") or "olympian" in text:
        return {
            "family": "volvo",
            "template_id": "volvo.9700_23",
            "camera_sui": "def/camera/units/interior_volvo_9700_23.sui",
            "camera_oculus_sui": "def/camera/units/interior_volvo_9700_23_oculus.sui",
            "bumper_camera": "camera.bumper.volvo.9700_23",
            "driver_animation": "/asset/character/human/driver_bus/$driver_type$/volvo_9700dd_ani.pma",
            "lamp_setup": "/def/vehicle/bus/volvo.9700_23/lamp_setup.sii",
            "chassis_sound": "/def/vehicle/bus/volvo.9700_23/chassis/sound.sui",
            "cabin_sound": "/def/vehicle/bus/volvo.9700_23/cabin/sound.sui",
            "interior_sound": "/def/vehicle/bus/volvo.9700_23/interior/sound.sui",
            "engine_sound": "/def/vehicle/bus/volvo.9700_23/engine/sound.sui",
            "transmission_sound": "/def/vehicle/bus/volvo.9700_23/transmission/sound.sui",
            "engine_icon": "engine_volvo_d13k",
        }
    if any(b in mk for b in ("man", "neoplan", "youngman")):
        return {
            "family": "man",
            "template_id": "man.lions_24",
            "camera_sui": "def/camera/units/interior_man_lions_24.sui",
            "camera_oculus_sui": "def/camera/units/interior_man_lions_24_oculus.sui",
            "bumper_camera": "camera.bumper.man.lions_24",
            "driver_animation": "/asset/character/human/driver_bus/$driver_type$/man_lions_coach_2024_ani.pma",
            "lamp_setup": "/def/vehicle/bus/scania.touring_23/lamp_setup.sii",
            "chassis_sound": "/def/vehicle/bus/man.lions_24/chassis/sound.sui",
            "cabin_sound": "/def/vehicle/bus/man.lions_24/cabin/sound.sui",
            "interior_sound": "/def/vehicle/bus/man.lions_24/interior/sound.sui",
            "engine_sound": "/def/vehicle/bus/man.lions_24/engine/sound_lo.sui",
            "transmission_sound": "/def/vehicle/bus/man.lions_24/transmission/sound.sui",
            "engine_icon": "engine_man_d26",
        }
    return {
        "family": "scania",
        "template_id": "scania.touring_23",
        "camera_sui": "def/camera/units/interior_scania_touring_23.sui",
        "camera_oculus_sui": "def/camera/units/interior_scania_touring_23_oculus.sui",
        "bumper_camera": "camera.bumper.scania.touring_23",
        "driver_animation": "/asset/character/human/driver_bus/$driver_type$/scania_touring_2023_ani.pma",
        "lamp_setup": "/def/vehicle/bus/scania.touring_23/lamp_setup.sii",
        "chassis_sound": "/def/vehicle/bus/scania.touring_23/chassis/sound.sui",
        "cabin_sound": "/def/vehicle/bus/scania.touring_23/cabin/sound.sui",
        "interior_sound": "/def/vehicle/bus/scania.touring_23/interior/sound.sui",
        "engine_sound": "/def/vehicle/bus/scania.touring_23/engine/sound.sui",
        "transmission_sound": "/def/vehicle/bus/scania.touring_23/transmission/sound.sui",
        "engine_icon": "engine_scania_dc13",
    }


def _has_any(text: str, tokens: tuple[str, ...]) -> bool:
    return any(re.search(rf"(?:^|[^a-z0-9]){re.escape(tok)}(?:$|[^a-z0-9])", text) for tok in tokens)


def chassis_realism(
    key: str,
    series: str,
    axles: int,
    length_m: float = 12.0,
    trans_name: str = "",
    eng_id: str = "",
) -> dict:
    """Return realistic HK chassis, tank, suspension, steering, gearbox, and lamp specs."""
    text = f"{key} {series}".lower()
    tname = (trans_name or "").lower()
    eid = (eng_id or "").lower()
    is_voith = "voith" in tname or "diwa" in tname
    is_old_zf = any(x in tname for x in ("4hp", "5hp"))
    is_airport = any(x in text for x in ("lwb", "airport", "flyer", "a_route", "9500", "55xx_a"))

    if "coaster" in text:
        is_modern = any(x in text for x in ("s6", "s7", "series 6", "series 7", "coaster6", "coaster7"))
        is_s7 = any(x in text for x in ("s7", "series 7", "coaster7"))
        return {
            "vehicle_class": "coaster_minibus",
            "fuel_tank_l": 95.0,
            "adblue_tank_l": 12.0 if is_modern else 0.0,
            "adblue_consumption": 0.04 if is_modern else 0.0,
            "residual_travel": (0.06, 0.07),
            "max_steering_angle": 45,
            "shift_time": 0.50,
            "retarder": 0,
            "rpm_range_low": (1100, 2100),
            "rpm_range_high": (1300, 2300),
            "rpm_range_power": (1600, 2600),
            "rpm_range_engine_brake": None,
            "speed_limiter_kmh": 100,
            "lamp_kind": "led" if is_s7 else "halogen",
            "cog_height": 0.90,
            "engine_icon": "engine_01",
            "trans_icon": "transmission_generic",
        }

    if "byd" in text or "electric" in text or eid == "ev300":
        return {
            "vehicle_class": "ev_bus",
            # Range-equivalent positive fuel capacity keeps ETS2 driving/economy functional.
            "fuel_tank_l": 250.0,
            "adblue_tank_l": 0.0,
            "adblue_consumption": 0.0,
            "residual_travel": (0.11, 0.08),
            "max_steering_angle": 51,
            "shift_time": 0.05,
            "retarder": 4,
            "rpm_range_low": (600, 2200),
            "rpm_range_high": (600, 2400),
            "rpm_range_power": (800, 2400),
            "rpm_range_engine_brake": None,
            "speed_limiter_kmh": 80,
            "lamp_kind": "led",
            "cog_height": 1.15,
            "engine_icon": "engine_01",
            "trans_icon": "transmission_generic",
        }

    classic_tokens = (
        "ads", "3av", "av", "va56", "9041", "avw", "avw2", "ap21", "6001",
        "olympian", "dragon", "centroliner", "5550", "farewell", "5001", "5041",
        "5061", "5090", "5xx", "ate", "801",
    )
    modern_tokens = (
        "e6m", "e6x", "ue6x", "v6b", "v6x", "65xx", "mcv", "atenu", "avbwu",
        "avbe", "avbwl", "avbml", "atee", "9500", "5518", "8208", "4000", "e400",
        "facelift", "mmc", "asud",
    )
    is_modern = _has_any(text, modern_tokens) or any(t in text for t in ("e6m", "e6x", "ue6x", "v6b", "v6x", "atenu", "avbwu"))
    is_classic = (not is_modern) and (
        _has_any(text, classic_tokens)
        or any(t in text for t in ("olympian", "dragon", "centroliner", "farewell"))
        or is_old_zf
    )
    is_euro6 = any(t in text for t in ("e6m", "e6x", "ue6x", "v6b", "v6x", "65xx", "mcv", "mmc", "asud"))

    if axles == 2:
        return {
            "vehicle_class": "single_deck",
            "fuel_tank_l": 280.0,
            "adblue_tank_l": 0.0 if is_classic else 30.0,
            "adblue_consumption": 0.0 if is_classic else 0.05,
            "residual_travel": (0.11, 0.08),
            "max_steering_angle": 52,
            "shift_time": 0.28 if is_voith else (0.45 if is_old_zf else 0.32),
            "retarder": 2 if is_old_zf else 3,
            "rpm_range_low": (850, 1550),
            "rpm_range_high": (950, 1700),
            "rpm_range_power": (1300, 1850),
            "rpm_range_engine_brake": (1500, 2000),
            "speed_limiter_kmh": 80 if is_airport else 70,
            "lamp_kind": "xenon" if is_euro6 else "halogen",
            "cog_height": 1.15,
            "engine_icon": None,
            "trans_icon": None,
        }

    if is_classic:
        return {
            "vehicle_class": "classic_dd",
            "fuel_tank_l": 320.0,
            "adblue_tank_l": 0.0,
            "adblue_consumption": 0.0,
            "residual_travel": (0.11, 0.08, 0.08),
            "max_steering_angle": 52 if length_m < 11.4 else 50,
            "shift_time": 0.30 if is_voith else 0.45,
            "retarder": 3 if is_voith else 2,
            "rpm_range_low": (850, 1550),
            "rpm_range_high": (950, 1700),
            "rpm_range_power": (1350, 1950),
            "rpm_range_engine_brake": (1500, 2000),
            "speed_limiter_kmh": 80 if is_airport else 70,
            "lamp_kind": "halogen",
            "cog_height": 1.48,
            "engine_icon": None,
            "trans_icon": None,
        }

    return {
        "vehicle_class": "modern_dd",
        "fuel_tank_l": 400.0 if (length_m >= 12.5 or is_airport) else 350.0,
        "adblue_tank_l": 45.0 if is_euro6 else 40.0,
        "adblue_consumption": 0.05,
        "residual_travel": (0.12, 0.08, 0.08),
        "max_steering_angle": 48 if length_m >= 12.5 else (52 if length_m < 11.4 else 50),
        "shift_time": 0.28 if is_voith else 0.32,
        "retarder": 3,
        "rpm_range_low": (800, 1450),
        "rpm_range_high": (900, 1600),
        "rpm_range_power": (1300, 1850),
        "rpm_range_engine_brake": (1500, 2000),
        "speed_limiter_kmh": 80 if is_airport else 70,
        "lamp_kind": "led" if is_euro6 else ("xenon" if any(t in text for t in ("atenu", "avbwu", "atee")) else "halogen"),
        "cog_height": 1.45,
        "engine_icon": None,
        "trans_icon": None,
    }


def _neg_num(value_str: str) -> str:
    val = float(value_str)
    if val == 0.0:
        return "0.0"
    return f"{-val:g}"


def build_rhd_interior_camera(template_text: str, template_id: str, unit_id: str, fov: int = 68) -> str:
    """Adapt a Coach DLC LHD interior camera template to Right-Hand-Drive (RHD).

    Mirrors mouse yaw limits, azimuth override ranges, and X lean offsets so
    looking right leans out the right-hand driver window (+X) instead of into
    the passenger doorway / centre aisle.
    """
    txt = template_text.replace(template_id, unit_id)
    # Mirror mouse left/right yaw limits
    m_l = re.search(r"(?m)^(\s*mouse_left_limit:\s*)([-+]?\d+(?:\.\d+)?)", txt)
    m_r = re.search(r"(?m)^(\s*mouse_right_limit:\s*)([-+]?\d+(?:\.\d+)?)", txt)
    if m_l and m_r:
        old_l, old_r = m_l[2], m_r[2]
        txt = re.sub(r"(?m)^(\s*mouse_left_limit:\s*)[-+]?\d+(?:\.\d+)?", rf"\g<1>{_neg_num(old_r)}", txt, count=1)
        txt = re.sub(r"(?m)^(\s*mouse_right_limit:\s*)[-+]?\d+(?:\.\d+)?", rf"\g<1>{_neg_num(old_l)}", txt, count=1)
    # Wide-enough natural bus windscreen FOV and tight near plane (no dash clipping)
    txt = re.sub(r"(?m)^(\s*camera_fov:\s*)\d+(?:\.\d+)?", rf"\g<1>{fov}", txt, count=1)
    txt = re.sub(r"(?m)^(\s*near_plane:\s*)\d+(?:\.\d+)?", r"\g<1>0.05", txt, count=1)
    txt = re.sub(r"(?m)^(\s*head_offset:\s*)\([^)]+\)", r"\g<1>(0.0, 0.0, 0.0)", txt, count=1)

    # Mirror azimuth ranges and head_offset_offset X so RHD driver leans RIGHT out the window.
    def _mirror_scalar(match: re.Match[str]) -> str:
        return f"{match[1]}{_neg_num(match[2])}"

    for field in ("start_azimuth", "end_azimuth", "start_left_right_default", "end_left_right_default"):
        txt = re.sub(rf"(?m)^(\s*{field}:\s*)([-+]?\d+(?:\.\d+)?)", _mirror_scalar, txt)

    def _mirror_vec_x(match: re.Match[str]) -> str:
        x, y, z = match[2], match[3], match[4]
        return f"{match[1]}({_neg_num(x)}, {y}, {z})"

    for field in ("start_head_offset_offset", "end_head_offset_offset"):
        txt = re.sub(
            rf"(?m)^(\s*{field}:\s*)\(\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*,\s*([-+]?\d+(?:\.\d+)?)\s*\)",
            _mirror_vec_x,
            txt,
        )
    return txt


def _mirror_rot_pair(text: str, prefix: str) -> str:
    """Swap left/right lamp rotation tuples and negate yaw (Y) & roll (Z) for LHT."""
    pat_l = re.compile(rf"(?m)^(\s*{prefix}_left_rot:\s*)\(\s*([^,]+),\s*([^,]+),\s*([^)]+)\)")
    pat_r = re.compile(rf"(?m)^(\s*{prefix}_right_rot:\s*)\(\s*([^,]+),\s*([^,]+),\s*([^)]+)\)")
    ml = pat_l.search(text)
    mr = pat_r.search(text)
    if not (ml and mr):
        return text
    lp = (float(ml[2]), float(ml[3]), float(ml[4]))
    rp = (float(mr[2]), float(mr[3]), float(mr[4]))
    # New left lamp gets mirrored old right lamp; new right lamp gets mirrored old left lamp.
    new_l = f"({rp[0]:.6f}, {-rp[1]:.6f}, {-rp[2]:.6f})"
    new_r = f"({lp[0]:.6f}, {-lp[1]:.6f}, {-lp[2]:.6f})"
    text = pat_l.sub(rf"\g<1>{new_l}", text, count=1)
    text = pat_r.sub(rf"\g<1>{new_r}", text, count=1)
    return text


def read_pmg_headlights(pmg_path: Path) -> tuple[float, float, float] | None:
    """Read (reflector_y, reflector_z, reflector_distance) from compiled coach.pmg lh_0/lh_1."""
    if not pmg_path.is_file():
        return None
    blob = pmg_path.read_bytes()
    if blob[:4] != b"\x15gmP":
        return None
    count = struct.unpack_from("<I", blob, 20)[0]
    offset = struct.unpack_from("<I", blob, 80)[0]
    alphabet = "\0" + "0123456789abcdefghijklmnopqrstuvwxyz_"
    found: dict[str, tuple[float, float, float]] = {}
    for i in range(count):
        pos = offset + i * 44
        if pos + 20 > len(blob):
            break
        token = struct.unpack_from("<Q", blob, pos)[0]
        name = ""
        while token:
            name += alphabet[token % 38]
            token //= 38
        if name in ("lh_0", "lh_1"):
            found[name] = struct.unpack_from("<3f", blob, pos + 8)
    if "lh_0" in found and "lh_1" in found:
        l0, l1 = found["lh_0"], found["lh_1"]
        # Real low-beam projector height on HK buses is ~0.72-0.90 m (minibus ~0.68-0.82 m).
        y = max(0.60, min(0.92, (l0[1] + l1[1]) / 2.0))
        z = (l0[2] + l1[2]) / 2.0 - 0.03
        dist = max(1.30, min(2.25, abs(l1[0] - l0[0])))
        return (round(y, 3), round(z, 3), round(dist, 3))
    return None


def build_lht_headlight(
    stock_def_root: Path,
    coach_dlc_root: Path,
    unit_id: str,
    lamp_kind: str,
    reflector_y: float,
    reflector_z: float,
    reflector_dist: float,
    unit_prefix: str = "std",
) -> str:
    """Build per-bus headlight unit matched to exact front bumper and HK LHT beam dip."""
    if lamp_kind == "led":
        src = coach_dlc_root / "def/vehicle/bus/man.lions_24/head_light/led.sii"
        old_unit = "led.man.lions_24.head_light"
    elif lamp_kind == "xenon":
        src = stock_def_root / "def/vehicle/truck/scania.streamline/head_light/xenon.sii"
        old_unit = "xenon.scania.streamline.head_light"
    else:
        src = stock_def_root / "def/vehicle/truck/scania.streamline/head_light/standard.sii"
        old_unit = "std.scania.streamline.head_light"
    new_unit = f"{unit_prefix}.{unit_id}.coach.head_light"

    text = src.read_text(encoding="utf-8-sig")
    # Match exact unit declaration even if source filename/unit suffix varies.
    text = re.sub(
        r"(?m)^(accessory_head_lights_data\s*:\s*)\S+",
        rf"\g<1>{new_unit}",
        text,
        count=1,
    )
    text = text.replace(old_unit, new_unit)
    text = re.sub(
        r"(?m)^(\s*reflectors_offset:\s*)\([^)]+\)",
        rf"\g<1>(0.000000, {reflector_y:.6f}, {reflector_z:.6f})",
        text,
        count=1,
    )
    text = re.sub(
        r"(?m)^(\s*reflectors_distance:\s*)[-+]?\d+(?:\.\d+)?",
        rf"\g<1>{reflector_dist:.3f}",
        text,
        count=1,
    )
    for prefix in ("low_beam", "hi_beam", "front_beam", "roof_beam", "front_roof_beam"):
        text = _mirror_rot_pair(text, prefix)
    return text


def head_light_filename(lamp_kind: str) -> str:
    return "led.sii" if lamp_kind == "led" else ("xenon.sii" if lamp_kind == "xenon" else "standard.sii")
