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


if __name__ == "__main__":
    unittest.main()
