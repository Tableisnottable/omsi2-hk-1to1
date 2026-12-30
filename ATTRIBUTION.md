# Data and texture attribution

## Hong Kong-wide development build

Scheduled builds use the Hong Kong Transport Department's
[public transport GTFS feed](https://static.data.gov.hk/td/pt-headway-en/gtfs.zip)
via DATA.GOV.HK. Network paths, interpolated times, frequency-based
departures and simulated duties are project calculations.

`HK_Full` uses the Geofabrik Hong Kong extract and OpenStreetMap boundary
relation 913110. Elevation uses AWS Terrain Tiles / Tilezen Skadi tiles
N22E113 and N22E114. See the provider's
[elevation attribution](https://github.com/tilezen/joerd/blob/master/docs/attribution.md)
and the [OpenStreetMap copyright and licence](https://www.openstreetmap.org/copyright).

When the optional asphalt set is used, the source is Dimitrios Savva's
[Asphalt Track](https://polyhaven.com/a/asphalt_track), published under CC0.
The map applies project-generated lane paint to derivatives of the material.
Facade textures and the generic bus-stop sign are authored by the project.

The `HK_Full` v3 visual pipeline uses the following additional CC0 datasets
and open government elevation data:

- **Hong Kong Lands Department Digital Terrain Model (DTM) 5m Grid**:
  [Whole_HK_DTM_5m.zip](https://www.landsd.gov.hk/landsd_psi_data/SMO/data/Whole_HK_DTM_5m.zip)
  via DATA.GOV.HK / Lands Department, HKSAR (Hong Kong 1980 Grid & HKPD),
  used to replace roof-inflated DSM heights with bare-earth terrain elevations.
  Re-attributed with full acknowledgement to the Lands Department, HKSAR
  Government under its Open Data Terms of Use.
- **Poly Haven CC0 PBR Textures** (1K Diffuse, OpenGL Normal, and ARM maps):
  `asphalt_track`, `asphalt_02`, `brick_pavement_02`, `concrete_wall_001`,
  `concrete_floor_worn_001`, `cliff_side`, `leafy_grass`, `brown_mud_leaves_01`,
  `coast_sand_02`, `chinese_hackberry_bark`, `metal_plate_02`, and
  `corrugated_iron_02` (<https://polyhaven.com/textures>, CC0 1.0).
  Exact authors, URLs, and SHA-256 checksums are recorded in the local build
  cache (`work/pbr-sources/manifest.json`). Hong Kong architectural facades,
  nightmaps, foliage cutouts, road markings, and generic signage are
  project-authored derivatives without third-party trademarks or logos.
- **Hong Kong Government CSDI / Open-Data Vector Datasets** (`HK_Full` v4):
  - Lands Department `Building` (`common/landsd_rcd_1637211194312_35158`,
    341,716 permanent `Tower`/`Podium` footprints with `BaseHeight`/`TopHeight`).
  - Highways Department `Lamp Post Location Data`
    (<https://plis.hyd.gov.hk/datagovhk/plis/lamppost_en.csv>, 145,456 lamp posts),
    `VIS_INV_TREE` (`common/hyd_rcd_1632210213867_60179`, 302,009 roadside trees),
    and `STR_SIGN_GANTRY` (`common/hyd_rcd_1632361137205_47283`, 1,373 gantries).
  - Civil Engineering and Development Department `pmis_pier`
    (`common/cedd_rcd_1696844622988_9055`, 207 public piers).
  - Transport Department `Routes and fares of public transport (GeoJSON)`
    (`JSON_BUS.json`, `JSON_GMB.json`).
  Used under the HKSAR Government Open Data Terms of Use with full provider
  acknowledgement.

## Tsing Yi development build

`Build-TsingYi.py` uses the Geofabrik Hong Kong OpenStreetMap extract
(<https://download.geofabrik.de/asia/china/hong-kong.html>), © OpenStreetMap
contributors under ODbL, and the N22E114 Skadi elevation tile from the
AWS Terrain Tiles open dataset (<https://registry.opendata.aws/terrain-tiles/>).
Preserve the elevation provider attribution documented by Tilezen:
<https://github.com/tilezen/joerd/blob/master/docs/attribution.md>.
Skadi is a composite elevation dataset; do not describe it as a surveyed road
profile or as newly measured 5 m terrain. Source digests are included in the
generated map manifest. Building facades, road/ground textures, water and bus
stop meshes in this build are authored procedurally by this project. They do
not contain imagery or assets copied from the installed simulator.

This file records sources used to author the OMSI package. Update it whenever
new map data, reference imagery, or third-party texture material is added.

## OpenStreetMap

Map geometry and stop locations are imported from OpenStreetMap contributors.

- Website: <https://www.openstreetmap.org/>
- Licence: Open Database Licence (ODbL)
- Attribution: `© OpenStreetMap contributors`

The generated OSM source and import manifests are kept under `src\osm` and
`maps\HP1C_*\osm_import.json`.

## Hong Kong Lands Department

Hong Kong orthophotos and map products may be used as authoring reference only
after checking the current terms for the selected dataset.

- Digital orthophoto information:
  <https://www.landsd.gov.hk/en/survey-mapping/mapping/aerial-photo-photogrammetric-products/digital-orthophoto.html>
- HK Map Service open-data information:
  <https://www.hkmapservice.gov.hk/OneStopSystem/faqDownloadOpenDigitalMaps>
- CSDI portal:
  <https://portal.csdi.gov.hk/csdi-webpage/>
- 3D Visualisation Map (individualised models):
  <https://portal.csdi.gov.hk/csdi-webpage/dataset/landsd_rcd_1671676915450_88604>
- 3D Visualisation Map (non-textured models):
  <https://portal.csdi.gov.hk/csdi-webpage/dataset/landsd_rcd_1742809441342_98380>
- 3D Spatial Data API:
  <https://portal.csdi.gov.hk/csdi-webpage/apidoc/3d-spatial-data-api>

When Lands Department data is used in an output, preserve the provider
attribution, copyright notice, logo requirements, and any dataset-specific
licence conditions. Do not assume that a web map tile may be redistributed
merely because it can be viewed or downloaded.

The Lands Department 3D Spatial Data API documents Cesium 3D Tiles in WGS84
and requires an API key obtained from the Lands Department. The published
dataset pages confirm territory-wide 3D building, infrastructure, terrain,
and (for the individualised model set) texture data. They do not by
themselves confirm that FBX, OBJ, IFC, OSGB, or indoor-network downloads are
available. Do not describe or build against those formats unless a separate
official dataset page and licence confirms them.

## Google imagery

Google Maps and Google Earth imagery is not included in this repository or in
release archives. Do not commit screenshots, downloaded tiles, or textures
derived from Google imagery unless the applicable licence explicitly permits
the intended use and redistribution.

Google Maps Platform can be used as a private, live authoring/reference
service only when an appropriately configured Google Cloud project, API key,
billing account, and attribution are provided. Its map tiles, Street View,
satellite imagery, and other rendered content must not be downloaded and
converted into OMSI scenery or texture assets under the standard Maps
Platform terms. The generator therefore does not depend on Google APIs and
does not store Google responses.

- Maps Platform: <https://mapsplatform.google.com/>
- Terms: <https://cloud.google.com/maps-platform/terms/>
- Map Tiles policies: <https://developers.google.com/maps/documentation/tile/policies>

## Project-authored textures

Textures created by this project should identify their source in the
corresponding asset notes and should not contain unlicensed logos, trademarks,
or copied imagery.
