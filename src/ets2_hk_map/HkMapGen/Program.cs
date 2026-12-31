using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;
using TruckLib.HashFs;

namespace HkMapGen;

internal static class Program
{
    private const string DefaultGameDir = @"A:\SteamLibrary\steamapps\common\Euro Truck Simulator 2";

    private static int Main(string[] args)
    {
        if (args.Length == 0 || args[0] == "inspect")
        {
            var gameDir = args.Length > 1 ? args[1] : DefaultGameDir;
            return InspectDefs(gameDir);
        }
        if (args[0] == "inspect-roads")
        {
            var gameDir = args.Length > 1 ? args[1] : DefaultGameDir;
            return InspectRoads(gameDir);
        }
        if (args[0] == "inspect-bus")
        {
            var gameDir = args.Length > 1 ? args[1] : DefaultGameDir;
            return InspectBusPrefabs(gameDir);
        }
        if (args[0] == "inspect-sample")
        {
            var gameDir = args.Length > 1 ? args[1] : DefaultGameDir;
            return InspectSampleSector(gameDir);
        }
        if (args[0] == "inspect-intersections")
        {
            var gameDir = args.Length > 1 ? args[1] : DefaultGameDir;
            return InspectIntersections(gameDir);
        }
        if (args[0] == "inspect-hub")
        {
            var gameDir = args.Length > 1 ? args[1] : DefaultGameDir;
            return InspectHubPpds(gameDir);
        }
        if (args[0] == "inspect-oneway")
        {
            var gameDir = args.Length > 1 ? args[1] : DefaultGameDir;
            return InspectOnewayPrefabsAndTunnels(gameDir);
        }
        if (args[0] == "build")
        {
            if (args.Length < 4)
            {
                Console.Error.WriteLine("Usage: HkMapGen build <tsingyi_data.json> <out_mod_dir> <game_dir>");
                return 2;
            }
            return MapBuilder.Build(args[1], args[2], args[3]);
        }
        if (args[0] == "build-golden")
        {
            if (args.Length < 4)
            {
                Console.Error.WriteLine("Usage: HkMapGen build-golden <tsingyi_data.json> <out_mod_dir> <game_dir>");
                return 2;
            }
            return GoldenSliceBuilder.Build(args[1], args[2], args[3]);
        }
        Console.Error.WriteLine($"Unknown command: {args[0]}");
        return 2;
    }

    private static int InspectDefs(string gameDir)
    {
        var defPath = Path.Combine(gameDir, "def.scs");
        var busPath = Path.Combine(gameDir, "dlc_bus.scs");
        using var defFs = HashFsReader.Open(defPath);
        using var busFs = HashFsReader.Open(busPath);

        Console.WriteLine("=== VERSION CHECK ===");
        var verPath = Path.Combine(gameDir, "version.scs");
        if (File.Exists(verPath))
        {
            using var verFs = HashFsReader.Open(verPath);
            foreach (var p in new[] { "/version.sii" })
            {
                if (verFs.FileExists(p))
                    Console.WriteLine(ReadText(verFs, p));
            }
        }

        Console.WriteLine("=== EXTERNAL BUS INCLUDES CHECK (from ADL_E6M 0.5.0) ===");
        var busIncludes = new[]
        {
            "/def/vehicle/bus/common_bus_data.sui",
            "/def/vehicle/bus/scania.touring_23/cabin/sound.sui",
            "/def/vehicle/bus/scania.touring_23/chassis/sound.sui",
            "/def/vehicle/bus/scania.touring_23/engine/sound.sui",
            "/def/vehicle/bus/scania.touring_23/interior/sound.sui",
            "/def/vehicle/bus/scania.touring_23/transmission/sound.sui",
            "/def/vehicle/truck/scania.streamline/cabin/sound.sui",
            "/def/vehicle/truck/scania.streamline/chassis/sound.sui",
            "/def/vehicle/truck/scania.streamline/engine/sound_lo.sui",
            "/def/vehicle/truck/scania.streamline/interior/sound.sui",
            "/def/vehicle/truck/scania.streamline/transmission/sound.sui",
        };
        foreach (var inc in busIncludes)
        {
            var inDef = defFs.FileExists(inc);
            var inBus = busFs.FileExists(inc);
            Console.WriteLine($"{(inDef || inBus ? "OK" : "MISSING"),-7} {inc} (def={inDef}, dlc_bus={inBus})");
        }

        Console.WriteLine("=== ROAD LOOK FILES IN def.scs ===");
        if (defFs.DirectoryExists("/def/world"))
        {
            var listing = defFs.GetDirectoryListing("/def/world");
            foreach (var f in listing.Files.Where(f => f.Contains("road_look") || f.Contains("terrain") || f.Contains("prefab")).Order())
                Console.WriteLine("  " + f);
        }

        Console.WriteLine("=== SAMPLE ROAD LOOK UNITS (road_look.template.sii / road_look.sii) ===");
        var roadLookUnits = new List<string>();
        foreach (var rp in new[] { "/def/world/road_look.template.sii", "/def/world/road_look.sii" })
        {
            if (!defFs.FileExists(rp)) continue;
            var txt = ReadText(defFs, rp);
            var matches = Regex.Matches(txt, @"road_look\s*:\s*(road\.[^\s{]+)\s*\{([^}]*)\}");
            Console.WriteLine($"File {rp}: {matches.Count} road_look units");
            foreach (Match m in matches)
            {
                var name = m.Groups[1].Value;
                var body = m.Groups[2].Value;
                var tmpl = Regex.Match(body, @"name:\s*""([^""]+)""").Groups[1].Value;
                if (name.Contains("uk") || tmpl.Contains("uk") || tmpl.Contains("city") || tmpl.Contains("1x1") || tmpl.Contains("2x2") || tmpl.Contains("3x3") || tmpl.Contains("oneway") || tmpl.Contains("hw") || tmpl.Contains("hw1") || tmpl.Contains("hw2") || tmpl.Contains("hw3") || tmpl.Contains("urb") || tmpl.Contains("rhd"))
                {
                    roadLookUnits.Add($"{name} | {tmpl}");
                }
            }
        }
        foreach (var u in roadLookUnits.Take(80))
            Console.WriteLine("  " + u);

        Console.WriteLine("=== SAMPLE COUNTRY DEF (uk.sui) ===");
        foreach (var cp in new[] { "/def/country.sii", "/def/country/uk.sui", "/def/map_data.sii" })
        {
            if (defFs.FileExists(cp))
            {
                Console.WriteLine($"--- {cp} ---");
                var lines = ReadText(defFs, cp).Split('\n').Take(45);
                foreach (var l in lines) Console.WriteLine(l.TrimEnd('\r'));
            }
        }

        Console.WriteLine("=== SAMPLE CITY DEF (london.sui) ===");
        foreach (var cp in new[] { "/def/city.sii", "/def/city/london.sui" })
        {
            if (defFs.FileExists(cp))
            {
                Console.WriteLine($"--- {cp} ---");
                var lines = ReadText(defFs, cp).Split('\n').Take(30);
                foreach (var l in lines) Console.WriteLine(l.TrimEnd('\r'));
            }
        }

        Console.WriteLine("=== TERRAIN MATERIALS SAMPLE ===");
        if (defFs.FileExists("/def/world/terrain_material.sii"))
        {
            var txt = ReadText(defFs, "/def/world/terrain_material.sii");
            var matches = Regex.Matches(txt, @"material_def\s*:\s*([^\s{]+)").Select(m => m.Groups[1].Value).Take(30);
            Console.WriteLine(string.Join(", ", matches));
        }

        return 0;
    }

    private static int InspectRoads(string gameDir)
    {
        var defPath = Path.Combine(gameDir, "def.scs");
        var mapPath = Path.Combine(gameDir, "base_map.scs");
        using var defFs = HashFsReader.Open(defPath);
        using var mapFs = HashFsReader.Open(mapPath);

        if (mapFs.FileExists("/map/europe.mbd"))
        {
            var mbd = mapFs.Extract("/map/europe.mbd")[0];
            Console.WriteLine($"europe.mbd CoreMapVersion = {BitConverter.ToUInt32(mbd, 0)}, bytes = {mbd.Length}");
        }

        Console.WriteLine("=== ROAD LOOKS BY LANE COUNT ===");
        foreach (var rp in new[] { "/def/world/road_look.template.sii", "/def/world/road_look.sii" })
        {
            if (!defFs.FileExists(rp)) continue;
            var txt = ReadText(defFs, rp);
            var matches = Regex.Matches(txt, @"road_look\s*:\s*road\.([^\s{]+)\s*\{([^}]*)\}");
            foreach (Match m in matches)
            {
                var id = m.Groups[1].Value;
                var body = m.Groups[2].Value;
                var name = Regex.Match(body, @"name:\s*""([^""]+)""").Groups[1].Value;
                var left = Regex.Matches(body, @"lanes_left\[\]").Count;
                var right = Regex.Matches(body, @"lanes_right\[\]").Count;
                var offset = Regex.Match(body, @"road_offset:\s*([0-9.]+)").Groups[1].Value;
                if (id.StartsWith("blke") || id.StartsWith("ger") || id.StartsWith("template") || id.StartsWith("uk") || id.StartsWith("eu") || name.Contains("city") || name.Contains("narrow") || name.Contains("one way") || name.Contains("exit"))
                {
                    if (id.Length <= 12)
                        Console.WriteLine($"  {rp.Split('/').Last(),-22} {id,-12} L={left} R={right} off={offset,-5} | {name}");
                }
            }
        }

        Console.WriteLine("=== BUS PREFABS ===");
        if (defFs.FileExists("/def/world/prefab.mod_bus.sii"))
        {
            var txt = ReadText(defFs, "/def/world/prefab.mod_bus.sii");
            foreach (var l in txt.Split('\n').Take(80)) Console.WriteLine("  " + l.TrimEnd('\r'));
        }
        Console.WriteLine("=== BASE CITY GARAGE/DEALER PREFAB SAMPLES ===");
        if (defFs.FileExists("/def/world/prefab.sii"))
        {
            var txt = ReadText(defFs, "/def/world/prefab.sii");
            var lines = Regex.Matches(txt, @"prefab_model\s*:\s*prefab\.([^\s{]+)\s*\{([^}]*)\}");
            foreach (Match m in lines)
            {
                var id = m.Groups[1].Value;
                var desc = Regex.Match(m.Groups[2].Value, @"model_desc:\s*""([^""]+)""").Groups[1].Value;
                if (desc.Contains("garage") || desc.Contains("bus") || desc.Contains("scania") || desc.Contains("dealer"))
                    Console.WriteLine($"  prefab.{id} -> {desc}");
            }
        }
        var sharePath = Path.Combine(gameDir, "base_share.scs");
        var basePath = Path.Combine(gameDir, "base.scs");
        var targets = new[]
        {
            "/prefab/garage_player/garage_small_01.ppd",
            "/prefab/bus_station/base_03/bus_station_03a1_small_8m_uk.ppd",
            "/prefab2/truck_dealer/scania/scania_truck_dealer_small.ppd",
            "/prefab2/truck_dealer/volvo/volvo_truck_dealer_small.ppd",
            "/prefab2/truck_dealer/man/man_truck_dealer_small.ppd",
            "/prefab/bus_station/base_03/bus_station_03a1_small_8m_uk.pmd",
            "/prefab/garage_player/garage_small_01.pmd",
        };
        using (var baseFs = HashFsReader.Open(basePath))
        using (var shareFs = HashFsReader.Open(sharePath))
        {
            Console.WriteLine("=== PPD/PMD CHECK ===");
            foreach (var t in targets)
                Console.WriteLine($"  {t} -> base={baseFs.FileExists(t)} share={shareFs.FileExists(t)}");
        }
        return 0;
    }

    private static int InspectBusPrefabs(string gameDir)
    {
        using var defFs = HashFsReader.Open(Path.Combine(gameDir, "def.scs"));
        using var baseFs = HashFsReader.Open(Path.Combine(gameDir, "base.scs"));
        var txt = ReadText(defFs, "/def/world/prefab.sii");
        var matches = Regex.Matches(txt, @"prefab_model\s*:\s*prefab\.([^\s{]+)\s*\{([^}]*)\}");
        foreach (Match m in matches)
        {
            var id = m.Groups[1].Value;
            var desc = Regex.Match(m.Groups[2].Value, @"model_desc:\s*""([^""]+)""").Groups[1].Value;
            if (!desc.Contains("bus")) continue;
            var ppdPath = Regex.Replace(desc, @"\.pmd$", ".ppd");
            if (!baseFs.FileExists(ppdPath)) continue;
            var ppd = TruckLib.Models.Ppd.PrefabDescriptor.Open(ppdPath, baseFs);
            var sp = string.Join(", ", ppd.SpawnPoints.Select(s => s.Type));
            Console.WriteLine($"prefab.{id,-16} {ppdPath,-62} nodes={ppd.Nodes.Count} spawns=[{sp}]");
        }
        return 0;
    }

    private static int InspectSampleSector(string gameDir)
    {
        using var mapFs = HashFsReader.Open(Path.Combine(gameDir, "base_map.scs"));
        var sectors = mapFs.GetDirectoryListing("/map/europe").Files
            .Where(f => f.EndsWith(".base"))
            .Order()
            .ToList();
        Console.WriteLine($"europe sectors: {sectors.Count}, sample: {sectors.First()}");
        var secName = Path.GetFileNameWithoutExtension(sectors.FirstOrDefault(s => s.Contains("sec-0001+0000")) ?? sectors[sectors.Count / 2]);
        var coord = new TruckLib.ScsMap.SectorCoordinate(short.Parse(secName.Substring(3, 5)), short.Parse(secName.Substring(8, 5)));
        var map = TruckLib.ScsMap.Map.Open("/map/europe.mbd", mapFs, [coord]);
        var roads = map.MapItems.Values.OfType<TruckLib.ScsMap.Road>().Where(r => r.RoadType.ToString().StartsWith("ger")).Take(5).ToList();
        if (roads.Count == 0)
            roads = map.MapItems.Values.OfType<TruckLib.ScsMap.Road>().Take(5).ToList();
        foreach (var r in roads)
        {
            Console.WriteLine($"Road {r.Uid:X}: type={r.RoadType} res={r.Resolution} lht={r.LeftHandTraffic} " +
                $"L.var={r.Left.Variant} L.look={r.Left.Look} R.var={r.Right.Variant} R.look={r.Right.Look} " +
                $"L.terr={r.Left.Terrain.Size} L.mat={string.Join(",", r.Left.Terrain.QuadData?.BrushMaterials?.Select(m => m.ToString()) ?? [])} " +
                $"R.terr={r.Right.Terrain.Size} view={r.ViewDistance} fwC={r.Node.ForwardCountry} bwC={r.Node.BackwardCountry} " +
                $"L.rule={r.Left.TrafficRule} R.rule={r.Right.TrafficRule} mat={r.Material}");
        }
        var pfs = map.MapItems.Values.OfType<TruckLib.ScsMap.Prefab>().Where(p => p.Model == "43002" || p.Model == "dealer16" || p.Model == "1bus").Take(5).ToList();
        if (pfs.Count == 0)
            pfs = map.MapItems.Values.OfType<TruckLib.ScsMap.Prefab>().Take(5).ToList();
        foreach (var p in pfs)
        {
            Console.WriteLine($"Prefab {p.Uid:X}: model={p.Model} var={p.Variant} look={p.Look} lht={p.LeftHandTraffic} slaves={p.SlaveItems.Count}");
        }
        // Scan 20 sectors for default Variant/Look/Material of our chosen road looks
        var wanted = new HashSet<string> { "ger16", "ger13", "ger5", "ger2", "ger14", "ger11", "ger9", "ger7", "ger1", "template0" };
        var found = new Dictionary<string, string>();
        foreach (var secFile in sectors.Take(40))
        {
            if (found.Count == wanted.Count) break;
            var sn = Path.GetFileNameWithoutExtension(secFile);
            var c = new TruckLib.ScsMap.SectorCoordinate(short.Parse(sn.Substring(3, 5)), short.Parse(sn.Substring(8, 5)));
            var m = TruckLib.ScsMap.Map.Open("/map/europe.mbd", mapFs, [c]);
            foreach (var r in m.MapItems.Values.OfType<TruckLib.ScsMap.Road>())
            {
                var rt = r.RoadType.ToString();
                if (wanted.Contains(rt) && !found.ContainsKey(rt) && (!string.IsNullOrEmpty(r.Right.Variant.ToString()) || !string.IsNullOrEmpty(r.Left.Variant.ToString())))
                {
                    found[rt] = $"L.var={r.Left.Variant} L.look={r.Left.Look} R.var={r.Right.Variant} R.look={r.Right.Look} mat={r.Material}";
                }
            }
        }
        Console.WriteLine("=== REAL STOCK ROAD LOOK DEFAULTS (base_map.scs) ===");
        foreach (var w in wanted.Order())
            Console.WriteLine($"  {w,-10}: {(found.TryGetValue(w, out var val) ? val : "NOT_IN_FIRST_40")}");
        return 0;
    }

    private static int InspectIntersections(string gameDir)
    {
        using var defFs = HashFsReader.Open(Path.Combine(gameDir, "def.scs"));
        using var baseFs = HashFsReader.Open(Path.Combine(gameDir, "base.scs"));
        using var mapFs = HashFsReader.Open(Path.Combine(gameDir, "base_map.scs"));

        Console.WriteLine("=== CANDIDATE T / X / ROUNDABOUT PREFABS ===");
        var pfFiles = new[] { "/def/world/prefab.sii", "/def/world/prefab.mod_germany4_reskin.sii", "/def/world/prefab.mod_universal_roads.sii" };
        int shown = 0;
        var candidates = new List<(string Id, string Ppd, int Nodes, string NodeInfo, string Vars, string Looks)>();
        foreach (var pfFile in pfFiles)
        {
            if (!defFs.FileExists(pfFile)) continue;
            var txt = ReadText(defFs, pfFile);
            foreach (Match m in Regex.Matches(txt, @"prefab_model\s*:\s*prefab\.([^\s{]+)\s*\{([^}]*)\}"))
            {
                var id = m.Groups[1].Value;
                var desc = Regex.Match(m.Groups[2].Value, @"model_desc:\s*""([^""]+)""").Groups[1].Value;
                if (!(desc.Contains("r1_x_r1") || desc.Contains("r1_t_r1") || desc.Contains("cross_1") || desc.Contains("r2_x_r2") || desc.Contains("r2_x_r1") || desc.Contains("r1_x_r2") || desc.Contains("roundabout")))
                    continue;
                if (desc.Contains("train") || desc.Contains("tram") || desc.Contains("dirt") || desc.Contains("ferry") || desc.Contains("dlc_"))
                    continue;
                var ppdPath = Regex.Replace(desc, @"\.pmd$", ".ppd");
                if (!baseFs.FileExists(ppdPath) || !baseFs.FileExists(desc)) continue;
                var ppd = TruckLib.Models.Ppd.PrefabDescriptor.Open(ppdPath, baseFs);
                if (ppd.Nodes.Count is not (3 or 4)) continue;
                var model = TruckLib.Models.Model.Open(desc, baseFs);
                var ni = string.Join(" | ", ppd.Nodes.Select((n, idx) => $"{idx}:({n.Position.X:F1},{n.Position.Z:F1}) dir({n.Direction.X:F2},{n.Direction.Z:F2})"));
                var vars = string.Join(",", model.Variants.Select(v => v.Name.ToString()).Take(4));
                var looks = string.Join(",", model.Looks.Select(l => l.Name.ToString()).Take(4));
                candidates.Add((id, ppdPath, ppd.Nodes.Count, ni, vars, looks));
                if (++shown >= 40) break;
            }
            if (shown >= 40) break;
        }
        foreach (var c in candidates)
        {
            Console.WriteLine($"prefab.{c.Id,-16} n={c.Nodes} {c.Ppd}");
            Console.WriteLine($"    nodes: {c.NodeInfo}");
            Console.WriteLine($"    vars=[{c.Vars}] looks=[{c.Looks}]");
        }

        Console.WriteLine("=== CHECK SEA / WATER TERRAIN MATERIALS & MODELS ===");
        if (defFs.FileExists("/def/world/terrain_material.water.sii"))
            Console.WriteLine(ReadText(defFs, "/def/world/terrain_material.water.sii").Substring(0, Math.Min(800, ReadText(defFs, "/def/world/terrain_material.water.sii").Length)));
        if (defFs.FileExists("/def/world/model.sii"))
        {
            var mtxt = ReadText(defFs, "/def/world/model.sii");
            foreach (Match m in Regex.Matches(mtxt, @"model_def\s*:\s*model\.([^\s{]+)\s*\{([^}]*)\}"))
            {
                var desc = Regex.Match(m.Groups[2].Value, @"model_desc:\s*""([^""]+)""").Groups[1].Value;
                if (desc.Contains("water") || desc.Contains("sea_plane") || desc.Contains("ocean"))
                    Console.WriteLine($"  model.{m.Groups[1].Value} -> {desc}");
            }
        }
        return 0;
    }

    private static int InspectHubPpds(string gameDir)
    {
        using var baseFs = HashFsReader.Open(Path.Combine(gameDir, "base.scs"));
        using var defFs = HashFsReader.Open(Path.Combine(gameDir, "def.scs"));
        var items = new[]
        {
            "/prefab/garage_player/garage_small_01.ppd",
            "/prefab2/bus_station/type_01/bus_station_01_bus.ppd",
            "/prefab2/truck_dealer/scania/scania_truck_dealer_small.ppd",
            "/prefab2/truck_dealer/volvo/volvo_truck_dealer_small.ppd",
            "/prefab2/truck_dealer/man/man_truck_dealer_small.ppd",
            "/prefab/cross_temp/sc/r1_x_r1_t_narrow_tmpl.ppd",
            "/prefab/cross_temp/sc/r1_x_r1_narrow_tmpl.ppd",
        };
        foreach (var path in items)
        {
            var ppd = TruckLib.Models.Ppd.PrefabDescriptor.Open(path, baseFs);
            Console.WriteLine($"{path} (nodes={ppd.Nodes.Count})");
            for (int i = 0; i < ppd.Nodes.Count; i++)
            {
                var n = ppd.Nodes[i];
                Console.WriteLine($"  [{i}] pos=({n.Position.X:F2},{n.Position.Y:F2},{n.Position.Z:F2}) dir=({n.Direction.X:F2},{n.Direction.Y:F2},{n.Direction.Z:F2})");
            }
        }
        Console.WriteLine("=== WATER MATERIAL CHECK ===");
        if (defFs.FileExists("/def/world/terrain_material.water.sii"))
            Console.WriteLine(ReadText(defFs, "/def/world/terrain_material.water.sii"));
        return 0;
    }

    private static int InspectOnewayPrefabsAndTunnels(string gameDir)
    {
        using var defFs = HashFsReader.Open(Path.Combine(gameDir, "def.scs"));
        using var baseFs = HashFsReader.Open(Path.Combine(gameDir, "base.scs"));
        using var mapFs = HashFsReader.Open(Path.Combine(gameDir, "base_map.scs"));

        Console.WriteLine("=== ONEWAY / FORK / EXIT / CROSS PREFABS ===");
        var pfFiles = defFs.GetDirectoryListing("/def/world").Files
            .Select(f => f.StartsWith('/') ? f : $"/def/world/{f}")
            .Where(f => Path.GetFileName(f).StartsWith("prefab") && f.EndsWith(".sii"))
            .Order()
            .ToList();
        var interestingIds = new HashSet<string> { "mod_ger_31", "mod_ger_32", "mod_ger_33", "mod_ger_20", "mod_ger_19", "mod_ger_108", "14bv9", "at_2i012", "ch_42035", "ch_42036", "ch_2y010", "271", "273", "274", "275", "276", "277", "278", "292", "293", "294", "343", "344", "351", "353", "354" };
        int shown = 0;
        foreach (var pfFile in pfFiles)
        {
            if (!defFs.FileExists(pfFile)) continue;
            var txt = ReadText(defFs, pfFile);
            foreach (Match m in Regex.Matches(txt, @"prefab_model\s*:\s*prefab\.([^\s{]+)\s*\{([^}]*)\}"))
            {
                var id = m.Groups[1].Value;
                var desc = Regex.Match(m.Groups[2].Value, @"model_desc:\s*""([^""]+)""").Groups[1].Value;
                bool match = interestingIds.Contains(id) || desc.Contains("cross_temp/ger/") || desc.Contains("fork_temp/ger/ger_r1") || desc.Contains("fork_temp/ger/ger_r2") || desc.Contains("fork_temp/ger/ger_hw2");
                if (!match) continue;
                if (desc.Contains("train") || desc.Contains("tram") || desc.Contains("toll") || desc.Contains("border") || desc.Contains("dlc_") || desc.Contains("fountain"))
                    continue;
                var ppdPath = Regex.Replace(desc, @"\.pmd$", ".ppd");
                if (!baseFs.FileExists(ppdPath) || !baseFs.FileExists(desc)) continue;
                var ppd = TruckLib.Models.Ppd.PrefabDescriptor.Open(ppdPath, baseFs);
                if (ppd.Nodes.Count is not (3 or 4)) continue;
                var model = TruckLib.Models.Model.Open(desc, baseFs);
                var ni = string.Join(" | ", ppd.Nodes.Select((n, idx) =>
                {
                    int inCnt = n.InputLines.Count(x => x != -1);
                    int outCnt = n.OutputLines.Count(x => x != -1);
                    return $"{idx}:({n.Position.X:F1},{n.Position.Z:F1})d({n.Direction.X:F2},{n.Direction.Z:F2})[in={inCnt},out={outCnt}]";
                }));
                var vars = string.Join(",", model.Variants.Select(v => v.Name.ToString()).Take(4));
                var looks = string.Join(",", model.Looks.Select(l => l.Name.ToString()).Take(4));
                Console.WriteLine($"prefab.{id,-18} n={ppd.Nodes.Count} {ppdPath}");
                Console.WriteLine($"  nodes: {ni}");
                Console.WriteLine($"  vars=[{vars}] looks=[{looks}]");
                if (++shown >= 120) break;
            }
            if (shown >= 120) break;
        }

        Console.WriteLine("=== CHECK Node ForwardItem/BackwardItem on base_map prefab.ch_42035 ===");
        foreach (var sf in mapFs.GetDirectoryListing("/map/europe").Files.Where(f => f.EndsWith(".base")).Order().Take(30))
        {
            var sn = Path.GetFileNameWithoutExtension(sf);
            var c = new TruckLib.ScsMap.SectorCoordinate(short.Parse(sn.Substring(3, 5)), short.Parse(sn.Substring(8, 5)));
            var m = TruckLib.ScsMap.Map.Open("/map/europe.mbd", mapFs, [c]);
            var samplePf = m.MapItems.Values.OfType<TruckLib.ScsMap.Prefab>().FirstOrDefault(p => p.Model == "ch_42035" || p.Model == "ch_42036");
            if (samplePf is not null)
            {
                Console.WriteLine($"Sample prefab.{samplePf.Model} uid={samplePf.Uid:X} origin={samplePf.Origin}");
                for (int i = 0; i < samplePf.Nodes.Count; i++)
                {
                    var n = samplePf.Nodes[i];
                    Console.WriteLine($"  node[{i}] fwd={n.ForwardItem?.GetType().Name ?? "null"}(isPf={ReferenceEquals(n.ForwardItem, samplePf)}) bwd={n.BackwardItem?.GetType().Name ?? "null"}(isPf={ReferenceEquals(n.BackwardItem, samplePf)})");
                }
                break;
            }
        }
        Console.WriteLine("=== CHECK at_2i012 & tunnel models in base.scs ===");
        foreach (var pfFile in pfFiles)
        {
            if (!defFs.FileExists(pfFile)) continue;
            var txt = ReadText(defFs, pfFile);
            foreach (Match m in Regex.Matches(txt, @"prefab_model\s*:\s*prefab\.(at_2i012)\s*\{([^}]*)\}"))
            {
                var desc = Regex.Match(m.Groups[2].Value, @"model_desc:\s*""([^""]+)""").Groups[1].Value;
                var ppdPath = Regex.Replace(desc, @"\.pmd$", ".ppd");
                Console.WriteLine($"prefab.at_2i012 -> {desc} base={baseFs.FileExists(desc)}");
                if (baseFs.FileExists(ppdPath))
                {
                    var ppd = TruckLib.Models.Ppd.PrefabDescriptor.Open(ppdPath, baseFs);
                    Console.WriteLine("  nodes: " + string.Join(" | ", ppd.Nodes.Select((n, idx) => $"{idx}:({n.Position.X:F1},{n.Position.Z:F1})d({n.Direction.X:F2},{n.Direction.Z:F2})[in={n.InputLines.Count(x => x != -1)},out={n.OutputLines.Count(x => x != -1)}]")));
                }
            }
        }
        if (defFs.FileExists("/def/world/model.sii"))
        {
            var mtxt = ReadText(defFs, "/def/world/model.sii");
            foreach (Match m in Regex.Matches(mtxt, @"model_def\s*:\s*model\.([^\s{]+)\s*\{([^}]*)\}"))
            {
                var id = m.Groups[1].Value;
                if (id is "53" or "54" or "mod_ger_10" or "mod_ger_11" or "mod_ger_12" or "mod_ger_13" or "mod_ger_14" or "mod_ger_15")
                {
                    var desc = Regex.Match(m.Groups[2].Value, @"model_desc:\s*""([^""]+)""").Groups[1].Value;
                    bool inBase = baseFs.FileExists(desc);
                    if (inBase)
                    {
                        var mod = TruckLib.Models.Model.Open(desc, baseFs);
                        Console.WriteLine($"  model.{id} -> {desc} vars=[{string.Join(",", mod.Variants.Select(v => v.Name))}] looks=[{string.Join(",", mod.Looks.Select(l => l.Name))}]");
                    }
                    else
                    {
                        Console.WriteLine($"  model.{id} -> {desc} (NOT IN base.scs)");
                    }
                }
            }
        }

        Console.WriteLine("=== BASE_MAP PREFABS WITH ONEWAY ROADS ===");
        var sectors = mapFs.GetDirectoryListing("/map/europe").Files.Where(f => f.EndsWith(".base")).Order().Take(30).ToList();
        var seenPairs = new HashSet<string>();
        foreach (var sf in sectors)
        {
            var sn = Path.GetFileNameWithoutExtension(sf);
            var c = new TruckLib.ScsMap.SectorCoordinate(short.Parse(sn.Substring(3, 5)), short.Parse(sn.Substring(8, 5)));
            var m = TruckLib.ScsMap.Map.Open("/map/europe.mbd", mapFs, [c]);
            foreach (var pf in m.MapItems.Values.OfType<TruckLib.ScsMap.Prefab>())
            {
                var arms = new List<string>();
                bool hasOnewayRoad = false;
                for (int i = 0; i < pf.Nodes.Count; i++)
                {
                    var n = pf.Nodes[i];
                    var r = (n.BackwardItem as TruckLib.ScsMap.Road) ?? (n.ForwardItem as TruckLib.ScsMap.Road);
                    if (r is not null)
                    {
                        bool isNode0 = i == 0;
                        bool roadFromNode = ReferenceEquals(n.ForwardItem, r);
                        var rt = r.RoadType.ToString();
                        if (rt is "ger9" or "ger13" or "ger16" or "ger5" or "ger2" || rt.Contains("1w") || rt.Contains("hw") || rt.Contains("exit"))
                            hasOnewayRoad = true;
                        arms.Add($"{i}:{rt}({(roadFromNode ? "fwd" : "bwd")})");
                    }
                }
                if (hasOnewayRoad && arms.Count >= 2)
                {
                    var key = $"{pf.Model}:{arms.Count}";
                    if (seenPairs.Add(key) && seenPairs.Count <= 25)
                        Console.WriteLine($"  prefab.{pf.Model,-14} var={pf.Variant} look={pf.Look} arms=[{string.Join(", ", arms)}]");
                }
            }
        }

        Console.WriteLine("=== TUNNEL MODELS IN def.scs ===");
        if (defFs.FileExists("/def/world/model.sii"))
        {
            var mtxt = ReadText(defFs, "/def/world/model.sii");
            int tShown = 0;
            foreach (Match m in Regex.Matches(mtxt, @"model_def\s*:\s*model\.([^\s{]+)\s*\{([^}]*)\}"))
            {
                var desc = Regex.Match(m.Groups[2].Value, @"model_desc:\s*""([^""]+)""").Groups[1].Value;
                if (desc.Contains("tunnel") && !desc.Contains("dlc_"))
                {
                    Console.WriteLine($"  model.{m.Groups[1].Value} -> {desc}");
                    if (++tShown >= 35) break;
                }
            }
        }
        return 0;
    }

    internal static string ReadText(IHashFsReader fs, string path)
    {
        return Encoding.UTF8.GetString(fs.Extract(path)[0]);
    }
}
