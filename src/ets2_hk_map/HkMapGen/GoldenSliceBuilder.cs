using System.IO.Compression;
using System.Numerics;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using TruckLib;
using TruckLib.HashFs;
using TruckLib.Models.Ppd;
using TruckLib.ScsMap;

namespace HkMapGen;

internal static class GoldenSliceBuilder
{
    private const string MapName = "hk_tsingyi";
    private const string CountryUnit = "hongkong";
    private const string CityUnit = "tsingyi";
    private const string ModVersion = "0.3.1";

    private sealed class Dataset
    {
        public string? map_name { get; set; }
        public CityAnchor? city_anchor { get; set; }
        public List<RoadChain>? roads { get; set; }
        public List<BusStopPoint>? bus_stops { get; set; }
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

    public static int Build(string dataPath, string outModDir, string gameDir)
    {
        var dataset = JsonSerializer.Deserialize<Dataset>(File.ReadAllText(dataPath, Encoding.UTF8))
            ?? throw new InvalidDataException($"Could not deserialize {dataPath}");
        if (dataset.roads is null || dataset.roads.Count == 0 || dataset.city_anchor is null)
            throw new InvalidDataException("Dataset is missing roads or city_anchor.");

        // 1. Validate stock ETS2 version, road looks, water material, and free country_id
        string baseMapVersion = "unknown";
        var validRoadLooks = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var usedCountryIds = new HashSet<int>();
        bool hasCalmWater = false;

        var verPath = Path.Combine(gameDir, "version.scs");
        if (File.Exists(verPath))
        {
            using var verFs = HashFsReader.Open(verPath);
            if (verFs.FileExists("/version.sii"))
            {
                var vm = Regex.Match(Program.ReadText(verFs, "/version.sii"), @"version:\s*""([^""]+)""");
                if (vm.Success) baseMapVersion = vm.Groups[1].Value;
            }
        }

        using (var defFs = HashFsReader.Open(Path.Combine(gameDir, "def.scs")))
        {
            foreach (var rp in new[] { "/def/world/road_look.template.sii", "/def/world/road_look.sii" })
            {
                if (!defFs.FileExists(rp)) continue;
                foreach (Match m in Regex.Matches(Program.ReadText(defFs, rp), @"road_look\s*:\s*road\.([^\s{]+)"))
                    validRoadLooks.Add(m.Groups[1].Value);
            }
            if (defFs.DirectoryExists("/def/country"))
            {
                foreach (var f in defFs.GetDirectoryListing("/def/country").Files.Where(f => f.EndsWith(".sui")))
                {
                    var fp = f.StartsWith('/') ? f : $"/def/country/{f}";
                    var cm = Regex.Match(Program.ReadText(defFs, fp), @"country_id:\s*(\d+)");
                    if (cm.Success && int.TryParse(cm.Groups[1].Value, out var cid))
                        usedCountryIds.Add(cid);
                }
            }
            if (defFs.FileExists("/def/world/terrain_material.water.sii"))
                hasCalmWater = Program.ReadText(defFs, "/def/world/terrain_material.water.sii").Contains("terrain_mat.wtr_tran_15");
        }
        if (!hasCalmWater)
            throw new InvalidDataException("Stock water material terrain_mat.wtr_tran_15 missing in def.scs.");

        byte hkCountryId = 200;
        while (usedCountryIds.Contains(hkCountryId) && hkCountryId < 254)
            hkCountryId++;

        // 2. Merge compatible degree-2 OSM road chains to restore continuous drivable splines
        var (mergedChains, degree2Merged) = MergeDegree2Chains(dataset.roads);
        int smoothedGroundNodes = SmoothGroundElevations(mergedChains);

        // 3. Create standalone 1:1 ETS2 map
        var nearbyYs = mergedChains.SelectMany(r => r.nodes)
            .Where(n => Vector2.Distance(new Vector2(n.x, n.z), new Vector2(dataset.city_anchor.x, dataset.city_anchor.z)) <= 600f)
            .Select(n => n.y)
            .OrderBy(y => y)
            .ToList();
        float streetY = nearbyYs.Count > 0 ? MathF.Max(6f, MathF.Min(nearbyYs[nearbyYs.Count / 2], 32f)) : 20f;

        var map = new Map
        {
            NormalScale = 1f,
            CityScale = 1f,
            EuropeMapUiCorrections = false,
            StartPosition = new Vector3(dataset.city_anchor.x, streetY + 25f, dataset.city_anchor.z),
        };
        var sectors = new HashSet<SectorCoordinate>();
        void EnsureSector(Vector3 pos)
        {
            var coord = new SectorCoordinate((short)MathF.Floor(pos.X / Map.SectorSize), (short)MathF.Floor(pos.Z / Map.SectorSize));
            if (sectors.Add(coord))
                map.AddSector(coord);
        }

        // Load stock prefabs from installed base.scs
        using var baseFs = HashFsReader.Open(Path.Combine(gameDir, "base.scs"));
        PrefabDescriptor LoadPpd(string path) => PrefabDescriptor.Open(path, baseFs);
        TruckLib.Models.Model LoadPmd(string path) => TruckLib.Models.Model.Open(path, baseFs);

        var ppdT = LoadPpd("/prefab/cross_temp/sc/r1_x_r1_t_narrow_tmpl.ppd");
        var pmdT = LoadPmd("/prefab/cross_temp/sc/r1_x_r1_t_narrow_tmpl.pmd");
        var ppdGar = LoadPpd("/prefab/garage_player/garage_small_01.ppd");
        var pmdGar = LoadPmd("/prefab/garage_player/garage_small_01.pmd");
        var ppdBus = LoadPpd("/prefab2/bus_station/type_01/bus_station_01_bus.ppd");
        var pmdBus = LoadPmd("/prefab2/bus_station/type_01/bus_station_01_bus.pmd");
        var ppdScania = LoadPpd("/prefab2/truck_dealer/scania/scania_truck_dealer_small.ppd");
        var pmdScania = LoadPmd("/prefab2/truck_dealer/scania/scania_truck_dealer_small.pmd");
        var ppdVolvo = LoadPpd("/prefab2/truck_dealer/volvo/volvo_truck_dealer_small.ppd");
        var pmdVolvo = LoadPmd("/prefab2/truck_dealer/volvo/volvo_truck_dealer_small.pmd");
        var ppdMan = LoadPpd("/prefab2/truck_dealer/man/man_truck_dealer_small.ppd");
        var pmdMan = LoadPmd("/prefab2/truck_dealer/man/man_truck_dealer_small.pmd");

        // 4. Identify geometrically clean ground two-way T-junctions for stock prefab.273 insertion
        var endpointAdj = new Dictionary<long, List<(int ChainIdx, bool IsStart)>>();
        for (int i = 0; i < mergedChains.Count; i++)
        {
            var ch = mergedChains[i];
            var sn = ch.nodes[0].osm_node;
            var en = ch.nodes[^1].osm_node;
            if (sn.HasValue) AddAdj(endpointAdj, sn.Value, (i, true));
            if (en.HasValue) AddAdj(endpointAdj, en.Value, (i, false));
        }

        // Pre-plan T-junction trimming so each trimmed arm stays >= 6m (above MinLength=3.75m)
        var tJunctionsPlaced = 0;
        var tJunctionsSkipped = 0;
        var chainTrimStart = new Dictionary<int, Vector3>();
        var chainTrimEnd = new Dictionary<int, Vector3>();
        var plannedJunctions = new List<(long OsmNode, Vector3 Pos, float Yaw, List<(int ChainIdx, bool IsStart, ushort PrefabNodeIdx, Vector3 ArmPos)> Arms)>();

        foreach (var (nid, arms) in endpointAdj)
        {
            if (arms.Count != 3) continue;
            if (arms.Any(a => mergedChains[a.ChainIdx].oneway || mergedChains[a.ChainIdx].bridge))
                continue;
            // Skip duplicate chain refs (self-loops)
            if (arms.Select(a => a.ChainIdx).Distinct().Count() != 3)
                continue;

            var jPos = ArmPos(mergedChains[arms[0].ChainIdx], arms[0].IsStart);
            var armDirs = new List<(int ChainIdx, bool IsStart, Vector2 Dir2D, float Len)>();
            bool ok = true;
            foreach (var a in arms)
            {
                var ch = mergedChains[a.ChainIdx];
                if (ch.length_m < 30.0) { ok = false; break; }
                var other = OtherEndDir(ch, a.IsStart, jPos);
                if (other.LengthSquared() < 1e-4f) { ok = false; break; }
                armDirs.Add((a.ChainIdx, a.IsStart, Vector2.Normalize(other), (float)ch.length_m));
            }
            if (!ok) { tJunctionsSkipped++; continue; }

            // Find the straightest pair (largest angle near 180 deg) to be the through-road [1]-[2]
            int bestA = 0, bestB = 1;
            float bestDot = 2f;
            for (int i = 0; i < 3; i++)
            {
                for (int j = i + 1; j < 3; j++)
                {
                    float dot = Vector2.Dot(armDirs[i].Dir2D, armDirs[j].Dir2D);
                    if (dot < bestDot)
                    {
                        bestDot = dot;
                        bestA = i;
                        bestB = j;
                    }
                }
            }
            if (bestDot > -0.65f) { tJunctionsSkipped++; continue; } // Through-arms not straight enough (>~50 deg bend)
            int stemIdx = 3 - bestA - bestB;
            // Stem should be roughly perpendicular to the through-road
            float stemDot = MathF.Abs(Vector2.Dot(armDirs[stemIdx].Dir2D, armDirs[bestA].Dir2D));
            if (stemDot > 0.58f) { tJunctionsSkipped++; continue; } // >~35 deg off orthogonal

            // In prefab.273 (r1_x_r1_t_narrow_tmpl): center is (18,0,0) relative to node 0 (-18,0,0):
            // stem [0] points (-1, 0), arm [1] points (0, -1), arm [2] points (0, +1).
            // Rotate so local stem (-1, 0) aligns with armDirs[stemIdx].Dir2D.
            var sd = armDirs[stemIdx].Dir2D;
            float yaw = MathF.Atan2(sd.Y, -sd.X); // Verify with actual rotated node vectors below!
            var rot = Quaternion.CreateFromYawPitchRoll(yaw, 0f, 0f);
            Vector3 WorldOfNode(int idx) => jPos + Vector3.Transform(ppdT.Nodes[idx].Position, rot);
            // Ensure chosen yaw actually aligns [0] closest to stem, [1]/[2] to bestA/bestB!
            var d0 = new Vector2(WorldOfNode(0).X - jPos.X, WorldOfNode(0).Z - jPos.Z);
            if (Vector2.Dot(Vector2.Normalize(d0), sd) < 0.75f)
            {
                yaw = MathF.Atan2(-sd.Y, -sd.X);
                rot = Quaternion.CreateFromYawPitchRoll(yaw, 0f, 0f);
                d0 = new Vector2(WorldOfNode(0).X - jPos.X, WorldOfNode(0).Z - jPos.Z);
                if (Vector2.Dot(Vector2.Normalize(d0), sd) < 0.75f) { tJunctionsSkipped++; continue; }
            }

            var w1 = new Vector2(WorldOfNode(1).X - jPos.X, WorldOfNode(1).Z - jPos.Z);
            var w2 = new Vector2(WorldOfNode(2).X - jPos.X, WorldOfNode(2).Z - jPos.Z);
            bool swap12 = Vector2.Dot(Vector2.Normalize(w1), armDirs[bestA].Dir2D) < Vector2.Dot(Vector2.Normalize(w2), armDirs[bestA].Dir2D);
            var idxA = (ushort)(swap12 ? 2 : 1);
            var idxB = (ushort)(swap12 ? 1 : 2);

            var armMaps = new List<(int ChainIdx, bool IsStart, ushort PrefabNodeIdx, Vector3 ArmPos)>
            {
                (armDirs[stemIdx].ChainIdx, armDirs[stemIdx].IsStart, 0, WorldOfNode(0)),
                (armDirs[bestA].ChainIdx, armDirs[bestA].IsStart, idxA, WorldOfNode(idxA)),
                (armDirs[bestB].ChainIdx, armDirs[bestB].IsStart, idxB, WorldOfNode(idxB)),
            };
            // Verify no double-trim conflicts on the same endpoint
            if (armMaps.Any(am => am.IsStart ? chainTrimStart.ContainsKey(am.ChainIdx) : chainTrimEnd.ContainsKey(am.ChainIdx)))
                continue;
            foreach (var am in armMaps)
            {
                if (am.IsStart) chainTrimStart[am.ChainIdx] = am.ArmPos;
                else chainTrimEnd[am.ChainIdx] = am.ArmPos;
            }
            plannedJunctions.Add((nid, jPos, yaw, armMaps));
        }

        // Orient two-way OSM chains so Start/End node polarity matches TruckLib Prefab.Attach rules
        // (prefab node 0 wants ForwardNode / IsStart=false; prefab node >=1 wants Node / IsStart=true).
        int chainsReversedForJunctions = OrientTwoWayChainsForJunctions(
            mergedChains, plannedJunctions, chainTrimStart, chainTrimEnd);

        // 5. Place OSM road chains (trimmed cleanly where a T-junction prefab owns an endpoint)
        var osmRoadStartNodes = new Dictionary<int, INode>();
        var osmRoadEndNodes = new Dictionary<int, INode>();
        var osmRoadSegments = 0;
        var chainsBuilt = 0;
        var chainsSkipped = 0;
        var bridgeChains = 0;
        var lookCounts = new Dictionary<string, int>();

        for (int ci = 0; ci < mergedChains.Count; ci++)
        {
            var chain = mergedChains[ci];
            var pts = FilterPoints(chain.nodes, minStepM: 4.5f, maxStepM: 900f);
            if (chainTrimStart.TryGetValue(ci, out var ts))
                pts = TrimStart(pts, ts, 19.0f);
            if (chainTrimEnd.TryGetValue(ci, out var te))
                pts = TrimEnd(pts, te, 19.0f);
            if (pts.Count < 2)
            {
                chainsSkipped++;
                continue;
            }

            var look = SelectRoadLook(chain);
            float terr = chain.bridge ? 0f : 14f;
            if (chain.bridge) bridgeChains++;

            var road = Road.Add(map, pts[0], pts[1], look, terr, terr);
            ConfigureRoad(road, chain.bridge, hkCountryId);
            EnsureSector(pts[0]);
            EnsureSector(pts[1]);
            osmRoadStartNodes[ci] = road.Node;
            osmRoadSegments++;

            for (int i = 2; i < pts.Count; i++)
            {
                road = road.Append(pts[i]);
                ConfigureRoad(road, chain.bridge, hkCountryId);
                EnsureSector(pts[i]);
                osmRoadSegments++;
            }
            osmRoadEndNodes[ci] = road.ForwardNode;
            lookCounts[look] = lookCounts.GetValueOrDefault(look) + 1;
            chainsBuilt++;
        }

        // Attach planned OSM T-junction prefabs directly to trimmed road nodes where direction permits
        int osmJunctionsAttached = 0;
        int osmJunctionArmsAttached = 0;
        int osmJunctionArmsPolarityConflict = 0;
        int osmJunctionArmsAttachError = 0;
        foreach (var pj in plannedJunctions)
        {
            var rot = Quaternion.CreateFromYawPitchRoll(pj.Yaw, 0f, 0f);
            var node0Pos = pj.Pos + Vector3.Transform(ppdT.Nodes[0].Position, rot);
            EnsureSector(node0Pos);
            var pf = Prefab.Add(map, node0Pos, "273", ppdT, pmdT, rot);
            pf.LeftHandTraffic = true;
            pf.ShowInUiMap = true;
            pf.Variant = "shoulder_a";
            pf.Look = "def_dk";
            foreach (var n in pf.Nodes) EnsureSector(n.Position);

            foreach (var am in pj.Arms)
            {
                // TruckLib Node.Merge rules:
                // - Prefab node 0 (red) accepts ONLY road.ForwardNode (green, IsStart=false)
                // - Prefab node >=1 (non-red) accepts ONLY road.Node (red, IsStart=true)
                bool canMerge = am.PrefabNodeIdx == 0 ? !am.IsStart : am.IsStart;
                if (!canMerge)
                {
                    osmJunctionArmsPolarityConflict++;
                    continue;
                }
                var mapNode = am.IsStart
                    ? osmRoadStartNodes.GetValueOrDefault(am.ChainIdx)
                    : osmRoadEndNodes.GetValueOrDefault(am.ChainIdx);
                if (mapNode is null) continue;
                try
                {
                    pf.Attach(am.PrefabNodeIdx, mapNode);
                    osmJunctionArmsAttached++;
                }
                catch
                {
                    // Skip incompatible arm safely; prefab stays valid in editor
                    osmJunctionArmsAttachError++;
                }
            }
            osmJunctionsAttached++;
            tJunctionsPlaced++;
        }

        // 6. Build ONE FULLY CONNECTED Tsing Yi Hub Avenue (garage + bus_station + Scania + Volvo + MAN)
        // and snap MAN[1] directly into a free ground two-way OSM road.Node so spawned buses can drive straight
        // onto the Tsing Yi road network (verified via BFS after Map.Open()).
        var allRoadPts = mergedChains.SelectMany(r => r.nodes).Select(n => new Vector2(n.x, n.z)).ToList();
        var hubOrigin = FindClearHubOrigin(new Vector3(dataset.city_anchor.x, streetY, dataset.city_anchor.z), allRoadPts, width: 650f, height: 320f);
        var (hubPrefabs, hubRoadSegs, hubNodesIds, hubSnappedToOsm, hubSnapDistM) = BuildConnectedHub(
            map, EnsureSector, hubOrigin, hkCountryId,
            ppdGar, pmdGar, ppdBus, pmdBus, ppdScania, pmdScania, ppdVolvo, pmdVolvo, ppdMan, pmdMan,
            mergedChains, osmRoadStartNodes);
        int totalRoadSegments = osmRoadSegments + hubRoadSegs;

        // 7. Add CityArea covering Tsing Yi Island
        var cityArea = CityArea.Add(map, new Vector3(0f, 10f, 0f), CityUnit, 4800f, 5600f);
        cityArea.ShowInUi = true;
        cityArea.TriggerVisit = true;
        EnsureSector(cityArea.Node.Position);

        // 8. Add calm sea plane (y=0.0m, wtr_tran_15) + seabed (y=-2.5m, "0") via BezierPatch tiles
        int waterPatches = 0;
        const float patchSize = 800f;
        for (float wx = -2800f; wx <= 2800f; wx += patchSize)
        {
            for (float wz = -3600f; wz <= 2000f; wz += patchSize)
            {
                var waterPos = new Vector3(wx, 0f, wz);
                var sea = BezierPatch.Add(map, waterPos, patchSize, patchSize, new Tesselation(2, 2));
                sea.QuadData.BrushMaterials = [new("wtr_tran_15")];
                sea.Collision = false;
                sea.TerrainShadows = false;
                sea.DetailVegetation = false;
                sea.ViewDistance = 2000;
                EnsureSector(waterPos);

                var bedPos = new Vector3(wx, -2.5f, wz);
                var bed = BezierPatch.Add(map, bedPos, patchSize, patchSize, new Tesselation(2, 2));
                bed.QuadData.BrushMaterials = [new("0")];
                bed.Collision = false;
                bed.TerrainShadows = false;
                bed.DetailVegetation = false;
                bed.ViewDistance = 2000;
                waterPatches++;
            }
        }

        // Stamp all nodes with Hong Kong country ID (left-hand traffic)
        foreach (var node in map.Nodes.Values)
        {
            node.ForwardCountry = hkCountryId;
            node.BackwardCountry = hkCountryId;
        }

        // 9. Stage files & save binary map
        Directory.CreateDirectory(outModDir);
        var stageDir = Path.Combine(outModDir, "mod_staging");
        if (Directory.Exists(stageDir)) Directory.Delete(stageDir, recursive: true);
        var mapDir = Path.Combine(stageDir, "map");
        var defCountryDir = Path.Combine(stageDir, "def", "country");
        var defCityDir = Path.Combine(stageDir, "def", "city");
        Directory.CreateDirectory(mapDir);
        Directory.CreateDirectory(defCountryDir);
        Directory.CreateDirectory(defCityDir);

        map.Save(mapDir, MapName, cleanSectorDirectory: true);
        WriteStandaloneDefs(stageDir, defCountryDir, defCityDir, baseMapVersion, hkCountryId, ModVersion);

        // 10. Full round-trip binary verification + BFS connectivity check across ALL 5 hub prefabs
        var mbdPath = Path.Combine(mapDir, $"{MapName}.mbd");
        uint coreVersion = BitConverter.ToUInt32(File.ReadAllBytes(mbdPath), 0);
        if (coreVersion != 907)
            throw new InvalidDataException($"Unexpected CoreMapVersion {coreVersion} (expected 907).");

        var reloaded = Map.Open(mbdPath);
        var reloadedRoads = reloaded.MapItems.Values.OfType<Road>().ToList();
        var reloadedPrefabs = reloaded.MapItems.Values.OfType<Prefab>().ToList();
        var reloadedGarages = reloaded.MapItems.Values.OfType<Garage>().Where(g => !g.IsBuyPoint).ToList();
        var reloadedBusStops = reloaded.MapItems.Values.OfType<BusStop>().ToList();
        var reloadedDealers = reloaded.MapItems.Values.OfType<Service>().Where(s => s.ServiceType == ServiceType.TruckDealer).ToList();
        var reloadedPatches = reloaded.MapItems.Values.OfType<BezierPatch>().ToList();

        if (reloadedRoads.Count != totalRoadSegments)
            throw new InvalidDataException($"Round-trip road count mismatch: {reloadedRoads.Count} vs {totalRoadSegments}");
        if (reloadedGarages.Count != 1 || reloadedBusStops.Count != 1 || reloadedDealers.Count != 3)
            throw new InvalidDataException($"Hub slave mismatch: garages={reloadedGarages.Count}, busStops={reloadedBusStops.Count}, dealers={reloadedDealers.Count}");
        if (reloadedPatches.Count != waterPatches * 2)
            throw new InvalidDataException($"BezierPatch mismatch: {reloadedPatches.Count} vs {waterPatches * 2}");

        foreach (var r in reloadedRoads)
        {
            if (!validRoadLooks.Contains(r.RoadType.ToString()))
                throw new InvalidDataException($"Invalid road look token: {r.RoadType}");
            if (!r.LeftHandTraffic)
                throw new InvalidDataException("Road lost LeftHandTraffic flag.");
            if (string.IsNullOrEmpty(r.Right.Variant.ToString()) || string.IsNullOrEmpty(r.Right.Look.ToString()))
                throw new InvalidDataException($"Road {r.RoadType} missing Right Variant/Look.");
            if (!float.IsFinite(r.Node.Position.X) || !float.IsFinite(r.Node.Position.Y) || !float.IsFinite(r.Node.Position.Z))
                throw new InvalidDataException("Non-finite node position.");
        }

        // BFS graph connectivity check over reloaded node UIDs (hub prefabs + reachable road segments)
        var hubVisited = BfsFromItem(reloaded, hubNodesIds[0]);
        var connectedHubItems = hubNodesIds.Count(uid => hubVisited.Contains(uid));
        if (connectedHubItems != hubNodesIds.Count)
            throw new InvalidDataException($"Hub connectivity FAILED: only {connectedHubItems}/{hubNodesIds.Count} hub prefabs reachable via BFS!");
        int hubReachableRoads = reloadedRoads.Count(r => hubVisited.Contains(r.Uid));
        if (hubSnappedToOsm && hubReachableRoads <= hubRoadSegs)
            throw new InvalidDataException($"Hub OSM snap FAILED: only {hubReachableRoads} roads reachable (expected > {hubRoadSegs}).");

        int expectedPrefabs = 5 + osmJunctionsAttached;
        if (reloadedPrefabs.Count != expectedPrefabs)
            throw new InvalidDataException($"Round-trip prefab count mismatch: {reloadedPrefabs.Count} vs {expectedPrefabs}");
        var reloadedTJunctions = reloadedPrefabs.Where(p => p.Model == "273").ToList();
        int reloadedTAttachedArms = reloadedTJunctions.Sum(p => p.Nodes.Count(n => n.BackwardItem is Road || n.ForwardItem is Road));
        if (reloadedTAttachedArms != osmJunctionArmsAttached)
            throw new InvalidDataException($"Round-trip T-junction attached arm mismatch: {reloadedTAttachedArms} vs {osmJunctionArmsAttached}");

        // 11. Package as uncompressed ZIP (.scs)
        var scsPath = Path.Combine(outModDir, "HK_TsingYi_ETS2_Map_v0.3.scs");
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

        var report = new
        {
            package = scsPath,
            package_bytes = new FileInfo(scsPath).Length,
            mod_version = ModVersion,
            map_name = MapName,
            target_ets2_version = baseMapVersion,
            core_map_version = coreVersion,
            scale = 1,
            country_unit = CountryUnit,
            country_id = hkCountryId,
            left_hand_traffic = true,
            city_units = new[] { CityUnit },
            sectors = sectors.Count,
            sector_files = Directory.GetFiles(Path.Combine(mapDir, MapName)).Length,
            degree2_chains_merged = degree2Merged,
            ground_nodes_smoothed = smoothedGroundNodes,
            chains_built = chainsBuilt,
            chains_skipped = chainsSkipped,
            bridge_chains = bridgeChains,
            road_segments = totalRoadSegments,
            total_nodes = reloaded.Nodes.Count,
            prefabs_total = reloadedPrefabs.Count,
            osm_t_junctions_placed = osmJunctionsAttached,
            osm_t_junctions_skipped = tJunctionsSkipped,
            osm_t_junction_arms_attached = osmJunctionArmsAttached,
            osm_t_junction_arms_polarity_conflict = osmJunctionArmsPolarityConflict,
            osm_t_junction_arms_attach_error = osmJunctionArmsAttachError,
            chains_reversed_for_junctions = chainsReversedForJunctions,
            hub_origin = new { x = hubOrigin.X, y = hubOrigin.Y, z = hubOrigin.Z },
            hub_prefabs = hubPrefabs,
            hub_bfs_connected = $"{connectedHubItems}/{hubNodesIds.Count}",
            hub_snapped_to_osm = hubSnappedToOsm,
            hub_snap_distance_m = MathF.Round(hubSnapDistM, 1),
            hub_reachable_road_segments = hubReachableRoads,
            hub_counts = new { garages = reloadedGarages.Count, bus_stops = reloadedBusStops.Count, dealers = reloadedDealers.Count },
            water_patches = waterPatches,
            seabed_patches = waterPatches,
            water_material = "terrain_mat.wtr_tran_15",
            road_look_counts = lookCounts,
            roundtrip_verified = true,
            stock_road_looks_verified = true,
            runtime_verified = false,
            notes = new[]
            {
                "Golden Slice v0.3: all 5 hub prefabs (garage, bus station, Scania/Volvo/MAN dealers) are physically wired into one BFS-verified connected road network.",
                "Compatible degree-2 OSM ways merged, ground elevation spikes smoothed, calm harbour sea plane (y=0.0m) + seabed (y=-2.5m) added via BezierPatch.",
                "Ground two-way OSM T-junctions matched to stock prefab.273 (r1_x_r1_t_narrow_tmpl); two-way chains oriented to satisfy TruckLib node polarity.",
                "Open in ETS2 Map Editor (-edit hk_tsingyi) and run Map > Recompute map (F8) before testing driving & Coach Mode."
            }
        };
        File.WriteAllText(Path.Combine(outModDir, "HK_TSINGYI_BUILD_REPORT.json"),
            JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }) + "\n", Encoding.UTF8);
        Console.WriteLine(JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    private static (List<object> Prefabs, int RoadSegments, List<ulong> HubItemUids, bool SnappedToOsm, float SnapDistM) BuildConnectedHub(
        Map map,
        Action<Vector3> ensureSector,
        Vector3 origin,
        byte countryId,
        PrefabDescriptor ppdGar, TruckLib.Models.Model pmdGar,
        PrefabDescriptor ppdBus, TruckLib.Models.Model pmdBus,
        PrefabDescriptor ppdScania, TruckLib.Models.Model pmdScania,
        PrefabDescriptor ppdVolvo, TruckLib.Models.Model pmdVolvo,
        PrefabDescriptor ppdMan, TruckLib.Models.Model pmdMan,
        List<RoadChain> mergedChains,
        Dictionary<int, INode> osmRoadStartNodes)
    {
        // Clean pass-through spine connecting all 5 hub prefabs in ONE node-UID-linked chain:
        // Garage[1] -> BusStation[0] -> BusStation[1] -> Scania[0] -> Scania[1] -> Volvo[0] -> Volvo[1] -> MAN[0]
        // Spacing each prefab cleanly 120m apart so bounding boxes never overlap!
        var specs = new (string Label, string Unit, PrefabDescriptor Ppd, TruckLib.Models.Model Pmd, Vector3 Offset)[]
        {
            ("garage",        "43002",    ppdGar,    pmdGar,    new Vector3(0f,   0f, 0f)),
            ("bus_station",   "1bus",     ppdBus,    pmdBus,    new Vector3(130f, 0f, 0f)),
            ("scania_dealer", "dealer16", ppdScania, pmdScania, new Vector3(260f, 0f, 0f)),
            ("volvo_dealer",  "dealer20", ppdVolvo,  pmdVolvo,  new Vector3(390f, 0f, 0f)),
            ("man_dealer",    "dealer12", ppdMan,    pmdMan,    new Vector3(520f, 0f, 0f)),
        };

        var placed = new List<Prefab>();
        var info = new List<object>();
        foreach (var s in specs)
        {
            var pos = origin + s.Offset;
            ensureSector(pos);
            var pf = Prefab.Add(map, pos, s.Unit, s.Ppd, s.Pmd, Quaternion.Identity);
            pf.LeftHandTraffic = true;
            pf.ShowInUiMap = true;
            if (s.Pmd.Variants.Count > 0) pf.Variant = s.Pmd.Variants[0].Name;
            if (s.Pmd.Looks.Count > 0) pf.Look = s.Pmd.Looks[0].Name;
            foreach (var slave in pf.SlaveItems)
            {
                if (slave is Garage g) g.CityName = CityUnit;
                else if (slave is BusStop bs) bs.CityName = CityUnit;
            }
            foreach (var n in pf.Nodes) ensureSector(n.Position);
            placed.Add(pf);
            info.Add(new { label = s.Label, unit = $"prefab.{s.Unit}", variant = pf.Variant.ToString(), look = pf.Look.ToString(), x = pos.X, y = pos.Y, z = pos.Z, nodes = pf.Nodes.Count, slaves = pf.SlaveItems.Count });
        }

        int roadSegs = 0;
        // Connect each prefab's non-red node [1] directly into the next prefab's red origin node [0]
        for (int i = 0; i < placed.Count - 1; i++)
        {
            var from = placed[i];
            var to = placed[i + 1];
            var r = from.AppendRoad(1, to.Nodes[0].Position, "ger1", 10f, 10f);
            ConfigureRoad(r, false, countryId);
            ensureSector(r.Node.Position);
            ensureSector(r.ForwardNode.Position);
            to.Attach(0, r.ForwardNode);
            roadSegs++;
        }

        // Snap MAN[1] directly to the best free two-way ground OSM road.Node:
        // prefer arterial/collector roads (primary/secondary/tertiary/residential) belonging to the
        // largest connected OSM component, then shortest connector distance.
        var exitStart = placed[^1].Nodes[1].Position;
        var compSizes = new Dictionary<ulong, int>();
        var snapCandidates = osmRoadStartNodes
            .Where(kv =>
                !mergedChains[kv.Key].bridge &&
                !mergedChains[kv.Key].oneway &&
                kv.Value.BackwardItem is null &&
                kv.Value.ForwardItem is Road)
            .Select(kv =>
            {
                var r = (Road)kv.Value.ForwardItem!;
                float dist = Vector3.Distance(exitStart, kv.Value.Position);
                return (ChainIdx: kv.Key, Node: kv.Value, RoadUid: r.Uid, Highway: mergedChains[kv.Key].highway, Dist: dist);
            })
            .Where(c => c.Dist >= 40f && c.Dist <= 1800f)
            .ToList();

        foreach (var c in snapCandidates)
        {
            if (!compSizes.ContainsKey(c.RoadUid))
            {
                var vis = BfsFromItem(map, c.RoadUid);
                int count = vis.Count;
                foreach (var u in vis) compSizes[u] = count;
            }
        }

        int HwRank(string hw) => hw switch
        {
            "primary" => 4,
            "secondary" => 3,
            "tertiary" => 2,
            "unclassified" or "residential" => 1,
            _ => 0,
        };

        var closeCandidates = snapCandidates.Where(c => c.Dist <= 650f).ToList();
        var rankedPool = closeCandidates.Count > 0 ? closeCandidates : snapCandidates;
        var snapCandidate = rankedPool
            .OrderByDescending(c => compSizes.GetValueOrDefault(c.RoadUid, 1))
            .ThenByDescending(c => HwRank(c.Highway))
            .ThenBy(c => c.Dist)
            .Select(c => (c.Node, c.Dist))
            .FirstOrDefault();

        bool snappedToOsm = false;
        float snapDistM = 0f;
        if (snapCandidate.Node is not null)
        {
            var target = snapCandidate.Node;
            snapDistM = snapCandidate.Dist;
            // Build smoothly spaced intermediate points (40-180 m per segment) with clamped elevation slope.
            int steps = Math.Max(2, (int)MathF.Ceiling(snapDistM / 120f));
            Road? conn = null;
            for (int s = 1; s <= steps; s++)
            {
                float t = s / (float)steps;
                var p = Vector3.Lerp(exitStart, target.Position, t);
                // Keep connector leaving MAN[1] briefly straight east (+X) on first step if target is forward/side.
                if (s == 1 && target.Position.X > exitStart.X + 60f)
                    p = new Vector3(exitStart.X + MathF.Min(65f, (target.Position.X - exitStart.X) * 0.35f), p.Y, MathHelperLerp(exitStart.Z, target.Position.Z, 0.15f));
                ensureSector(p);
                if (conn is null)
                    conn = placed[^1].AppendRoad(1, p, "ger1", 12f, 12f);
                else
                    conn = conn.Append(p);
                ConfigureRoad(conn, false, countryId);
                roadSegs++;
            }
            if (conn is not null)
            {
                try
                {
                    target.Merge(conn.ForwardNode);
                    snappedToOsm = true;
                }
                catch
                {
                    snappedToOsm = false;
                }
            }
        }
        else
        {
            var exitPos = exitStart + new Vector3(110f, 0f, 0f);
            var exitRoad = placed[^1].AppendRoad(1, exitPos, "ger1", 12f, 12f);
            ConfigureRoad(exitRoad, false, countryId);
            ensureSector(exitPos);
            roadSegs++;
        }

        return (info, roadSegs, placed.Select(p => p.Uid).ToList(), snappedToOsm, snapDistM);
    }

    private static float MathHelperLerp(float a, float b, float t) => a + (b - a) * t;

    private static HashSet<ulong> BfsFromItem(Map map, ulong startUid)
    {
        var visitedItems = new HashSet<ulong>();
        var queue = new Queue<IMapItem>();
        if (!map.MapItems.TryGetValue(startUid, out var start))
            return visitedItems;
        visitedItems.Add(startUid);
        queue.Enqueue(start);
        while (queue.Count > 0)
        {
            var item = queue.Dequeue();
            IEnumerable<INode> nodes = item switch
            {
                Prefab p => p.Nodes,
                Road r => [r.Node, r.ForwardNode],
                _ => []
            };
            foreach (var n in nodes)
            {
                foreach (var obj in new[] { n.BackwardItem, n.ForwardItem })
                {
                    if (obj is MapItem mi && visitedItems.Add(mi.Uid))
                        queue.Enqueue(mi);
                }
            }
        }
        return visitedItems;
    }

    private static (List<RoadChain> Chains, int MergedCount) MergeDegree2Chains(List<RoadChain> input)
    {
        var active = input.ToDictionary(c => Guid.NewGuid(), c => new RoadChain
        {
            osm_way_id = c.osm_way_id,
            highway = c.highway,
            oneway = c.oneway,
            lanes = c.lanes,
            bridge = c.bridge,
            layer = c.layer,
            name = c.name,
            length_m = c.length_m,
            nodes = c.nodes.Select(n => new RoadPoint { osm_node = n.osm_node, x = n.x, y = n.y, z = n.z }).ToList()
        });

        int merged = 0;
        while (true)
        {
            var byNode = new Dictionary<long, List<(Guid Id, bool IsStart)>>();
            foreach (var (id, ch) in active)
            {
                if (ch.nodes[0].osm_node is long s) AddAdj(byNode, s, (id, true));
                if (ch.nodes[^1].osm_node is long e) AddAdj(byNode, e, (id, false));
            }

            bool didMerge = false;
            foreach (var (_, list) in byNode)
            {
                if (list.Count != 2) continue;
                var (aId, aStart) = list[0];
                var (bId, bStart) = list[1];
                if (aId == bId || !active.TryGetValue(aId, out var a) || !active.TryGetValue(bId, out var b)) continue;
                if (a.highway != b.highway || a.oneway != b.oneway || a.lanes != b.lanes || a.bridge != b.bridge) continue;

                // Ensure A ends at the shared node and B starts at the shared node
                if (a.oneway)
                {
                    if (aStart == bStart) continue; // Cannot merge head-to-head or tail-to-tail one-way roads
                    if (aStart && !bStart) { (a, b) = (b, a); (aId, bId) = (bId, aId); }
                }
                else
                {
                    if (aStart) a.nodes.Reverse();
                    if (!bStart) b.nodes.Reverse();
                }

                if (a.nodes.Count + b.nodes.Count > 40) continue; // Keep chains manageable
                a.nodes.AddRange(b.nodes.Skip(1));
                a.length_m += b.length_m;
                active.Remove(bId);
                merged++;
                didMerge = true;
                break;
            }
            if (!didMerge) break;
        }
        return (active.Values.ToList(), merged);
    }

    private static int SmoothGroundElevations(List<RoadChain> chains)
    {
        int smoothed = 0;
        foreach (var ch in chains)
        {
            if (ch.bridge || ch.nodes.Count < 3) continue;
            var orig = ch.nodes.Select(n => n.y).ToList();
            for (int i = 1; i < ch.nodes.Count - 1; i++)
            {
                ch.nodes[i].y = orig[i - 1] * 0.25f + orig[i] * 0.5f + orig[i + 1] * 0.25f;
                smoothed++;
            }
        }
        return smoothed;
    }

    private static int OrientTwoWayChainsForJunctions(
        List<RoadChain> chains,
        List<(long OsmNode, Vector3 Pos, float Yaw, List<(int ChainIdx, bool IsStart, ushort PrefabNodeIdx, Vector3 ArmPos)> Arms)> plannedJunctions,
        Dictionary<int, Vector3> chainTrimStart,
        Dictionary<int, Vector3> chainTrimEnd)
    {
        var refsByChain = new Dictionary<int, List<(int JIdx, int ArmIdx)>>();
        for (int ji = 0; ji < plannedJunctions.Count; ji++)
        {
            var arms = plannedJunctions[ji].Arms;
            for (int ai = 0; ai < arms.Count; ai++)
            {
                if (!refsByChain.TryGetValue(arms[ai].ChainIdx, out var list))
                    refsByChain[arms[ai].ChainIdx] = list = [];
                list.Add((ji, ai));
            }
        }

        int reversedCount = 0;
        foreach (var (ci, refs) in refsByChain)
        {
            if (chains[ci].oneway) continue;
            int scoreAsIs = 0;
            int scoreRev = 0;
            foreach (var (ji, ai) in refs)
            {
                var am = plannedJunctions[ji].Arms[ai];
                bool wantStart = am.PrefabNodeIdx != 0;
                if (am.IsStart == wantStart) scoreAsIs++;
                if ((!am.IsStart) == wantStart) scoreRev++;
            }
            if (scoreRev <= scoreAsIs) continue;

            chains[ci].nodes.Reverse();
            bool hasS = chainTrimStart.TryGetValue(ci, out var ts);
            bool hasE = chainTrimEnd.TryGetValue(ci, out var te);
            chainTrimStart.Remove(ci);
            chainTrimEnd.Remove(ci);
            if (hasS) chainTrimEnd[ci] = ts;
            if (hasE) chainTrimStart[ci] = te;

            foreach (var (ji, ai) in refs)
            {
                var am = plannedJunctions[ji].Arms[ai];
                plannedJunctions[ji].Arms[ai] = (am.ChainIdx, !am.IsStart, am.PrefabNodeIdx, am.ArmPos);
            }
            reversedCount++;
        }
        return reversedCount;
    }

    private static void AddAdj<T>(Dictionary<long, List<T>> dict, long key, T val)
    {
        if (!dict.TryGetValue(key, out var list))
            dict[key] = list = [];
        list.Add(val);
    }

    private static Vector3 ArmPos(RoadChain ch, bool isStart)
    {
        var n = isStart ? ch.nodes[0] : ch.nodes[^1];
        return new Vector3(n.x, n.y, n.z);
    }

    private static Vector2 OtherEndDir(RoadChain ch, bool isStart, Vector3 jPos)
    {
        var n = isStart ? ch.nodes[Math.Min(1, ch.nodes.Count - 1)] : ch.nodes[Math.Max(0, ch.nodes.Count - 2)];
        return new Vector2(n.x - jPos.X, n.z - jPos.Z);
    }

    private static List<Vector3> TrimStart(List<Vector3> pts, Vector3 target, float trimDist)
    {
        int idx = 0;
        float acc = 0f;
        while (idx < pts.Count - 2 && acc < trimDist)
        {
            acc += Vector3.Distance(pts[idx], pts[idx + 1]);
            idx++;
        }
        var kept = pts.Skip(idx).ToList();
        if (kept.Count == 0 || Vector3.Distance(target, kept[0]) >= 4.0f)
            kept.Insert(0, target);
        else
            kept[0] = target;
        return kept;
    }

    private static List<Vector3> TrimEnd(List<Vector3> pts, Vector3 target, float trimDist)
    {
        int idx = pts.Count - 1;
        float acc = 0f;
        while (idx > 1 && acc < trimDist)
        {
            acc += Vector3.Distance(pts[idx], pts[idx - 1]);
            idx--;
        }
        var kept = pts.Take(idx + 1).ToList();
        if (kept.Count == 0 || Vector3.Distance(kept[^1], target) >= 4.0f)
            kept.Add(target);
        else
            kept[^1] = target;
        return kept;
    }

    private static List<Vector3> FilterPoints(List<RoadPoint> nodes, float minStepM, float maxStepM)
    {
        var result = new List<Vector3>(nodes.Count);
        foreach (var n in nodes)
        {
            var v = new Vector3(n.x, n.y, n.z);
            if (result.Count == 0) { result.Add(v); continue; }
            var dist = Vector3.Distance(result[^1], v);
            if (dist < minStepM) continue;
            if (dist > maxStepM)
            {
                int steps = (int)MathF.Ceiling(dist / maxStepM);
                var prev = result[^1];
                for (int s = 1; s < steps; s++)
                    result.Add(Vector3.Lerp(prev, v, s / (float)steps));
            }
            result.Add(v);
        }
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

    private static string SelectRoadLook(RoadChain chain)
    {
        var hw = chain.highway;
        if (hw.EndsWith("_link"))
            return chain.oneway ? (chain.lanes >= 2 ? "ger13" : "ger2") : "ger1";
        if (hw is "motorway" or "trunk")
        {
            if (chain.oneway) return chain.lanes >= 3 ? "ger16" : chain.lanes == 2 ? "ger13" : "ger5";
            return chain.lanes >= 6 ? "ger14" : chain.lanes >= 4 ? "ger11" : "ger1";
        }
        if (hw is "primary" or "secondary" or "tertiary")
        {
            if (chain.oneway) return chain.lanes >= 3 ? "ger16" : chain.lanes == 2 ? "ger9" : "ger5";
            return chain.lanes >= 4 ? "ger7" : "ger1";
        }
        return chain.oneway ? "ger5" : "ger1";
    }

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

    private static Vector3 FindClearHubOrigin(Vector3 anchor, List<Vector2> roadPts, float width, float height)
    {
        for (float radius = 200f; radius <= 2400f; radius += 200f)
        {
            foreach (var dir in new[] { (1f, 0f), (1f, -1f), (0f, -1f), (-1f, -1f), (1f, 1f), (0f, 1f) })
            {
                var o = new Vector3(anchor.X + dir.Item1 * radius, anchor.Y, anchor.Z + dir.Item2 * radius);
                bool blocked = roadPts.Any(p => p.X >= o.X - 40f && p.X <= o.X + width && p.Y >= o.Z - 60f && p.Y <= o.Z + height);
                if (!blocked) return o;
            }
        }
        return new Vector3(1350f, anchor.Y, -2100f);
    }

    private static void WriteStandaloneDefs(string stageDir, string defCountryDir, string defCityDir, string baseMapVersion, byte hkCountryId, string modVersion)
    {
        File.WriteAllText(Path.Combine(stageDir, "manifest.sii"),
$@"SiiNunit
{{
mod_package : .hk_tsingyi_map
{{
	package_version: ""{modVersion}""
	display_name: ""Hong Kong Tsing Yi 1:1 Golden Slice (ETS2)""
	author: ""Local OSM/Skadi generator (TruckLib 0.5.4)""
	category[]: ""map""
	description_file: ""mod_description.txt""
}}
}}
", new UTF8Encoding(false));

        File.WriteAllText(Path.Combine(stageDir, "mod_description.txt"),
$@"Standalone 1:1 Hong Kong - Tsing Yi Golden Slice v{modVersion} for ETS2 {baseMapVersion} (format 907, left-hand traffic).
Includes BFS-verified connected Tsing Yi Hub (garage, bus station, Scania/Volvo/MAN dealers), merged degree-2 OSM roads, smoothed ground elevations, stock T-junction prefabs, and calm harbour sea/seabed planes.
Run Map > Recompute map (F8) in ETS2 Map Editor before testing driving or Coach Mode. Runtime unverified.
", new UTF8Encoding(false));

        File.WriteAllText(Path.Combine(stageDir, "def", "country.hongkong.sii"),
            "SiiNunit\n{\n@include \"country/hongkong.sui\"\n}\n", new UTF8Encoding(false));
        File.WriteAllText(Path.Combine(defCountryDir, "hongkong.sui"),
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

        File.WriteAllText(Path.Combine(stageDir, "def", "city.hongkong.sii"),
            "SiiNunit\n{\n@include \"city/tsingyi.sui\"\n}\n", new UTF8Encoding(false));
        File.WriteAllText(Path.Combine(defCityDir, "tsingyi.sui"),
@"city_data : city.tsingyi
{
	city_name: ""Tsing Yi""
	city_name_localized: ""Tsing Yi""
	country: hongkong
	population: 190000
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
}
", new UTF8Encoding(false));
    }
}
