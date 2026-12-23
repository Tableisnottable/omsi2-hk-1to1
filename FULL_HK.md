# Hong Kong-wide map / 全港地圖

`HK_Full` is a single territory-wide OMSI 2 and openOMSI development map.
It places the western and eastern terrain, road splines, bus stops and
building footprints on the same 300 m tile grid. Roads follow the cached
OpenStreetMap extract and are selected by segment midpoint within the Hong
Kong administrative boundary. The build retains land, occupied tiles and
nearby water. Land classification uses OSM coastline geometry with DEM
fallback. Distant open sea is omitted.

The generated package has road-based spawn points in Hong Kong Island,
Kowloon, the New Territories and Lantau. OSM bus route references are
available for route authoring. The optional TD timetable adds connected
services. Junction AI paths, signals and tunnel interiors still need
authoring. Bridge heights are estimates. The
coordinate grid uses a local metre approximation, and the 5 m terrain
lattice is interpolated from coarser Skadi samples.

The streetscape pass adds shared window and facade materials, a textured
bus-stop sign, and dashed lane dividers on qualifying multilane roads.
Texture offsets follow linked road sections, including across tile
boundaries. Lane paint is inferred from the road cross section. Actual
intersection markings, curb restrictions and stop layouts require
street-level reference.

## Build

With Python 3.11 or newer, run these commands from the repository root.

```powershell
py -m venv work/venv
$python = '.\work\venv\Scripts\python.exe'
& $python -m pip install -r src/scripts/requirements-hk-full.txt
& $python src/scripts/Fetch-TsingYi.py --full-hk
& $python src/scripts/Build-TsingYi.py --full-hk
curl.exe -fLsS https://static.data.gov.hk/td/pt-headway-en/gtfs.zip -o work/td-headway-en.zip
& $python src/scripts/Generate-HKFull-Timetable.py --root work/hk-full --gtfs work/td-headway-en.zip
& $python src/scripts/Repair-HKFull-TsingYi.py --root work/hk-full
& $python src/scripts/Validate-TsingYi.py --asset HK_Full --root work/hk-full --report work/hk-full/maps/HK_Full/offline_validation.json
& $python src/scripts/Package-HongKong.py
```

The build validates its outputs before publishing `maps/HK_Full`,
`Splines/HK_Full` and `Sceneryobjects/HK_Full` under `work/hk-full`.
The build folder contains the source checksums, road and stop counts,
and offline validation report.

`--asphalt-material PATH` accepts a directory containing `asphalt.bmp`,
`asphalt_normal_gl.png` and `asphalt_rough.png`. One CC0 source is Poly
Haven's **Asphalt Track** by Dimitrios Savva. Convert the diffuse image to
BMP and use the PNG companion maps with the Enhanced renderer in openOMSI
0.3.52. Check material scale, shadows and performance from the cockpit in
the simulator. [Material source](https://polyhaven.com/a/asphalt_track) ·
[openOMSI 0.3.52 PBR reference](https://github.com/openOMSI-org/openOMSI/blob/41d69ab/docs/PBR.md)

## Scheduled services / 時間表及字軌

Build in a clean staging folder. Back up any custom content before installing.
The [Hong Kong Transport Department GTFS feed](https://static.data.gov.hk/td/pt-headway-en/gtfs.zip)
provides stop order, service days, departure windows and journey times.
The generator interpolates intermediate times by distance on the map's
directed road network. The feed contains no route shapes. A path can differ
from the real service even when all platforms match. The reference build
uses no CBM timetable or save data.

The reference snapshot has 239 operator and line combinations and 357
connected patterns. The remaining 3,176 patterns are excluded from the menu.
See `maps/HK_Full/td_services.json` for reasons, platform distances, trip
names, IBIS and destination codes, source checksum and holiday dates.
The generator uses weekly templates even for game years outside the feed.
Only holidays supplied in the snapshot receive exceptions. Times after
24:00 belong to the previous service day. Departures within frequency
windows are estimates. Simulated vehicle duties allow at least five minutes
between trips at the same platform. Unmatched trips can have their own duty.
The portable package uses the stock MAN EN92 for all scheduled traffic.

### Optional local Hong Kong AI

With the game closed, use a separate copy of the generated map for local AI.
Set `$game` to the OMSI 2 installation containing your vehicle add-ons.

```powershell
& $python src/scripts/Configure-HKFull-AI.py --root work/hk-full --omsi-root $game
```

This rewrites the staged `ailists.cfg` and timetable depot groups. Copy those
files together and put `HK_Full_TD.hof` in the selected vehicle folders.
See `FLEETS` and `TRAFFIC` in the script for the required local models.
Keep this variant local. The stock ZIP does not include third-party vehicles.
Vehicle pools cover KMB, Citybus, LWB, NLB, MTR and green minibuses.
K12, K14, K17 and K18 use the MTR pool even when the feed lists KMB.
Traffic weights, registrations and vehicle assignments are simulated.

### Road visibility and gaps

Reinstall all three map folders together when upgrading an older build.
The water plane, buildings, stops and entry markers use absolute heights.
Older builds could lift water over roads by adding the tile's terrain height.
Single-lane two-way roads share a centreline. AI passing still needs testing.
The Tsing Yi repair leaves 1,711 tunnel and building-passage ways omitted.
X42C from Tsing Yi towards Kowloon still lacks a scheduled outbound pattern.
The original route search failed
between Ching Tao House and Beacon Heights. A successful
file check does not establish that every turn is clear for a double-decker.

## Tsing Yi road repair

Run the repair once on a separate staging copy after generating the timetable.
It requires the original 408,346-spline snapshot and matching OSM extract.
Skip this step for other snapshots until the approach IDs have been checked.
The four Cheung Tsing and Nam Wan bores follow OSM alignments with estimated
grades, terrain cuts and visual tunnel linings. The side walls have no collision.
The pass raises the Tsing Tsuen Road decks at Tam Kon Shan, opens the space
under the station and portal buildings, and positions the seven 248M poles
at the left kerb. Building supports and hillside cover remain unfinished.
The scheduled paths are unchanged. Check the sharp turns at Cheung Wang
with a full-length bus. Start a fresh session to avoid resuming off the road.

## In-game check

With the simulator closed, extract `release/OMSI2-Hong-Kong-All-in-One.zip`
into the OMSI 2 installation. The ZIP contains the full `maps/HK_Full`,
`Splines/HK_Full` and `Sceneryobjects/HK_Full` folders and uses standard
OMSI 2 content for dependencies such as the driver and ticket pack. Select
**HK Full - Hong Kong 1:1 (TD Timetable)** and **Timetable**. In the
reference build try **KMB 248M**, Saturday **12:55**, duty **002**, spawn
**Tsing Yi Station - 248M**. Use depot **HK_Full_TD**. For other player
buses copy `maps/HK_Full/HK_Full_TD.hof` into their vehicle folders or the
openOMSI shared HOFs directory. Custom destination displays may require
additional vehicle-specific formats. Duty numbers can change with each feed.
Check boarding, turning clearance and destination changes in the simulator.
For independent road checks select **Free Drive** and a starting point.
Test Central, Tsing Yi and Tung Chung separately. Record the first load
time, repeat the same load, and check road contact, visibility, and
frame time once underway. Use the same bus, camera, and time of day when
comparing graphics modes.

Building footprints use shared facade materials. Detailed bus interchanges,
surveyed road markings, kerbs, landmarks, lighting and level-of-detail work
can be authored corridor by corridor on this grid.

Roads, stops, boundary and footprints © OpenStreetMap contributors, ODbL.
Elevation comes from the AWS Skadi / Tilezen elevation tiles. See the
[project attribution](ATTRIBUTION.md).
