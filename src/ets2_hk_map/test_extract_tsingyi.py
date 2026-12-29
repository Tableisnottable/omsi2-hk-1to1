"""Unit tests for ETS2 Tsing Yi OSM/DEM extractor helpers."""
from __future__ import annotations

import gzip
import importlib.util
import math
import struct
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "extract_tsingyi_json",
    Path(__file__).with_name("extract_tsingyi_json.py"),
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ExtractTsingYiTests(unittest.TestCase):
    def test_projection_uses_ets2_axes(self):
        x0, z0 = mod.project_ets2(mod.ORIGIN_LAT, mod.ORIGIN_LON)
        self.assertAlmostEqual(x0, 0.0, places=5)
        self.assertAlmostEqual(z0, 0.0, places=5)
        xe, ze = mod.project_ets2(mod.ORIGIN_LAT, mod.ORIGIN_LON + 0.01)
        xn, zn = mod.project_ets2(mod.ORIGIN_LAT + 0.01, mod.ORIGIN_LON)
        self.assertGreater(xe, 900.0)
        self.assertAlmostEqual(ze, 0.0, places=5)
        self.assertAlmostEqual(xn, 0.0, places=5)
        self.assertLess(zn, -900.0)

    def test_parse_oneway(self):
        self.assertEqual(mod.parse_oneway("motorway", None), 1)
        self.assertEqual(mod.parse_oneway("primary", "yes"), 1)
        self.assertEqual(mod.parse_oneway("primary", "-1"), -1)
        self.assertEqual(mod.parse_oneway("primary", "no"), 0)
        self.assertEqual(mod.parse_oneway("secondary", None), 0)

    def test_skadi_dem_bilinear_and_nodata(self):
        # Tiny 2x2 synthetic HGT tile (N22E114)
        grid = struct.pack(">4h", 100, 200, -32768, 40)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "N22E114.hgt.gz"
            path.write_bytes(gzip.compress(grid))
            dem = mod.SkadiDem(path)
            self.assertAlmostEqual(dem.sample(23.0, 114.0), 100.0)
            self.assertAlmostEqual(dem.sample(23.0, 115.0), 200.0)
            self.assertAlmostEqual(dem.sample(22.0, 114.0), 0.0)
            self.assertAlmostEqual(dem.sample(22.5, 114.5), (100 + 200 + 0 + 40) / 4.0)

    def test_resample_splits_junctions_and_clamps_grade(self):
        class FlatOrCliffDem:
            def sample(self, lat, lon):
                return 0.0 if lon < 114.095 else 50.0

        way = {
            "osm_way_id": 123,
            "highway": "secondary",
            "oneway": False,
            "lanes": 2,
            "bridge": False,
            "layer": 0,
            "name": "Test Rd",
            "ref": "",
            "maxspeed": 50,
            "pts": [
                (1, 22.34, 114.094),
                (2, 22.34, 114.095),
                (3, 22.34, 114.096),
            ],
        }
        chains = mod.resample_and_elevate(way, FlatOrCliffDem(), junction_nodes={2}, max_grade=0.085)
        self.assertEqual(len(chains), 2)
        for ch in chains:
            for a, b in zip(ch["nodes"], ch["nodes"][1:]):
                dx = math.hypot(b["x"] - a["x"], b["z"] - a["z"])
                if dx > 0:
                    self.assertLessEqual(abs(b["y"] - a["y"]) / dx, 0.0851)


if __name__ == "__main__":
    unittest.main()
