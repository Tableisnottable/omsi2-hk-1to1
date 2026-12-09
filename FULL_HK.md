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
available for route authoring. Timetables, junction AI paths, signals and
tunnel interiors still need authoring. Bridge heights are estimates. The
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

## In-game check

With the simulator closed, extract `release/OMSI2-Hong-Kong-All-in-One.zip`
into the OMSI 2 installation. The ZIP contains the full `maps/HK_Full`,
`Splines/HK_Full` and `Sceneryobjects/HK_Full` folders and uses standard
OMSI 2 content for dependencies such as the driver and ticket pack. Select
**Hong Kong 1:1 - development**, **Free Drive**, and a starting point.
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
