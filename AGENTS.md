# AGENTS.md

Repository guidance for coding agents working in `omsi2-hk-1to1`.

## Project Overview

Data-driven Hong Kong 1:1 map-generation tools, route catalogues, HOF data, browser viewers, and an experimental ETS2 bus conversion pipeline for **OMSI 2 / OpenOMSI**.

### Map builds (do not confuse)
- `HK_Full` ([FULL_HK.md](FULL_HK.md)): Primary territory-wide map (HK Island, Kowloon, New Territories, Lantau) staged under `work/hk-full/{maps,Splines,Sceneryobjects}/HK_Full`.
- `HK_TsingYi` ([TSING_YI.md](TSING_YI.md)): Focused Tsing Yi island build. Generated outputs (`maps/HK_TsingYi/`, `Splines/HK_TsingYi/`, `Sceneryobjects/HK_TsingYi/`) are Git-ignored.
- `HK_Region_<name>`: Rectangular selections built via `Build-TsingYi.py --region <name> --bounds W S E N` into `work/hk-regions/` (requires bounds inside the cached N22E114 tile).
- `HK_BigMap` ([BIGMAP.md](BIGMAP.md)): Older experimental 483-tile combined district grid built by `Convert-OsmToBigMap.py` from partial district extracts (tracked in Git).
- `HP1C_*`: Earlier 19-area single-tile (300 m) district scaffold (`Convert-OsmToMap.py`).

### Other components
- `src/scripts/`: Python and PowerShell generators, timetable builders, road repairs, validators, and packagers.
- `src/scripts/tests/`: `unittest` suite covering road repair, timetables, extent math, KMB open data, and regional imports.
- `src/e6m_ets2/` ([src/e6m_ets2/README.md](src/e6m_ets2/README.md)): Experimental OMSI 2 → ETS2 Coach Mode conversion scripts. Local game assets and compiled `.scs` packages stay outside Git.
- `routes/` ([routes/README.md](routes/README.md)): Normalized route CSVs (`route_details.csv`, `hk_bus_routes.csv`, `nr_routes.csv`, `other_routes.csv`, `cancelled_routes.csv`), category summary, and CBM save extractor docs.
- `web/` and `preview/cesium/`: Static Leaflet map / route viewer and Lands Department 3D Tiles reference preview. Serve from the **repo root** (`py -m http.server 8000`) so sibling CSVs load.

## Environment & Commands

- **Python**: Requires Python 3.11+. Docs show `.\work\venv\Scripts\python.exe`; on this workspace, the installed venv with `osmium` and test dependencies is **`.\work\city-import-venv\Scripts\python.exe`** (system `py` is 3.13.5 without `osmium`).
- **Requirements**:
  - `src/scripts/requirements-tsingyi.txt` (`osmium`)
  - `src/scripts/requirements-hk-full.txt` (`osmium`, `numpy`, `shapely`, `Pillow`)
  - `src/scripts/requirements-cbm-reference.txt` (`msgpack`, `lz4`)
- **Shell**: Windows PowerShell 5.1 (no `&&`/`||` chaining or POSIX tools).

### Verification
```powershell
# Python unit tests (uses the venv containing osmium)
.\work\city-import-venv\Scripts\python.exe -m unittest discover -s src/scripts/tests

# Single test file
.\work\city-import-venv\Scripts\python.exe -m unittest discover -s src/scripts/tests -p test_tsingyi_road_contact.py

# Offline map validators
.\work\city-import-venv\Scripts\python.exe src/scripts/Validate-TsingYi.py --asset HK_Full --root work/hk-full --report work/hk-full/maps/HK_Full/offline_validation.json
.\work\city-import-venv\Scripts\python.exe src/scripts/Validate-TsingYi.py   # HK_TsingYi default
powershell.exe -File .\src\scripts\Test-Map.ps1                              # Legacy HP1C scaffold check only
```

### Build Pipelines (see docs for full flags & caveats)
- **Full HK (`HK_Full`)**: `Fetch-TsingYi.py --full-hk` → `Build-TsingYi.py --full-hk` → `Generate-HKFull-Timetable.py --root work/hk-full --gtfs work/td-headway-en.zip` → `Repair-HKFull-TsingYi.py --root work/hk-full` → `Validate-TsingYi.py` → `Package-HongKong.py`.
- **Tsing Yi (`HK_TsingYi`)**: `Fetch-TsingYi.py` → `Build-TsingYi.py` → `Validate-TsingYi.py` → `Package-TsingYi.py --output release/tsingyi`.
- **Local HK AI fleets (optional, local-only)**: `Configure-HKFull-AI.py --root work/hk-full --omsi-root <OMSI2>`.
- **Route data**: `Import-BusRoutes.py`, `Import-CancelledRoutes.py`, `Classify-BusRoutes.py`, `Fetch-KmbOpenData.py`, `Audit-KmbMapCoverage.py`, `Generate-KmbTsingYiTimetable.py`, `Extract-CbmMapReference.py`.
- **Legacy HP1C release**: `Test-Map.ps1` → `Build-Release.ps1`.

## Important Gotchas & Rules

- **Never run `setup.ps1`**: It is an obsolete bootstrap script that overwrites `README.md`, `.gitignore`, and scripts under `src/scripts/`.
- **Offline validation ≠ playable verification**: Validators only check file/graph structure, IDs, terrain seams, and grades. Do not claim simulator loading, driving, passenger boarding, AI passing, or frame rate are verified without an actual OMSI 2 / OpenOMSI runtime test.
- **`Repair-HKFull-TsingYi.py` is snapshot-specific**: It expects the original 408,346-spline snapshot and matching OSM extract; skip for other snapshots until approach IDs are checked ([FULL_HK.md](FULL_HK.md)).
- **OMSI file formats**: Map tiles (`tile_<TX>_<TY>.map`) are UTF-16LE with BOM, paired with 61×61 `.map.terrain` grids. Object/spline IDs must be globally unique across tiles; water planes, buildings, stops, and entry markers use consistent elevation rules (see [BIGMAP.md](BIGMAP.md) and [FULL_HK.md](FULL_HK.md)).
- **Licensing, secrets & ignored assets**:
  - Keep `LANDSD_3D_API_KEY` in the environment; never commit API keys.
  - Do not commit or package third-party vehicle add-ons, Google Maps/Earth imagery, `work/`, `release/*.zip`, `*.osm.pbf`, `*.hgt`, or `*.hgt.gz`.
  - Maintain ODbL, AWS Skadi/Tilezen, DATA.GOV.HK, and CC0 attributions per [ATTRIBUTION.md](ATTRIBUTION.md).
- **Dirty working tree**: Leave pre-existing local modifications/untracked files alone unless requested (commonly `maps/HK_BigMap/`, `Sceneryobjects/HK_Objects/texture/`, `release/`, and `_tmp_*`).
- **Keep `HK_Full` AI variants separate**: The portable package uses stock MAN EN92; third-party fleet configurations from `Configure-HKFull-AI.py` stay local only.
