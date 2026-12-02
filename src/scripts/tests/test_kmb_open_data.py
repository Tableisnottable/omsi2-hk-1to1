"""Offline checks for KMB's public route/stop API importer."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "kmb_open_data", Path(__file__).parents[1] / "Fetch-KmbOpenData.py"
)
kmb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kmb)
generator_spec = importlib.util.spec_from_file_location(
    "kmb_timetable_generator", Path(__file__).parents[1] / "Generate-KmbTsingYiTimetable.py"
)
generator = importlib.util.module_from_spec(generator_spec)
generator_spec.loader.exec_module(generator)


class KmbOpenDataTests(unittest.TestCase):
    def test_official_direction_mapping_and_url_escaping(self):
        self.assertEqual(
            kmb.stop_sequence_path({"route": "248M", "bound": "O", "service_type": "1"}),
            "route-stop/248M/outbound/1",
        )
        self.assertEqual(
            kmb.stop_sequence_path({"route": "E11A", "bound": "I", "service_type": "2"}),
            "route-stop/E11A/inbound/2",
        )
        self.assertEqual(
            kmb.stop_sequence_path({"route": "X/1", "bound": "O", "service_type": "1"}),
            "route-stop/X%2F1/outbound/1",
        )

    def test_unknown_direction_fails_instead_of_guessing(self):
        with self.assertRaises(ValueError):
            kmb.stop_sequence_path({"route": "1", "bound": "C", "service_type": "1"})

    def test_official_timetable_uses_operator_direction_codes(self):
        url = kmb.timetable_url("248M", "O")
        self.assertIn("action=getschedule", url)
        self.assertIn("route=248M", url)
        self.assertIn("bound=1", url)
        self.assertIn("bound=2", kmb.timetable_url("249M", "I"))
        with self.assertRaises(ValueError):
            kmb.timetable_url("1", "C")

    def test_published_headway_range_expands_inside_overnight_window(self):
        departures = generator.expand_timetable_record(
            {"BoundText1": "22:00-00:00", "BoundTime1": "20-30"}, "1"
        )
        self.assertEqual([row["minute"] for row in departures], [1320.0, 1345.0, 1370.0, 1395.0, 1420.0])
        self.assertTrue(all(row["source"] == "published_headway_midpoint" for row in departures))

    def test_exact_departures_keep_published_times(self):
        departures = generator.expand_timetable_record(
            {"BoundText1": "23:55,00:15", "BoundTime1": ""}, "1"
        )
        self.assertEqual([row["minute"] for row in departures], [1435, 1455])
        self.assertTrue(all(row["source"] == "exact_departure" for row in departures))

    def test_bad_frequency_is_rejected(self):
        with self.assertRaises(ValueError):
            generator.expand_timetable_record(
                {"BoundText1": "07:00-08:00", "BoundTime1": "0"}, "1"
            )

    def test_daytype_schedule_moves_after_midnight_rows_to_next_service_day(self):
        records = [
            {"OrderSeq": "1", "BoundText1": "22:00-00:15", "BoundTime1": "60"},
            {"OrderSeq": "2", "BoundText1": "00:15-01:15", "BoundTime1": "30"},
        ]
        departures = generator.expand_day_schedule(records, "1")
        self.assertEqual(
            [row["minute"] for row in departures],
            [1320.0, 1380.0, 1440.0, 1455.0, 1485.0, 1515],
        )

    def test_final_midnight_bus_is_included_once(self):
        departures = generator.expand_day_schedule([
            {"OrderSeq": "1", "BoundText1": "22:00-00:00", "BoundTime1": "60"}
        ], "1")
        self.assertEqual([row["minute"] for row in departures], [1320, 1380, 1440])
        self.assertEqual(departures[-1]["source"], "published_last_departure")

    def test_vehicle_duties_allow_trip_time_and_layover(self):
        departures = [{"minute": minute} for minute in range(0, 61, 10)]
        duties = generator.vehicle_duties(departures, 25)
        self.assertEqual(len(duties), 3)
        self.assertEqual(sorted(row["minute"] for duty in duties for row in duty), list(range(0, 61, 10)))
        for duty in duties:
            for previous, following in zip(duty, duty[1:]):
                self.assertGreaterEqual(following["minute"] - previous["minute"], 30)

    def test_equal_distance_stop_matches_are_deterministic(self):
        stop = {"lat": "22.3", "long": "114.1", "name_en": "Example"}
        platforms = [
            {"lat": 22.3, "lon": 114.1, "object_id": index, "name": str(index)}
            for index in [10, 11]
        ]
        matches = generator.match_stops([{"stop": "x", "seq": "1"}], {"x": stop}, platforms)
        self.assertEqual(matches[0]["map_object"], 10)

    def test_native_output_uses_single_crlf(self):
        self.assertEqual(generator.crlf_bytes(["[name]", "Test", ""]), b"[name]\r\nTest\r\n\r\n")

    def test_shared_station_link_rejects_second_path_for_same_pair(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "TTData").mkdir()
            stops = [{"map_object": number} for number in [1, 2]]
            lane = {"id": 3, "path": 0, "tile": 4, "length": 50.0}
            start, end = (0, 0, 0, 0), (0, 0, 30, 0)
            blocks = generator.station_link_blocks(stops, [(start, end, 30, [0])], [lane])
            path = folder / "TTData/StnLinks.cfg"
            path.write_bytes(generator.crlf_bytes(blocks))
            routes = [{"stop_object_ids": [1, 2]}]
            generator.validate_station_links(folder, routes)
            path.write_bytes(generator.crlf_bytes(blocks * 2))
            with self.assertRaisesRegex(ValueError, "Multiple station links"):
                generator.validate_station_links(folder, routes)

    def test_vehicle_resource_check_detects_missing_script(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "Vehicles/Example"
            package.mkdir(parents=True)
            (package / "Test.bus").write_bytes(b"[model]\r\nmodel.cfg\r\n[script]\r\n1\r\nmain.osc\r\n")
            (package / "model.cfg").write_bytes(b"model")
            with self.assertRaisesRegex(ValueError, "main.osc"):
                generator.validate_vehicle_files(root, r"Vehicles\Example\Test.bus")
            (package / "main.osc").write_bytes(b"script")
            report = generator.validate_vehicle_files(root, r"Vehicles\Example\Test.bus")
            self.assertEqual(report["direct_resource_files"], 2)
            with self.assertRaises(ValueError):
                generator.validate_vehicle_files(root, "../Test.bus")

    def test_validator_rejects_overlapping_tours(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / "TTData").mkdir()
            stops = [{"map_object": number} for number in [1, 2]]
            # A 6 km leg takes 20 minutes with the generator's speed assumption.
            rows = generator.trip_file("1", "Example", stops, [(None, None, 6000, [])], 20)
            (folder / "TTData/KMB_1_O_1.ttp").write_bytes(generator.crlf_bytes(rows))
            (folder / "TTData/KMB_TsingYi.ttl").write_bytes(generator.crlf_bytes([
                "[userallowed]", "[newtour]", "1 O1 D 01", generator.DEPOT_NAME, 1023,
                "[addtrip]", "KMB_1_O_1", 0, 0,
                "[addtrip]", "KMB_1_O_1", 0, 10,
            ]))
            (folder / "ailists.cfg").write_bytes(generator.crlf_bytes([
                "[aigroup_depot]", generator.DEPOT_NAME, "KMB_TsingYi",
            ]))
            routes = [{"name": "KMB_1_O_1", "route": "1", "stop_object_ids": [1, 2]}]
            services = [{"departure_count": 2, "vehicle_duties": 1}]
            with self.assertRaisesRegex(ValueError, "overlapping"):
                generator.validate_generated_files(folder, routes, services)

    def test_failed_publication_restores_old_files(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / "map"
            folder.mkdir()
            (folder / "first").write_bytes(b"old")
            pending = {"first": b"new", "second": b"new"}
            real_replace = generator.os.replace

            def fail_second(source, target):
                if Path(target).name == "second":
                    raise OSError("Simulated publication failure")
                return real_replace(source, target)

            with patch.object(generator, "validate_generated_files", return_value={"passed": True}):
                with patch.object(generator.os, "replace", side_effect=fail_second):
                    with self.assertRaises(OSError):
                        generator.publish_bundle(folder, pending, [], [])
            self.assertEqual((folder / "first").read_bytes(), b"old")
            self.assertFalse((folder / "second").exists())


if __name__ == "__main__":
    unittest.main()
