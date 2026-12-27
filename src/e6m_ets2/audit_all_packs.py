"""Audit all three installed Hong Kong ETS2 Coach Mode packs together."""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

from settings import ROOT, GAME_HOME, VERSION, COACH_SOURCES, COACH_METADATA
from legends_settings import LEGENDS_VERSION, LEGENDS_MODNAME, LEGENDS_BUSES
from variants_settings import VARIANTS_VERSION, VARIANTS_MODNAME, VARIANTS_BUSES

OUT_DIR = ROOT / "outputs/E6M_ETS2"
MAIN_MOD = "ADL_E6M_ETS2_Test_v0.1.scs"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_units(archive: Path) -> tuple[set[str], list[str]]:
    units: set[str] = set()
    dups: list[str] = []
    with zipfile.ZipFile(archive) as z:
        for nm in z.namelist():
            if not nm.endswith(".sii") or nm == "manifest.sii":
                continue
            txt = z.read(nm).decode("utf-8-sig")
            for m in re.finditer(r"(?m)^[A-Za-z_0-9]+\s*:\s*([A-Za-z_0-9.]+)\s*\{", txt):
                uid = m[1]
                if uid.startswith("."):
                    continue
                if uid in units:
                    dups.append(uid)
                units.add(uid)
    return units, dups


def main() -> None:
    packs = [
        ("main", MAIN_MOD, VERSION, 1 + len(COACH_SOURCES)),
        ("legends", LEGENDS_MODNAME, LEGENDS_VERSION, len(LEGENDS_BUSES)),
        ("variants", VARIANTS_MODNAME, VARIANTS_VERSION, len(VARIANTS_BUSES)),
    ]
    summary = {"packs": {}, "cross_mod_collisions": [], "total_coach_models": 0, "dealers": {}}
    all_units: dict[str, str] = {}
    dealers: Counter[str] = Counter()
    dealers["scania"] += 1  # E6M
    for k in COACH_SOURCES:
        dealers[COACH_METADATA[k]["dealer"]] += 1
    for k, spec in LEGENDS_BUSES.items():
        dealers[spec["dealer"]] += 1
    for k, spec in VARIANTS_BUSES.items():
        dealers[spec["dealer"]] += 1

    for label, mod_name, ver, count in packs:
        built = OUT_DIR / mod_name
        installed = GAME_HOME / "mod" / mod_name
        built_hash = sha256(built)
        inst_hash = sha256(installed) if installed.is_file() else None
        units, dups = collect_units(built)
        collisions = sorted(uid for uid in units if uid in all_units)
        summary["cross_mod_collisions"].extend(collisions)
        for uid in units:
            all_units.setdefault(uid, label)
        summary["packs"][label] = {
            "archive": mod_name,
            "version": ver,
            "models": count,
            "bytes": built.stat().st_size,
            "built_sha256": built_hash,
            "installed_sha256": inst_hash,
            "installed_matches_build": built_hash == inst_hash,
            "global_units": len(units),
            "internal_duplicates": dups,
        }
        summary["total_coach_models"] += count

    summary["dealers"] = dict(sorted(dealers.items()))
    summary["game_runtime_verified"] = False
    out_file = OUT_DIR / "FULL_HK_FLEET_MANIFEST.json"
    out_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    assert not summary["cross_mod_collisions"], f"Cross-mod collisions: {summary['cross_mod_collisions']}"
    for label, info in summary["packs"].items():
        assert info["installed_matches_build"], f"{label} installed archive hash mismatch"
        assert not info["internal_duplicates"], f"{label} internal duplicates: {info['internal_duplicates']}"


if __name__ == "__main__":
    main()
