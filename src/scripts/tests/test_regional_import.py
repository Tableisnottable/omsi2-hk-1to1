"""Regression checks for rectangular region clipping and OSM coastline orientation."""
import importlib.util
import math
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    'regional_builder', Path(__file__).parents[1]/'Build-TsingYi.py')
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)
spec = importlib.util.spec_from_file_location(
    'regional_geometry', Path(__file__).parents[1]/'Convert-OsmToMap.py')
geometry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(geometry)


class RegionalImportTests(unittest.TestCase):
    def test_projection_and_crossing_way_with_both_nodes_outside(self):
        area = builder.Area((114.103, 22.351, 114.144, 22.377))
        lat,lon = area.unproject(*area.project(22.36,114.12))
        self.assertAlmostEqual(lat,22.36)
        self.assertAlmostEqual(lon,114.12)
        self.assertTrue(area.intersects(((22.36,114.09),(22.36,114.15))))
        self.assertFalse(area.intersects(((22.30,114.09),(22.31,114.15))))

    def test_rectangular_clip_preserves_direction_and_square_calls(self):
        self.assertEqual(geometry.clip_segment((-10,50),(110,50),0,100,(0,60)),
                         ((0.,50.),(100.,50.)))
        self.assertEqual(geometry.clip_segment((110,50),(-10,50),0,100,(0,60)),
                         ((100.,50.),(0.,50.)))
        self.assertIsNone(geometry.clip_segment((-10,70),(110,70),0,100,(0,60)))
        self.assertEqual(geometry.clip_segment((10,-10),(10,110),0,100),
                         ((10.,0.),(10.,100.)))
        start,end = geometry.clip_segment((-10,-10),(110,110),0,100,(0,60))
        self.assertTrue(math.dist(start,(0.,0.))<1e-8)
        self.assertTrue(math.dist(end,(60.,60.))<1e-8)

    def test_coast_land_left_for_closed_island_and_open_mainland(self):
        class Terrain:
            def at(self,x,y):
                return 0.
        island = [[(1,0.,0.),(2,100.,0.),(3,100.,100.),(4,0.,100.),(1,0.,0.)]]
        land = builder.coast_mask(island,Terrain())
        self.assertTrue(land(50,50))
        self.assertFalse(land(-10,50))
        self.assertFalse(land(110,50))
        self.assertFalse(land(50,110))
        mainland = builder.coast_mask([[(1,20.,-100.),(2,20.,100.)]],Terrain())
        self.assertTrue(mainland(10,50))
        self.assertFalse(mainland(30,50))

    def test_custom_asset_road_repair_keeps_namespace(self):
        spec = importlib.util.spec_from_file_location(
            'road_contact_fixture',Path(__file__).with_name('test_tsingyi_road_contact.py'))
        fixture = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(fixture)
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            fixture.RoadContactTests().fixture(root)
            asset = 'HK_Region_Example'
            for category in ('maps','Splines'):
                (root/category/'HK_TsingYi').rename(root/category/asset)
            for path in (root/'maps'/asset).glob('*.map'):
                path.write_text(path.read_text(encoding='utf-16').replace('HK_TsingYi',asset),
                                encoding='utf-16')
            first = fixture.repair.repair(root,asset=asset)
            second = fixture.repair.repair(root,asset=asset)
            self.assertEqual(first['surface_object_ids'],second['surface_object_ids'])
            self.assertEqual(second['terrain_vertices_lowered'],0)
            self.assertFalse((root/'Sceneryobjects/HK_TsingYi').exists())
            for path in (root/'maps'/asset).glob('*.map'):
                self.assertNotIn('HK_TsingYi',path.read_text(encoding='utf-16'))


if __name__ == '__main__':
    unittest.main()
