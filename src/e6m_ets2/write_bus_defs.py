"""Generate Coach Mode definitions for all configured Hong Kong buses."""
import re

from build_e6m import BASE
from settings import COACH_SOURCES, COACH_METADATA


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


def _patch_chassis(text: str, meta: dict) -> str:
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
    for idx, weight in enumerate(weights):
        text = re.sub(rf"(kerb_weight\[{idx}\]: )\d+", rf"\g<1>{weight}", text)
    text = re.sub(r"(?m)^ passenger_capacity: \d+", f" passenger_capacity: {meta['capacity']}", text)
    text = re.sub(r"(?m)^ cog_height: [0-9.]+", f" cog_height: {meta['cog_height']}", text)
    return text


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

        # Rewrite template references carefully; patch engine/transmission bodies directly after rewrite.
        if file.is_relative_to(source_root):
            sub_orig = file.relative_to(source_root).as_posix()
            sub_rel = rewrite(sub_orig)
            if sub_orig.startswith("engine/") and engine_spec:
                # Rewrite unit/paths without clobbering engine internals, then replace engine attributes.
                base_rewritten = text.replace("adl.e6m", unit_id).replace("adl_e6m", model_key)
                text = _replace_engine(base_rewritten, engine_spec, unit_id)
            elif sub_orig.startswith("transmission/") and trans_spec:
                base_rewritten = text.replace("adl.e6m", unit_id).replace("adl_e6m", model_key)
                text = _replace_transmission(base_rewritten, trans_spec, unit_id)
            else:
                text = rewrite(text)
                if sub_rel.startswith("chassis/"):
                    text = _patch_chassis(text, meta)
                elif sub_rel.startswith("cabin/"):
                    text = re.sub(r"(?m)^ doors: \d+", f" doors: {meta['doors']}", text)
                elif sub_rel.startswith("paint_job/"):
                    text = re.sub(r'(?m)^ name: "[^"]+"', f' name: "{meta["livery"]}"', text, count=1)
        else:
            text = rewrite(text)
            if axles == 2:
                text = re.sub(r"(?m)^ accessories\[\]: \.a_(?:tire|disc|hub|nuts)2\n", "", text)
                text = re.sub(r"(?ms)^vehicle_wheel_accessory : \.a_(?:tire|disc|hub|nuts)2 \{\n.*?^\}\n", "", text)

        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    print(f"Wrote {len(source_files)} definition files for {make} {series} ({dealer} dealer, {axles} axles)")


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
