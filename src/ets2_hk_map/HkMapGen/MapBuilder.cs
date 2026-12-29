using System.IO.Compression;
using System.Numerics;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using TruckLib;
using TruckLib.HashFs;
using TruckLib.Models;
using TruckLib.Models.Ppd;
using TruckLib.ScsMap;

namespace HkMapGen;

internal static class MapBuilder
{
    private const string MapName = "hk_tsingyi";
    private const string CountryUnit = "hongkong";
    private const string CityUnit = "tsingyi";
    private const string ModVersion = "0.2.0";

    private sealed class TsingYiDataset
    {
        public string? map_name { get; set; }
        public double[]? bounds_wgs84 { get; set; }
        public double[]? origin_wgs84 { get; set; }
        public CityAnchor? city_anchor { get; set; }
        public List<CityDef>? cities { get; set; }
        public List<RoadChain>? roads { get; set; }
        public List<BusStopPoint>? bus_stops { get; set; }
    }

    private sealed class CityDef
    {
        public string unit { get; set; } = "";
        public string name { get; set; } = "";
        public int population { get; set; } = 100000;
        public float x { get; set; }
        public float y { get; set; }
        public float z { get; set; }
    }

    private sealed class CityAnchor
    {
        public string? name { get; set; }
        public float x { get; set; }
        public float y { get; set; }
        public float z { get; set; }
    }

    private sealed class RoadChain
    {
        public long osm_way_id { get; set; }
        public string highway { get; set; } = "";
        public bool oneway { get; set; }
        public int lanes { get; set; }
        public bool bridge { get; set; }
        public int layer { get; set; }
        public string? name { get; set; }
        public string? @ref { get; set; }
        public double length_m { get; set; }
        public List<RoadPoint> nodes { get; set; } = [];
    }

    private sealed class RoadPoint
    {
        public long? osm_node { get; set; }
        public float x { get; set; }
        public float y { get; set; }
        public float z { get; set; }
    }

    private sealed class BusStopPoint
    {
        public long osm_id { get; set; }
        public string? name { get; set; }
        public float x { get; set; }
        public float z { get; set; }
    }

    public static int Build(string dataPath, string outModDir, string gameDir)
    {
        var json = File.ReadAllText(dataPath, Encoding.UTF8);
        var dataset = JsonSerializer.Deserialize<TsingYiDataset>(json)
            ?? throw new InvalidDataException($"Could not deserialize {dataPath}");
        if (dataset.roads is null || dataset.roads.Count == 0 || dataset.city_anchor is null)
            throw new InvalidDataException("Dataset is missing roads or city_anchor.");

        // 1. Validate stock ETS2 defs directly from the installed def.scs
        var defPath = Path.Combine(gameDir, "def.scs");
        var validRoadLooks = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var usedCountryIds = new HashSet<int>();
        string baseMapVersion = "unknown";
        var verPath = Path.Combine(gameDir, "version.scs");
        if (File.Exists(verPath))
        {
            using var verFs = HashFsReader.Open(verPath);
            if (verFs.FileExists("/version.sii"))
            {
                var vt = Program.ReadText(verFs, "/version.sii");
                var vm = Regex.Match(vt, @"version:\s*""([^""]+)""");
                if (vm.Success) baseMapVersion = vm.Groups[1].Value;
            }
        }

        using (var defFs = HashFsReader.Open(defPath))
        {
            foreach (var rp in new[] { "/def/world/road_look.template.sii", "/def/world/road_look.sii" })
            {
                if (!defFs.FileExists(rp)) continue;
                var txt = Program.ReadText(defFs, rp);
                foreach (Match m in Regex.Matches(txt, @"road_look\s*:\s*road\.([^\s{]+)"))
                    validRoadLooks.Add(m.Groups[1].Value);
            }
            if (defFs.DirectoryExists("/def/country"))
            {
                foreach (var f in defFs.GetDirectoryListing("/def/country").Files.Where(f => f.EndsWith(".sui")))
                {
                    var fp = f.StartsWith('/') ? f : $"/def/country/{f}";
                    var txt = Program.ReadText(defFs, fp);
                    var cm = Regex.Match(txt, @"country_id:\s*(\d+)");
                    if (cm.Success && int.TryParse(cm.Groups[1].Value, out var cid))
                        usedCountryIds.Add(cid);
                }
            }
        }

        byte hkCountryId = 200;
        while (usedCountryIds.Contains(hkCountryId) && hkCountryId < 254)
            hkCountryId++;
        if (usedCountryIds.Contains(hkCountryId))
            throw new InvalidOperationException("No free country_id available.");

        // Pick verified stock road looks (without "road." prefix)
        var chosenLooks = new Dictionary<string, string>
        {
            ["hw_ow_3"] = RequireLook(validRoadLooks, "ger16"),
            ["hw_ow_2"] = RequireLook(validRoadLooks, "ger13"),
            ["hw_ow_1"] = RequireLook(validRoadLooks, "ger5"),
            ["ramp_ow_1"] = RequireLook(validRoadLooks, "ger2"),
            ["hw_tw_3"] = RequireLook(validRoadLooks, "ger14"),
            ["hw_tw_2"] = RequireLook(validRoadLooks, "ger11"),
            ["city_ow_2"] = RequireLook(validRoadLooks, "ger9"),
            ["city_tw_2"] = RequireLook(validRoadLooks, "ger7"),
            ["city_tw_1"] = RequireLook(validRoadLooks, "ger1"),
            ["narrow_tw_1"] = RequireLook(validRoadLooks, "ger1"),
        };

        Console.WriteLine($"ETS2 version: {baseMapVersion}; free country_id={hkCountryId}; stock road_looks loaded={validRoadLooks.Count}");
        Console.WriteLine($"Road looks verified: {string.Join(", ", chosenLooks.Select(kv => $"{kv.Key}={kv.Value}"))}");

        // 2. Construct 1:1 standalone map in TruckLib (format 907 = ETS2 1.59-1.62)
        var map = new Map
        {
            NormalScale = 1f,
            CityScale = 1f,
            EuropeMapUiCorrections = false,
            StartPosition = new Vector3(dataset.city_anchor.x, dataset.city_anchor.y + 18f, dataset.city_anchor.z),
        };

        var sectors = new HashSet<SectorCoordinate>();
        void EnsureSector(Vector3 pos)
        {
            var sx = (short)MathF.Floor(pos.X / Map.SectorSize);
            var sz = (short)MathF.Floor(pos.Z / Map.SectorSize);
            var coord = new SectorCoordinate(sx, sz);
            if (sectors.Add(coord))
                map.AddSector(coord);
        }

        var lookCounts = new Dictionary<string, int>();
        int chainsBuilt = 0;
        int chainsSkipped = 0;
        int segmentsBuilt = 0;
        int bridgeChains = 0;
        float minX = float.MaxValue, maxX = float.MinValue;
        float minY = float.MaxValue, maxY = float.MinValue;
        float minZ = float.MaxValue, maxZ = float.MinValue;

        foreach (var chain in dataset.roads)
        {
            var pts = FilterPoints(chain.nodes, minStepM: 4.5f, maxStepM: 900f);
            if (pts.Count < 2)
            {
                chainsSkipped++;
                continue;
            }

            var look = SelectRoadLook(chain, chosenLooks);
            float terrainSize = chain.bridge ? 0f : 10f;
            if (chain.bridge) bridgeChains++;

            Road road = Road.Add(map, pts[0], pts[1], look, terrainSize, terrainSize);
            ConfigureRoad(road, chain.bridge, hkCountryId);
            EnsureSector(pts[0]);
            EnsureSector(pts[1]);
            segmentsBuilt++;

            for (int i = 2; i < pts.Count; i++)
            {
                road = road.Append(pts[i]);
                ConfigureRoad(road, chain.bridge, hkCountryId);
                EnsureSector(pts[i]);
                segmentsBuilt++;
            }

            foreach (var p in pts)
            {
                if (p.X < minX) minX = p.X;
                if (p.X > maxX) maxX = p.X;
                if (p.Y < minY) minY = p.Y;
                if (p.Y > maxY) maxY = p.Y;
                if (p.Z < minZ) minZ = p.Z;
                if (p.Z > maxZ) maxZ = p.Z;
            }

            lookCounts[look] = lookCounts.GetValueOrDefault(look) + 1;
            chainsBuilt++;
        }

        var mapName = string.IsNullOrWhiteSpace(dataset.map_name) ? MapName : dataset.map_name!;
        var isFullMap = mapName != MapName;
        var modVersion = isFullMap ? "0.2.0" : ModVersion;
        var scsFileName = isFullMap ? "HK_Full_Backbone_ETS2_Map_v0.2.scs" : "HK_TsingYi_ETS2_Map_v0.2.scs";
        var displayName = isFullMap
            ? "Hong Kong Full Backbone 1:1 (ETS2 Prototype)"
            : "Hong Kong Tsing Yi 1:1 (ETS2 Prototype)";
        var cities = (dataset.cities is { Count: > 0 })
            ? dataset.cities
            : new List<CityDef> { new() { unit = CityUnit, name = "Tsing Yi", population = 190000, x = 0f, y = 10f, z = 0f } };
        var hubCityUnit = cities.Any(c => c.unit == CityUnit) ? CityUnit : cities[0].unit;

        // Add CityArea(s) so UI map labels every Hong Kong district and assigns Hong Kong LHT zone
        var cityPos = new Vector3(dataset.city_anchor.x, dataset.city_anchor.y, dataset.city_anchor.z);
        EnsureSector(cityPos);
        foreach (var city in cities)
        {
            float w = isFullMap ? 2600f : 4400f;
            float h = isFullMap ? 2600f : 5200f;
            var cityArea = CityArea.Add(map, new Vector3(city.x, MathF.Max(5f, city.y), city.z), city.unit, w, h);
            cityArea.ShowInUi = true;
            cityArea.TriggerVisit = true;
            EnsureSector(cityArea.Node.Position);
        }

        // Place starter hub prefabs from installed base.scs (garage, UK LHT bus station, Scania/Volvo/MAN dealers)
        // on a clear flat pad near Tsing Yi, plus district bus stations (and regional garages) across hk_full.
        var allRoadPts = dataset.roads.SelectMany(r => r.nodes).Select(n => new Vector2(n.x, n.z)).ToList();
        var starterHubSpecs = new (string Label, string Unit, string PpdPath, string PmdPath, Vector3 Offset)[]
        {
            ("garage", "43002", "/prefab/garage_player/garage_small_01.ppd", "/prefab/garage_player/garage_small_01.pmd", new Vector3(0f, 0f, 0f)),
            ("bus_station", "1bus", "/prefab2/bus_station/type_01/bus_station_01_bus.ppd", "/prefab2/bus_station/type_01/bus_station_01_bus.pmd", new Vector3(140f, 0f, 0f)),
            ("scania_dealer", "dealer16", "/prefab2/truck_dealer/scania/scania_truck_dealer_small.ppd", "/prefab2/truck_dealer/scania/scania_truck_dealer_small.pmd", new Vector3(280f, 0f, 0f)),
            ("volvo_dealer", "dealer20", "/prefab2/truck_dealer/volvo/volvo_truck_dealer_small.ppd", "/prefab2/truck_dealer/volvo/volvo_truck_dealer_small.pmd", new Vector3(0f, 0f, 160f)),
            ("man_dealer", "dealer12", "/prefab2/truck_dealer/man/man_truck_dealer_small.ppd", "/prefab2/truck_dealer/man/man_truck_dealer_small.pmd", new Vector3(140f, 0f, 160f)),
        };
        var regionalGarageCities = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "central", "tsimshatsui", "shatin", "tuenmun", "airport"
        };

        float starterStreetY = ComputeStreetElevation(dataset.roads, new Vector2(cityPos.X, cityPos.Z), 15f);
        var hubAnchor = new Vector3(cityPos.X, MathF.Min(starterStreetY, 35f), cityPos.Z);
        map.StartPosition = new Vector3(hubAnchor.X, hubAnchor.Y + 18f, hubAnchor.Z);

        var occupiedPads = new List<(float xMin, float xMax, float zMin, float zMax)>();
        var hubBase = FindClearPad(hubAnchor, allRoadPts, occupiedPads, width: 380f, depth: 260f);
        var placedPrefabs = new List<object>();
        var prefabCache = new Dictionary<string, (PrefabDescriptor Ppd, TruckLib.Models.Model Model)>();
        int garagesPlaced = 0;
        int busStopsPlaced = 0;
        int dealersPlaced = 0;
        int expectedPrefabs = 0;

        using (var baseFs = HashFsReader.Open(Path.Combine(gameDir, "base.scs")))
        {
            (PrefabDescriptor Ppd, TruckLib.Models.Model Model) LoadPrefabAsset(string ppdPath, string pmdPath)
            {
                if (!prefabCache.TryGetValue(ppdPath, out var cached))
                {
                    if (!baseFs.FileExists(ppdPath) || !baseFs.FileExists(pmdPath))
                        throw new FileNotFoundException($"Missing stock prefab asset in base.scs: {ppdPath}");
                    cached = (PrefabDescriptor.Open(ppdPath, baseFs), TruckLib.Models.Model.Open(pmdPath, baseFs));
                    prefabCache[ppdPath] = cached;
                }
                return cached;
            }

            void PlaceStockPrefab(string label, string cityUnit, string unit, string ppdPath, string pmdPath, Vector3 pos)
            {
                var (ppd, model) = LoadPrefabAsset(ppdPath, pmdPath);
                EnsureSector(pos);
                var pf = Prefab.Add(map, pos, unit, ppd, model, Quaternion.Identity);
                pf.LeftHandTraffic = true;
                pf.ShowInUiMap = true;
                if (model.Variants.Count > 0)
                    pf.Variant = model.Variants[0].Name;
                if (model.Looks.Count > 0)
                    pf.Look = model.Looks[0].Name;

                foreach (var slave in pf.SlaveItems)
                {
                    if (slave is Garage g)
                    {
                        g.CityName = cityUnit;
                        if (!g.IsBuyPoint) garagesPlaced++;
                    }
                    else if (slave is BusStop bs)
                    {
                        bs.CityName = cityUnit;
                        busStopsPlaced++;
                    }
                    else if (slave is Service svc && svc.ServiceType == ServiceType.TruckDealer)
                    {
                        dealersPlaced++;
                    }
                }

                // Connect a 25m approach stub to node 0 if unoccupied
                if (pf.Nodes.Count > 0 && pf.Nodes[0].BackwardItem is null)
                {
                    var stubEnd = pf.Nodes[0].Position + new Vector3(0f, 0f, 25f);
                    var stub = pf.AppendRoad(0, stubEnd, chosenLooks["city_tw_1"], 6f, 6f);
                    ConfigureRoad(stub, false, hkCountryId);
                    EnsureSector(stubEnd);
                    segmentsBuilt++;
                }

                foreach (var n in pf.Nodes)
                    EnsureSector(n.Position);

                expectedPrefabs++;
                placedPrefabs.Add(new
                {
                    label,
                    city = cityUnit,
                    unit = $"prefab.{unit}",
                    variant = pf.Variant.ToString(),
                    look = pf.Look.ToString(),
                    x = pos.X,
                    y = pos.Y,
                    z = pos.Z,
                    slave_count = pf.SlaveItems.Count
                });
            }

            foreach (var spec in starterHubSpecs)
            {
                PlaceStockPrefab(spec.Label, hubCityUnit, spec.Unit, spec.PpdPath, spec.PmdPath, hubBase + spec.Offset);
            }

            if (isFullMap)
            {
                foreach (var city in cities)
                {
                    if (string.Equals(city.unit, hubCityUnit, StringComparison.OrdinalIgnoreCase))
                        continue;

                    float cityY = ComputeStreetElevation(dataset.roads, new Vector2(city.x, city.z), city.y);
                    var cityAnchorPos = new Vector3(city.x, cityY, city.z);
                    bool addGarage = regionalGarageCities.Contains(city.unit);
                    float padW = addGarage ? 240f : 110f;
                    var padOrigin = FindClearPad(cityAnchorPos, allRoadPts, occupiedPads, width: padW, depth: 120f);

                    if (addGarage)
                    {
                        PlaceStockPrefab(
                            $"garage_{city.unit}",
                            city.unit,
                            "43002",
                            "/prefab/garage_player/garage_small_01.ppd",
                            "/prefab/garage_player/garage_small_01.pmd",
                            padOrigin);
                        PlaceStockPrefab(
                            $"bus_station_{city.unit}",
                            city.unit,
                            "1bus",
                            "/prefab2/bus_station/type_01/bus_station_01_bus.ppd",
                            "/prefab2/bus_station/type_01/bus_station_01_bus.pmd",
                            padOrigin + new Vector3(140f, 0f, 0f));
                    }
                    else
                    {
                        PlaceStockPrefab(
                            $"bus_station_{city.unit}",
                            city.unit,
                            "1bus",
                            "/prefab2/bus_station/type_01/bus_station_01_bus.ppd",
                            "/prefab2/bus_station/type_01/bus_station_01_bus.pmd",
                            padOrigin);
                    }
                }
            }
        }

        // Stamp all nodes with Hong Kong country ID for left-hand traffic enforcement
        foreach (var node in map.Nodes.Values)
        {
            node.ForwardCountry = hkCountryId;
            node.BackwardCountry = hkCountryId;
        }

        // 3. Stage mod directory cleanly
        Directory.CreateDirectory(outModDir);
        var stageDir = Path.Combine(outModDir, "mod_staging");
        if (Directory.Exists(stageDir))
            Directory.Delete(stageDir, recursive: true);
        var mapDir = Path.Combine(stageDir, "map");
        var defCountryDir = Path.Combine(stageDir, "def", "country");
        var defCityDir = Path.Combine(stageDir, "def", "city");
        Directory.CreateDirectory(mapDir);
        Directory.CreateDirectory(defCountryDir);
        Directory.CreateDirectory(defCityDir);

        map.Save(mapDir, mapName, cleanSectorDirectory: true);

        // Write manifest, description, country (LHT!), cities
        File.WriteAllText(Path.Combine(stageDir, "manifest.sii"),
$@"SiiNunit
{{
mod_package : .{mapName}_map
{{
	package_version: ""{modVersion}""
	display_name: ""{displayName}""
	author: ""Local OSM/Skadi generator (TruckLib 0.5.4)""
	category[]: ""map""
	description_file: ""mod_description.txt""
}}
}}
", new UTF8Encoding(false));

        File.WriteAllText(Path.Combine(stageDir, "mod_description.txt"),
$@"Standalone 1:1 Hong Kong ({mapName}) map prototype generated from cached OpenStreetMap (ODbL) and AWS Skadi elevation tiles.
Target game: ETS2 {baseMapVersion} (map format 907, left-hand traffic).
Status: Development road & elevation prototype. Run Map > Recompute map (F8) in ETS2 Map Editor before authoring prefabs, intersections, buildings, and additional bus stations.
Runtime driving and Coach Mode boarding have not yet been verified in-game.
", new UTF8Encoding(false));

        File.WriteAllText(Path.Combine(stageDir, "def", "country.hongkong.sii"),
$@"SiiNunit
{{
@include ""country/{CountryUnit}.sui""
}}
", new UTF8Encoding(false));

        File.WriteAllText(Path.Combine(defCountryDir, $"{CountryUnit}.sui"),
$@"country_data : country.data.{CountryUnit}
{{
	country_id: {hkCountryId}

	name: ""Hong Kong""
	name_localized: ""Hong Kong""
	country_code: ""HK""
	iso_country_code: hkg

	pos: (0, 0, 0)

	fuel_price: 2.65

	lights_mandatory: false
	imperial_units: false
	leftside_traffic: true
	trailer_standalone: false
	driving_tired_offence: false

	time_zone: 480
	time_zone_name: ""HKT""

	mass_limit_per_axle_count[]: 18000
	mass_limit_per_axle_count[]: 26000
	mass_limit_per_axle_count[]: 38000
	mass_limit_per_axle_count[]: 40000
	mass_limit_per_axle_count[]: 44000
}}
", new UTF8Encoding(false));

        var cityIncludes = string.Join("\n", cities.Select(c => $"@include \"city/{c.unit}.sui\""));
        File.WriteAllText(Path.Combine(stageDir, "def", "city.hongkong.sii"),
$@"SiiNunit
{{
{cityIncludes}
}}
", new UTF8Encoding(false));

        foreach (var c in cities)
        {
            File.WriteAllText(Path.Combine(defCityDir, $"{c.unit}.sui"),
$@"city_data : city.{c.unit}
{{
	city_name: ""{c.name}""
	city_name_localized: ""{c.name}""
	country: {CountryUnit}
	population: {c.population}

	map_x_offsets[]: 0
	map_x_offsets[]: 0
	map_x_offsets[]: 0
	map_x_offsets[]: 0
	map_x_offsets[]: 0
	map_x_offsets[]: 0
	map_x_offsets[]: 0
	map_x_offsets[]: 0

	map_y_offsets[]: 0
	map_y_offsets[]: 0
	map_y_offsets[]: 0
	map_y_offsets[]: 0
	map_y_offsets[]: 0
	map_y_offsets[]: 0
	map_y_offsets[]: 0
	map_y_offsets[]: 0

	vehicle_brands[]: ""scania""
	vehicle_brands[]: ""volvo""
	vehicle_brands[]: ""man""
}}
", new UTF8Encoding(false));
        }

        // 4. Round-trip binary verification via TruckLib.Map.Open
        var mbdPath = Path.Combine(mapDir, $"{mapName}.mbd");
        var headerBytes = File.ReadAllBytes(mbdPath);
        uint coreVersion = BitConverter.ToUInt32(headerBytes, 0);
        if (coreVersion != 907)
            throw new InvalidDataException($"Unexpected CoreMapVersion {coreVersion} (expected 907).");

        var reloaded = Map.Open(mbdPath);
        var reloadedRoads = reloaded.MapItems.Values.OfType<Road>().ToList();
        var reloadedCities = reloaded.MapItems.Values.OfType<CityArea>().ToList();
        var reloadedPrefabs = reloaded.MapItems.Values.OfType<Prefab>().ToList();
        var reloadedGarages = reloaded.MapItems.Values.OfType<Garage>().Where(g => !g.IsBuyPoint).ToList();
        var reloadedBusStops = reloaded.MapItems.Values.OfType<BusStop>().ToList();
        var reloadedDealers = reloaded.MapItems.Values.OfType<Service>().Where(s => s.ServiceType == ServiceType.TruckDealer).ToList();
        if (reloadedRoads.Count != segmentsBuilt)
            throw new InvalidDataException($"Round-trip road count mismatch: {reloadedRoads.Count} vs {segmentsBuilt}");
        if (reloadedCities.Count != cities.Count)
            throw new InvalidDataException($"Round-trip CityArea count mismatch: {reloadedCities.Count} vs {cities.Count}");
        if (reloadedPrefabs.Count != expectedPrefabs)
            throw new InvalidDataException($"Round-trip prefab count mismatch: {reloadedPrefabs.Count} vs {expectedPrefabs}");
        if (reloadedGarages.Count != garagesPlaced || reloadedBusStops.Count != busStopsPlaced || reloadedDealers.Count != dealersPlaced)
            throw new InvalidDataException($"Hub slave count mismatch after round-trip: garages={reloadedGarages.Count}/{garagesPlaced}, busStops={reloadedBusStops.Count}/{busStopsPlaced}, dealers={reloadedDealers.Count}/{dealersPlaced}");
        var busStopCities = new HashSet<string>(reloadedBusStops.Select(b => b.CityName.ToString()), StringComparer.OrdinalIgnoreCase);
        foreach (var city in cities)
        {
            if (!busStopCities.Contains(city.unit))
                throw new InvalidDataException($"Missing BusStop for district '{city.unit}' after round-trip.");
        }
        foreach (var r in reloadedRoads)
        {
            if (!validRoadLooks.Contains(r.RoadType.ToString()))
                throw new InvalidDataException($"Invalid road look token after round-trip: {r.RoadType}");
            if (!r.LeftHandTraffic)
                throw new InvalidDataException("Road lost LeftHandTraffic flag after round-trip.");
            if (string.IsNullOrEmpty(r.Right.Variant.ToString()) || string.IsNullOrEmpty(r.Right.Look.ToString()))
                throw new InvalidDataException($"Road {r.RoadType} missing Right Variant/Look after round-trip.");
            if (!float.IsFinite(r.Node.Position.X) || !float.IsFinite(r.Node.Position.Y) || !float.IsFinite(r.Node.Position.Z))
                throw new InvalidDataException("Non-finite node coordinate detected.");
        }

        // 5. Package as uncompressed ZIP (.scs) for maximum ETS2/Map Editor compatibility
        var scsPath = Path.Combine(outModDir, scsFileName);
        var tmpScs = scsPath + ".tmp";
        if (File.Exists(tmpScs)) File.Delete(tmpScs);
        using (var zip = ZipFile.Open(tmpScs, ZipArchiveMode.Create))
        {
            foreach (var file in Directory.GetFiles(stageDir, "*", SearchOption.AllDirectories).Order())
            {
                var rel = Path.GetRelativePath(stageDir, file).Replace('\\', '/');
                zip.CreateEntryFromFile(file, rel, CompressionLevel.NoCompression);
            }
        }
        File.Move(tmpScs, scsPath, overwrite: true);

        var sectorFiles = Directory.GetFiles(Path.Combine(mapDir, mapName)).Length;
        var report = new
        {
            package = scsPath,
            package_bytes = new FileInfo(scsPath).Length,
            mod_version = modVersion,
            map_name = mapName,
            target_ets2_version = baseMapVersion,
            core_map_version = coreVersion,
            scale = 1,
            country_unit = CountryUnit,
            country_id = hkCountryId,
            left_hand_traffic = true,
            city_units = cities.Select(c => c.unit).ToList(),
            sectors = sectors.Count,
            sector_files = sectorFiles,
            chains_built = chainsBuilt,
            chains_skipped = chainsSkipped,
            bridge_chains = bridgeChains,
            road_segments = segmentsBuilt,
            total_nodes = reloaded.Nodes.Count,
            hub_city = hubCityUnit,
            hub_origin = new { x = hubBase.X, y = hubBase.Y, z = hubBase.Z },
            hub_prefabs = placedPrefabs,
            hub_counts = new { garages = reloadedGarages.Count, bus_stops = reloadedBusStops.Count, dealers = reloadedDealers.Count },
            road_look_counts = lookCounts,
            bounds_m = new { minX, maxX, minY, maxY, minZ, maxZ },
            roundtrip_verified = true,
            stock_road_looks_verified = true,
            runtime_verified = false,
            notes = new[]
            {
                "Generated from cached OSM (ODbL) and AWS Skadi elevation tiles.",
                isFullMap
                    ? $"Includes starter hub at {hubCityUnit} (garage, bus station, Scania/Volvo/MAN dealers) plus BusStation spawns across all {cities.Count} HK districts and {garagesPlaced} regional garages on clear pads (not yet snapped into the OSM road graph)."
                    : $"Includes 5 stock base.scs hub prefabs on a clear pad near {hubCityUnit} (garage, bus station with BusStation spawn, Scania/Volvo/MAN dealers) not yet snapped into the OSM road graph.",
                "Tunnels omitted; OSM intersections are un-prefabbed road nodes meeting at shared coordinates.",
                $"Open in ETS2 Map Editor (-edit {mapName}) and run Map > Recompute map (F8) to build bounding boxes and verify visuals.",
                "Not yet tested inside ETS2 runtime or Coach Mode."
            }
        };
        var reportPath = Path.Combine(outModDir, $"{mapName.ToUpperInvariant()}_BUILD_REPORT.json");
        File.WriteAllText(reportPath, JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }) + "\n", Encoding.UTF8);
        Console.WriteLine(JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    private static List<Vector3> FilterPoints(List<RoadPoint> nodes, float minStepM, float maxStepM)
    {
        var result = new List<Vector3>(nodes.Count);
        foreach (var n in nodes)
        {
            var v = new Vector3(n.x, n.y, n.z);
            if (result.Count == 0)
            {
                result.Add(v);
                continue;
            }
            var dist = Vector3.Distance(result[^1], v);
            if (dist < minStepM)
                continue;
            if (dist > maxStepM)
            {
                int steps = (int)MathF.Ceiling(dist / maxStepM);
                var prev = result[^1];
                for (int s = 1; s < steps; s++)
                    result.Add(Vector3.Lerp(prev, v, s / (float)steps));
            }
            result.Add(v);
        }
        // Keep exact endpoint if it wasn't too close
        if (nodes.Count >= 2)
        {
            var last = new Vector3(nodes[^1].x, nodes[^1].y, nodes[^1].z);
            if (result.Count == 1 && Vector3.Distance(result[0], last) >= 4.0f)
                result.Add(last);
            else if (result.Count >= 2 && Vector3.Distance(result[^1], last) > 0.1f && Vector3.Distance(result[^2], last) >= 4.0f)
                result[^1] = last;
        }
        return result;
    }

    private static string SelectRoadLook(RoadChain chain, Dictionary<string, string> looks)
    {
        var hw = chain.highway;
        bool isLink = hw.EndsWith("_link");
        bool isHw = hw is "motorway" or "trunk";
        if (isLink)
            return chain.oneway ? (chain.lanes >= 2 ? looks["hw_ow_2"] : looks["ramp_ow_1"]) : looks["city_tw_1"];
        if (isHw)
        {
            if (chain.oneway)
                return chain.lanes >= 3 ? looks["hw_ow_3"] : chain.lanes == 2 ? looks["hw_ow_2"] : looks["hw_ow_1"];
            return chain.lanes >= 6 ? looks["hw_tw_3"] : chain.lanes >= 4 ? looks["hw_tw_2"] : looks["city_tw_1"];
        }
        if (hw is "primary" or "secondary" or "tertiary")
        {
            if (chain.oneway)
                return chain.lanes >= 3 ? looks["hw_ow_3"] : chain.lanes == 2 ? looks["city_ow_2"] : looks["hw_ow_1"];
            return chain.lanes >= 4 ? looks["city_tw_2"] : looks["city_tw_1"];
        }
        return chain.oneway ? looks["hw_ow_1"] : looks["narrow_tw_1"];
    }

    // Verified directly from installed ETS2 1.62.4.2 base_map.scs sectors via `inspect-sample`.
    private static readonly Dictionary<string, (string LVar, string LLook, string RVar, string RLook, string Mat)> RoadStyleDefaults = new()
    {
        ["ger1"]  = ("default", "ger_1", "broken_de",   "ger_1", "0"),
        ["ger7"]  = ("city",    "ger_1", "city",        "ger_1", "0"),
        ["ger11"] = ("default", "ger_3", "default",     "ger_3", "0"),
        ["ger14"] = ("default", "ger_1", "default",     "ger_1", "0"),
        ["ger9"]  = ("",        "",      "default",     "ger_1", "0"),
        ["ger13"] = ("",        "",      "default",     "ger_3", "0"),
        ["ger16"] = ("",        "",      "default",     "ger_1", "0"),
        ["ger2"]  = ("",        "",      "it_lin",      "ger_3", "0"),
        ["ger5"]  = ("",        "",      "it_no_lanes", "ger_4", "0"),
    };

    private static void ConfigureRoad(Road road, bool bridge, byte countryId)
    {
        road.Resolution = RoadResolution.Normal;
        road.LeftHandTraffic = true;
        road.ShowInUiMap = true;
        road.AiVehicles = true;
        road.Collision = true;
        road.Boundary = !bridge;
        road.ViewDistance = 950;
        if (RoadStyleDefaults.TryGetValue(road.RoadType.ToString(), out var st))
        {
            if (st.LVar.Length > 0) road.Left.Variant = st.LVar;
            if (st.LLook.Length > 0) road.Left.Look = st.LLook;
            if (st.RVar.Length > 0) road.Right.Variant = st.RVar;
            if (st.RLook.Length > 0) road.Right.Look = st.RLook;
            road.Material = st.Mat;
        }
        road.Node.ForwardCountry = countryId;
        road.Node.BackwardCountry = countryId;
        road.ForwardNode.ForwardCountry = countryId;
        road.ForwardNode.BackwardCountry = countryId;
    }

    private static float ComputeStreetElevation(List<RoadChain> roads, Vector2 center, float fallbackY)
    {
        // Use the median nearby road elevation rather than raw Skadi DSM pixels
        // (high-rise towers can bias Skadi radar heights >100m above street level).
        var nearbyYs = roads.SelectMany(r => r.nodes)
            .Where(n => Vector2.Distance(new Vector2(n.x, n.z), center) <= 800f)
            .Select(n => n.y)
            .OrderBy(y => y)
            .ToList();
        float streetY = nearbyYs.Count > 0 ? nearbyYs[nearbyYs.Count / 2] : fallbackY;
        return MathF.Max(4f, MathF.Min(streetY, 40f));
    }

    private static Vector3 FindClearPad(
        Vector3 anchor,
        List<Vector2> roadPts,
        List<(float xMin, float xMax, float zMin, float zMax)> occupiedPads,
        float width,
        float depth)
    {
        var dirs = new[]
        {
            (1f, 0f), (1f, -1f), (0f, -1f), (-1f, -1f),
            (-1f, 0f), (-1f, 1f), (0f, 1f), (1f, 1f),
        };
        for (float radius = 160f; radius <= 3600f; radius += 180f)
        {
            foreach (var dir in dirs)
            {
                var origin = new Vector3(anchor.X + dir.Item1 * radius, MathF.Max(4f, anchor.Y), anchor.Z + dir.Item2 * radius);
                float xMin = origin.X - 45f, xMax = origin.X + width - 45f;
                float zMin = origin.Z - 45f, zMax = origin.Z + depth - 45f;

                bool overlapsPad = false;
                foreach (var pad in occupiedPads)
                {
                    if (xMax >= pad.xMin && xMin <= pad.xMax && zMax >= pad.zMin && zMin <= pad.zMax)
                    {
                        overlapsPad = true;
                        break;
                    }
                }
                if (overlapsPad) continue;

                bool blocked = false;
                foreach (var p in roadPts)
                {
                    if (p.X >= xMin && p.X <= xMax && p.Y >= zMin && p.Y <= zMax)
                    {
                        blocked = true;
                        break;
                    }
                }
                if (!blocked)
                {
                    occupiedPads.Add((xMin - 20f, xMax + 20f, zMin - 20f, zMax + 20f));
                    return origin;
                }
            }
        }
        var fallback = new Vector3(anchor.X + 2700f, MathF.Max(4f, anchor.Y), anchor.Z - 1800f);
        occupiedPads.Add((fallback.X - 65f, fallback.X + width - 25f, fallback.Z - 65f, fallback.Z + depth - 25f));
        return fallback;
    }

    private static string RequireLook(HashSet<string> valid, string look)
    {
        if (!valid.Contains(look))
            throw new InvalidDataException($"Stock road_look 'road.{look}' not found in def.scs");
        return look;
    }
}
