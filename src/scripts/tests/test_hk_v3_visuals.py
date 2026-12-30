"""Unit tests for the HK_Full v3 visual pipeline modules."""
from __future__ import annotations

import math
import struct
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import hk_buildings
import hk_dtm
import hk_open_data
import hk_streetscape
import hk_terrain_paint


class HkV3VisualsTests(unittest.TestCase):
    def test_wgs84_to_hk80_grid_control_points(self):
        # Central & Victoria Peak approximate HK1980 Grid bounds
        e_c, n_c = hk_dtm.wgs84_to_hk80_grid(22.2830, 114.1585)
        self.assertTrue(833500 < e_c < 835500, f"Unexpected Central easting {e_c}")
        self.assertTrue(815000 < n_c < 817000, f"Unexpected Central northing {n_c}")

        e_tms, n_tms = hk_dtm.wgs84_to_hk80_grid(22.4119, 114.1233)
        self.assertTrue(829500 < e_tms < 832000, f"Unexpected Tai Mo Shan easting {e_tms}")
        self.assertTrue(829000 < n_tms < 831500, f"Unexpected Tai Mo Shan northing {n_tms}")

    def test_building_classification_and_roof_separation(self):
        tex_office, pod_office = hk_buildings.classify_building_facade(
            {"building": "office"}, height=140.0, area=800.0, osm_id=101
        )
        self.assertIn(tex_office, ("facade_glass_blue.bmp", "facade_glass_silver.bmp"))
        self.assertTrue(pod_office)

        tex_ind, pod_ind = hk_buildings.classify_building_facade(
            {"building": "industrial"}, height=42.0, area=900.0, osm_id=202
        )
        self.assertEqual(tex_ind, "facade_industrial.bmp")
        self.assertFalse(pod_ind)

        # Extruded tall tower produces podium + main wall + dedicated roof + penthouse concrete
        poly = [(0.0, 0.0), (20.0, 0.0), (20.0, 16.0), (0.0, 16.0)]
        geom = hk_buildings.build_building_geometry(poly, 5.0, 48.0, "facade_estate_harmony.bmp", True)
        self.assertIn("facade_shopfront_podium.bmp", geom)
        self.assertIn("facade_estate_harmony.bmp", geom)
        self.assertIn("facade_roof.bmp", geom)
        self.assertIn("hk_concrete.bmp", geom)

        # Wall vertices must carry unit outward horizontal normals (not placeholder (0,0,1))
        wall_verts = geom["facade_estate_harmony.bmp"][0][0]
        for v in wall_verts:
            nx, ny, nz = v[3], v[4], v[5]
            self.assertAlmostEqual(math.sqrt(nx * nx + ny * ny + nz * nz), 1.0, places=4)
            self.assertAlmostEqual(nz, 0.0, places=4)

    def test_dds_mask_and_water_binary_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            alpha = np.zeros((64, 64), dtype=np.uint8)
            alpha[0, 0] = 255  # north-west corner
            dds_path = p / "tile_0_0.map.1.dds"
            hk_terrain_paint.write_dds_bgra8(dds_path, alpha)
            raw = dds_path.read_bytes()
            self.assertEqual(raw[:4], b"DDS ")
            self.assertEqual(len(raw), 128 + 64 * 64 * 4)
            h, w = struct.unpack_from("<II", raw, 12)
            self.assertEqual((h, w), (64, 64))
            # BGRA pixel (0,0): RGB=255, A=255
            self.assertEqual(tuple(raw[128:132]), (255, 255, 255, 255))

            water_path = p / "tile_0_0.map.water"
            hk_terrain_paint.write_water_file(water_path, level=-0.4)
            wraw = water_path.read_bytes()
            self.assertEqual(len(wraw), 20)
            cnt, z0, z1, z2, z3 = struct.unpack("<I4f", wraw)
            self.assertEqual(cnt, 1)
            for z in (z0, z1, z2, z3):
                self.assertAlmostEqual(z, -0.4, places=5)

    def test_streetscape_assets_and_mesh_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            created = hk_streetscape.author_streetscape_assets(root, "HK_Test", "Test")
            self.assertIn("hk_streetlamp.sco", created)
            self.assertIn("hk_bus_shelter.sco", created)
            self.assertIn("hk_bridge_pier.sco", created)
            self.assertIn("hk_tree_banyan.sco", created)
            self.assertIn("bus_stop.sco", created)

            # Every generated .x mesh must carry valid DirectX header, matching braces & MeshNormals
            models = root / "Sceneryobjects" / "HK_Test" / "model"
            for xp in models.glob("*.x"):
                txt = xp.read_text(encoding="ascii")
                self.assertTrue(txt.startswith("xof 0303txt 0032"))
                self.assertEqual(txt.count("{"), txt.count("}"), xp.name)
                self.assertIn("MeshNormals {", txt, xp.name)

    def test_groundtex_cfg_lines(self):
        lines = hk_terrain_paint.groundtex_cfg_lines("HK_Full")
        self.assertEqual(lines.count("[groundtex]"), 5)
        self.assertTrue(any("hk_grass.bmp" in str(x) for x in lines))
        self.assertTrue(any("hk_urban.bmp" in str(x) for x in lines))

    def test_landsd_building_classification(self):
        t_pod, add_pod = hk_open_data.classify_landsd_building("Podium", "Pacific Place", 18.0, 1200.0, 1)
        self.assertEqual(t_pod, "facade_shopfront_podium.bmp")
        self.assertFalse(add_pod)

        t_icc, add_icc = hk_open_data.classify_landsd_building("Tower", "International Commerce Centre", 460.0, 2200.0, 2)
        self.assertIn(t_icc, ("facade_glass_blue.bmp", "facade_glass_silver.bmp"))
        self.assertTrue(add_icc)

        t_ind, _ = hk_open_data.classify_landsd_building("Tower", "Tsing Yi Industrial Centre", 45.0, 900.0, 3)
        self.assertEqual(t_ind, "facade_industrial.bmp")

        t_civ, _ = hk_open_data.classify_landsd_building("Tower", "Queen Mary Hospital", 50.0, 1100.0, 4)
        self.assertEqual(t_civ, "facade_civic.bmp")


if __name__ == "__main__":
    unittest.main()
