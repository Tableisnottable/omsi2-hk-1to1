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
Build a local snapshot and audit it against the Tsing Yi road graph with:

```powershell
python .\src\scripts\Fetch-KmbOpenData.py
python .\src\scripts\Audit-KmbMapCoverage.py
python .\src\scripts\Generate-KmbTsingYiTimetable.py
```

The fetch records all current KMB route directions, stop sequences and locations,
plus official day-type timetable windows, headways and exact departure times.
The audit then checks which stop sequences match and connect on the Tsing Yi
road graph. The timetable builder currently creates 248M, 249M and 49M with
all official stops matched locally and 826 departures across weekday, Saturday and
Sunday/holiday schedules. These are divided into 38 generated vehicle duties
across nine route/day groups. The largest simultaneous day group needs 13 buses.

KMB gives frequency ranges for some periods rather than a departure for every
bus. The generated timetable places representative departures at the midpoint
of those published ranges and retains the original range in
`KMB_TsingYi_manifest.json`. Route running times are estimates based on road
distance and stop dwell. Duties include an assumed five-minute layover, generated
fleet numbers and `SIM-` registrations. Operator driver rosters and vehicle
allocations require further source data. Stop-platform matching uses a 65 m
threshold and street paths use shortest-road routing. Actual routing, passenger
operation, driving and performance still need your OMSI test.

Generated route data and map files stay local. Copy
`maps\HK_TsingYi\KMB_TsingYi.hof` beside your installed bus to use its
route display. Trips on additional routes need complete stop matching and road
connections within the map selected for timetable generation.

## Installed Hong Kong bus models

The current local Tsing Yi installation uses existing Enviro500 MMC E6M and
ATENU, Volvo B8L V6B, and Enviro200 AAU packages in the generated `KMB Tsing Yi`
depot. These four selected variants passed direct model, sound, script, path and
passenger-cabin resource checks. Their package model configurations and referenced
meshes are present. Vehicle controls, sounds, passenger loading and destination
equipment await an in-game check. The mixed fleet is a development allocation.

Supply installed vehicle paths when rebuilding this depot. For example, an E6M
and ATENU build uses the following command.

```powershell
python .\src\scripts\Generate-KmbTsingYiTimetable.py `
  --vehicles-root 'A:\SteamLibrary\steamapps\common\OMSI 2' `
  --vehicle 'Vehicles\ADL_E500MMC_KMB_E6M\E6M_Yellow_White.bus' `
  --vehicle 'Vehicles\ADL_E500MMC_KMB_ATENU\ATENU.bus'
```

The command verifies the selected `.bus` files and their direct resource
references before generating the depot. The default build uses the stock MAN
EN92 package. Outputs are validated together before publication, and a failed
file replacement restores the previous files. Copy the generated small timetable
files, `ailists.cfg` and HOF into the existing `HK_TsingYi` installation after a
successful rebuild. The map's original `248M_TEST` line also remains available.

For the installed build, load `HK_TsingYi`, select `KMB_TsingYi` in the bus's
depot/HOF selector and choose a duty under `KMB_TsingYi` in the timetable menu.
Duty names begin with `248M`, `249M` or `49M`.

The installed library also contains player packages for Enviro500 ATE/ATEE,
Long Win and NWST variants, Volvo Wright, Dennis Dragon, Volvo Olympian,
Neoplan Centroliner, Scania K230UB ASB/ASC and YoungMan JNP6120GR. Those families
need variant-specific integration and verification. The available Coaster
packages contain model assets, while their checked package roots have no player
`.bus` configurations. Electric and further coach families require additional
player-model work. Full Hong Kong vehicle and route coverage is still in progress.

The shared installed-package scanner can produce a local fleet inventory.

```powershell
python .\src\e6m_ets2\inventory_buses.py --output work\kmb-open-data\bus-inventory.json
```

Source model packages, the downloaded KMB snapshot and generated map data stay
local. GitHub receives the small source and documentation changes.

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
