"""Small fixtures for the full-map schedule builder, independent of local game files."""
from pathlib import Path
import runpy
import tempfile
import unittest

td = runpy.run_path(str(Path(__file__).resolve().parents[1]/'Generate-HKFull-Timetable.py'))


class ScheduleTests(unittest.TestCase):
    def test_ai_operator_and_feeder_exceptions(self):
        fleet = runpy.run_path(str(Path(__file__).resolve().parents[1]/'Configure-HKFull-AI.py'))['fleet']
        for menu, group in [('KMB X42C','KMB'), ('KMB K12','MTR'), ('LRTFeeder K76','MTR'),
                            ('GMB 88','GMB'), ('CTB 1','CTB'), ('LWB A31','LWB'), ('NLB 11','NLB')]:
            self.assertEqual(fleet(menu),group)
        with self.assertRaises(ValueError):
            fleet('Unknown 1')

    def test_shared_lane_reverse_path_keeps_forward_index(self):
        make = runpy.run_path(str(Path(__file__).resolve().parents[1]/'Build-TsingYi.py'))['spline_file']
        with tempfile.TemporaryDirectory() as temp:
            profile = Path(temp)/'test.sli'
            for oneway, expected in [(True, ['0']), (False, ['0','1'])]:
                make(profile, 3.8, 1, 1, oneway)
                parts = profile.read_text('ascii').split('[path]\n')[1:]
                self.assertEqual([p.splitlines()[4] for p in parts], expected)

    def test_holiday_calendar(self):
        calendar = dict.fromkeys('monday tuesday wednesday thursday friday saturday sunday'.split(), '0')
        calendar.update(service_id='s', saturday='1', start_date='20200101', end_date='20991231')
        masks, holidays = td['masks']([calendar], [
            dict(date='20260404', service_id='s', exception_type='2')])
        self.assertEqual(masks, {'s': 32})
        self.assertEqual(holidays, ['20260404'])

    def test_duty_waits_at_matching_pole(self):
        rows = [(0, 'one', 0, 600, 1, 2, 63), (899, 'early', 0, 600, 2, 1, 63),
                (900, 'other', 0, 600, 3, 1, 63), (900, 'back', 0, 600, 2, 1, 63)]
        tours = td['duties'](rows)
        self.assertEqual(len(tours), 3)
        self.assertIn((((0, 'one', 0), (900, 'back', 0)), 63), tours)

    def test_cross_midnight_and_timepoints(self):
        self.assertEqual(td['clock']('25:15:00'), 90900)
        self.assertEqual(td['profile']([(0,0), None, (120,130), None, (300,300)], [1,2,1,1]),
                         [(0,0), (40,40), (120,130), (215,215), (300,300)])

    def test_boundary_join_keeps_elevated_roads_separate(self):
        adj = {(300.,15.01,4.): [1], (300.,15.,8.): [2]}
        td['stitch']([{'end': (300.01,15.,4.)}], adj)
        self.assertEqual(adj[300.01,15.,4.], [1])

    def test_no_immediate_reversal(self):
        a = dict(id=1, length=25, a=(0,0,0), b=(25,0,0), end=(25,0,0))
        b = dict(id=1, length=25, a=(25,0,0), b=(0,0,0), end=(0,0,0))
        route = td['connect']({'point': (1,0)}, {'point': (10,0)},
            {(0,0,1,0): (0,[])}, [(0,1,15,0)], [a,b], {(25,0,0): [1]})
        self.assertFalse(route)
