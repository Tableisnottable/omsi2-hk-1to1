"""Prepare a separate ETS2 home for an isolated manual crash test."""
import argparse
from pathlib import Path
import shutil

from settings import ROOT, VERSION
from validate_e6m_defs import PACKAGE, main as validate
from legends_settings import LEGENDS_MODNAME, LEGENDS_VERSION

GAME_EXE = Path(r"A:\SteamLibrary\steamapps\common\Euro Truck Simulator 2\bin\win_x64\eurotrucks2.exe")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-exe", type=Path, default=GAME_EXE)
    parser.add_argument("--with-legends", action="store_true", help="Also stage HK_Legends_ETS2 companion pack")
    args = parser.parse_args()
    exe = args.game_exe.resolve(strict=True)
    validate()
    tag = f"{VERSION}_legends_{LEGENDS_VERSION}" if args.with_legends else VERSION
    test_home = ROOT / "work" / f"ets2_coach_test_{tag}"
    game_home = test_home / "Euro Truck Simulator 2"
    mod_dir = game_home / "mod"
    mod_dir.mkdir(parents=True, exist_ok=True)
    for src in (PACKAGE, *((PACKAGE.with_name(LEGENDS_MODNAME),) if args.with_legends else ())):
        if not src.is_file():
            raise FileNotFoundError(f"Missing mod package: {src}")
        mod = mod_dir / src.name
        temporary = mod.with_suffix(".installing")
        shutil.copyfile(src, temporary)
        temporary.replace(mod)
    launcher = test_home / "Start ETS2 Coach Test.cmd"
    launcher.write_text(
        "@echo off\n"
        f'cd /d "{exe.parent}"\n'
        f'"{exe}" -homedir "{test_home}" -unlimitedlog\n',
        encoding="utf-8",
    )
    print(f"Test launcher: {launcher}")
    print(f"Test log after running ETS2: {game_home / 'game.log.txt'}")


if __name__ == "__main__":
    main()
