"""Generate Coach Mode definitions for the additional three-axle buses."""
import re

from build_e6m import BASE

COACHES = (
    ("adl", "atenu", "ADL", "Enviro500 MMC ATENU"),
    ("volvo", "v6b", "Volvo", "B8L V6B"),
)


def volvo_definition(path, text):
    if path == "chassis/6x2.sii":
        # 15.5 t in V6B.bus. The individual axle weights are estimates.
        for axle, weight in enumerate((5200, 6900, 3400)):
            text = re.sub(rf"(kerb_weight\[{axle}\]: )\d+", rf"\g<1>{weight}", text)
        return text
    if path == "engine/d8k.sii":
        # D8K350 max-throttle curve from the OMSI configuration, normalized to 1400 Nm.
        points = ((0, 0), (550, 650), (900, 1000), (1200, 1400), (1600, 1400),
                  (2000, 1200), (2200, 1133), (2600, 300), (2650, 0))
        curve = "".join(f" torque_curve[]: ({rpm}, {torque / 1400:.6f})\n" for rpm, torque in points)
        text = re.sub(r"(?m)^ torque_curve\[\]:[^\n]+\n", "", text)
        text = text.replace("@include", curve + "@include")
        return (text.replace("Cummins ISL9 Euro VI 340", "Volvo D8K350")
                .replace("340 hp (250 kW)", "350 hp (257 kW)")
                .replace("1500 Nm at 1200-1400 rpm", "1400 Nm at 1200-1600 rpm")
                .replace("torque: 1500", "torque: 1400").replace("volume: 8.9", "volume: 7.7")
                .replace("rpm_idle: 700", "rpm_idle: 550").replace("rpm_limit: 2350", "rpm_limit: 2650"))
    if path == "transmission/ecolife.sii":
        return text.replace("6AP1700", "6AP1600C").replace("differential_ratio: 6.20", "differential_ratio: 5.73")
    return text


def write_coach(brand, model, make, series):
    unit_id = f"{brand}.{model}"
    model_key = f"{brand}_{model}"
    replacements = [
        ("Enviro500 MMC E6M", series),
        ("/bus_dealer/adl/", f"/bus_dealer/{brand}/"),
        ("adl.e6m", unit_id),
        ("adl_e6m", model_key),
        ("e6m_cab", "bus_cab"),
        ("e6m", model),
        ("E6M", model.upper()),
        ('"ADL"', f'"{make}"'),
    ]
    if brand == "volvo":
        replacements.append(("isl9", "d8k"))

    def rewrite(value):
        for before, after in replacements:
            value = value.replace(before, after)
        return value

    source_root = BASE / "def/vehicle/bus/adl.e6m.coach"
    source_files = sorted(source_root.rglob("*.sii"))
    if not source_files:
        raise FileNotFoundError(f"Run write_defs.py first. Missing definitions in {source_root}")
    source_files.extend(BASE / path for path in (
        "def/vehicle/bus_dealer/adl/adl_e6m.sii",
        "def/vehicle/bus_desktop/adl.e6m.sii",
        "def/camera/units/interior_adl_e6m.sui",
        "def/camera/units/interior_adl_e6m_oculus.sui",
        "def/camera/camera_storage.e6m.sii",
        "def/camera/camera_storage.oculus.e6m.sii",
    ))
    for file in source_files:
        relative = rewrite(file.relative_to(BASE).as_posix())
        target = BASE / relative
        text = rewrite(file.read_text(encoding="utf-8-sig"))
        if brand == "volvo" and file.is_relative_to(source_root):
            text = volvo_definition(rewrite(file.relative_to(source_root).as_posix()), text)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    print(f"Wrote {len(source_files)} definition files for {make} {series}")


def main():
    for coach in COACHES:
        write_coach(*coach)
    manifest = BASE / "manifest.sii"
    manifest_text = manifest.read_text(encoding="utf-8-sig")
    manifest_text = re.sub(r'(?m)(display_name:\s*")[^"]+',
                           r'\1KMB Bus Conversion Pack - E6M, ATENU and V6B', manifest_text)
    manifest.write_text(manifest_text, encoding="utf-8")
    (BASE / "mod_description.txt").write_text(
        "KMB double-deckers converted locally from OMSI 2.\n"
        "In Coach Mode, look for E6M and ATENU under ADL, and B8L V6B under Volvo.\n"
        "The E6M truck prototype is listed under Scania in the truck mod dealer.\n"
        "Animated doors, passenger boarding and coach jobs are pending.\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
