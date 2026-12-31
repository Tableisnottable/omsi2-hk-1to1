"""Unit tests for territory-wide Hong Kong ETS2 road backbone extractor."""
from __future__ import annotations

import gzip
import importlib.util
import math
import struct
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "extract_hk_ets2_json",
    Path(__file__).with_name("extract_hk_ets2_json.py"),
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ExtractHkBackboneTests(unittest.TestCase):
    def test_multi_tile_skadi_dem_handles_114e_boundary(self):
        # Two synthetic 2x2 tiles spanning 113E..115E at 22N..23N
        west_grid = struct.pack(">4h", 10, 20, 30, 40)
        east_grid = struct.pack(">4h", 50, 60, -32768, 80)
        with tempfile.TemporaryDirectory() as tmp:
            w_path = Path(tmp) / "N22E113.hgt.gz"
            e_path = Path(tmp) / "N22E114.hgt.gz"
            w_path.write_bytes(gzip.compress(west_grid))
            e_path.write_bytes(gzip.compress(east_grid))
            dem = mod.MultiTileSkadiDem([w_path, e_path])
            self.assertAlmostEqual(dem.sample(22.5, 113.5), 25.0)
            self.assertAlmostEqual(dem.sample(23.0, 114.0), 50.0)
            self.assertAlmostEqual(dem.sample(22.0, 114.0), 0.0)
            self.assertAlmostEqual(dem.sample(22.5, 114.5), (50 + 60 + 0 + 80) / 4.0)
            # Outside loaded tiles returns sea level 0.0
            self.assertAlmostEqual(dem.sample(21.5, 114.5), 0.0)

    def test_build_chain_clamps_grade_and_adds_bridge_lift(self):
        class StepDem:
            def sample(self, lat, lon):
                return 0.0 if lon < 114.17 else 80.0

        way = {
            "osm_way_id": 999,
            "highway": "motorway",
            "oneway": True,
            "lanes": 3,
            "bridge": True,
            "layer": 2,
            "name": "Test Highway",
            "ref": "Route 3",
        }
        pts = [
            (1, 22.3193, 114.169),
            (2, 22.3193, 114.171),
        ]
        ch = mod.build_chain(pts, way, StepDem(), max_seg_m=50.0, max_grade=0.085)
        self.assertIsNotNone(ch)
        self.assertGreaterEqual(ch["nodes"][0]["y"], 13.0)
        for a, b in zip(ch["nodes"], ch["nodes"][1:]):
            dx = math.hypot(b["x"] - a["x"], b["z"] - a["z"])
            if dx > 0:
                self.assertLessEqual(abs(b["y"] - a["y"]) / dx, 0.0851)

    def test_city_list_has_unique_units(self):
        units = [u for u, _, _, _, _ in mod.HK_CITIES]
        self.assertEqual(len(units), len(set(units)))
        self.assertIn("tsingyi", units)
        self.assertIn("central", units)
        self.assertIn("airport", units)
        for hub in ("central", "tsimshatsui", "shatin", "tuenmun", "airport"):
            self.assertIn(hub, units)

    def test_composite_dem_prefers_dtm_and_falls_back(self):
        class FakeDtm:
            def sample_latlon(self, lat, lon):
                return 14.5 if lon >= 114.0 else None

        class FakeSkadi:
            def sample(self, lat, lon):
                return 31.0

        dem = mod.CompositeDem(FakeDtm(), FakeSkadi())
        self.assertAlmostEqual(dem.sample(22.3, 114.1), 14.5)
        self.assertAlmostEqual(dem.sample(22.3, 113.9), 31.0)
        self.assertEqual(dem.dtm_hits, 1)
        self.assertEqual(dem.fallback_hits, 1)

    def test_tunnel_profiles_support_mountain_and_subsea_tunnels(self):
        class RidgeAndHarbourDem:
            def sample(self, lat, lon):
                # Mountain ridge in the middle of lat=22.40, sea (0.0) in the middle of lat=22.29
                if abs(lat - 22.40) < 0.01:
                    return 220.0 if 114.172 <= lon <= 114.188 else 75.0
                if abs(lat - 22.29) < 0.01:
                    return 0.0 if 114.172 <= lon <= 114.188 else 5.0
                return 10.0

        dem = RidgeAndHarbourDem()
        ways = [
            {"osm_way_id": 1, "highway": "trunk", "oneway": True, "lanes": 2, "bridge": False, "tunnel": False, "layer": 0, "name": "Approach", "ref": "", "pts": [(10, 22.40, 114.165), (11, 22.40, 114.170)]},
            {"osm_way_id": 2, "highway": "trunk", "oneway": True, "lanes": 2, "bridge": False, "tunnel": True, "layer": -1, "name": "Mountain Tunnel", "ref": "", "pts": [(11, 22.40, 114.170), (12, 22.40, 114.180), (13, 22.40, 114.190)]},
            {"osm_way_id": 3, "highway": "trunk", "oneway": True, "lanes": 2, "bridge": False, "tunnel": False, "layer": 0, "name": "Exit", "ref": "", "pts": [(13, 22.40, 114.190), (14, 22.40, 114.195)]},
            {"osm_way_id": 4, "highway": "trunk", "oneway": True, "lanes": 2, "bridge": False, "tunnel": False, "layer": 0, "name": "Harbour Approach", "ref": "", "pts": [(20, 22.29, 114.165), (21, 22.29, 114.170)]},
            {"osm_way_id": 5, "highway": "trunk", "oneway": True, "lanes": 2, "bridge": False, "tunnel": True, "layer": -2, "name": "Cross Harbour", "ref": "", "pts": [(21, 22.29, 114.170), (22, 22.29, 114.190)]},
            {"osm_way_id": 6, "highway": "trunk", "oneway": True, "lanes": 2, "bridge": False, "tunnel": False, "layer": 0, "name": "Harbour Exit", "ref": "", "pts": [(22, 22.29, 114.190), (23, 22.29, 114.195)]},
        ]
        base_y, portal_dist, subsea = mod.compute_tunnel_profiles(ways, dem)
        self.assertNotIn(1, subsea)
        self.assertIn(4, subsea)
        m_chain = mod.build_chain(ways[1]["pts"], ways[1], dem, tunnel_base_y=base_y, tunnel_portal_dist=portal_dist, is_subsea=False)
        h_chain = mod.build_chain(ways[4]["pts"], ways[4], dem, tunnel_base_y=base_y, tunnel_portal_dist=portal_dist, is_subsea=True)
        self.assertIsNotNone(m_chain)
        self.assertIsNotNone(h_chain)
        self.assertTrue(m_chain["tunnel"])
        # Mountain tunnel stays near portal elevation (~75m) instead of climbing the 220m ridge
        self.assertLess(max(n["y"] for n in m_chain["nodes"]), 80.0)
        # Subsea tunnel connects portals at ~5m and dips below -2.5m seabed in mid-harbour
        self.assertAlmostEqual(h_chain["nodes"][0]["y"], 5.0, places=1)
        self.assertAlmostEqual(h_chain["nodes"][-1]["y"], 5.0, places=1)
        self.assertLess(min(n["y"] for n in h_chain["nodes"]), -5.0)

    def test_split_ways_at_interior_junction_nodes(self):
        ways = [
            {
                "osm_way_id": 100,
                "highway": "primary",
                "oneway": True,
                "lanes": 2,
                "bridge": False,
                "tunnel": False,
                "layer": 0,
                "name": "Main",
                "ref": "",
                "pts": [
                    (1, 22.3000, 114.1600),
                    (2, 22.3000, 114.1605),  # ~51 m from start
                    (3, 22.3000, 114.1610),  # ~51 m from mid
                ],
            },
            {
                "osm_way_id": 101,
                "highway": "secondary",
                "oneway": False,
                "lanes": 2,
                "bridge": False,
                "tunnel": False,
                "layer": 0,
                "name": "Side",
                "ref": "",
                "pts": [
                    (2, 22.3000, 114.1605),
                    (4, 22.3005, 114.1605),
                ],
            },
            {
                "osm_way_id": 102,
                "highway": "secondary",
                "oneway": True,
                "lanes": 1,
                "bridge": False,
                "tunnel": False,
                "layer": 0,
                "name": "TinyStubGuard",
                "ref": "",
                "pts": [
                    (10, 22.31000, 114.17000),
                    (11, 22.31001, 114.17001),  # ~1.5 m from start -> must NOT split
                    (12, 22.31050, 114.17000),
                ],
            },
            {
                "osm_way_id": 103,
                "highway": "secondary",
                "oneway": True,
                "lanes": 1,
                "bridge": False,
                "tunnel": False,
                "layer": 0,
                "name": "TinyCross",
                "ref": "",
                "pts": [
                    (11, 22.31001, 114.17001),
                    (13, 22.31001, 114.17050),
                ],
            },
        ]
        jnodes = mod.find_junction_nodes(ways)
        self.assertIn(2, jnodes)
        self.assertIn(11, jnodes)
        main_parts = mod.split_way_at_junctions(ways[0], jnodes)
        self.assertEqual(len(main_parts), 2)
        self.assertEqual(main_parts[0]["pts"][-1][0], 2)
        self.assertEqual(main_parts[1]["pts"][0][0], 2)
        stub_parts = mod.split_way_at_junctions(ways[2], jnodes)
        self.assertEqual(len(stub_parts), 1)


if __name__ == "__main__":
    unittest.main()
