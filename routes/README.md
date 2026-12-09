# Hong Kong bus routes

`hk_bus_routes.csv` is a normalized snapshot of the route catalogue from
[HK Bus Crawling](https://github.com/hkbus/hk-bus-crawling). It includes the
operators present in that source, including KMB, Citybus, NLB, MTR bus, and
other public-transport services.

`nr_routes.csv` is intentionally separate. It contains the approved
Residents' Service routes published by the Transport Department for Hong Kong
Island, Kowloon, and the New Territories. The importer reads the official
HTML route tables and records the source page for every row. The linked PDF
schedule remains the authoritative detailed timetable for each route.

HKeMobility's public route-search page is useful for manual verification, but
its `getrouteinfo7` backend is an interactive service and rejected direct bulk
requests during validation.

`other_routes.csv` records the Transport Department's approved contract-hire
services and regular hotel services. These listings are not fixed route
catalogues in the same sense as franchised buses; the linked official PDF
contains the detailed schedule and stops.

From the repository root, regenerate the snapshots with:

```powershell
python .\src\scripts\Import-BusRoutes.py
```

The route data is time-sensitive; check `routes\sources.json` for the source
URL and generation timestamp.

`src\scripts\Fetch-KmbOpenData.py` downloads KMB's current route directions,
ordered stop sequences and stop locations, plus the operator's published
timetable records. Timetable rows identify service-day classes, first and last
service windows, published headway ranges, and exact departures where provided.

Build `HK_TsingYi` before running the coverage audit or timetable generator.
Follow the Tsing Yi build guide to create its roads and bus-stop metadata.
[Tsing Yi setup](../TSING_YI.md)

Build a local snapshot and audit it against the Tsing Yi road graph with the
following commands.

```powershell
python .\src\scripts\Fetch-KmbOpenData.py
python .\src\scripts\Audit-KmbMapCoverage.py
python .\src\scripts\Generate-KmbTsingYiTimetable.py
```

The fetch records KMB route directions, stop sequences and locations, plus
published timetable windows, headways and exact departures. The audit checks
stop matches and directed road connections on the generated Tsing Yi map.
The timetable builder targets 248M, 249M and 49M with weekday, Saturday and
Sunday/holiday schedules. Generated departure counts, vehicle duties and fleet
requirements depend on the downloaded snapshot and matching map data. Inspect
`maps/HK_TsingYi/KMB_TsingYi_manifest.json` after generation for the result.

KMB gives frequency ranges for some periods rather than a departure for every
bus. The generated timetable places representative departures at the midpoint
of those published ranges and retains the original range in
`KMB_TsingYi_manifest.json`. Route running times are estimates based on road
distance and stop dwell. Duties include an assumed five-minute layover, generated
fleet numbers and `SIM-` registrations. Operator driver rosters and vehicle
allocations require further source data. Stop-platform matching uses a 65 m
threshold and street paths use shortest-road routing. Actual routing, passenger
operation, driving and performance require an in-game test.

Generated route data and map files stay local. Copy
`maps\HK_TsingYi\KMB_TsingYi.hof` beside your installed bus to use its
route display. Trips on additional routes need complete stop matching and road
connections within the map selected for timetable generation.

## Configure your bus models

The timetable generator accepts OMSI-root-relative `.bus` paths from your
installed vehicle packages. Set `$omsiRoot` to your game directory and replace
the example vehicle paths with the variants available in that installation.
The example below selects an Enviro500 MMC E6M and ATENU for the generated
`KMB Tsing Yi` depot.

```powershell
$omsiRoot = 'C:\Path\To\OMSI 2'
python .\src\scripts\Generate-KmbTsingYiTimetable.py `
  --vehicles-root $omsiRoot `
  --vehicle 'Vehicles\ADL_E500MMC_KMB_E6M\E6M_Yellow_White.bus' `
  --vehicle 'Vehicles\ADL_E500MMC_KMB_ATENU\ATENU.bus'
```

The command verifies the selected `.bus` files and their direct resource
references before generating the depot. The default build uses the stock MAN
EN92 package. Outputs are validated together before publication, and a failed
file replacement restores the previous files. Copy the generated small timetable
files, `ailists.cfg` and HOF into the existing `HK_TsingYi` installation after a
successful rebuild. The map's original `248M_TEST` line also remains available.

After installation, load `HK_TsingYi`, select `KMB_TsingYi` in the bus's
depot/HOF selector and choose a duty under `KMB_TsingYi` in the timetable menu.
Duty names begin with `248M`, `249M` or `49M`.

Vehicle controls, sounds, passenger loading and destination equipment require
variant-specific in-game checks. The generated mixed fleet is a development
allocation. To inspect the `.bus` configurations and model references in your
own vehicle library, run the package scanner against its `Vehicles` folder.

```powershell
python .\src\e6m_ets2\inventory_buses.py `
  --vehicles (Join-Path $omsiRoot 'Vehicles') `
  --output work\kmb-open-data\bus-inventory.json
```

Obtain compatible bus packages separately and follow their authors'
installation instructions. Downloaded route snapshots, generated map data and
vehicle inventory reports are written to the selected local output folders.

`cancelled_routes.csv` lists 909 cancelled Hong Kong bus routes (Citybus,
NWFB, CMB, KMB, Long Win, NLB, KCR/MTR buses, cross-harbour, joint and
residents' services) with their cancellation dates and reasons, imported
from the Chinese Wikipedia list of cancelled bus routes. Regenerate with:

```powershell
python .\src\scripts\Import-CancelledRoutes.py
```

Cancelled routes are also merged into `route_details.csv` under the `Cancelled route 已取消` service group.

Every route CSV carries a `category` column, assigned heuristically by
`src\scripts\RouteCategories.py` using route-number patterns described by the [Hong Kong Bus Wiki](https://hkbus.fandom.com/wiki/%E5%B7%B4%E5%A3%AB%E8%B7%AF%E7%B7%9A%E7%B7%A8%E8%99%9F%E6%96%B9%E6%B3%95):
letter prefixes (A airport, B border, E Lantau, N overnight, R recreational,
X express, K/M MTR feeder), letter suffixes (P peak, R recreational,
X express, H hospital, N deep-night) and regional number ranges (1-99 Hong
Kong Island, 100-199/600s/900s cross-harbour, Lantau A/E/S/X).
`hk_bus_routes.csv`, `route_details.csv` and `other_routes.csv` also carry a
`region` column (Hong Kong Island, Kowloon/NT, cross-harbour, Lantau) inferred
from the origin/destination place names. Recompute with:

```powershell
python .\src\scripts\Classify-BusRoutes.py
```

`category_summary.json` records the category counts per dataset. Categories and
inferred regions are catalogue aids. Operator-specific exceptions need manual
review. The focused island build includes the provisional `248M_TEST` and the
KMB timetable generator described above. Map setup is covered in the Tsing Yi guide.
[TSING_YI.md](../TSING_YI.md)

## CBM 存檔地圖參考

`Extract-CbmMapReference.py` 可從 City Bus Manager 的 MessagePack/LZ4
存檔擷取路線製作參考，包括營辦商車組、同號獨立路線、停站模式、WGS84
經緯度走線、站序及原始時間表。

使用 Python 3.11 或更新版本。準備自己的 CBM `.savegame` 檔案，在專案根目錄
安裝依賴後執行。將範例路徑改成存檔的實際位置。

```powershell
python -m pip install -r src/scripts/requirements-cbm-reference.txt
python src/scripts/Extract-CbmMapReference.py 'C:\Path\To\YourSave.savegame' `
  --output work/cbm-map-reference
```

可選參數按用途加入。

- `--metafile 'C:\Path\To\YourSave.metafile'` 讀取配套存檔中繼資料。
- `--map-stops maps/HK_TsingYi/bus_stops.json` 比對已生成地圖的站點位置。
- `--match-metres 65` 設定站點配對距離，預設為 65 米。

輸出目錄預設為 `work/cbm-map-reference`。每次匯出會產生下列檔案。

| 檔案 | 內容 |
| --- | --- |
| `network.json` | 路線、停站模式、站序、時間表及車廠 |
| `route-shapes.geojson` | WGS84 路線走線，可在 GIS 工具開啟 |
| `stops.geojson` | 存檔站點及途經點座標 |
| `report.json` | 資料筆數、來源 SHA-256、結構核對及待確認項目 |
| `map-stop-coverage.json` | 指定 `--map-stops` 後產生的站點位置配對結果 |
| `unmatched-stops.geojson` | 指定 `--map-stops` 後產生的待核對站點位置 |

站點配對量度鄰近位置。行車方向、道路兩側、車道連接、隧道及路口需要逐段
驗證。匯出檔保留原始 .NET 時間數值及跨午夜出發秒數。缺少服務日或發車時間
的活動線會保留空白設定，實際啟用條件需要額外核對。

CBM 行車時間、出車分配及車廠設定可以包含模擬值，營辦商實際班次需要官方
資料核對。匯出結果可用於 OMSI 路線製作，後續仍需建立 OMSI 時間表、
道路路徑及完成遊戲行駛測試。筆數和覆蓋率會隨存檔及目標地圖而改變，
請以該次輸出的 `report.json` 為準。
