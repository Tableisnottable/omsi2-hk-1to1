#!/usr/bin/env python3
"""Package the validated HK_Full build as one OMSI installation ZIP."""

import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile


def package(root, output):
    asset = "HK_Full"
    map_dir = root / "maps" / asset
    manifest = json.loads((map_dir / "build_manifest.json").read_text(encoding="utf-8"))
    report = json.loads((map_dir / "offline_validation.json").read_text(encoding="utf-8"))
    if (manifest.get("map") != asset or report.get("passed") is not True or report.get("errors")
            or any(report.get(key) != manifest.get(key) for key in ("tiles", "road_splines", "bus_stops"))):
        raise ValueError("Run full-map offline validation successfully before packaging")

    repo = Path(__file__).resolve().parents[2]
    entries = [(repo / name, name) for name in ("FULL_HK.md", "ATTRIBUTION.md")]
    if manifest.get("td_timetable"):
        hof = map_dir / "HK_Full_TD.hof"
        entries.append((hof, "Vehicles/MAN_NL_NG/" + hof.name))
    for category in ("maps", "Sceneryobjects", "Splines"):
        folder = root / category / asset
        if not folder.is_dir():
            raise FileNotFoundError(folder)
        entries.extend((path, path.relative_to(root).as_posix())
                       for path in sorted(folder.rglob("*")) if path.is_file())

    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, suffix=".tmp", delete=False) as stream:
        stage = Path(stream.name)
    try:
        with ZipFile(stage, "w", ZIP_DEFLATED, compresslevel=4) as archive:
            for source, name in entries:
                archive.write(source, name)
        with ZipFile(stage) as archive:
            if len(archive.infolist()) != len(entries) or archive.testzip() is not None:
                raise ValueError(f"Archive verification failed for {output}")
        with stage.open("rb") as stream:
            sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
        os.replace(stage, output)
    finally:
        stage.unlink(missing_ok=True)
    return {"archive": str(output), "bytes": output.stat().st_size,
            "files": len(entries), "sha256": sha256}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path("work/hk-full"))
    parser.add_argument("--output", type=Path, default=Path("release/OMSI2-Hong-Kong-All-in-One.zip"))
    args = parser.parse_args()
    print(json.dumps(package(args.root.resolve(), args.output.resolve()), indent=2))


if __name__ == "__main__":
    main()
