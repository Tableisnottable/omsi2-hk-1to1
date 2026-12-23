import math
from pathlib import Path
import runpy
import unittest

repair = runpy.run_path(str(Path(__file__).resolve().parents[1]/'Repair-HKFull-TsingYi.py'))


class RoadTests(unittest.TestCase):
    def test_tile_corners_and_reverse_direction(self):
        for start, end in [((10, 10), (901, 901)), ((901, 901), (10, 10))]:
            parts = list(repair['split_at_tiles']([start, end]))
            self.assertEqual(len(parts), 4)
            self.assertEqual(parts[0][0], start)
            self.assertEqual(parts[-1][1], end)
            self.assertAlmostEqual(sum(math.dist(a, b) for a, b, _ in parts), math.dist(start, end))
            for first, second in zip(parts, parts[1:]):
                self.assertEqual(first[1], second[0])

    def test_left_kerb_on_both_directions(self):
        record = [0]*5 + [50, 10, 20, 0, 100, 0, 5]
        for direction, expected in [(0, (45.95, 45, 11.33)), (1, (54.05, 95, 13.83))]:
            path = [0, 1.75 if direction else -1.75, .08, 3.5, direction]
            x, y, z, shift = repair['kerb_position'](record, path, 25)
            self.assertAlmostEqual(shift, -2.3)
            for value, target in zip((x, y, z), expected):
                self.assertAlmostEqual(value, target)

    def test_reviewed_bores_have_different_ends(self):
        ends = [i for pair in repair['BORES'].values() for i in pair]
        self.assertEqual(len(set(ends)), 8)
