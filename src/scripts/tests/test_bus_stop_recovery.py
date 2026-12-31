from pathlib import Path
import runpy
import unittest

builder = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'Build-TsingYi.py'))


class BusStopRecoveryTests(unittest.TestCase):
    def test_classify_bus_stop_node_variants(self):
        self.assertEqual(
            builder['classify_bus_stop_node']({'highway': 'bus_stop'}, full=False),
            (True, True, 0.0),
        )
        self.assertEqual(
            builder['classify_bus_stop_node']({'public_transport': 'platform', 'bus': 'yes'}, full=False),
            (False, False, 0.0),
        )
        self.assertEqual(
            builder['classify_bus_stop_node']({'public_transport': 'platform', 'bus': 'yes'}, full=True),
            (True, False, 6.0),
        )
        self.assertEqual(
            builder['classify_bus_stop_node']({'amenity': 'bus_station', 'name': 'Kwong Yuen'}, full=True),
            (True, False, 25.0),
        )
        self.assertEqual(
            builder['classify_bus_stop_node']({'amenity': 'bus_station', 'bus': 'no'}, full=True),
            (False, False, 0.0),
        )
        self.assertEqual(
            builder['classify_bus_stop_node']({'amenity': 'bus_station', 'subway': 'yes'}, full=True),
            (False, False, 0.0),
        )

    def test_is_bus_platform_way_filters_non_bus_and_private(self):
        self.assertFalse(builder['is_bus_platform_way']({'highway': 'bus_stop'}, full=False))
        self.assertTrue(builder['is_bus_platform_way']({'highway': 'bus_stop', 'public_transport': 'platform'}, full=True))
        self.assertTrue(builder['is_bus_platform_way']({'public_transport': 'platform', 'bus': 'yes'}, full=True))
        self.assertTrue(builder['is_bus_platform_way']({'amenity': 'bus_station', 'bus': 'yes'}, full=True))
        self.assertFalse(builder['is_bus_platform_way']({'public_transport': 'platform', 'bus': 'yes', 'train': 'yes'}, full=True))
        self.assertFalse(builder['is_bus_platform_way']({'public_transport': 'platform', 'bus': 'yes', 'access': 'private'}, full=True))
        self.assertTrue(builder['is_bus_platform_way']({'public_transport': 'platform', 'bus': 'designated', 'access': 'private'}, full=True))
        self.assertFalse(builder['is_bus_platform_way']({'public_transport': 'platform', 'subway': 'yes'}, full=True))

    def test_way_bus_stop_centroid_ignores_duplicate_closing_vertex(self):
        square = [(0.0, 0.0), (0.0, 10.0), (10.0, 10.0), (10.0, 0.0), (0.0, 0.0)]
        self.assertEqual(builder['way_bus_stop_centroid'](square), (5.0, 5.0))
        line = [(22.25, 113.86), (22.25, 113.88)]
        clat, clon = builder['way_bus_stop_centroid'](line)
        self.assertAlmostEqual(clat, 22.25)
        self.assertAlmostEqual(clon, 113.87)


if __name__ == '__main__':
    unittest.main()
