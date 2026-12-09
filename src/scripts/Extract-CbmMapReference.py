#!/usr/bin/env python3
"""Extract City Bus Manager route references and audit nearby OMSI platforms."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys


def read_fields(source, msgpack, lz4):
    """Stream LZ4 blocks so large passenger/history fields stay compressed."""
    selected = {0, 52, 55, 56, 87}
    with source.open("rb") as stream:
        outer = msgpack.Unpacker(stream, strict_map_key=False, max_buffer_size=128 * 1024**2)
        count = outer.read_array_header()
        header = outer.unpack()
        if not isinstance(header, msgpack.ExtType) or header.code != 98:
            raise ValueError("Expected CBM MessagePack LZ4 block-array format")
        sizes_reader = msgpack.Unpacker()
        sizes_reader.feed(header.data)
        sizes = list(sizes_reader)
        if len(sizes) != count - 1 or any(size <= 0 or size > 32768 for size in sizes):
            raise ValueError("Invalid CBM block sizes")
        blocks = iter(sizes)
        reader = msgpack.Unpacker(strict_map_key=False, use_list=False, max_buffer_size=1024**3)

        def read(method):
            while True:
                try:
                    return method()
                except msgpack.OutOfData:
                    try:
                        size = next(blocks)
                    except StopIteration as error:
                        raise ValueError("Truncated CBM save fields") from error
                    reader.feed(lz4.decompress(outer.unpack(), uncompressed_size=size))

        if read(reader.read_array_header) <= max(selected):
            raise ValueError("CBM root has fewer fields than the supported schema")
        fields = {}
        for index in range(max(selected) + 1):
            if index in selected:
                fields[index] = read(reader.unpack)
            else:
                read(reader.skip)
    return fields


def fingerprint(path):
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"file": path.name, "bytes": path.stat().st_size, "sha256": digest}


def timetable_data(table, groups):
    ticks_per_second = 10_000_000
    ticks_per_day = 86400 * ticks_per_second
    midnight = table[4] // ticks_per_day * ticks_per_day
    return {
        "id": table[0], "name": table[1], "days_sunday_zero": table[3],
        "stop_offsets_seconds": table[2],
        "first_tour_ticks": table[4], "last_tour_ticks": table[5],
        "interval_minutes": table[6], "rush_interval_minutes": table[7],
        "disabled_step_ids": table[8], "vehicle_group_id": table[12],
        "vehicle_group": groups.get(table[12], str(table[12])),
        "custom_times": table[13], "departure_ticks": table[14],
        "departure_seconds_from_first_tour_midnight": [
            (value - midnight) // ticks_per_second for value in table[14]
        ],
        "destination_step_ids": table[15], "depot_id": table[17],
        "break_after_tour_minutes": table[7001],
        "has_service_days": bool(table[3]),
        "has_custom_departures": bool(table[14]),
        "provenance": "CBM save values; operator timetable verification pending",
    }


def catalogue(fields, msgpack):
    groups = {row[0]: row[1] for row in fields[52]}
    stops = [{"id": row[0], "name": row[1], "lat": row[3], "lon": row[4],
              "waypoint": row[13]} for row in fields[56]]
    stop_ids = {stop["id"] for stop in stops}
    if len(stop_ids) != len(stops):
        raise ValueError("Duplicate CBM stop identifiers")
    routes, patterns, features, issues = [], {}, [], []
    for row in fields[55]:
        route = {"id": row[0], "name": row[1], "colour": row[3],
                 "deleted": row[5], "hidden": row[6], "activated": row[12],
                 "pattern_ids": []}
        routes.append(route)
        configs = [(table[9], table) for table in row[4]]
        if not configs:
            configs = [(row[8], None)]
        for config, table in configs:
            steps = config[5]
            sequence = [step[1] for step in steps]
            shape = config[6][0] if config[6] else ()
            coordinates = [[point[1], point[0]] for point in shape]
            key = hashlib.sha256(msgpack.packb([row[0], sequence, coordinates])).hexdigest()[:24]
            if key not in patterns:
                missing = sorted(set(sequence) - stop_ids)
                if missing:
                    issues.append({"pattern_id": key, "missing_stop_ids": missing})
                patterns[key] = {
                    "id": key, "route_id": row[0], "route_name": row[1],
                    "stop_ids": sequence, "shape_points": len(shape),
                    "cbm_distance_km": config[2], "schedules": [],
                }
                route["pattern_ids"].append(key)
                if len(coordinates) >= 2:
                    features.append({"type": "Feature", "properties": {
                        "pattern_id": key, "route_id": row[0], "route_name": row[1],
                        "colour": row[3], "source": "CBM saved route geometry"},
                        "geometry": {"type": "LineString", "coordinates": coordinates}})
            if table is not None:
                schedule = timetable_data(table, groups)
                schedule["step_ids"] = [step[0] for step in steps]
                if len(table[2]) != len(steps):
                    issues.append({"timetable_id": table[0], "issue": "Stop/time count mismatch"})
                if any(b < a for a, b in zip(table[2], table[2][1:])):
                    issues.append({"timetable_id": table[0], "issue": "Stop offsets decrease"})
                patterns[key]["schedules"].append(schedule)
    depots = [{"id": row[0], "name": row[1], "lat": row[2][0], "lon": row[2][1]}
              for row in fields[87]]
    return {"save_name": fields[0], "coordinate_order": "WGS84 longitude, latitude in GeoJSON",
            "routes": routes, "patterns": list(patterns.values()), "stops": stops,
            "depots": depots, "validation_issues": issues}, features


def stop_coverage(stops, map_path, threshold):
    mapped = json.loads(map_path.read_text(encoding="utf-8"))
    if not mapped:
        raise ValueError("Map has no bus stops")
    mx = 111320 * math.cos(math.radians(22.35))
    my = 110574
    cells = defaultdict(list)
    for stop in mapped:
        cells[math.floor(stop["lon"] * mx / threshold),
              math.floor(stop["lat"] * my / threshold)].append(stop)
    matches = []
    for stop in stops:
        if stop["waypoint"]:
            continue
        cx = math.floor(stop["lon"] * mx / threshold)
        cy = math.floor(stop["lat"] * my / threshold)
        nearby = [candidate for x in range(cx - 1, cx + 2) for y in range(cy - 1, cy + 2)
                  for candidate in cells[x, y]]
        closest = min(nearby, key=lambda other: math.hypot(
            (stop["lon"] - other["lon"]) * mx, (stop["lat"] - other["lat"]) * my), default=None)
        distance = None if closest is None else math.hypot(
            (stop["lon"] - closest["lon"]) * mx, (stop["lat"] - closest["lat"]) * my)
        matched = distance is not None and distance <= threshold
        matches.append({"cbm_stop_id": stop["id"], "cbm_name": stop["name"],
                        "matched": matched, "map_object_id": closest.get("object_id") if matched else None,
                        "osm_id": closest.get("osm_id") if matched else None,
                        "distance_metres": round(distance, 2) if matched else None})
    return {"map_stops_source": fingerprint(map_path), "threshold_metres": threshold,
            "matching": "Nearest platform proximity; road side and lane connectivity require checking",
            "mapped_platforms": len(mapped), "cbm_passenger_stops": len(matches),
            "matched_stops": sum(match["matched"] for match in matches), "matches": matches}


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("savegame", type=Path)
    parser.add_argument("--metafile", type=Path)
    parser.add_argument("--map-stops", type=Path)
    parser.add_argument("--output", type=Path, default=Path("work/cbm-map-reference"))
    parser.add_argument("--match-metres", type=float, default=65.0)
    parser.add_argument("--dependency-dir", type=Path, help="Optional existing msgpack/lz4 package folder")
    args = parser.parse_args()
    if not math.isfinite(args.match_metres) or args.match_metres <= 0:
        parser.error("--match-metres must be positive and finite")
    if args.dependency_dir:
        sys.path.insert(0, str(args.dependency_dir))
    import msgpack
    import lz4.block

    fields = read_fields(args.savegame, msgpack, lz4.block)
    data, features = catalogue(fields, msgpack)
    schedules = [table for pattern in data["patterns"] for table in pattern["schedules"]]
    sources = [fingerprint(args.savegame)]
    metadata = None
    if args.metafile:
        metadata = msgpack.unpackb(args.metafile.read_bytes(), strict_map_key=False)
        sources.append(fingerprint(args.metafile))
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(), "sources": sources,
        "save_name": data["save_name"], "metadata_city": metadata[1] if metadata else None,
        "routes": len(data["routes"]), "patterns": len(data["patterns"]),
        "timetables": len(schedules), "stops_and_waypoints": len(data["stops"]),
        "passenger_stops": sum(not stop["waypoint"] for stop in data["stops"]),
        "depots": len(data["depots"]), "geometry_features": len(features),
        "timetables_by_vehicle_group": dict(Counter(table["vehicle_group"] for table in schedules)),
        "timetables_without_service_days": sum(not table["has_service_days"] for table in schedules),
        "timetables_without_custom_departures": sum(not table["has_custom_departures"] for table in schedules),
        "unscheduled_references": [{"route_name": pattern["route_name"], "timetable": table["name"],
                                    "id": table["id"], "pattern_id": pattern["id"]}
                                   for pattern in data["patterns"] for table in pattern["schedules"]
                                   if not table["has_service_days"] or not table["has_custom_departures"]],
        "validation_issues": data["validation_issues"],
        "runtime_tested": False,
        "limitations": [
            "Saved CBM route geometry and schedules need operator-source verification.",
            "Event activation rules cannot be inferred from empty service days or departures.",
            "CBM running times, fleet groups and depots can include simulated allocations.",
            "OMSI junction paths, tunnel roads, timetable files and in-game operation require integration.",
        ],
    }
    args.output.mkdir(parents=True, exist_ok=True)
    if args.map_stops:
        coverage = stop_coverage(data["stops"], args.map_stops, args.match_metres)
        matches = {row["cbm_stop_id"]: row["matched"] for row in coverage["matches"]}
        coverage["patterns"] = [{"pattern_id": pattern["id"], "route_name": pattern["route_name"],
                                 "stops": len(pattern["stop_ids"]),
                                 "matched_stops": sum(matches.get(stop, False) for stop in pattern["stop_ids"])}
                                for pattern in data["patterns"]]
        coverage["patterns_with_all_stops_near_platforms"] = sum(
            bool(row["stops"]) and row["stops"] == row["matched_stops"] for row in coverage["patterns"])
        report["coverage"] = {key: value for key, value in coverage.items() if key not in {"matches", "patterns"}}
        write_json(args.output / "map-stop-coverage.json", coverage)
        unmatched_ids = {row["cbm_stop_id"] for row in coverage["matches"] if not row["matched"]}
        write_json(args.output / "unmatched-stops.geojson", {"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"id": stop["id"], "name": stop["name"]},
             "geometry": {"type": "Point", "coordinates": [stop["lon"], stop["lat"]]}}
            for stop in data["stops"] if stop["id"] in unmatched_ids]})
    write_json(args.output / "network.json", data)
    write_json(args.output / "route-shapes.geojson", {"type": "FeatureCollection", "features": features})
    write_json(args.output / "stops.geojson", {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"id": stop["id"], "name": stop["name"], "waypoint": stop["waypoint"]},
         "geometry": {"type": "Point", "coordinates": [stop["lon"], stop["lat"]]}} for stop in data["stops"]]})
    write_json(args.output / "report.json", report)
    print(json.dumps({key: value for key, value in report.items()
                      if key not in {"unscheduled_references", "sources", "limitations"}}, ensure_ascii=False, indent=2))
    print(f"Output directory {args.output.resolve()}")


if __name__ == "__main__":
    main()
