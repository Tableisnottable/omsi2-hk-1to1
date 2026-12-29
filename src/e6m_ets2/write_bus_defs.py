"""Generate Coach Mode definitions for all configured Hong Kong buses."""
import re

from build_e6m import BASE, ROOT
from settings import COACH_SOURCES, COACH_METADATA
from realism_profiles import (
    coach_base_profile,
    chassis_realism,
    build_rhd_interior_camera,
    build_lht_headlight,
    read_pmg_headlights,
)
import json

STOCK_DEF = ROOT / "work/ets2_def"
BUS_DLC = ROOT / "work/coach_dlc_extract"
CACHE_DIR = ROOT / "work/tools/conversion/rsrc/e6m/@cache"


def _replace_engine(text: str, spec: dict, unit_id: str) -> str:
    old_id = "isl9"
    eid = spec["id"]
    curve = "".join(f" torque_curve[]: ({rpm}, {ratio:.6f})\n" for rpm, ratio in spec["curve"])
    text = text.replace(f"{old_id}.{unit_id}.coach.engine", f"{eid}.{unit_id}.coach.engine")
    text = re.sub(r'(?m)^ name: "[^"]+"', f' name: "{spec["name"]}"', text, count=1)
    text = re.sub(r'(?m)^ info\[\]:[^\n]+\n', '', text)
    text = text.replace(" icon:", f' info[]: "{spec["info"][0]}"\n info[]: "{spec["info"][1]}"\n icon:', 1)
    text = re.sub(r'(?m)^ torque: [0-9.]+', f' torque: {spec["torque"]}', text, count=1)
    text = re.sub(r'(?m)^ volume: [0-9.]+', f' volume: {spec["volume"]}', text, count=1)
    text = re.sub(r'(?m)^ rpm_idle: [0-9]+', f' rpm_idle: {spec["rpm_idle"]}', text, count=1)
    text = re.sub(r'(?m)^ rpm_limit: [0-9]+', f' rpm_limit: {spec["rpm_limit"]}', text, count=1)
    text = re.sub(r"(?m)^ torque_curve\[\]:[^\n]+\n", "", text)
    text = text.replace("@include", curve + "@include", 1)
    return text


def _replace_transmission(text: str, spec: dict, unit_id: str) -> str:
    old_id = "ecolife"
    tid = spec["id"]
    text = text.replace(f"{old_id}.{unit_id}.coach.transmission", f"{tid}.{unit_id}.coach.transmission")
    text = re.sub(r'(?m)^ name: "[^"]+"', f' name: "{spec["name"]}"', text, count=1)
    text = re.sub(r'(?m)^ differential_ratio: [0-9.]+', f' differential_ratio: {spec["diff_ratio"]}', text, count=1)
    text = re.sub(r"(?m)^ ratios_reverse\[\d+\]:[^\n]+\n", "", text)
    text = re.sub(r"(?m)^ ratios_forward\[\d+\]:[^\n]+\n", "", text)
    ratios = "".join(f" ratios_reverse[{i}]: {r}\n" for i, r in enumerate(spec["ratios_reverse"]))
    ratios += "".join(f" ratios_forward[{i}]: {r}\n" for i, r in enumerate(spec["ratios_forward"]))
    text = text.replace("@include", ratios + "@include", 1)
    return text


def _patch_chassis(text: str, meta: dict, prof: dict, rspec: dict) -> str:
    axles = meta["axles"]
    weights = meta["kerb_weights"]
    drive_axle = meta.get("drive_axle", 1)
    if axles == 2:
        for field in ("residual_travel", "powered_axle", "steerable_axle", "liftable_axle"):
            entries = list(re.finditer(rf"(?m)^ {field}\[\]:[^\n]+\n", text))
            assert len(entries) == 3, f"Expected 3 {field} entries"
            last = entries[-1]
            text = text[:last.start()] + text[last.end():]
        text = re.sub(r"(?m)^ kerb_weight\[2\]:[^\n]+\n", "", text)
    else:
        powered = [i == drive_axle for i in range(3)]
        steerable = [True, False, drive_axle == 1]
        for field, values in (("powered_axle", powered), ("steerable_axle", steerable)):
            entries = list(re.finditer(rf"(?m)^ {field}\[\]:[^\n]+\n", text))
            assert len(entries) == 3
            block = "".join(f" {field}[]: {'true' if v else 'false'}\n" for v in values)
            text = text[:entries[0].start()] + block + text[entries[-1].end():]
    # Apply real-world air/leaf suspension travel, AdBlue tank, steering lock, and CoG.
    res_entries = list(re.finditer(r"(?m)^ residual_travel\[\]:[^\n]+\n", text))
    assert len(res_entries) == axles
    res_block = "".join(f" residual_travel[]: {v:.2f}\n" for v in rspec["residual_travel"][:axles])
    text = text[:res_entries[0].start()] + res_block + text[res_entries[-1].end():]
    text = re.sub(r"(?m)^ adblue_tank_size: [0-9.]+", f" adblue_tank_size: {rspec['adblue_tank_l']:.1f}", text)
    text = re.sub(r"(?m)^ max_steering_angle: \d+", f" max_steering_angle: {rspec['max_steering_angle']}", text)
    for idx, weight in enumerate(weights):
        text = re.sub(rf"(kerb_weight\[{idx}\]: )\d+", rf"\g<1>{weight}", text)
    text = re.sub(r"(?m)^ passenger_capacity: \d+", f" passenger_capacity: {meta['capacity']}", text)
    text = re.sub(r"(?m)^ cog_height: [0-9.]+", f" cog_height: {meta.get('cog_height', rspec['cog_height'])}", text)
    text = re.sub(r'(?m)^ lamp_setup: "[^"]+"', f' lamp_setup: "{prof["lamp_setup"]}"', text)
    text = re.sub(r'(?m)^@include "/def/vehicle/bus/[^"]+/chassis/sound\.sui"', f'@include "{prof["chassis_sound"]}"', text)
    return text


def _measure_front_lights(model_key: str) -> tuple[float, float, float]:
    pmg = CACHE_DIR / "vehicle/truck" / model_key / "coach.pmg"
    measured = read_pmg_headlights(pmg)
    if measured is not None:
        return measured
    rep_path = ROOT / "work/bus_models" / f"{model_key}.json"
    if rep_path.is_file():
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        bb = rep.get("body_bounds_scs")
        if bb:
            w = bb[0][1] - bb[0][0]
            return (round(max(0.55, min(1.15, bb[1][0] + 0.85)), 3), round(bb[2][0] - 0.03, 3), round(max(1.30, min(2.25, w * 0.70)), 3))
    return (0.83, -5.02, 1.92)


def _measure_length(model_key: str) -> float:
    rep_path = ROOT / "work/bus_models" / f"{model_key}.json"
    if rep_path.is_file():
        rep = json.loads(rep_path.read_text(encoding="utf-8"))
        dims = rep.get("dimensions_metres_xyz")
        if dims and len(dims) == 3:
            return float(dims[2])
    return 12.0


def write_coach(model_key: str) -> None:
    meta = COACH_METADATA[model_key]
    brand = meta["brand"]
    model = meta["model"]
    make = meta["make"]
    series = meta["series"]
    dealer = meta["dealer"]
    axles = meta["axles"]
    unit_id = f"{brand}.{model}"

    replacements = [
        ("Enviro500 MMC E6M", series),
        ("/bus_dealer/scania/", f"/bus_dealer/{dealer}/"),
        ("adl.e6m", unit_id),
        ("adl_e6m", model_key),
        ("e6m_cab", "bus_cab"),
        ("e6m", model),
        ("E6M", model.upper()),
        ('"ADL"', f'"{make}"'),
    ]
    engine_spec = meta.get("engine")
    trans_spec = meta.get("transmission")
    if engine_spec:
        replacements.append(("isl9", engine_spec["id"]))
    if trans_spec:
        replacements.append(("ecolife", trans_spec["id"]))
    if axles == 2:
        replacements.extend((("6x2", "4x2"), ("chassis_4x24", "chassis_4x2")))

    prof = coach_base_profile(make, model_key, series)
    length_m = _measure_length(model_key)
    rspec = chassis_realism(
        model_key,
        series,
        axles,
        length_m=length_m,
        trans_name=trans_spec["name"] if trans_spec else "ZF EcoLife 6-speed automatic",
        eng_id=engine_spec["id"] if engine_spec else "isl9",
    )
    hl_y, hl_z, hl_dist = _measure_front_lights(model_key)

    def rewrite(value: str) -> str:
        for before, after in replacements:
            value = value.replace(before, after)
        return value

    # Handle engine/transmission IDs inside source paths cleanly even if reused across models.
    source_root = BASE / "def/vehicle/bus/adl.e6m.coach"
    source_files = sorted(source_root.rglob("*.sii"))
    if not source_files:
        raise FileNotFoundError(f"Run write_defs.py first. Missing definitions in {source_root}")
    source_files.extend(BASE / path for path in (
        "def/vehicle/bus_dealer/scania/adl_e6m.sii",
        "def/vehicle/bus_desktop/adl_e6m.sii",
        "def/camera/units/interior_adl_e6m.sui",
        "def/camera/units/interior_adl_e6m_oculus.sui",
        "def/camera/camera_storage.e6m.sii",
        "def/camera/camera_storage.oculus.e6m.sii",
    ))

    # Give each coach a unique camera storage filename to prevent collisions (e.g. lwb_e500 vs nwst_e500).
    for file in source_files:
        rel_orig = file.relative_to(BASE).as_posix()
        relative = rewrite(rel_orig)
        if rel_orig == "def/camera/camera_storage.e6m.sii":
            relative = f"def/camera/camera_storage.{model_key}.sii"
        elif rel_orig == "def/camera/camera_storage.oculus.e6m.sii":
            relative = f"def/camera/camera_storage.oculus.{model_key}.sii"
        target = BASE / relative
        text = file.read_text(encoding="utf-8-sig")

        # Rewrite template references carefully; patch engine/transmission/realism directly after rewrite.
        if file.is_relative_to(source_root):
            sub_orig = file.relative_to(source_root).as_posix()
            sub_rel = rewrite(sub_orig)
            if sub_orig.startswith("engine/"):
                base_rewritten = text.replace("adl.e6m", unit_id).replace("adl_e6m", model_key)
                if engine_spec:
                    text = _replace_engine(base_rewritten, engine_spec, unit_id)
                else:
                    text = base_rewritten
                eng_icon = rspec["engine_icon"] or prof["engine_icon"]
                text = re.sub(r'(?m)^ icon: "[^"]+"', f' icon: "{eng_icon}"', text, count=1)
                text = re.sub(r"(?m)^ rpm_range_low_gear:[^\n]+", f" rpm_range_low_gear: {rspec['rpm_range_low']}", text, count=1)
                text = re.sub(r"(?m)^ rpm_range_high_gear:[^\n]+", f" rpm_range_high_gear: {rspec['rpm_range_high']}", text, count=1)
                text = re.sub(r"(?m)^ rpm_range_(?:power|engine_brake):[^\n]+\n", "", text)
                text = re.sub(r"(?m)^ (?:adblue_consumption|no_adblue_power_limit):[^\n]+\n", "", text)
                extra = f" rpm_range_power: {rspec['rpm_range_power']}\n"
                if rspec["rpm_range_engine_brake"] is not None:
                    extra += f" rpm_range_engine_brake: {rspec['rpm_range_engine_brake']}\n"
                if rspec["adblue_consumption"] > 0:
                    extra += f" adblue_consumption: {rspec['adblue_consumption']:.2f}\n no_adblue_power_limit: 0.5\n"
                text = text.replace("@include", extra + "@include", 1)
                text = re.sub(r'(?m)^@include "/def/vehicle/bus/[^"]+/engine/sound[^\n"]*"', f'@include "{prof["engine_sound"]}"', text)
            elif sub_orig.startswith("transmission/"):
                base_rewritten = text.replace("adl.e6m", unit_id).replace("adl_e6m", model_key)
                if trans_spec:
                    text = _replace_transmission(base_rewritten, trans_spec, unit_id)
                else:
                    text = base_rewritten
                if rspec["trans_icon"]:
                    text = re.sub(r'(?m)^ icon: "[^"]+"', f' icon: "{rspec["trans_icon"]}"', text, count=1)
                text = re.sub(r"(?m)^ shift_time: [0-9.]+", f" shift_time: {rspec['shift_time']:.2f}", text, count=1)
                text = re.sub(r"(?m)^ retarder: \d+", f" retarder: {rspec['retarder']}", text, count=1)
                text = re.sub(r'(?m)^@include "/def/vehicle/bus/[^"]+/transmission/sound\.sui"', f'@include "{prof["transmission_sound"]}"', text)
            elif sub_orig.startswith("head_light/"):
                text = build_lht_headlight(STOCK_DEF, BUS_DLC, unit_id, rspec["lamp_kind"], hl_y, hl_z, hl_dist, unit_prefix="std")
            elif sub_orig.startswith("accessory/tank/"):
                text = rewrite(text)
                text = re.sub(r'(?m)^ name: "[^"]+"', f' name: "{int(rspec["fuel_tank_l"])} L fuel tank"', text, count=1)
                text = re.sub(r"(?m)^ fuel_tank_size: [0-9.]+", f" fuel_tank_size: {rspec['fuel_tank_l']:.1f}", text, count=1)
            else:
                text = rewrite(text)
                if sub_rel == "data.sii":
                    text = re.sub(r'(?m)^ driver_animation: "[^"]+"', f' driver_animation: "{prof["driver_animation"]}"', text)
                    text = re.sub(r'(?m)^ bumper_camera: \S+', f' bumper_camera: {prof["bumper_camera"]}', text)
                elif sub_rel.startswith("chassis/"):
                    text = _patch_chassis(text, meta, prof, rspec)
                elif sub_rel.startswith("cabin/"):
                    text = re.sub(r"(?m)^ doors: \d+", f" doors: {meta['doors']}", text)
                    text = re.sub(r'(?m)^@include "/def/vehicle/bus/[^"]+/cabin/sound\.sui"', f'@include "{prof["cabin_sound"]}"', text)
                elif sub_rel.startswith("interior/"):
                    text = re.sub(r"(?m)^ left_hand_traffic:[^\n]+\n", "", text)
                    text = re.sub(r"(?m)^ speed_limiter_value:[^\n]+\n", "", text)
                    text = text.replace(
                        " seat_left_limit:",
                        f" left_hand_traffic: true\n speed_limiter_value: {rspec['speed_limiter_kmh']}\n seat_left_limit:",
                        1,
                    )
                    text = re.sub(r'(?m)^@include "/def/vehicle/bus/[^"]+/interior/sound\.sui"', f'@include "{prof["interior_sound"]}"', text)
                elif sub_rel.startswith("paint_job/"):
                    text = re.sub(r'(?m)^ name: "[^"]+"', f' name: "{meta["livery"]}"', text, count=1)
        elif rel_orig == "def/camera/units/interior_adl_e6m.sui":
            tpl = (BUS_DLC / prof["camera_sui"]).read_text(encoding="utf-8-sig")
            text = build_rhd_interior_camera(tpl, prof["template_id"], unit_id, fov=68)
        elif rel_orig == "def/camera/units/interior_adl_e6m_oculus.sui":
            tpl = (BUS_DLC / prof["camera_oculus_sui"]).read_text(encoding="utf-8-sig")
            text = build_rhd_interior_camera(tpl, prof["template_id"], unit_id, fov=68)
        else:
            text = rewrite(text)
            if axles == 2:
                text = re.sub(r"(?m)^ accessories\[\]: \.a_(?:tire|disc|hub|nuts)2\n", "", text)
                text = re.sub(r"(?ms)^vehicle_wheel_accessory : \.a_(?:tire|disc|hub|nuts)2 \{\n.*?^\}\n", "", text)

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    print(f"Wrote {len(source_files)} definition files for {make} {series} ({dealer}/{prof['family']}, {axles}ax, {rspec['vehicle_class']}, {rspec['lamp_kind']} @{hl_z:.2f}m)")


def main() -> None:
    obsolete = (
        "def/vehicle/bus_dealer/adl/adl_e6m.sii",
        "def/vehicle/bus_dealer/adl/adl_atenu.sii",
        "def/vehicle/bus_desktop/adl.e6m.sii",
        "def/vehicle/bus_desktop/adl.atenu.sii",
        "def/vehicle/bus_desktop/volvo.v6b.sii",
        "def/camera/camera_storage.atenu.sii",
        "def/camera/camera_storage.oculus.atenu.sii",
        "def/camera/camera_storage.v6b.sii",
        "def/camera/camera_storage.oculus.v6b.sii",
        "def/camera/camera_storage.asb.sii",
        "def/camera/camera_storage.oculus.asb.sii",
    )
    for generated in (BASE, BASE.parent / "tools/conversion/rsrc/e6m/@cache"):
        for path in obsolete:
            (generated / path).unlink(missing_ok=True)

    for model_key in COACH_SOURCES:
        write_coach(model_key)

    by_dealer: dict[str, list[str]] = {"scania": ["Enviro500 MMC E6M"], "volvo": [], "man": []}
    for model_key in COACH_SOURCES:
        meta = COACH_METADATA[model_key]
        by_dealer.setdefault(meta["dealer"], []).append(meta["series"])

    manifest = BASE / "manifest.sii"
    manifest_text = manifest.read_text(encoding="utf-8-sig")
    manifest_text = re.sub(r'(?m)(display_name:\s*")[^"]+',
                           r'\1Hong Kong Bus Conversion Pack', manifest_text)
    manifest.write_text(manifest_text, encoding="utf-8")
    lines = [
        f"Hong Kong buses converted locally from OMSI 2 ({1 + len(COACH_SOURCES)} Coach Mode models).",
        f"Coach Mode - Scania dealer: {', '.join(by_dealer.get('scania', []))}.",
        f"Coach Mode - Volvo dealer: {', '.join(by_dealer.get('volvo', []))}.",
        f"Coach Mode - MAN dealer: {', '.join(by_dealer.get('man', []))}.",
        "The E6M truck prototype is listed under Scania in the truck mod dealer.",
        "Animated doors, passenger boarding and coach jobs are pending.",
    ]
    (BASE / "mod_description.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
