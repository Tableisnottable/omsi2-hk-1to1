# Local KMB bus conversions for ETS2

Version 0.7.0 targets ETS2 1.62.4.2 and packages **40 distinct Hong Kong Coach Mode
models** across Scania (16), Volvo (12) and MAN (12) dealers, covering all 15 installed
drivable Hong Kong OMSI 2 bus packages plus prototype conversions of `AI_KMB_BYD`
electric buses (2) and `Toyota_Coaster` public light buses (5: Series 7 GMB/RMB and
Series 6/5/3 GMB). Version `0.7.0` adds the shared `realism_profiles.py` upgrade
across all three packs: make-matched ETS2 Coach DLC sound/animation/camera banks
(`volvo.9700_23`, `man.lions_24`, `scania.touring_23`), mirrored RHD interior
cameras (`left_hand_traffic: true`, `FOV 68`, `near_plane: 0.05`), per-bus LHT
bumper-measured headlights (halogen/xenon/LED from compiled `coach.pmg`), realistic
per-class fuel/AdBlue tanks, air vs leaf suspension travel, steering lock, shift
times, retarder stages, RPM bands, speed limiters, legal collision width clamping
(`<= 2.58 m` / Coaster `<= 2.15 m`), and sibling OMSI 2 texture recovery (cutting
missing texture refs across all 163 models from `70` down to `5`). Preflight passed
(`18,453` files, `5,060` DDS textures, `rhd_lht_realism_checks: passed`, `0` errors);
dealer preview, purchasing and driving await in-game testing.
See the [Hong Kong fleet list](HK_FLEET.md) for all 40 models plus the companion
`HK_Legends_ETS2_v0.1.scs` (`0.4.0`, `101` AI-source, Coaster & heritage Hong Kong
legends, `490.1 MB`, `0` cross-mod unit collisions, built by `build_legends_pack.py`)
and `HK_Variants_ETS2_v0.1.scs` (`0.2.0`, `22` door, livery & sub-variant models,
`1,192.0 MB`, `0` cross-mod unit collisions, built by
`build_legends_pack.py --pack variants`), totaling **163** Hong Kong buses and
minibuses across KMB, CTB, NWFB, LWB, NLB, MTR Bus, GMB, RMB, AMS and
School/Private. Run `audit_all_packs.py` to verify all three packs together, and
use `prepare_test.py --with-legends --with-variants` to stage all packs together
in an isolated ETS2 test profile (staged at
`ets2_coach_test_0.7.0_legends_0.4.0_variants_0.2.0`).

## Crash investigation

The November 22 and December 12, 2026 logs reach profile `trucksmp` cleanly
without an E6M/HK bus crash (0 `<ERROR>` lines). They scan mods in the game
home, but do not record the HK Coach Mode packs becoming active.
`game.log.txt` previously warned that `bus` was an unknown package category, so
version 0.2.2 removed that category while retaining the native Coach Mode dealer
definitions. The append-only `game.crash.txt` starts on March 23, 2025 (ETS2
1.53.3.21) and its most recent entries are from November 14, 2026 (`1.62.3.3s`),
with no newer crashes since.

A crash was reported on 0.3.1. The available logs predate that build, so the
current cause remains unconfirmed. The isolated test below writes a separate
log and starts with a separate ETS2 profile directory.

The 0.1.2 repair added rear wheel accessories at offset 2 and resized seven
undersized textures to 4x4 before DDS compilation. This version also fixes
unfinished 0.2.0 coach integration:

- Separate `coach.pmg` and `truck.pmg` avoid mixing wheel groups.
- Coach locators match the installed stock Scania Touring: `wheel_a_0` through
  `wheel_a_3` and `wheel_b_0` through `wheel_b_1`, with identity rotations.
- Separate `adl.e6m.coach` unit IDs avoid global collisions with `adl.e6m`.
- Native coach dealer and browser registrations use the bus definition tree.
- Passenger capacity is provisionally 80 and suspension class is `bus`.
- Automatic coach jobs stay disabled until door/boarding support is tested.
- The ATENU has its own model and texture paths, coach definitions, dealer entry,
  camera IDs, and wheel locators. Engine and passenger capacity values are
  provisional copies from the E6M coach template.

## Build inputs

To see which installed OMSI packages are candidates for future drivable
conversions, run the inventory tool. It follows root-level `.bus` files to model
CFGs and O3D references, labels likely AI/traffic packages, and writes only a
local report; it does not copy or publish game assets.

```powershell
python .\src\e6m_ets2\inventory_buses.py
```

The report is written to `work/e6m_ets2/bus_inventory.json` by default. A
drivable candidate is only an inventory result; encrypted geometry, shared
dependencies, author permissions, cockpit setup, axle layouts, and ETS2 runtime
compatibility must still be checked before packaging each bus.

Before attempting a family, inspect a specific OMSI bus configuration with the
local O3D importer. This report checks each referenced mesh, flags encrypted or
unreadable geometry, measures mesh bounds, and lists missing textures. It does
not modify the source bus or package an ETS2 mod.

```powershell
$env:E6M_WORKSPACE = '<path to the existing E6M build workspace>'
python .\src\e6m_ets2\inspect_bus.py 'A:\SteamLibrary\steamapps\common\OMSI 2\Vehicles\ADL_E500MMC_KMB_ATENU\ATENU.bus'
```

The per-configuration report is written under `work/bus_audits/` in the local
build workspace unless `--output` is specified.

The current ATENU geometry was built from `ATENU.bus` after passing that audit.
To rebuild visible body geometry and measured two- or three-axle wheel locators
in the local SCS source tree:

```powershell
python .\src\e6m_ets2\build_bus_geometry.py 'A:\SteamLibrary\steamapps\common\OMSI 2\Vehicles\ADL_E500MMC_KMB_ATENU\ATENU.bus' --key adl_atenu
```

The geometry exporter writes intermediate model files. The build command below
exports the included buses, generates their definitions, compiles the
models, packages the mod, and checks the package. All 15 installed drivable
Hong Kong packages are covered by the 40 main Coach Mode models (plus 123
additional AI, Coaster, heritage, and door/livery variants across the Legends
and Variants companion packs); non-HK, AI-only, and model-only packages are
documented in [HK_FLEET.md](HK_FLEET.md).

Only the conversion scripts and reports belong in this repository. Locally
installed OMSI and SCS game meshes, textures, sounds, compiled packages, Blender
scenes, and downloaded conversion tools remain in the ignored build workspace.
Original asset rights remain with their authors. This repository does not supply
those assets or imply permission to redistribute them.

Python with NumPy and Pillow is required. Set `E6M_WORKSPACE` to the existing
conversion workspace, or prepare an ignored workspace at `work/e6m_ets2` beneath
this repository. It needs:

| Path inside the workspace | Local prerequisite |
| --- | --- |
| `work/vendor/Blender-O3D-IO-Public/o3d_io/o3dconvert.py` | OMSI O3D reader |
| `work/tools/conversion/` | SCS Conversion Tools with `extra_mount.txt` containing `e6m` |
| `work/tools/conversion/e6m` | Directory junction pointing to `work/scs_source` |
| `work/ets2_def/` | Definitions extracted from the installed ETS2 `def.scs` |
| `work/coach_dlc_extract/` | Installed `dlc_bus.scs` extracted locally |

The OMSI input defaults to
`A:\SteamLibrary\steamapps\common\OMSI 2\Vehicles\ADL_E500MMC_KMB_E6M`;
override with `E6M_OMSI_BUS`. The other buses default to sibling packages in
the same Vehicles directory. Set `E6M_OMSI_VEHICLES` to choose a different
Vehicles directory for those buses. `E6M_ETS2_HOME` overrides the normal
Documents game home.

```powershell
.\src\e6m_ets2\build.ps1 -Workspace '<existing conversion workspace>' -Install
```

Use `-Python` to specify the interpreter if `python` is unavailable on PATH.
Use `-SkipMeshes` for definition edits with current model source files.
The validator checks model variants, duplicate global IDs,
incorrect wheel groups, incomplete axle accessories, invalid texture dimensions
or payload lengths, and stale manifest versions. Installation validates first,
requires ETS2 to be closed, backs up the old package, and checks the installed
SHA256. A static pass does not confirm playability.

## Test

Prepare a separate game home after building the package:

```powershell
python .\src\e6m_ets2\prepare_test.py
```

With ETS2 closed and Steam running, open the generated **Start ETS2 Coach
Test.cmd**, create a local test profile, and activate only **Hong Kong Bus
Conversion Pack** (or add the Legends and Variants packs when staged with
`--with-legends --with-variants`). In Coach Mode, check the 40 main packaged
models across Scania (16), Volvo (12), and MAN (12) dealers (see
[HK_FLEET.md](HK_FLEET.md)). These locations follow the packaged dealer and
browser presets and await an in-game check. The E6M truck prototype remains at
Access Mod Dealer / Scania. Use F2
virtual mirrors and automatic transmission. Dashboard controls, destination
displays, animated doors, wipers, and passenger boarding remain unfinished for
these coaches.

After a failure, preserve `game.log.txt` and `game.crash.txt` from the game home
before restarting. Check the mod version in that log and record the exact stage
(activation, dealer list, preview, purchase, or driving).
