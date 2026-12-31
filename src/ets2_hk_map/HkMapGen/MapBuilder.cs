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
        public string? source_dtm { get; set; }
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
        public bool tunnel { get; set; }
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

    private sealed class LoadedJunctionTemplate
    {
        public string Unit { get; init; } = "";
        public PrefabDescriptor Ppd { get; init; } = null!;
        public TruckLib.Models.Model Model { get; init; } = null!;
        public string Variant { get; init; } = "";
        public string Look { get; init; } = "";
        public float MinCosAngle { get; init; }
        public Vector3 LocalCenter { get; init; }
        public string[] NodeFlow { get; init; } = [];
        public Vector2[] LocalOutDir { get; init; } = [];
        public Vector3[] LocalOffset { get; init; } = [];
        public float[] ArmRadius { get; init; } = [];
    }

    private sealed record PlannedJunctionArm(int ChainIdx, bool IsStart, ushort PrefabNodeIdx, Vector3 ArmPos, float TrimDist);

    private sealed record PlannedJunction(long OsmNode, LoadedJunctionTemplate Template, Vector3 Pos, float Yaw, List<PlannedJunctionArm> Arms);

    public static int Build(string dataPath, string outModDir, string gameDir)
    {
        var json = File.ReadAllText(dataPath, Encoding.UTF8);
        var dataset = JsonSerializer.Deserialize<TsingYiDataset>(json)
            ?? throw new InvalidDataException($"Could not deserialize {dataPath}");
        if (dataset.roads is null || dataset.roads.Count == 0 || dataset.city_anchor is null)
            throw new InvalidDataException("Dataset is missing roads or city_anchor.");

        // 1. Validate stock ETS2 defs directly from installed def.scs
        var defPath = Path.Combine(gameDir, "def.scs");
        var validRoadLooks = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        var usedCountryIds = new HashSet<int>();
        bool hasCalmWater = false;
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
            if (defFs.FileExists("/def/world/terrain_material.water.sii"))
                hasCalmWater = Program.ReadText(defFs, "/def/world/terrain_material.water.sii").Contains("terrain_mat.wtr_tran_15");
        }

        byte hkCountryId = 200;
        while (usedCountryIds.Contains(hkCountryId) && hkCountryId < 254)
            hkCountryId++;
        if (usedCountryIds.Contains(hkCountryId))
            throw new InvalidOperationException("No free country_id available.");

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

        var mapName = string.IsNullOrWhiteSpace(dataset.map_name) ? MapName : dataset.map_name!;
        var isFullMap = mapName != MapName;
        var modVersion = isFullMap ? "0.5.0" : ModVersion;
        var scsFileName = isFullMap ? "HK_Full_Backbone_ETS2_Map_v0.5.scs" : "HK_TsingYi_ETS2_Map_v0.2.scs";
        var displayName = isFullMap
            ? "Hong Kong Full Backbone 1:1 (ETS2 v0.5)"
            : "Hong Kong Tsing Yi 1:1 (ETS2 Prototype)";
        var cities = (dataset.cities is { Count: > 0 })
            ? dataset.cities
            : new List<CityDef> { new() { unit = CityUnit, name = "Tsing Yi", population = 190000, x = 0f, y = 10f, z = 0f } };
        var hubCityUnit = cities.Any(c => c.unit == CityUnit) ? CityUnit : cities[0].unit;

        Console.WriteLine($"ETS2 version: {baseMapVersion}; map={mapName} v{modVersion}; free country_id={hkCountryId}; calmWater={hasCalmWater}");

        // 2. O(N) degree-2 road merging + ground spike smoothing
        var (mergedChains, degree2Merged) = MergeDegree2ChainsLinear(dataset.roads);
        int smoothedGroundNodes = SmoothGroundElevations(mergedChains);
        Console.WriteLine($"Merged degree-2 chains: {dataset.roads.Count} -> {mergedChains.Count} (-{degree2Merged}); smoothed ground nodes={smoothedGroundNodes}");

        // 3. Construct 1:1 standalone map in TruckLib (format 907 = ETS2 1.59-1.62)
        var cityPos = new Vector3(dataset.city_anchor.x, dataset.city_anchor.y, dataset.city_anchor.z);
        float starterStreetY = ComputeStreetElevation(mergedChains, new Vector2(cityPos.X, cityPos.Z), 15f);
        var hubAnchor = new Vector3(cityPos.X, MathF.Min(starterStreetY, 35f), cityPos.Z);
        var map = new Map
        {
            NormalScale = 1f,
            CityScale = 1f,
            EuropeMapUiCorrections = false,
            StartPosition = new Vector3(hubAnchor.X, hubAnchor.Y + 25f, hubAnchor.Z),
        };

        var sectors = new HashSet<SectorCoordinate>();
        void EnsureSector(Vector3 pos)
        {
            var coord = new SectorCoordinate((short)MathF.Floor(pos.X / Map.SectorSize), (short)MathF.Floor(pos.Z / Map.SectorSize));
            if (sectors.Add(coord))
                map.AddSector(coord);
        }

        using var baseFs = HashFsReader.Open(Path.Combine(gameDir, "base.scs"));
        var prefabCache = new Dictionary<string, (PrefabDescriptor Ppd, TruckLib.Models.Model Model)>();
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

        // 4. Plan geometrically clean two-way, one-way, and mixed ground intersections (3-way & 4-way)
        var templateSpecs = new (string Unit, string PpdPath, string PmdPath, string PreferredVar, string PreferredLook, float MinCosAngle)[]
        {
            // Two-way ground junctions
            ("273",      "/prefab/cross_temp/sc/r1_x_r1_t_narrow_tmpl.ppd",                              "/prefab/cross_temp/sc/r1_x_r1_t_narrow_tmpl.pmd",                              "shoulder_a", "def_dk", 0.78f),
            ("271",      "/prefab/cross_temp/sc/r1_x_r1_narrow_tmpl.ppd",                                "/prefab/cross_temp/sc/r1_x_r1_narrow_tmpl.pmd",                                "shoulder_a", "def_dk", 0.78f),
            // 3-way one-way merges (IN + IN + OUT)
            ("ch_4201l", "/prefab2/cross_temp/ger/ger_r2_one_way_x_r1_one_way_t_in_right_tmpl.ppd",      "/prefab2/cross_temp/ger/ger_r2_one_way_x_r1_one_way_t_in_right_tmpl.pmd",      "default",    "ger_1",  0.78f),
            ("ch_2k001", "/prefab2/cross_temp/ger/ger_r3_one_way_x_r3_one_way_t_tmpl.ppd",               "/prefab2/cross_temp/ger/ger_r3_one_way_x_r3_one_way_t_tmpl.pmd",               "default",    "ger_1",  0.78f),
            ("ch_42035", "/prefab2/fork_temp/ger/ger_r2_one_way_joint_straight.ppd",                     "/prefab2/fork_temp/ger/ger_r2_one_way_joint_straight.pmd",                     "default",    "ger_1",  0.86f),
            ("mod_ger_22","/prefab2/fork_temp/ger/ger_hw2_one_way_joint_tmpl.ppd",                       "/prefab2/fork_temp/ger/ger_hw2_one_way_joint_tmpl.pmd",                       "sh_ger",     "ger_1",  0.86f),
            // 3-way one-way splits / exits (IN + OUT + OUT)
            ("ch_4203f", "/prefab2/cross_temp/ger/ger_r2_one_way_x_r1_one_way_t_out_left_tmpl.ppd",      "/prefab2/cross_temp/ger/ger_r2_one_way_x_r1_one_way_t_out_left_tmpl.pmd",      "default",    "ger_1",  0.78f),
            ("ch_4201y", "/prefab2/cross_temp/ger/ger_r2_one_way_left_exit.ppd",                         "/prefab2/cross_temp/ger/ger_r2_one_way_left_exit.pmd",                         "default",    "ger_1",  0.82f),
            ("ch_4202v", "/prefab2/fork_temp/ger/ger_r2_one_way_split_right_tmpl.ppd",                   "/prefab2/fork_temp/ger/ger_r2_one_way_split_right_tmpl.pmd",                   "default",    "ger_1",  0.82f),
            ("ch_42036", "/prefab2/fork_temp/ger/ger_r2_one_way_joint_straight_mirrored.ppd",            "/prefab2/fork_temp/ger/ger_r2_one_way_joint_straight_mirrored.pmd",            "default",    "ger_1",  0.86f),
            ("mod_ger_21","/prefab2/fork_temp/ger/ger_hw2_one_way_joint_mirrored_tmpl.ppd",              "/prefab2/fork_temp/ger/ger_hw2_one_way_joint_mirrored_tmpl.pmd",              "sh_ger",     "ger_1",  0.86f),
            // 3-way mixed (2W + 2W + IN/OUT, 2W + IN + OUT)
            ("ch_4201m", "/prefab2/cross_temp/ger/ger_r1_narrow_x_oneway_in.ppd",                        "/prefab2/cross_temp/ger/ger_r1_narrow_x_oneway_in.pmd",                        "default",    "ger_1",  0.78f),
            ("ch_4201n", "/prefab2/cross_temp/ger/ger_r1_narrow_x_oneway_out.ppd",                       "/prefab2/cross_temp/ger/ger_r1_narrow_x_oneway_out.pmd",                       "default",    "ger_1",  0.78f),
            ("at_2i012", "/prefab2/cross_temp/at/at_r2_one_way_x_r1_narrow_t_tmpl.ppd",                  "/prefab2/cross_temp/at/at_r2_one_way_x_r1_narrow_t_tmpl.pmd",                  "no_lines",   "ger_1",  0.78f),
            ("ch_4202u", "/prefab2/fork_temp/ger/ger_r1_split_one_way_mirrored_tmpl.ppd",                "/prefab2/fork_temp/ger/ger_r1_split_one_way_mirrored_tmpl.pmd",                "default",    "ger_1",  0.80f),
            ("ch_4201p", "/prefab2/fork_temp/ger/ger_r1_exit_mirrored_oneway.ppd",                       "/prefab2/fork_temp/ger/ger_r1_exit_mirrored_oneway.pmd",                       "default",    "ger_1",  0.80f),
            // 4-way one-way & mixed crossings
            ("mod_ger_93","/prefab2/cross_temp/ger/ger_r2_one_way_x_r2_one_way_tmpl.ppd",                "/prefab2/cross_temp/ger/ger_r2_one_way_x_r2_one_way_tmpl.pmd",                "clean",      "ger_1",  0.78f),
            ("mod_ger_2", "/prefab2/cross_temp/ger/ger_r1_narrow_x_r1_exit_tmpl.ppd",                    "/prefab2/cross_temp/ger/ger_r1_narrow_x_r1_exit_tmpl.pmd",                    "sh_ger_1",   "ger_1",  0.78f),
            ("ch_4201z", "/prefab2/cross_temp/ger/ger_r1_x_r1_exit_x_r2_one_way_tmpl.ppd",               "/prefab2/cross_temp/ger/ger_r1_x_r1_exit_x_r2_one_way_tmpl.pmd",               "default",    "ger_1",  0.78f),
            ("ch_4201za","/prefab2/cross_temp/ger/ger_r1_x_r1_r1_one_way_tmpl.ppd",                      "/prefab2/cross_temp/ger/ger_r1_x_r1_r1_one_way_tmpl.pmd",                      "default",    "ger_1",  0.78f),
        };
        var loadedTemplates = templateSpecs
            .Select(s => BuildJunctionTemplate(s.Unit, s.PpdPath, s.PmdPath, s.PreferredVar, s.PreferredLook, s.MinCosAngle, LoadPrefabAsset))
            .Where(t => t.NodeFlow[0] != "OUT")
            .ToList();
        var templatesBySig = new Dictionary<(int Degree, string Sig), List<LoadedJunctionTemplate>>();
        foreach (var t in loadedTemplates)
        {
            var sig = (t.Ppd.Nodes.Count, string.Join(",", t.NodeFlow.OrderBy(f => f)));
            AddAdj(templatesBySig, sig, t);
        }

        var endpointAdj = new Dictionary<long, List<(int ChainIdx, bool IsStart)>>();
        for (int i = 0; i < mergedChains.Count; i++)
        {
            var ch = mergedChains[i];
            if (ch.nodes[0].osm_node is long sn) AddAdj(endpointAdj, sn, (i, true));
            if (ch.nodes[^1].osm_node is long en) AddAdj(endpointAdj, en, (i, false));
        }

        int tJunctionsSkipped = 0;
        int xJunctionsSkipped = 0;
        var chainTrimStart = new Dictionary<int, (Vector3 Pos, float TrimDist)>();
        var chainTrimEnd = new Dictionary<int, (Vector3 Pos, float TrimDist)>();
        var plannedJunctions = new List<PlannedJunction>();

        foreach (var (nid, arms) in endpointAdj)
        {
            if (arms.Count is not (3 or 4)) continue;
            if (arms.Any(a => mergedChains[a.ChainIdx].bridge || mergedChains[a.ChainIdx].tunnel)) continue;
            if (arms.Select(a => a.ChainIdx).Distinct().Count() != arms.Count) continue;

            var jPos = ArmPos(mergedChains[arms[0].ChainIdx], arms[0].IsStart);
            var armInfos = new List<(int ChainIdx, bool IsStart, Vector2 Dir2D, float Len, string Flow)>();
            bool ok = true;
            foreach (var a in arms)
            {
                var ch = mergedChains[a.ChainIdx];
                var other = OtherEndDir(ch, a.IsStart, jPos);
                if (other.LengthSquared() < 1e-4f) { ok = false; break; }
                string flow = !ch.oneway ? "2W" : (a.IsStart ? "OUT" : "IN");
                armInfos.Add((a.ChainIdx, a.IsStart, Vector2.Normalize(other), (float)ch.length_m, flow));
            }
            if (!ok) { if (arms.Count == 3) tJunctionsSkipped++; else xJunctionsSkipped++; continue; }

            var sigKey = (arms.Count, string.Join(",", armInfos.Select(a => a.Flow).OrderBy(f => f)));
            if (!templatesBySig.TryGetValue(sigKey, out var candidates))
            {
                if (arms.Count == 3) tJunctionsSkipped++; else xJunctionsSkipped++;
                continue;
            }

            LoadedJunctionTemplate? bestTmpl = null;
            float bestScore = float.MinValue;
            float bestYaw = 0f;
            List<PlannedJunctionArm>? bestArms = null;

            foreach (var tmpl in candidates)
            {
                for (int anchorArm = 0; anchorArm < armInfos.Count; anchorArm++)
                {
                    if (armInfos[anchorArm].Flow != tmpl.NodeFlow[0]) continue;
                    float? yawOpt = SolveYaw(tmpl.LocalOutDir[0], armInfos[anchorArm].Dir2D);
                    if (yawOpt is null) continue;
                    float yaw = yawOpt.Value;
                    var rot = Quaternion.CreateFromYawPitchRoll(yaw, 0f, 0f);

                    // Match remaining nodes (1..N-1) to remaining arms via greedy/exact best permutation
                    var remArms = Enumerable.Range(0, armInfos.Count).Where(i => i != anchorArm).ToArray();
                    foreach (var perm in Permutations(remArms))
                    {
                        bool match = true;
                        float score = Vector2.Dot(RotateXZ(tmpl.LocalOutDir[0], rot), armInfos[anchorArm].Dir2D);
                        var paired = new List<(int NodeIdx, int ArmIdx)>(armInfos.Count) { (0, anchorArm) };
                        for (int k = 0; k < perm.Length; k++)
                        {
                            int nodeIdx = k + 1;
                            int armIdx = perm[k];
                            if (armInfos[armIdx].Flow != tmpl.NodeFlow[nodeIdx]) { match = false; break; }
                            float dot = Vector2.Dot(RotateXZ(tmpl.LocalOutDir[nodeIdx], rot), armInfos[armIdx].Dir2D);
                            if (dot < tmpl.MinCosAngle) { match = false; break; }
                            score += dot;
                            paired.Add((nodeIdx, armIdx));
                        }
                        if (!match) continue;

                        // Ensure every arm has enough length to trim without colliding with an existing junction at its far end
                        bool lenOk = true;
                        var candidateArms = new List<PlannedJunctionArm>(armInfos.Count);
                        foreach (var (nodeIdx, armIdx) in paired)
                        {
                            var a = armInfos[armIdx];
                            float trimDist = tmpl.ArmRadius[nodeIdx] + 2.0f;
                            bool alreadyTrimmedSameEnd = a.IsStart ? chainTrimStart.ContainsKey(a.ChainIdx) : chainTrimEnd.ContainsKey(a.ChainIdx);
                            if (alreadyTrimmedSameEnd) { lenOk = false; break; }
                            float otherTrim = a.IsStart
                                ? (chainTrimEnd.TryGetValue(a.ChainIdx, out var te) ? te.TrimDist : 0f)
                                : (chainTrimStart.TryGetValue(a.ChainIdx, out var ts) ? ts.TrimDist : 0f);
                            if (trimDist + otherTrim + 8.0f > a.Len) { lenOk = false; break; }
                            var worldArmPos = jPos + Vector3.Transform(tmpl.LocalOffset[nodeIdx], rot);
                            candidateArms.Add(new PlannedJunctionArm(a.ChainIdx, a.IsStart, (ushort)nodeIdx, worldArmPos, trimDist));
                        }
                        if (!lenOk) continue;

                        if (score > bestScore)
                        {
                            bestScore = score;
                            bestTmpl = tmpl;
                            bestYaw = yaw;
                            bestArms = candidateArms;
                        }
                    }
                }
            }

            if (bestTmpl is null || bestArms is null)
            {
                if (arms.Count == 3) tJunctionsSkipped++; else xJunctionsSkipped++;
                continue;
            }

            foreach (var am in bestArms)
            {
                if (am.IsStart) chainTrimStart[am.ChainIdx] = (am.ArmPos, am.TrimDist);
                else chainTrimEnd[am.ChainIdx] = (am.ArmPos, am.TrimDist);
            }
            plannedJunctions.Add(new PlannedJunction(nid, bestTmpl, jPos, bestYaw, bestArms));
        }

        int chainsReversedForJunctions = OrientTwoWayChainsForJunctions(
            mergedChains, plannedJunctions, chainTrimStart, chainTrimEnd);

        // 5. Build OSM roads
        var osmRoadStartNodes = new Dictionary<int, INode>();
        var osmRoadEndNodes = new Dictionary<int, INode>();
        var lookCounts = new Dictionary<string, int>();
        int chainsBuilt = 0;
        int chainsSkipped = 0;
        int segmentsBuilt = 0;
        int bridgeChains = 0;
        int tunnelChains = 0;
        float minX = float.MaxValue, maxX = float.MinValue;
        float minY = float.MaxValue, maxY = float.MinValue;
        float minZ = float.MaxValue, maxZ = float.MinValue;

        for (int ci = 0; ci < mergedChains.Count; ci++)
        {
            var chain = mergedChains[ci];
            var pts = FilterPoints(chain.nodes, minStepM: 4.5f, maxStepM: 900f);
            if (chainTrimStart.TryGetValue(ci, out var ts)) pts = TrimStart(pts, ts.Pos, ts.TrimDist);
            if (chainTrimEnd.TryGetValue(ci, out var te)) pts = TrimEnd(pts, te.Pos, te.TrimDist);
            if (pts.Count < 2)
            {
                chainsSkipped++;
                continue;
            }

            var look = SelectRoadLook(chain, chosenLooks);
            bool suppressTerrain = chain.bridge || chain.tunnel;
            float terrainSize = suppressTerrain ? 0f : 12f;
            if (chain.bridge) bridgeChains++;
            if (chain.tunnel) tunnelChains++;

            Road road = Road.Add(map, pts[0], pts[1], look, terrainSize, terrainSize);
            ConfigureRoad(road, suppressTerrain, hkCountryId);
            EnsureSector(pts[0]);
            EnsureSector(pts[1]);
            osmRoadStartNodes[ci] = road.Node;
            segmentsBuilt++;

            for (int i = 2; i < pts.Count; i++)
            {
                road = road.Append(pts[i]);
                ConfigureRoad(road, suppressTerrain, hkCountryId);
                EnsureSector(pts[i]);
                segmentsBuilt++;
            }
            osmRoadEndNodes[ci] = road.ForwardNode;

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

        // Attach planned OSM 3-way & 4-way intersection prefabs directly to trimmed road nodes
        int osmTJunctionsAttached = 0;
        int osmTArmsAttached = 0;
        int osmTArmsPolarityConflict = 0;
        int osmTArmsAttachError = 0;
        int osmXJunctionsAttached = 0;
        int osmXArmsAttached = 0;
        int osmXArmsPolarityConflict = 0;
        int osmXArmsAttachError = 0;
        var junctionUnitCounts = new Dictionary<string, int>();
        var placedJunctionUids = new List<(ulong Uid, int Degree)>();

        foreach (var pj in plannedJunctions)
        {
            var tmpl = pj.Template;
            bool is4Way = tmpl.Ppd.Nodes.Count == 4;
            var rot = Quaternion.CreateFromYawPitchRoll(pj.Yaw, 0f, 0f);
            var node0Pos = pj.Pos + Vector3.Transform(tmpl.LocalOffset[0], rot);
            EnsureSector(node0Pos);
            var pf = Prefab.Add(map, node0Pos, tmpl.Unit, tmpl.Ppd, tmpl.Model, rot);
            pf.LeftHandTraffic = true;
            pf.ShowInUiMap = true;
            pf.Variant = tmpl.Variant;
            pf.Look = tmpl.Look;
            foreach (var n in pf.Nodes) EnsureSector(n.Position);

            for (int ai = 0; ai < pj.Arms.Count; ai++)
            {
                var am = pj.Arms[ai];
                // Prefab node 0 (origin) only accepts Road.ForwardNode (!IsStart); slave nodes 1..N-1 accept either end.
                if (am.PrefabNodeIdx == 0 && am.IsStart)
                {
                    if (is4Way) osmXArmsPolarityConflict++; else osmTArmsPolarityConflict++;
                    continue;
                }
                var mapNode = am.IsStart
                    ? osmRoadStartNodes.GetValueOrDefault(am.ChainIdx)
                    : osmRoadEndNodes.GetValueOrDefault(am.ChainIdx);
                if (mapNode is null) continue;
                try
                {
                    pf.Attach(am.PrefabNodeIdx, mapNode);
                    if (is4Way) osmXArmsAttached++; else osmTArmsAttached++;
                }
                catch
                {
                    if (is4Way) osmXArmsAttachError++; else osmTArmsAttachError++;
                }
            }
            if (is4Way) osmXJunctionsAttached++; else osmTJunctionsAttached++;
            junctionUnitCounts[tmpl.Unit] = junctionUnitCounts.GetValueOrDefault(tmpl.Unit) + 1;
            placedJunctionUids.Add((pf.Uid, tmpl.Ppd.Nodes.Count));
        }

        // 6. Add CityArea(s)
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

        // 7. Build connected Tsing Yi starter 5-prefab spine + regional district hubs snapped to OSM roads
        var allRoadPts = mergedChains.SelectMany(r => r.nodes).Select(n => new Vector2(n.x, n.z)).ToList();
        var starterSpecs = new (string Label, string Unit, string PpdPath, string PmdPath, Vector3 Offset)[]
        {
            ("garage",        "43002",    "/prefab/garage_player/garage_small_01.ppd",                "/prefab/garage_player/garage_small_01.pmd",                new Vector3(0f,   0f, 0f)),
            ("bus_station",   "1bus",     "/prefab2/bus_station/type_01/bus_station_01_bus.ppd",      "/prefab2/bus_station/type_01/bus_station_01_bus.pmd",      new Vector3(130f, 0f, 0f)),
            ("scania_dealer", "dealer16", "/prefab2/truck_dealer/scania/scania_truck_dealer_small.ppd", "/prefab2/truck_dealer/scania/scania_truck_dealer_small.pmd", new Vector3(260f, 0f, 0f)),
            ("volvo_dealer",  "dealer20", "/prefab2/truck_dealer/volvo/volvo_truck_dealer_small.ppd",   "/prefab2/truck_dealer/volvo/volvo_truck_dealer_small.pmd",   new Vector3(390f, 0f, 0f)),
            ("man_dealer",    "dealer12", "/prefab2/truck_dealer/man/man_truck_dealer_small.ppd",       "/prefab2/truck_dealer/man/man_truck_dealer_small.pmd",       new Vector3(520f, 0f, 0f)),
        };
        var regionalGarageCities = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            "central", "tsimshatsui", "shatin", "tuenmun", "airport"
        };

        var occupiedPads = new List<(float xMin, float xMax, float zMin, float zMax)>();
        var claimedOsmNodes = new HashSet<INode>();
        var placedPrefabs = new List<object>();
        int garagesPlaced = 0;
        int busStopsPlaced = 0;
        int dealersPlaced = 0;
        int expectedHubPrefabs = 0;
        int hubsSnappedToOsm = 0;
        var hubSnapDetails = new List<object>();

        // Precompute free open ground OSM start nodes once for fast district hub snapping
        // (allows one-way outgoing start nodes too, e.g. Airport/Central/TST divided arterials,
        // since traffic flows cleanly from prefab[1] -> connector -> target.Node).
        var freeStartCandidates = osmRoadStartNodes
            .Where(kv =>
                !mergedChains[kv.Key].bridge &&
                !mergedChains[kv.Key].tunnel &&
                kv.Value.BackwardItem is null &&
                kv.Value.ForwardItem is Road)
            .Select(kv => (ChainIdx: kv.Key, Node: kv.Value, RoadUid: ((Road)kv.Value.ForwardItem!).Uid, Highway: mergedChains[kv.Key].highway, OneWay: mergedChains[kv.Key].oneway))
            .ToList();
        var compSizes = new Dictionary<ulong, int>();
        foreach (var c in freeStartCandidates)
        {
            if (!compSizes.ContainsKey(c.RoadUid))
            {
                var vis = BfsFromItem(map, c.RoadUid);
                int cnt = vis.Count;
                foreach (var u in vis) compSizes[u] = cnt;
            }
        }

        Prefab PlacePrefab(string label, string cityUnit, string unit, string ppdPath, string pmdPath, Vector3 pos)
        {
            var (ppd, model) = LoadPrefabAsset(ppdPath, pmdPath);
            EnsureSector(pos);
            var pf = Prefab.Add(map, pos, unit, ppd, model, Quaternion.Identity);
            pf.LeftHandTraffic = true;
            pf.ShowInUiMap = true;
            if (model.Variants.Count > 0) pf.Variant = model.Variants[0].Name;
            if (model.Looks.Count > 0) pf.Look = model.Looks[0].Name;
            foreach (var slave in pf.SlaveItems)
            {
                if (slave is Garage g) { g.CityName = cityUnit; if (!g.IsBuyPoint) garagesPlaced++; }
                else if (slave is BusStop bs) { bs.CityName = cityUnit; busStopsPlaced++; }
                else if (slave is Service svc && svc.ServiceType == ServiceType.TruckDealer) dealersPlaced++;
            }
            foreach (var n in pf.Nodes) EnsureSector(n.Position);
            expectedHubPrefabs++;
            placedPrefabs.Add(new { label, city = cityUnit, unit = $"prefab.{unit}", variant = pf.Variant.ToString(), look = pf.Look.ToString(), x = pos.X, y = pos.Y, z = pos.Z, slave_count = pf.SlaveItems.Count });
            return pf;
        }

        void LinkChain(List<Prefab> chain)
        {
            for (int i = 0; i < chain.Count - 1; i++)
            {
                var r = chain[i].AppendRoad(1, chain[i + 1].Nodes[0].Position, chosenLooks["city_tw_1"], 10f, 10f);
                ConfigureRoad(r, false, hkCountryId);
                EnsureSector(r.Node.Position);
                EnsureSector(r.ForwardNode.Position);
                chain[i + 1].Attach(0, r.ForwardNode);
                segmentsBuilt++;
            }
        }

        int HwRank(string hw) => hw switch
        {
            "secondary" => 4,
            "primary" => 3,
            "tertiary" or "unclassified" or "residential" => 2,
            "trunk" => 1,
            _ => 0,
        };

        (bool Snapped, float DistM) SnapEndToOsm(Prefab exitPrefab, string cityUnit, float maxPreferredDist, float maxFallbackDist)
        {
            var exitStart = exitPrefab.Nodes[1].Position;
            var available = freeStartCandidates
                .Where(c => !claimedOsmNodes.Contains(c.Node) && c.Node.BackwardItem is null)
                .Select(c => (c.Node, c.RoadUid, c.Highway, c.OneWay, Dist: Vector3.Distance(exitStart, c.Node.Position)))
                .Where(c => c.Dist >= 40f && c.Dist <= maxFallbackDist)
                .ToList();
            var near = available.Where(c => c.Dist <= maxPreferredDist).ToList();
            var pool = near.Count > 0 ? near : available;
            var surfacePool = pool.Where(c => c.Highway is not ("motorway" or "motorway_link")).ToList();
            if (surfacePool.Count > 0) pool = surfacePool;
            var best = pool
                .OrderByDescending(c => compSizes.GetValueOrDefault(c.RoadUid, 1))
                .ThenByDescending(c => !c.OneWay)
                .ThenByDescending(c => HwRank(c.Highway))
                .ThenBy(c => c.Dist)
                .FirstOrDefault();

            if (best.Node is not null)
            {
                int steps = Math.Max(2, (int)MathF.Ceiling(best.Dist / 160f));
                Road? conn = null;
                for (int s = 1; s <= steps; s++)
                {
                    float t = s / (float)steps;
                    var p = Vector3.Lerp(exitStart, best.Node.Position, t);
                    EnsureSector(p);
                    conn = conn is null ? exitPrefab.AppendRoad(1, p, chosenLooks["city_tw_1"], 12f, 12f) : conn.Append(p);
                    ConfigureRoad(conn, false, hkCountryId);
                    segmentsBuilt++;
                }
                if (conn is not null)
                {
                    try
                    {
                        best.Node.Merge(conn.ForwardNode);
                        claimedOsmNodes.Add(best.Node);
                        hubsSnappedToOsm++;
                        hubSnapDetails.Add(new { city = cityUnit, snapped = true, highway = best.Highway, oneway = best.OneWay, dist_m = MathF.Round(best.Dist, 1), component_size = compSizes.GetValueOrDefault(best.RoadUid, 1) });
                        return (true, best.Dist);
                    }
                    catch { /* fallback stub below if node merge rejected */ }
                }
            }
            var stubEnd = exitStart + new Vector3(45f, 0f, 0f);
            var stub = exitPrefab.AppendRoad(1, stubEnd, chosenLooks["city_tw_1"], 8f, 8f);
            ConfigureRoad(stub, false, hkCountryId);
            EnsureSector(stubEnd);
            segmentsBuilt++;
            hubSnapDetails.Add(new { city = cityUnit, snapped = false, dist_m = 0f, component_size = 0 });
            return (false, 0f);
        }

        // Starter Tsing Yi 5-prefab connected hub spine
        var hubBase = FindClearPad(hubAnchor, allRoadPts, occupiedPads, width: 650f, depth: 200f);
        var starterChain = starterSpecs.Select(s => PlacePrefab(s.Label, hubCityUnit, s.Unit, s.PpdPath, s.PmdPath, hubBase + s.Offset)).ToList();
        LinkChain(starterChain);
        var starterSnap = SnapEndToOsm(starterChain[^1], hubCityUnit, maxPreferredDist: 900f, maxFallbackDist: 2200f);
        var starterUids = starterChain.Select(p => p.Uid).ToList();

        // Regional district hubs across the other 14 HK districts
        if (isFullMap)
        {
            foreach (var city in cities)
            {
                if (string.Equals(city.unit, hubCityUnit, StringComparison.OrdinalIgnoreCase)) continue;
                float cityY = ComputeStreetElevation(mergedChains, new Vector2(city.x, city.z), city.y);
                var anchorPos = new Vector3(city.x, cityY, city.z);
                bool addGarage = regionalGarageCities.Contains(city.unit);
                var padOrigin = FindClearPad(anchorPos, allRoadPts, occupiedPads, width: addGarage ? 250f : 115f, depth: 120f);
                var localChain = new List<Prefab>();
                if (addGarage)
                {
                    localChain.Add(PlacePrefab($"garage_{city.unit}", city.unit, "43002", "/prefab/garage_player/garage_small_01.ppd", "/prefab/garage_player/garage_small_01.pmd", padOrigin));
                    localChain.Add(PlacePrefab($"bus_station_{city.unit}", city.unit, "1bus", "/prefab2/bus_station/type_01/bus_station_01_bus.ppd", "/prefab2/bus_station/type_01/bus_station_01_bus.pmd", padOrigin + new Vector3(130f, 0f, 0f)));
                }
                else
                {
                    localChain.Add(PlacePrefab($"bus_station_{city.unit}", city.unit, "1bus", "/prefab2/bus_station/type_01/bus_station_01_bus.ppd", "/prefab2/bus_station/type_01/bus_station_01_bus.pmd", padOrigin));
                }
                LinkChain(localChain);
                SnapEndToOsm(localChain[^1], city.unit, maxPreferredDist: 900f, maxFallbackDist: 2200f);
            }
        }

        // 8. Victoria Harbour & Hong Kong coastal sea plane (y=0.0m, wtr_tran_15) + seabed (y=-2.5m, "0")
        int waterPatches = 0;
        if (hasCalmWater && minX < maxX && minZ < maxZ)
        {
            float patchSize = isFullMap ? 2000f : 800f;
            float startX = MathF.Floor((minX - 1200f) / patchSize) * patchSize;
            float endX = MathF.Ceiling((maxX + 1200f) / patchSize) * patchSize;
            float startZ = MathF.Floor((minZ - 1200f) / patchSize) * patchSize;
            float endZ = MathF.Ceiling((maxZ + 1200f) / patchSize) * patchSize;
            for (float wx = startX; wx <= endX; wx += patchSize)
            {
                for (float wz = startZ; wz <= endZ; wz += patchSize)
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
        }

        foreach (var node in map.Nodes.Values)
        {
            node.ForwardCountry = hkCountryId;
            node.BackwardCountry = hkCountryId;
        }

        // 9. Stage & save binary map
        Directory.CreateDirectory(outModDir);
        var stageDir = Path.Combine(outModDir, "mod_staging");
        if (Directory.Exists(stageDir)) Directory.Delete(stageDir, recursive: true);
        var mapDir = Path.Combine(stageDir, "map");
        var defCountryDir = Path.Combine(stageDir, "def", "country");
        var defCityDir = Path.Combine(stageDir, "def", "city");
        Directory.CreateDirectory(mapDir);
        Directory.CreateDirectory(defCountryDir);
        Directory.CreateDirectory(defCityDir);

        map.Save(mapDir, mapName, cleanSectorDirectory: true);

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
$@"Standalone 1:1 Hong Kong ({mapName}) v{modVersion} generated from cached OpenStreetMap (ODbL), {(string.IsNullOrWhiteSpace(dataset.source_dtm) ? "AWS Skadi elevation tiles" : "Lands Department 5m bare-earth DTM (AWS Skadi fallback)")}.
Target game: ETS2 {baseMapVersion} (map format 907, left-hand traffic).
Includes merged degree-2 road chains, smoothed ground elevations, cross-harbour & mountain tunnels, stock prefab.273 T-junctions & prefab.271 X-junctions, calm harbour sea/seabed planes, connected Tsing Yi 5-prefab starter spine, and road-snapped regional hubs across {cities.Count} HK districts.
Run Map > Recompute map (F8) in ETS2 Map Editor before testing driving or Coach Mode. Runtime unverified.
", new UTF8Encoding(false));

        File.WriteAllText(Path.Combine(stageDir, "def", "country.hongkong.sii"),
            $"SiiNunit\n{{\n@include \"country/{CountryUnit}.sui\"\n}}\n", new UTF8Encoding(false));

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
            $"SiiNunit\n{{\n{cityIncludes}\n}}\n", new UTF8Encoding(false));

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

        // 10. Full round-trip binary verification + starter BFS check
        var mbdPath = Path.Combine(mapDir, $"{mapName}.mbd");
        uint coreVersion = BitConverter.ToUInt32(File.ReadAllBytes(mbdPath), 0);
        if (coreVersion != 907)
            throw new InvalidDataException($"Unexpected CoreMapVersion {coreVersion} (expected 907).");

        var reloaded = Map.Open(mbdPath);
        var reloadedRoads = reloaded.MapItems.Values.OfType<Road>().ToList();
        var reloadedCities = reloaded.MapItems.Values.OfType<CityArea>().ToList();
        var reloadedPrefabs = reloaded.MapItems.Values.OfType<Prefab>().ToList();
        var reloadedGarages = reloaded.MapItems.Values.OfType<Garage>().Where(g => !g.IsBuyPoint).ToList();
        var reloadedBusStops = reloaded.MapItems.Values.OfType<BusStop>().ToList();
        var reloadedDealers = reloaded.MapItems.Values.OfType<Service>().Where(s => s.ServiceType == ServiceType.TruckDealer).ToList();
        var reloadedPatches = reloaded.MapItems.Values.OfType<BezierPatch>().ToList();

        int expectedTotalPrefabs = expectedHubPrefabs + osmTJunctionsAttached + osmXJunctionsAttached;
        if (reloadedRoads.Count != segmentsBuilt)
            throw new InvalidDataException($"Round-trip road count mismatch: {reloadedRoads.Count} vs {segmentsBuilt}");
        if (reloadedCities.Count != cities.Count)
            throw new InvalidDataException($"Round-trip CityArea count mismatch: {reloadedCities.Count} vs {cities.Count}");
        if (reloadedPrefabs.Count != expectedTotalPrefabs)
            throw new InvalidDataException($"Round-trip prefab count mismatch: {reloadedPrefabs.Count} vs {expectedTotalPrefabs}");
        if (reloadedGarages.Count != garagesPlaced || reloadedBusStops.Count != busStopsPlaced || reloadedDealers.Count != dealersPlaced)
            throw new InvalidDataException($"Hub slave mismatch: garages={reloadedGarages.Count}/{garagesPlaced}, busStops={reloadedBusStops.Count}/{busStopsPlaced}, dealers={reloadedDealers.Count}/{dealersPlaced}");
        if (reloadedPatches.Count != waterPatches * 2)
            throw new InvalidDataException($"BezierPatch mismatch: {reloadedPatches.Count} vs {waterPatches * 2}");

        var busStopCities = new HashSet<string>(reloadedBusStops.Select(b => b.CityName.ToString()), StringComparer.OrdinalIgnoreCase);
        foreach (var city in cities)
            if (!busStopCities.Contains(city.unit))
                throw new InvalidDataException($"Missing BusStop for district '{city.unit}' after round-trip.");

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

        var starterVisited = BfsFromItem(reloaded, starterUids[0]);
        int starterConnected = starterUids.Count(uid => starterVisited.Contains(uid));
        if (starterConnected != starterUids.Count)
            throw new InvalidDataException($"Starter hub BFS FAILED: {starterConnected}/{starterUids.Count}");
        int starterReachableRoads = reloadedRoads.Count(r => starterVisited.Contains(r.Uid));
        if (starterSnap.Snapped && starterReachableRoads <= starterUids.Count)
            throw new InvalidDataException($"Starter hub OSM snap FAILED: only {starterReachableRoads} roads reachable.");

        int reloadedTAttachedArms = 0;
        int reloadedXAttachedArms = 0;
        foreach (var (uid, degree) in placedJunctionUids)
        {
            if (reloaded.MapItems.TryGetValue(uid, out var item) && item is Prefab rp)
            {
                int attached = rp.Nodes.Count(n => n.BackwardItem is Road || n.ForwardItem is Road);
                if (degree == 4) reloadedXAttachedArms += attached;
                else reloadedTAttachedArms += attached;
            }
        }
        if (reloadedTAttachedArms != osmTArmsAttached)
            throw new InvalidDataException($"Round-trip 3-way junction arm mismatch: {reloadedTAttachedArms} vs {osmTArmsAttached}");
        if (reloadedXAttachedArms != osmXArmsAttached)
            throw new InvalidDataException($"Round-trip 4-way junction arm mismatch: {reloadedXAttachedArms} vs {osmXArmsAttached}");

        // 11. Package uncompressed ZIP (.scs)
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
            source_dtm = dataset.source_dtm,
            country_unit = CountryUnit,
            country_id = hkCountryId,
            left_hand_traffic = true,
            city_units = cities.Select(c => c.unit).ToList(),
            sectors = sectors.Count,
            sector_files = sectorFiles,
            degree2_chains_merged = degree2Merged,
            ground_nodes_smoothed = smoothedGroundNodes,
            chains_built = chainsBuilt,
            chains_skipped = chainsSkipped,
            bridge_chains = bridgeChains,
            tunnel_chains = tunnelChains,
            road_segments = segmentsBuilt,
            total_nodes = reloaded.Nodes.Count,
            prefabs_total = reloadedPrefabs.Count,
            osm_t_junctions_placed = osmTJunctionsAttached,
            osm_t_junctions_skipped = tJunctionsSkipped,
            osm_t_junction_arms_attached = osmTArmsAttached,
            osm_t_junction_arms_polarity_conflict = osmTArmsPolarityConflict,
            osm_t_junction_arms_attach_error = osmTArmsAttachError,
            osm_x_junctions_placed = osmXJunctionsAttached,
            osm_x_junctions_skipped = xJunctionsSkipped,
            osm_x_junction_arms_attached = osmXArmsAttached,
            osm_x_junction_arms_polarity_conflict = osmXArmsPolarityConflict,
            osm_x_junction_arms_attach_error = osmXArmsAttachError,
            osm_junctions_by_prefab = junctionUnitCounts,
            chains_reversed_for_junctions = chainsReversedForJunctions,
            hub_city = hubCityUnit,
            hub_origin = new { x = hubBase.X, y = hubBase.Y, z = hubBase.Z },
            starter_bfs_connected = $"{starterConnected}/{starterUids.Count}",
            starter_snapped_to_osm = starterSnap.Snapped,
            starter_snap_distance_m = MathF.Round(starterSnap.DistM, 1),
            starter_reachable_road_segments = starterReachableRoads,
            hubs_snapped_to_osm = $"{hubsSnappedToOsm}/{cities.Count}",
            hub_snap_details = hubSnapDetails,
            hub_counts = new { garages = reloadedGarages.Count, bus_stops = reloadedBusStops.Count, dealers = reloadedDealers.Count },
            water_patches = waterPatches,
            seabed_patches = waterPatches,
            water_material = hasCalmWater ? "terrain_mat.wtr_tran_15" : "none",
            road_look_counts = lookCounts,
            bounds_m = new { minX, maxX, minY, maxY, minZ, maxZ },
            roundtrip_verified = true,
            stock_road_looks_verified = true,
            runtime_verified = false,
            notes = new[]
            {
                "v0.5 hk_full adds interior OSM junction splitting and stock ETS2 one-way, mixed, and two-way 3-way/4-way intersection prefabs (ger_*/at_2i012/273/271) alongside cross-harbour/mountain tunnels, O(N) degree-2 merging, smoothed ground elevations, Victoria Harbour sea/seabed planes, connected Tsing Yi 5-prefab starter spine, and road-snapped regional hubs.",
                "Tunnel portal/tube scenery props and arterial T-junction hub taps await v0.6.",
                $"Open in ETS2 Map Editor (-edit {mapName}) and run Map > Recompute map (F8) before testing driving or Coach Mode."
            }
        };
        var reportPath = Path.Combine(outModDir, $"{mapName.ToUpperInvariant()}_BUILD_REPORT.json");
        File.WriteAllText(reportPath, JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }) + "\n", Encoding.UTF8);
        Console.WriteLine(JsonSerializer.Serialize(report, new JsonSerializerOptions { WriteIndented = true }));
        return 0;
    }

    private static (List<RoadChain> Chains, int MergedCount) MergeDegree2ChainsLinear(List<RoadChain> input)
    {
        var chains = input.Select(c => new RoadChain
        {
            osm_way_id = c.osm_way_id,
            highway = c.highway,
            oneway = c.oneway,
            lanes = c.lanes,
            bridge = c.bridge,
            tunnel = c.tunnel,
            layer = c.layer,
            name = c.name,
            @ref = c.@ref,
            length_m = c.length_m,
            nodes = c.nodes.Select(n => new RoadPoint { osm_node = n.osm_node, x = n.x, y = n.y, z = n.z }).ToList()
        }).ToList();

        var adj = new Dictionary<long, List<(int Idx, bool IsStart)>>();
        for (int i = 0; i < chains.Count; i++)
        {
            var ch = chains[i];
            if (ch.nodes.Count < 2) continue;
            if (ch.nodes[0].osm_node is long s) AddAdj(adj, s, (i, true));
            if (ch.nodes[^1].osm_node is long e) AddAdj(adj, e, (i, false));
        }

        bool CanPair(int aIdx, bool aStart, int bIdx, bool bStart)
        {
            if (aIdx == bIdx) return false;
            var a = chains[aIdx];
            var b = chains[bIdx];
            if (a.highway != b.highway || a.oneway != b.oneway || a.lanes != b.lanes || a.bridge != b.bridge || a.tunnel != b.tunnel)
                return false;
            if (a.oneway && aStart == bStart) return false;
            return true;
        }

        var used = new bool[chains.Count];
        var result = new List<RoadChain>(chains.Count);
        int merged = 0;

        for (int startIdx = 0; startIdx < chains.Count; startIdx++)
        {
            if (used[startIdx] || chains[startIdx].nodes.Count < 2) continue;
            used[startIdx] = true;
            var acc = chains[startIdx];

            bool Extend(bool forward)
            {
                var nodeOpt = forward ? acc.nodes[^1].osm_node : acc.nodes[0].osm_node;
                if (nodeOpt is not long nid || !adj.TryGetValue(nid, out var list) || list.Count != 2) return false;
                var other = list.FirstOrDefault(e => !used[e.Idx]);
                if (used[other.Idx]) return false;
                bool accIsStart = !forward;
                if (!CanPair(startIdx, accIsStart, other.Idx, other.IsStart)) return false;
                var next = chains[other.Idx];
                if (acc.nodes.Count + next.nodes.Count - 1 > 40) return false;

                if (forward)
                {
                    if (!other.IsStart) next.nodes.Reverse();
                    acc.nodes.AddRange(next.nodes.Skip(1));
                }
                else
                {
                    if (other.IsStart) next.nodes.Reverse();
                    var combined = new List<RoadPoint>(next.nodes.Count + acc.nodes.Count - 1);
                    combined.AddRange(next.nodes);
                    combined.AddRange(acc.nodes.Skip(1));
                    acc.nodes = combined;
                }
                acc.length_m += next.length_m;
                used[other.Idx] = true;
                merged++;
                return true;
            }

            while (Extend(forward: true)) { }
            if (!acc.oneway) while (Extend(forward: false)) { }
            result.Add(acc);
        }
        return (result, merged);
    }

    private static int SmoothGroundElevations(List<RoadChain> chains)
    {
        int smoothed = 0;
        foreach (var ch in chains)
        {
            if (ch.bridge || ch.tunnel || ch.nodes.Count < 3) continue;
            var orig = ch.nodes.Select(n => n.y).ToList();
            for (int i = 1; i < ch.nodes.Count - 1; i++)
            {
                ch.nodes[i].y = orig[i - 1] * 0.25f + orig[i] * 0.5f + orig[i + 1] * 0.25f;
                smoothed++;
            }
        }
        return smoothed;
    }

    private static LoadedJunctionTemplate BuildJunctionTemplate(
        string unit,
        string ppdPath,
        string pmdPath,
        string preferredVar,
        string preferredLook,
        float minCosAngle,
        Func<string, string, (PrefabDescriptor Ppd, TruckLib.Models.Model Model)> loader)
    {
        var (ppd, model) = loader(ppdPath, pmdPath);
        int n = ppd.Nodes.Count;
        var avg = Vector3.Zero;
        float minPx = float.MaxValue, maxPx = float.MinValue, minPz = float.MaxValue, maxPz = float.MinValue;
        foreach (var nd in ppd.Nodes)
        {
            avg += nd.Position;
            if (nd.Position.X < minPx) minPx = nd.Position.X;
            if (nd.Position.X > maxPx) maxPx = nd.Position.X;
            if (nd.Position.Z < minPz) minPz = nd.Position.Z;
            if (nd.Position.Z > maxPz) maxPz = nd.Position.Z;
        }
        avg /= n;

        // Least-squares intersection of inward node rays; falls back to node centroid if parallel/degenerate.
        double a00 = 0, a01 = 0, a11 = 0, b0 = 0, b1 = 0;
        foreach (var nd in ppd.Nodes)
        {
            var dir2 = new Vector2(nd.Direction.X, nd.Direction.Z);
            if (dir2.LengthSquared() < 1e-6f) continue;
            dir2 = Vector2.Normalize(dir2);
            double nx = -dir2.Y, nz = dir2.X;
            double rhs = nx * nd.Position.X + nz * nd.Position.Z;
            a00 += nx * nx; a01 += nx * nz; a11 += nz * nz;
            b0 += nx * rhs; b1 += nz * rhs;
        }
        double det = a00 * a11 - a01 * a01;
        var center = new Vector3(avg.X, 0f, avg.Z);
        if (Math.Abs(det) > 1e-3)
        {
            float cx = (float)((a11 * b0 - a01 * b1) / det);
            float cz = (float)((a00 * b1 - a01 * b0) / det);
            if (cx >= minPx - 5f && cx <= maxPx + 5f && cz >= minPz - 5f && cz <= maxPz + 5f)
                center = new Vector3(cx, 0f, cz);
        }

        var flows = new string[n];
        var outDirs = new Vector2[n];
        var offsets = new Vector3[n];
        var radii = new float[n];
        for (int i = 0; i < n; i++)
        {
            var nd = ppd.Nodes[i];
            bool hasIn = nd.InputLines.Any(x => x != -1);
            bool hasOut = nd.OutputLines.Any(x => x != -1);
            flows[i] = (hasIn && hasOut) ? "2W" : hasIn ? "IN" : "OUT";
            outDirs[i] = Vector2.Normalize(new Vector2(-nd.Direction.X, -nd.Direction.Z));
            offsets[i] = new Vector3(nd.Position.X - center.X, 0f, nd.Position.Z - center.Z);
            radii[i] = new Vector2(offsets[i].X, offsets[i].Z).Length();
        }

        var variant = model.Variants.Any(v => v.Name.ToString() == preferredVar)
            ? preferredVar
            : (model.Variants.Count > 0 ? model.Variants[0].Name.ToString() : "default");
        var look = model.Looks.Any(l => l.Name.ToString() == preferredLook)
            ? preferredLook
            : (model.Looks.Count > 0 ? model.Looks[0].Name.ToString() : "ger_1");

        return new LoadedJunctionTemplate
        {
            Unit = unit,
            Ppd = ppd,
            Model = model,
            Variant = variant,
            Look = look,
            MinCosAngle = minCosAngle,
            LocalCenter = center,
            NodeFlow = flows,
            LocalOutDir = outDirs,
            LocalOffset = offsets,
            ArmRadius = radii,
        };
    }

    private static Vector2 RotateXZ(Vector2 v, Quaternion rot)
    {
        var t = Vector3.Transform(new Vector3(v.X, 0f, v.Y), rot);
        return new Vector2(t.X, t.Z);
    }

    private static float? SolveYaw(Vector2 localOut, Vector2 targetOut)
    {
        float dot = Vector2.Dot(localOut, targetOut);
        float yaw = MathF.Atan2(localOut.Y * targetOut.X - localOut.X * targetOut.Y, dot);
        if (Vector2.Dot(RotateXZ(localOut, Quaternion.CreateFromYawPitchRoll(yaw, 0f, 0f)), targetOut) >= 0.999f)
            return yaw;
        yaw = -yaw;
        if (Vector2.Dot(RotateXZ(localOut, Quaternion.CreateFromYawPitchRoll(yaw, 0f, 0f)), targetOut) >= 0.999f)
            return yaw;
        return null;
    }

    private static IEnumerable<int[]> Permutations(int[] items)
    {
        if (items.Length == 2)
        {
            yield return new[] { items[0], items[1] };
            yield return new[] { items[1], items[0] };
            yield break;
        }
        if (items.Length == 3)
        {
            yield return new[] { items[0], items[1], items[2] };
            yield return new[] { items[0], items[2], items[1] };
            yield return new[] { items[1], items[0], items[2] };
            yield return new[] { items[1], items[2], items[0] };
            yield return new[] { items[2], items[0], items[1] };
            yield return new[] { items[2], items[1], items[0] };
            yield break;
        }
        yield return items;
    }

    private static int OrientTwoWayChainsForJunctions(
        List<RoadChain> chains,
        List<PlannedJunction> plannedJunctions,
        Dictionary<int, (Vector3 Pos, float TrimDist)> chainTrimStart,
        Dictionary<int, (Vector3 Pos, float TrimDist)> chainTrimEnd)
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
            int scoreAsIs = 0, scoreRev = 0;
            foreach (var (ji, ai) in refs)
            {
                var am = plannedJunctions[ji].Arms[ai];
                if (am.PrefabNodeIdx != 0) continue;
                if (!am.IsStart) scoreAsIs++;
                else scoreRev++;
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
                plannedJunctions[ji].Arms[ai] = am with { IsStart = !am.IsStart };
            }
            reversedCount++;
        }
        return reversedCount;
    }

    private static HashSet<ulong> BfsFromItem(Map map, ulong startUid)
    {
        var visitedItems = new HashSet<ulong>();
        var queue = new Queue<IMapItem>();
        if (!map.MapItems.TryGetValue(startUid, out var start)) return visitedItems;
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
                foreach (var obj in new[] { n.BackwardItem, n.ForwardItem })
                    if (obj is MapItem mi && visitedItems.Add(mi.Uid))
                        queue.Enqueue(mi);
        }
        return visitedItems;
    }

    private static void AddAdj<TKey, T>(Dictionary<TKey, List<T>> dict, TKey key, T val) where TKey : notnull
    {
        if (!dict.TryGetValue(key, out var list)) dict[key] = list = [];
        list.Add(val);
    }

    private static Vector3 ArmPos(RoadChain ch, bool isStart)
    {
        var n = isStart ? ch.nodes[0] : ch.nodes[^1];
        return new Vector3(n.x, n.y, n.z);
    }

    private static Vector2 OtherEndDir(RoadChain ch, bool isStart, Vector3 jPos)
    {
        if (isStart)
        {
            for (int i = 1; i < ch.nodes.Count; i++)
            {
                var d = new Vector2(ch.nodes[i].x - jPos.X, ch.nodes[i].z - jPos.Z);
                if (d.Length() >= 6.0f || i == ch.nodes.Count - 1) return d;
            }
        }
        else
        {
            for (int i = ch.nodes.Count - 2; i >= 0; i--)
            {
                var d = new Vector2(ch.nodes[i].x - jPos.X, ch.nodes[i].z - jPos.Z);
                if (d.Length() >= 6.0f || i == 0) return d;
            }
        }
        return Vector2.Zero;
    }

    private static List<Vector3> TrimStart(List<Vector3> pts, Vector3 target, float trimDist)
    {
        int idx = 0;
        float acc = 0f;
        while (idx < pts.Count - 1 && acc < trimDist) { acc += Vector3.Distance(pts[idx], pts[idx + 1]); idx++; }
        var kept = pts.Skip(idx).ToList();
        if (kept.Count == 0 || Vector3.Distance(target, kept[0]) >= 4.0f) kept.Insert(0, target);
        else kept[0] = target;
        return kept;
    }

    private static List<Vector3> TrimEnd(List<Vector3> pts, Vector3 target, float trimDist)
    {
        int idx = pts.Count - 1;
        float acc = 0f;
        while (idx > 0 && acc < trimDist) { acc += Vector3.Distance(pts[idx], pts[idx - 1]); idx--; }
        var kept = pts.Take(idx + 1).ToList();
        if (kept.Count == 0 || Vector3.Distance(kept[^1], target) >= 4.0f) kept.Add(target);
        else kept[^1] = target;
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
                for (int s = 1; s < steps; s++) result.Add(Vector3.Lerp(prev, v, s / (float)steps));
            }
            result.Add(v);
        }
        if (nodes.Count >= 2)
        {
            var last = new Vector3(nodes[^1].x, nodes[^1].y, nodes[^1].z);
            if (result.Count == 1 && Vector3.Distance(result[0], last) >= 4.0f) result.Add(last);
            else if (result.Count >= 2 && Vector3.Distance(result[^1], last) > 0.1f && Vector3.Distance(result[^2], last) >= 4.0f) result[^1] = last;
        }
        return result;
    }

    private static string SelectRoadLook(RoadChain chain, Dictionary<string, string> looks)
    {
        var hw = chain.highway;
        if (hw.EndsWith("_link"))
            return chain.oneway ? (chain.lanes >= 2 ? looks["hw_ow_2"] : looks["ramp_ow_1"]) : looks["city_tw_1"];
        if (hw is "motorway" or "trunk")
        {
            if (chain.oneway) return chain.lanes >= 3 ? looks["hw_ow_3"] : chain.lanes == 2 ? looks["hw_ow_2"] : looks["hw_ow_1"];
            return chain.lanes >= 6 ? looks["hw_tw_3"] : chain.lanes >= 4 ? looks["hw_tw_2"] : looks["city_tw_1"];
        }
        if (hw is "primary" or "secondary" or "tertiary")
        {
            if (chain.oneway) return chain.lanes >= 3 ? looks["hw_ow_3"] : chain.lanes == 2 ? looks["city_ow_2"] : looks["hw_ow_1"];
            return chain.lanes >= 4 ? looks["city_tw_2"] : looks["city_tw_1"];
        }
        return chain.oneway ? looks["hw_ow_1"] : looks["narrow_tw_1"];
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
        var dirs = new[] { (1f, 0f), (1f, -1f), (0f, -1f), (-1f, -1f), (-1f, 0f), (-1f, 1f), (0f, 1f), (1f, 1f) };
        for (float radius = 160f; radius <= 3600f; radius += 180f)
        {
            foreach (var dir in dirs)
            {
                var origin = new Vector3(anchor.X + dir.Item1 * radius, MathF.Max(4f, anchor.Y), anchor.Z + dir.Item2 * radius);
                float xMin = origin.X - 45f, xMax = origin.X + width - 45f;
                float zMin = origin.Z - 45f, zMax = origin.Z + depth - 45f;
                bool overlapsPad = false;
                foreach (var pad in occupiedPads)
                    if (xMax >= pad.xMin && xMin <= pad.xMax && zMax >= pad.zMin && zMin <= pad.zMax) { overlapsPad = true; break; }
                if (overlapsPad) continue;
                bool blocked = false;
                foreach (var p in roadPts)
                    if (p.X >= xMin && p.X <= xMax && p.Y >= zMin && p.Y <= zMax) { blocked = true; break; }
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
