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


if __name__ == "__main__":
    unittest.main()
