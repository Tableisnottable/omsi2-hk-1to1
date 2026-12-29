import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build_tunnels as bt


class BuildTunnelsTests(unittest.TestCase):
    def test_chain_merges_linear_oneway_and_stops_at_mismatch(self):
        ways = {
            1: {'nodes': [10, 11], 'oneway': 'yes'},
            2: {'nodes': [11, 12], 'oneway': 'yes'},
            3: {'nodes': [12, 13], 'oneway': ''},
            4: {'nodes': [20, 21], 'oneway': 'yes'},
        }
        chains = bt.chain_tunnel_ways(ways)
        self.assertIn([1, 2], chains)
        self.assertIn([3], chains)
        self.assertIn([4], chains)

    def test_straight_profile_when_clear(self):
        knots = bt.solve_vertical_profile(1000.0, 40.0, 42.0, [(500.0, 70.0)])
        self.assertEqual(knots, [(0.0, 40.0), (1000.0, 42.0)])

    def test_dipped_land_profile_clears_low_crossing(self):
        constraints = [(952.0, 18.3), (2594.0, 28.8)]
        knots = bt.solve_vertical_profile(4785.9, 32.7, 30.5, constraints)
        self.assertIsNotNone(knots)
        for d, oz in constraints:
            self.assertGreaterEqual(oz - bt.eval_profile(knots, d), bt.MIN_ROAD_CLEARANCE)
        for (d0, z0), (d1, z1) in zip(knots, knots[1:]):
            self.assertLessEqual(abs((z1 - z0) / (d1 - d0)), bt.DEFAULT_MAX_GRADE)

    def test_subsea_profile_dips_below_water(self):
        knots = bt.solve_vertical_profile(1852.5, 3.5, 10.7, [], is_subsea=True, subsea_z=-12.0)
        self.assertIsNotNone(knots)
        self.assertLessEqual(bt.eval_profile(knots, 900.0) + bt.SHELL_HEIGHT, bt.WATER_Z - 5.0)
        for (d0, z0), (d1, z1) in zip(knots, knots[1:]):
            self.assertLessEqual(abs((z1 - z0) / (d1 - d0)), bt.HARD_GRADE_CAP)

    def test_split_at_tiles_is_continuous(self):
        parts = list(bt.split_at_tiles([(10.0, 10.0), (901.0, 901.0)]))
        self.assertEqual(len(parts), 4)
        self.assertEqual(parts[0][0], (10.0, 10.0))
        self.assertEqual(parts[-1][1], (901.0, 901.0))
        self.assertAlmostEqual(sum(math.dist(a, b) for a, b, _ in parts), math.dist((10, 10), (901, 901)))


if __name__ == '__main__':
    unittest.main()
