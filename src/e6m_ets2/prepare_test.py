"""Prepare a separate ETS2 home for an isolated manual crash test."""
import argparse
from pathlib import Path
import shutil

from settings import ROOT, VERSION
from validate_e6m_defs import PACKAGE, main as validate

GAME_EXE = Path(r"A:\SteamLibrary\steamapps\common\Euro Truck Simulator 2\bin\win_x64\eurotrucks2.exe")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-exe", type=Path, default=GAME_EXE)
    args = parser.parse_args()
    exe = args.game_exe.resolve(strict=True)
    validate()
    test_home = ROOT / "work" / f"ets2_coach_test_{VERSION}"
    game_home = test_home / "Euro Truck Simulator 2"
    mod = game_home / "mod" / PACKAGE.name
    mod.parent.mkdir(parents=True, exist_ok=True)
    temporary = mod.with_suffix(".installing")
    shutil.copyfile(PACKAGE, temporary)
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
