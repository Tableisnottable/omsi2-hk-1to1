#!/usr/bin/env python3
"""Match official KMB stop sequences to OMSI bus stops and directed road paths."""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
from pathlib import Path


STOP_MATCH_METRES = 65.0


def load_module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def stop_distance(a: dict, b: dict) -> float:
    lat = float(a["lat"])
    lon_a = float(a.get("lon", a.get("long")))
    lon_b = float(b.get("lon", b.get("long")))
    dx = (lon_a - lon_b) * 111320 * math.cos(math.radians(lat))
    dy = (float(a["lat"]) - float(b["lat"])) * 110574
    return math.hypot(dx, dy)


def audit(root: Path, network_path: Path) -> dict:
    root = root.resolve()
    network = json.loads(network_path.read_text(encoding="utf-8"))
    map_dir = root / "maps" / "HK_TsingYi"
    map_stops = json.loads((map_dir / "bus_stops.json").read_text(encoding="utf-8"))
    kmb_stops = {str(row["stop"]): row for row in network["stops"]}
    references = {}

    def nearest_map_stop(stop: dict) -> tuple[float, dict]:
        return min(((stop_distance(stop, mapped), mapped) for mapped in map_stops),
                   key=lambda pair: pair[0])

    for key, sequence in network["sequences"].items():
        route, bound, service_type = key.split("|")
        stops = [
            {**kmb_stops[str(row["stop"])], "seq": row["seq"]}
            for row in sequence["stops"]
        ]
        matches = []
        for row in stops:
            distance, mapped = nearest_map_stop(row)
            if distance <= STOP_MATCH_METRES:
                matches.append((row, distance, mapped))
        if not matches:
            continue
        references[key] = (route, bound, service_type, stops, matches)

    touching = []
    complete = []
    lanes = adjacency = None
    timetable = None
    for key, (route, bound, service_type, stops, matches) in sorted(references.items()):
        match_by_id = {str(stop["stop"]): (distance, mapped)
                       for stop, distance, mapped in matches}
        details = {
            "route": route,
            "bound": bound,
            "service_type": service_type,
            "official_stops": len(stops),
            "matched_stops": len(matches),
        }
        touching.append(details)
        if len(matches) != len(stops):
            continue
        complete.append(details)
        if timetable is None:
            timetable = load_module(
                Path(__file__).with_name("Generate-TsingYi-Timetable.py"),
                "kmb_tsingyi_timetable",
            )
            lanes, adjacency = timetable.network(root)
        ordered = []
        for row in stops:
            distance, mapped = match_by_id[str(row["stop"])]
            ordered.append({
                "lat": float(row["lat"]),
                "lon": float(row["long"]),
                "name": row["name_en"],
            })
        try:
            legs = timetable.plan(ordered, lanes, adjacency)
        except ValueError as error:
            details["road_path_connected"] = False
            details["road_path_error"] = str(error)
        else:
            details["road_path_connected"] = True
            details["road_path_km"] = round(sum(leg[2] for leg in legs) / 1000, 3)
            details["station_link_entries"] = sum(len(leg[3]) for leg in legs)
        details["stop_matches"] = [
            {
                "seq": row["seq"],
                "name": row["name_en"],
                "kmb_stop": row["stop"],
                "map_stop": mapped["name"],
                "map_object": int(mapped["object_id"]),
                "distance_m": round(distance, 2),
            }
            for row in stops
            for distance, mapped in [match_by_id[str(row["stop"])]]
        ]

    routable = [row for row in complete if row.get("road_path_connected")]
    return {
        "source": network["source"],
        "snapshot_utc": network["downloaded_utc"],
        "map": "HK_TsingYi",
        "stop_match_threshold_m": STOP_MATCH_METRES,
        "counts": {
            "official_route_directions": network["counts"]["route_directions"],
            "official_route_numbers": network["counts"]["unique_route_numbers"],
            "official_stops": network["counts"]["stops"],
            "official_route_stop_entries": network["counts"]["stop_sequence_entries"],
            "directions_with_a_map_stop": len(touching),
            "directions_with_every_stop_mapped": len(complete),
            "fully_mapped_and_road_connected_directions": len(routable),
        },
        "directions_with_a_map_stop": touching,
        "directions_with_every_stop_mapped": complete,
    }


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=root)
    parser.add_argument("--network", type=Path, default=root / "work/kmb-open-data/network.json")
    parser.add_argument("--output", type=Path, default=root / "work/kmb-open-data/tsingyi-coverage.json")
    args = parser.parse_args()
    report = audit(args.root, args.network)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), **report["counts"]}, indent=2))


if __name__ == "__main__":
    main()
