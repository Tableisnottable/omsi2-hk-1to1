"""Checks for the full-map coastline and 114°E DEM boundary."""

import importlib.util
import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
has_full_dependencies = all(importlib.util.find_spec(package) for package in ("numpy", "shapely"))
if has_full_dependencies:
    import numpy as np
    from hong_kong_extent import Terrain


@unittest.skipUnless(has_full_dependencies, "Full Hong Kong build dependencies are required")
class HongKongExtentTests(unittest.TestCase):
    def test_row_classification_preserves_land_at_zero_elevation(self):
        position = np.array([0, 100])
        facing_north = np.array([False, True])
        heights = np.zeros(3)
        x = np.array([-20, 30, 120])
        self.assertEqual(Terrain.classify(position, facing_north, x, heights).tolist(),
                         [False, True, False])

    def test_scalar_and_lattice_dem_select_west_and_east_tiles(self):
        class Area:
            def unproject(self, x, y):
                return y, x

        dem = Terrain.__new__(Terrain)
        dem.area = Area()
        dem.n = 3
        dem.dem = [np.array([[3, 8, 12]] * 3), np.array([[12, 20, 29]] * 3)]
        longitudes = np.array([113.75, 114 - 1e-7, 114, 114.25])
        latitudes = np.full(4, 22.3)
        heights = dem.elevations(longitudes, latitudes)
        np.testing.assert_allclose(heights, [10, 12, 12, 16], atol=1e-5)
        for lon, height in zip(longitudes, heights):
            self.assertTrue(math.isclose(dem.at(lon, 22.3), height))
