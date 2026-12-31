# Hong Kong 1:1 ETS2 Map Prototype (`hk_tsingyi`)

Generates a standalone **1:1 scale** (`NormalScale = 1`, `CityScale = 1`), left-hand-traffic Hong Kong (**Tsing Yi Island**) map mod for **Euro Truck Simulator 2 `1.62.4.2`** (map format version **`907`**) from cached OpenStreetMap (ODbL) and AWS Skadi DEM data using [TruckLib](https://github.com/sk-zk/TruckLib) `0.5.4`.

## Current v0.3 Golden Slice Scope & Status (`hk_tsingyi`)

- **Generated, round-trip verified & BFS-checked** (`HK_TsingYi_ETS2_Map_v0.3.scs`, `3.96 MB`, `v0.3.1`, uncompressed ZIP `.scs`, via `GoldenSliceBuilder.cs`):
  - **`624` compatible degree-2 OSM chains merged** (`1,420` → `796` continuous drivable chains; `0` skipped) and **`3,175` ground nodes smoothed** (damps Skadi high-rise radar spikes)
  - `5,024` road segments / `5,967` nodes across `4` ETS2 sectors (`20` sector files), `103` merged bridge chains
  - **`13` ground two-way OSM T-junctions** matched to stock `prefab.273` (`r1_x_r1_t_narrow_tmpl`, `shoulder_a` / `def_dk`, `LeftHandTraffic = true`), with `16` two-way chains oriented so **`37/39` arms are wired node-UID-to-node-UID** (`2` skipped where both ends of one chain face opposing double-ended prefab polarity)
  - **`5/5` BFS-verified connected Tsing Yi Hub spine snapped onto OSM** (`y = 26.56 m`, linked node-UID-to-node-UID via `Prefab.AppendRoad()` + `Attach()` and merged onto the largest ground two-way OSM component within `650 m`: **`566.7 m` connector, `26` reachable road segments verified after `Map.Open()`**):
    - Player garage (`prefab.43002`, linked to `city.tsingyi`, includes fuel pump & buy point)
    - Bus station (`prefab.1bus`, `BusStation` spawn linked to `city.tsingyi`)
    - Scania (`prefab.dealer16`), Volvo (`prefab.dealer20`), and MAN (`prefab.dealer12`) dealers covering all 40 `0.7.0` Hong Kong buses (and 163 across all three packs)
  - **Calm harbour sea plane (`y = 0.0 m`, `terrain_mat.wtr_tran_15`) + dark seabed (`y = -2.5 m`, `"0"`)**: `64 + 64` `BezierPatch` tiles (`800 m × 800 m`)
  - All `road_look` tokens (`ger16`, `ger13`, `ger5`, `ger2`, `ger14`, `ger11`, `ger9`, `ger7`, `ger1`) plus real `Variant` / `Look` / `Material = "0"` / `ViewDistance = 950` defaults verified directly against installed ETS2 `1.62.4.2` `def.scs` and `base_map.scs` sectors (`inspect-sample`)
  - Custom country definition `country.data.hongkong` (`country_id: 200`, `leftside_traffic: true`, `time_zone: 480` HKT) and city area `city.tsingyi`
  - Re-deserialized cleanly via `TruckLib.ScsMap.Map.Open()` (`roundtrip_verified: true`, `hub_bfs_connected: "5/5"`, `37/39` T-junction arms verified)
  - Also verified via `TruckLib.HashFs` that all **11/11 external `@include` targets** referenced by the Hong Kong Bus Conversion Pack exist inside installed `def.scs` and `dlc_bus.scs`.
- **Not yet verified in-game (`runtime_verified: false`)**:
  - Needs ETS2 Map Editor (`Open HK Tsing Yi Map Editor.cmd`, `-edit hk_tsingyi`) → **Map > Recompute map (`F8`)** to rebuild bounding boxes/sector metadata and inspect visuals.
  - Known v0.3.1 limitations: tunnels omitted; hub connector merges directly onto an open ground OSM road endpoint (not yet an arterial T-junction on Tsing King Road); 2/39 T-junction arms still face double-ended same-polarity conflicts; no buildings, HK road markings, or bilingual signage yet.

## Rebuild Commands

Prerequisites stay under Git-ignored `work/ets2_hk_map/`:
- Portable .NET 10 SDK at `work/ets2_hk_map/dotnet/dotnet.exe`
- Cached inputs at `work/tsingyi-inputs/{hong-kong-latest.osm.pbf, N22E114.hgt.gz}`
- Python venv `work/city-import-venv/Scripts/python.exe` (with `osmium`)

```powershell
# 1. Extract Tsing Yi road chains, DEM elevations & bus stops
.\work\city-import-venv\Scripts\python.exe src/ets2_hk_map/extract_tsingyi_json.py --output work/ets2_hk_map/tsingyi_data_full.json

# 2. Verify installed ETS2 version, def.scs road looks, bus/intersection prefabs, and dlc_bus.scs includes (read-only)
.\work\ets2_hk_map\dotnet\dotnet.exe run --project src/ets2_hk_map/HkMapGen/HkMapGen.csproj -- inspect
.\work\ets2_hk_map\dotnet\dotnet.exe run --project src/ets2_hk_map/HkMapGen/HkMapGen.csproj --no-restore -- inspect-roads
.\work\ets2_hk_map\dotnet\dotnet.exe run --project src/ets2_hk_map/HkMapGen/HkMapGen.csproj --no-restore -- inspect-bus
.\work\ets2_hk_map\dotnet\dotnet.exe run --project src/ets2_hk_map/HkMapGen/HkMapGen.csproj --no-restore -- inspect-intersections
.\work\ets2_hk_map\dotnet\dotnet.exe run --project src/ets2_hk_map/HkMapGen/HkMapGen.csproj --no-restore -- inspect-hub

# 3. Build & round-trip verify HK_TsingYi_ETS2_Map_v0.3.scs (Golden Slice)
.\work\ets2_hk_map\dotnet\dotnet.exe run --project src/ets2_hk_map/HkMapGen/HkMapGen.csproj --no-restore -- build-golden work/ets2_hk_map/tsingyi_data_full.json work/ets2_hk_map/out "A:\SteamLibrary\steamapps\common\Euro Truck Simulator 2"
```

## Isolated Test Launchers

Two separate isolated `-homedir` folders keep your main ETS2 / TruckersMP profile untouched (do not activate `hk_tsingyi` and `hk_full` at the same time):

- **Tsing Yi Golden Slice (`hk_tsingyi` v0.3)** — `work/ets2_hk_map/test_home/`:
  - **`Open HK Tsing Yi Map Editor.cmd`**: Launches `eurotrucks2.exe -edit hk_tsingyi -homedir ... -unlimitedlog`.
  - **`Start ETS2 HK Map & Bus Test.cmd`**: Launches ETS2 with `HK_TsingYi_ETS2_Map_v0.3.scs` (`0.3.1`) + `ADL_E6M_ETS2_Test_v0.1.scs` (`0.7.0`, 40 HK buses).
- **Full HK Backbone (`hk_full` v0.5.0)** — `work/ets2_hk_map/test_home_full/`:
  - **`HK_Full_Backbone_ETS2_Map_v0.5.scs`** (`60.6 MB`, `source_dtm: Whole_HK_DTM_5m` — `105,608 / 105,608` bare-earth LandsD 5m DTM samples with `0` Skadi fallbacks, `15` districts, `143` sectors / `715` sector files, **`188` interior OSM junction splits** (`24,049` ways → `23,510` chains) + **`6,978` compatible degree-2 chains merged** (`23,510` → `16,532`, `0` skipped), **`47,094` ground nodes smoothed**, `74,423` road segments / `92,183` nodes, `1,934.58 km` source network, `2,358` merged bridge chains, **`207` merged tunnel chains (`238` OSM tunnel ways including Cross-Harbour/EHC/WHC/TM-CLK `-12 m` subsea tubes & Lion Rock/Tate's Cairn/Eagle's Nest/Cheung Tsing/Shing Mun/Aberdeen land tunnels with `Terrain.Size = 0`)**, **`1,136` stock 3-way & 4-way intersection prefabs placed (`1,123` 3-way + `13` 4-way across `17` one-way, mixed & two-way templates: `ch_4201y`, `mod_ger_21`, `mod_ger_22`, `ch_4202v`, `ch_42035`, `ch_4201l`, `ch_42036`, `mod_ger_93`, `273`, `ch_4203f`, `ch_4202u`, `ch_4201p`, `at_2i012`, `ch_2k001`, `ch_4201m`, `ch_4201n`, `mod_ger_2`; `3,421 / 3,421` arms attached, `0` polarity conflicts, `0` attach errors; `8` two-way chains reversed)**, **`572 + 572` Victoria Harbour / coastal sea & seabed `BezierPatch` tiles** (`wtr_tran_15`), **`5/5` BFS-verified connected Tsing Yi starter spine** (`y = 9.85 m`, `39` reachable road segments), **`15/15` district hubs snapped onto OSM roads (`225.4–790.7 m`, avoiding motorways, component size `17–71`)**, `6` regional player garages (`tsingyi`/`central`/`tsimshatsui`/`shatin`/`tuenmun`/`airport`), `15` district `BusStation` spawns, `3` truck dealers at `tsingyi`, `roundtrip_verified: true`, `runtime_verified: false`).
  - **`Open HK Full Map Editor.cmd`**: Launches `eurotrucks2.exe -edit hk_full -homedir ... -unlimitedlog`.
  - **`Start ETS2 HK Full & Bus Test.cmd`**: Launches ETS2 with `HK_Full_Backbone_ETS2_Map_v0.5.scs` + `ADL_E6M_ETS2_Test_v0.1.scs` (`0.7.0`, 40 HK buses).

```powershell
# Full Hong Kong backbone rebuild (motorway/trunk/primary/secondary + links, 15 districts; uses LandsD 5m DTM if present)
.\work\city-import-venv\Scripts\python.exe src/ets2_hk_map/extract_hk_ets2_json.py --output work/ets2_hk_map/hk_backbone_data.json
.\work\ets2_hk_map\dotnet\dotnet.exe run --project src/ets2_hk_map/HkMapGen/HkMapGen.csproj --no-restore -- build work/ets2_hk_map/hk_backbone_data.json work/ets2_hk_map/out_full "A:\SteamLibrary\steamapps\common\Euro Truck Simulator 2"
```

## Attribution

Roads, bus stops, and geometry © OpenStreetMap contributors (ODbL). Elevation from Hong Kong Lands Department 5m bare-earth DTM (`Whole_HK_DTM_5m`) with AWS Skadi / Tilezen fallback. Generated using `TruckLib` (`0.5.4`) and `TruckLib.HashFs` (`0.2.7`). Original ETS2 assets remain in the user's local game installation and are not redistributed.
