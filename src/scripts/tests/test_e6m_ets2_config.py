"""Offline unit tests for ETS2 Hong Kong bus conversion metadata and axle geometry."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ETS2_DIR = Path(__file__).resolve().parents[2] / "e6m_ets2"
if str(ETS2_DIR) not in sys.path:
    sys.path.insert(0, str(ETS2_DIR))

from settings import COACH_SOURCES, COACH_METADATA
from legends_settings import LEGENDS_BUSES
from variants_settings import VARIANTS_BUSES
import realism_profiles as rp

VALID_DEALERS = {"scania", "volvo", "man"}


class Ets2FleetMetadataTests(unittest.TestCase):
    def test_main_and_legends_unit_ids_are_globally_unique(self) -> None:
        seen: dict[str, str] = {"adl.e6m": "main:adl_e6m"}
        for key in COACH_SOURCES:
            self.assertIn(key, COACH_METADATA, f"Missing metadata for {key}")
            meta = COACH_METADATA[key]
            uid = f"{meta['brand']}.{meta['model']}"
            self.assertNotIn(uid, seen, f"Duplicate unit ID {uid} for {key} and {seen.get(uid)}")
            seen[uid] = f"main:{key}"
            self.assertIn(meta["dealer"], VALID_DEALERS, f"Invalid dealer for {key}: {meta['dealer']}")
            self.assertIn(meta["axles"], (2, 3), f"Invalid axle count for {key}")
            self.assertEqual(len(meta["kerb_weights"]), meta["axles"])
            self.assertGreater(meta["capacity"], 0)
        for key, spec in LEGENDS_BUSES.items():
            uid = f"hkleg.{key.replace('_', '')}"
            self.assertNotIn(uid, seen, f"Duplicate legend unit ID {uid} for {key} and {seen.get(uid)}")
            seen[uid] = f"legends:{key}"
            self.assertIn(spec["dealer"], VALID_DEALERS, f"Invalid dealer for {key}: {spec['dealer']}")
            self.assertGreater(spec["mass"], 0)
            self.assertGreater(spec["cap"], 0)
        for key, spec in VARIANTS_BUSES.items():
            uid = f"hkvar.{key.replace('_', '')}"
            self.assertNotIn(uid, seen, f"Duplicate variant unit ID {uid} for {key} and {seen.get(uid)}")
            seen[uid] = f"variants:{key}"
            self.assertIn(spec["dealer"], VALID_DEALERS, f"Invalid dealer for {key}: {spec['dealer']}")
            self.assertGreater(spec["mass"], 0)
            self.assertGreater(spec["cap"], 0)

    def test_axle_points_snaps_symmetry_and_detects_drive_axle(self) -> None:
        try:
            import numpy as np
            import build_bus_geometry as bg
        except (ImportError, FileNotFoundError) as exc:
            self.skipTest(f"Local ETS2 workspace or dependency unavailable: {exc}")

        def wheel_box(x0, x1, y0, y1, z0, z1):
            pts = np.array(
                [[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)],
                dtype=np.float32,
            )
            return {"positions": pts}

        # 3-axle rear-drive with slight L/R Z asymmetry (1.2 mm)
        wheels = [
            wheel_box(-1.20, -0.90, 0.0, 1.0, -3.100, -2.100),
            wheel_box(0.90, 1.20, 0.0, 1.0, -3.101, -2.101),
            wheel_box(-1.20, -0.90, 0.0, 1.0, 1.500, 2.500),
            wheel_box(0.90, 1.20, 0.0, 1.0, 1.500, 2.500),
            wheel_box(-1.22, -0.62, 0.0, 1.0, 3.000, 4.000),
            wheel_box(0.62, 1.22, 0.0, 1.0, 3.002, 4.002),
        ]
        axles, drive = bg.axle_points(wheels, expected_axles=3)
        self.assertEqual(drive, 2)
        for axle in axles:
            self.assertAlmostEqual(axle["left"][2], axle["right"][2], places=6)
            self.assertAlmostEqual(axle["left"][1], axle["right"][1], places=6)

        # 2-axle with combined dual-side rear mesh (like AAU / BYD)
        wheels_2 = [
            wheel_box(-1.18, -0.88, 0.0, 0.9, -3.0, -2.1),
            wheel_box(0.88, 1.18, 0.0, 0.9, -3.0, -2.1),
            wheel_box(-1.18, 1.18, 0.0, 0.9, 2.2, 3.1),
        ]
        axles_2, drive_2 = bg.axle_points(wheels_2, expected_axles=2)
        self.assertEqual(len(axles_2), 2)
        self.assertEqual(drive_2, 1)
        self.assertLess(axles_2[1]["left"][0], 0)
        self.assertGreater(axles_2[1]["right"][0], 0)

    def test_realism_profiles_brand_sounds_and_classes(self) -> None:
        sc = rp.coach_base_profile("ADL", "adl_e6m", "Enviro500 MMC E6M")
        self.assertEqual(sc["family"], "scania")
        self.assertTrue(sc["engine_sound"].endswith("scania.touring_23/engine/sound.sui"))

        vv = rp.coach_base_profile("Volvo", "volvo_v6b", "B8L V6B")
        self.assertEqual(vv["family"], "volvo")
        self.assertTrue(vv["engine_sound"].endswith("volvo.9700_23/engine/sound.sui"))
        self.assertTrue(vv["lamp_setup"].endswith("volvo.9700_23/lamp_setup.sii"))

        mn = rp.coach_base_profile("YoungMan", "youngman_1830", "JNP6120GR #1830")
        self.assertEqual(mn["family"], "man")
        self.assertTrue(mn["engine_sound"].endswith("man.lions_24/engine/sound_lo.sui"))
        self.assertTrue(mn["lamp_setup"].endswith("scania.touring_23/lamp_setup.sii"))

        coaster = rp.chassis_realism("coaster_s3_gmb", "Coaster Series 3 GMB", 2, 7.2, "5-speed automatic", "n04c")
        self.assertEqual(coaster["vehicle_class"], "coaster_minibus")
        self.assertEqual(coaster["fuel_tank_l"], 95.0)
        self.assertEqual(coaster["adblue_tank_l"], 0.0)
        self.assertEqual(coaster["retarder"], 0)
        self.assertEqual(coaster["max_steering_angle"], 45)

        ev = rp.chassis_realism("byd_kmb", "K9R/B12A Electric", 2, 12.0, "Electric reduction drive", "ev300")
        self.assertEqual(ev["vehicle_class"], "ev_bus")
        self.assertEqual(ev["adblue_tank_l"], 0.0)
        self.assertEqual(ev["shift_time"], 0.05)
        self.assertEqual(ev["retarder"], 4)
        self.assertEqual(ev["lamp_kind"], "led")

        classic = rp.chassis_realism("dennis_ads", "Dragon 9.9M ADS", 3, 9.9, "Voith DIWA 3 speed", "lt10")
        self.assertEqual(classic["vehicle_class"], "classic_dd")
        self.assertEqual(classic["adblue_tank_l"], 0.0)
        self.assertEqual(classic["lamp_kind"], "halogen")

        lwb = rp.chassis_realism("volvo_3avbwu1", "B9TL Wright 12.8M 3AVBWU1", 3, 12.8, "ZF EcoLife 6AP", "d9b310")
        self.assertEqual(lwb["vehicle_class"], "modern_dd")
        self.assertEqual(lwb["fuel_tank_l"], 400.0)
        self.assertEqual(lwb["max_steering_angle"], 48)
        self.assertEqual(lwb["residual_travel"], (0.12, 0.08, 0.08))

    def test_rhd_camera_and_lht_headlight_mirroring(self) -> None:
        sample_cam = (
            "vehicle_interior_camera: camera.interior.volvo.9700_23\n{\n"
            " mouse_right_limit: -190\n mouse_left_limit: 190\n"
            " camera_fov: 65\n near_plane: 0.2\n head_offset: (0, 0, 0)\n"
            " start_azimuth: 80\n end_azimuth: 115\n"
            " start_head_offset_offset: (0.0, -0.1, -0.2)\n"
            " end_head_offset_offset: (-0.6, -0.15, -0.3)\n}\n"
        )
        rhd = rp.build_rhd_interior_camera(sample_cam, "volvo.9700_23", "volvo.v6b", fov=68)
        self.assertIn("camera.interior.volvo.v6b", rhd)
        self.assertIn("camera_fov: 68", rhd)
        self.assertIn("near_plane: 0.05", rhd)
        self.assertIn("start_azimuth: -80", rhd)
        self.assertIn("end_azimuth: -115", rhd)
        self.assertIn("end_head_offset_offset: (0.6, -0.15, -0.3)", rhd)

        sample_hl = (
            "SiiNunit\n{\naccessory_head_lights_data : std.scania.streamline.head_light\n{\n"
            " reflectors_offset: (0.0, 0.87, -3.29)\n reflectors_distance: 1.92\n"
            " low_beam_left_rot: (-3.500000, 5.000000, 0.000000)\n"
            " low_beam_right_rot: (-2.500000, -2.000000, 1.800000)\n}\n}\n"
        )
        flipped = rp._mirror_rot_pair(sample_hl, "low_beam")
        self.assertIn("low_beam_left_rot: (-2.500000, 2.000000, -1.800000)", flipped)
        self.assertIn("low_beam_right_rot: (-3.500000, -5.000000, -0.000000)", flipped)


if __name__ == "__main__":
    unittest.main()
