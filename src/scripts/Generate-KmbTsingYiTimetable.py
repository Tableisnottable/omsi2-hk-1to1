#!/usr/bin/env python3
"""Generate OMSI services for complete KMB routes mapped in Tsing Yi.

Stop sequences and published timetable windows come from KMB. Where KMB gives
headway ranges instead of individual departure times, representative departures
use the range midpoint. Vehicle running time is estimated from the generated
road path and remains an in-game check.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import re
import tempfile
from pathlib import Path


STOP_MATCH_METRES = 65.0
ROAD_SPEED_METRES_PER_MINUTE = 300.0
STOP_DWELL_MINUTES = 0.333333
LAYOVER_MINUTES = 5.0
DEPOT_NAME = "KMB Tsing Yi"
DEFAULT_VEHICLE = r"Vehicles\MAN_NL_NG\MAN_EN92_main.bus"
DAY_MASKS = {"MF": 799, "W": 799, "MS": 831, "S": 800, "H": 960, "D": 1023}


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
    east = (lon_a - lon_b) * 111320 * math.cos(math.radians(lat))
    north = (lat - float(b["lat"])) * 110574
    return math.hypot(east, north)


def parse_clock(value: str) -> int:
    match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", value)
    if not match:
        raise ValueError(f"Invalid KMB timetable time: {value!r}")
    hour, minute = map(int, match.groups())
    if minute > 59 or hour > 47:
        raise ValueError(f"Out-of-range KMB timetable time: {value!r}")
    return hour * 60 + minute


def frequency_midpoint(value: str) -> float:
    values = [float(part) for part in re.findall(r"\d+(?:\.\d+)?", value)]
    if not values or min(values) <= 0:
        raise ValueError(f"Invalid KMB headway: {value!r}")
    return sum(values) / len(values)


def expand_timetable_record(record: dict, bound: str) -> list[dict]:
    text = str(record.get(f"BoundText{bound}", "")).strip()
    interval = str(record.get(f"BoundTime{bound}", "")).strip()
    if not text:
        return []

    if "-" not in text:
        times = []
        previous = -1
        for value in text.split(","):
            departure = parse_clock(value)
            if departure < previous:
                departure += 24 * 60
            times.append({
                "minute": departure,
                "source": "exact_departure",
                "published_text": value.strip(),
            })
            previous = departure
        return times

    start_text, end_text = text.split("-", 1)
    start = parse_clock(start_text)
    end = parse_clock(end_text)
    if end <= start:
        end += 24 * 60
    headway = frequency_midpoint(interval)
    departures = []
    minute = float(start)
    while minute < end:
        departures.append({
            "minute": minute,
            "source": "published_headway_midpoint",
            "window": text,
            "published_headway": interval,
            "representative_headway": headway,
        })
        minute += headway
    return departures


def expand_day_schedule(records: list[dict], bound: str) -> list[dict]:
    departures = []
    passed_evening_period = False
    ordered = sorted(records, key=lambda row: int(row.get("OrderSeq", 0)))
    for record in ordered:
        text = str(record.get(f"BoundText{bound}", "")).strip()
        if not text:
            continue
        start_text = text.split("-", 1)[0].split(",", 1)[0].strip()
        start = parse_clock(start_text)
        current = expand_timetable_record(record, bound)
        if start < 3 * 60 and passed_evening_period:
            for departure in current:
                departure["minute"] += 24 * 60
        departures.extend(current)
        if start >= 18 * 60:
            passed_evening_period = True
    # The last operating-window endpoint is the published last bus.
    if ordered:
        final_text = str(ordered[-1].get(f"BoundText{bound}", "")).strip()
        if "-" in final_text and departures:
            endpoint = parse_clock(final_text.split("-", 1)[1])
            while endpoint < departures[-1]["minute"]:
                endpoint += 24 * 60
            departures.append({"minute": endpoint, "source": "published_last_departure",
                               "published_text": final_text.split("-", 1)[1].strip()})
    return sorted({row["minute"]: row for row in departures}.values(), key=lambda row: row["minute"])


def vehicle_duties(departures: list[dict], duration: float) -> list[list[dict]]:
    duties = []
    available = []
    for departure in sorted(departures, key=lambda row: row["minute"]):
        index = min(range(len(available)), key=available.__getitem__) if available else 0
        if not available or available[index] > departure["minute"]:
            index = len(duties)
            duties.append([])
            available.append(0.0)
        duties[index].append(departure)
        available[index] = departure["minute"] + duration + LAYOVER_MINUTES
    return duties


def format_minutes(value: float) -> str:
    return f"{value:.3f}"


def validate_vehicle_files(omsi_root: Path, relative: str, *, allow_ovh=False) -> dict:
    path = Path(relative.replace("\\", "/"))
    extensions = (".bus", ".ovh") if allow_ovh else (".bus",)
    if (path.is_absolute() or ".." in path.parts or path.suffix.lower() not in extensions
            or not path.parts or path.parts[0].lower() != "vehicles"):
        raise ValueError(f"Invalid OMSI vehicle path: {relative}")
    bus = omsi_root / path
    lines = bus.read_bytes().decode("latin-1").splitlines()
    references = []
    single = {"[model]", "[sound]", "[sound_ai]", "[paths]", "[passengercabin]"}
    arrays = {"[varnamelist]", "[stringvarnamelist]", "[script]", "[constfile]"}
    for index, line in enumerate(lines):
        tag = line.strip().lower()
        if tag in single:
            references.append(lines[index + 1].strip())
        elif tag in arrays:
            count = int(lines[index + 1])
            values = lines[index + 2:index + 2 + count]
            if count < 0 or len(values) != count:
                raise ValueError(f"Incomplete {tag} section in {relative}")
            references.extend(value.strip() for value in values)
    if not references:
        raise ValueError(f"Vehicle has no resource references: {relative}")
    missing = [value for value in references
               if not (bus.parent / value.replace("\\", "/")).is_file()]
    if missing:
        raise ValueError(f"Missing vehicle resources in {relative}: {missing}")
    return {"vehicle": relative, "direct_resource_files": len(references),
            "runtime_tested": False}


def match_stops(sequence: list[dict], kmb_stops: dict, map_stops: list[dict]) -> list[dict] | None:
    matches = []
    for route_stop in sequence:
        stop = kmb_stops[str(route_stop["stop"])]
        distance, mapped = min(((stop_distance(stop, platform), platform) for platform in map_stops),
                               key=lambda pair: pair[0])
        if distance > STOP_MATCH_METRES:
            return None
        matches.append({
            **stop,
            "lat": float(stop["lat"]),
            "lon": float(stop["long"]),
            "name": stop["name_en"],
            "seq": int(route_stop["seq"]),
            "map_object": int(mapped["object_id"]),
            "map_name": mapped["name"],
            "map_distance_m": round(distance, 3),
        })
    return matches


def route_trip_name(route: str, bound: str, service_type: str) -> str:
    return f"KMB_{route}_{bound}_{service_type}"


def trip_file(route: str, destination: str, stops: list[dict], legs: list[tuple],
              duration: float) -> list[str]:
    rows = [
        "Time Table Trip File",
        "Official KMB stop order. Running time is an estimate for driving tests.",
        "",
        "[trip]",
        "",
        destination,
        route,
        "",
    ]
    for stop in stops:
        rows += ["[station_typ2]", stop["map_object"], ""]
    rows += ["[profile]", "KMB published service; estimated road running time",
             f"{duration:.5f}", ""]

    elapsed = 0.0
    rows += ["[profile_man_arr_time]", 0, "0.00000", "",
             "[profile_man_dep_time]", 0, "0.00000", ""]
    for index, leg in enumerate(legs):
        _, _, length, _ = leg
        elapsed += length / ROAD_SPEED_METRES_PER_MINUTE
        rows += ["[profile_man_arr_time]", index + 1, f"{elapsed:.5f}", ""]
        if index + 1 < len(legs):
            elapsed += STOP_DWELL_MINUTES
        rows += ["[profile_man_dep_time]", index + 1, f"{elapsed:.5f}", ""]
    return rows


def station_link_blocks(stops: list[dict], legs: list[tuple],
                        lanes: list[dict]) -> list[str]:
    blocks = []
    for source, target, leg in zip(stops, stops[1:], legs):
        a, b, length, entries = leg
        block = ["[StnLink]", f"{length:.6f}", source["map_object"], target["map_object"],
                 f"{a[3]:.6f}", f"{b[3]:.6f}", f"{a[2]:.6f}", f"{b[2]:.6f}",
                 0, len(entries) - 1, ""]
        for lane_index in entries:
            lane = lanes[lane_index]
            block += ["[StnLink_entry]", lane["id"], lane["path"], lane["tile"],
                      f"{lane['length']:.6f}", -1, 0, 0, ""]
        blocks.append("\r\n".join(map(str, block)))
    return blocks


def link_pair(block: str) -> tuple[int, int]:
    fields = block.splitlines()
    return int(fields[1]), int(fields[2])


def plan_platforms(timetable, stops: list[dict], lanes: list[dict],
                   adjacency: dict, anchors: dict) -> list[tuple]:
    legs = timetable.plan(stops, lanes, adjacency, anchors)
    proposed = dict(anchors)
    for source, target, (start, end, _, _) in zip(stops, stops[1:], legs):
        for platform, candidate in ((source, start), (target, end)):
            object_id = platform["object_id"]
            if proposed.setdefault(object_id, candidate) != candidate:
                raise ValueError(f"Inconsistent lane position at platform {object_id}")
    anchors.update(proposed)
    return legs


def validate_station_links(folder: Path, routes: list[dict]) -> None:
    raw = (folder / "TTData/StnLinks.cfg").read_text(encoding="ascii")
    links = {}
    pairs = {pair for route in routes for pair in zip(route["stop_object_ids"], route["stop_object_ids"][1:])}
    for block in raw.split("[StnLink]\n")[1:]:
        pair = link_pair(block)
        if pair not in pairs:
            continue
        if pair in links:
            raise ValueError(f"Multiple station links for platforms {pair}")
        fields = block.splitlines()
        entries = [tuple(fields[index + 1:index + 4])
                   for index, item in enumerate(fields) if item == "[StnLink_entry]"]
        if not entries:
            raise ValueError(f"Station link has no road paths for platforms {pair}")
        links[pair] = (entries[0] + (fields[3], fields[5]), entries[-1] + (fields[4], fields[6]))
    anchors = {}
    for pair in sorted(pairs):
        if pair not in links:
            raise ValueError(f"Missing station link for platforms {pair}")
        for platform, candidate in zip(pair, links[pair]):
            if anchors.setdefault(platform, candidate) != candidate:
                raise ValueError(f"Inconsistent station link lane position at platform {platform}")


def validate_generated_files(folder: Path, routes: list[dict], services: list[dict]) -> dict:
    timetable = (folder / "TTData/KMB_TsingYi.ttl").read_text(encoding="ascii")
    if "[userallowed]" not in timetable:
        raise ValueError("KMB timetable line is not enabled for player duties")
    trip_names = {route["name"] for route in routes}
    timetable_trips = re.findall(r"\[addtrip\]\r?\n([^\r\n]+)", timetable)
    if not timetable_trips or not set(timetable_trips) <= trip_names:
        raise ValueError("KMB timetable references a missing or unknown trip file")
    expected_departures = sum(service["departure_count"] for service in services)
    expected_duties = sum(service["vehicle_duties"] for service in services)
    if len(timetable_trips) != expected_departures or timetable.count("[newtour]") != expected_duties:
        raise ValueError("KMB timetable tour or departure count mismatch")

    durations = {}
    for route in routes:
        path = folder / "TTData" / f"{route['name']}.ttp"
        content = path.read_text(encoding="ascii")
        stop_ids = list(map(int, re.findall(r"\[station_typ2\]\r?\n(\d+)", content)))
        if stop_ids != route["stop_object_ids"]:
            raise ValueError(f"{route['route']} stop platform sequence mismatch")
        profile = re.search(r"\[profile\]\r?\n[^\r\n]+\r?\n([\d.]+)", content)
        if profile is None:
            raise ValueError(f"{route['route']} has no OMSI trip profile")
        duration = float(profile.group(1))
        durations[route["name"]] = duration
        arrivals = [(int(index), float(value)) for index, value in re.findall(
            r"\[profile_man_arr_time\]\r?\n(\d+)\r?\n([\d.]+)", content
        )]
        departures = [(int(index), float(value)) for index, value in re.findall(
            r"\[profile_man_dep_time\]\r?\n(\d+)\r?\n([\d.]+)", content
        )]
        expected_indices = list(range(len(stop_ids)))
        if [index for index, _ in arrivals] != expected_indices:
            raise ValueError(f"{route['route']} arrival profile has missing stops")
        if [index for index, _ in departures] != expected_indices:
            raise ValueError(f"{route['route']} departure profile has missing stops")
        if arrivals[0][1] != 0 or abs(arrivals[-1][1] - duration) > 0.001:
            raise ValueError(f"{route['route']} runtime does not match its trip profile")
        if any(arrive > depart for (_, arrive), (_, depart) in zip(arrivals, departures)):
            raise ValueError(f"{route['route']} dwell times run backwards")
        if any(depart > arrive for (_, depart), (_, arrive) in zip(departures, arrivals[1:])):
            raise ValueError(f"{route['route']} stop times run backwards")

    ai = (folder / "ailists.cfg").read_text(encoding="ascii")
    if f"[aigroup_depot]\n{DEPOT_NAME}\nKMB_TsingYi\n" not in ai:
        raise ValueError("KMB depot and HOF are missing from ailists.cfg")
    seen_tours = set()
    actual_departures = []
    for block in timetable.split("[newtour]\n")[1:]:
        header = block.splitlines()
        if header[0] in seen_tours or header[1] != DEPOT_NAME:
            raise ValueError("Duplicate duty name or invalid depot")
        seen_tours.add(header[0])
        available = -1.0
        for name, profile, minute in re.findall(r"\[addtrip\]\n([^\n]+)\n(\d+)\n([\d.]+)", block):
            start = float(minute)
            if profile != "0" or start + 0.001 < available:
                raise ValueError("Invalid trip profile or overlapping vehicle duties")
            available = start + durations[name] + LAYOVER_MINUTES
            actual_departures.append((name, int(header[2]), start))
    expected_times = [
        (route_trip_name(service["route"], service["bound"], service["service_type"]),
         service["day_mask"], float(format_minutes(departure["minute"])))
        for service in services for departure in service["departures"]
    ]
    if sorted(actual_departures) != sorted(expected_times):
        raise ValueError("Timetable departure times or operating-day masks differ from the manifest")

    validate_station_links(folder, routes)

    hof = (folder / "KMB_TsingYi.hof").read_text(encoding="ascii").replace("\r\n", "\n")
    if "[name]\nKMB_TsingYi" not in hof:
        raise ValueError("KMB HOF has an unexpected name")
    for route in routes:
        for stop in route["stop_matches"]:
            name = stop["map_platform"].encode("ascii", errors="replace").decode("ascii")
            if f"[addbusstop]\n{name}\n" not in hof:
                raise ValueError("HOF stop names do not match mapped platforms")
    return {
        "passed": True,
        "runtime_tested": False,
        "routes": len(routes),
        "service_groups": len(services),
        "vehicle_duties": expected_duties,
        "published_departures_and_frequency_representatives": expected_departures,
    }


def publish_bundle(folder: Path, pending: dict[str, bytes], routes: list[dict], services: list[dict]) -> dict:
    """Validate all outputs before publication and restore prior files on failure."""
    with tempfile.TemporaryDirectory(prefix="kmb-timetable-", dir=folder.parent) as directory:
        stage = Path(directory)
        for relative, content in pending.items():
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        validation = validate_generated_files(stage, routes, services)
        previous = {}
        try:
            for relative in pending:
                target = folder / relative
                previous[relative] = target.read_bytes() if target.exists() else None
                target.parent.mkdir(parents=True, exist_ok=True)
                os.replace(stage / relative, target)
        except BaseException:
            for relative, content in previous.items():
                target = folder / relative
                if content is None:
                    target.unlink(missing_ok=True)
                else:
                    target.write_bytes(content)
            raise
    return validation


def crlf_bytes(rows: list) -> bytes:
    return ("\r\n".join(map(str, rows)) + "\r\n").encode("ascii", errors="replace")


def generate(root: Path, snapshot_path: Path, vehicles: list[str] | None = None) -> dict:
    root = root.resolve()
    folder = root / "maps/HK_TsingYi"
    network = json.loads(snapshot_path.read_text(encoding="utf-8"))
    kmb_stops = {str(row["stop"]): row for row in network["stops"]}
    map_stops = json.loads((folder / "bus_stops.json").read_text(encoding="utf-8"))
    timetable = load_module(Path(__file__).with_name("Generate-TsingYi-Timetable.py"),
                            "kmb_timetable_network")
    lanes, adjacency = timetable.network(root)

    trips = []
    schedules = []
    timetable_rows = ["Time Table Line File", "KMB routes with official published schedules.",
                      "", "[userallowed]", "", "[priority]", 1, ""]
    raw_links = (folder / "TTData/StnLinks.cfg").read_text(encoding="ascii")
    preamble, *existing_blocks = raw_links.split("[StnLink]\n")
    route_hof = []
    pending = {}
    catalogue = {(row["route"], row["bound"], row["service_type"]): row for row in network["routes"]}
    platforms = {int(row["object_id"]): row for row in map_stops}
    anchors = {}
    planned_links = {}
    old_manifest = folder / "timetable_manifest.json"
    if old_manifest.is_file():
        for trip in json.loads(old_manifest.read_text(encoding="utf-8"))["trips"]:
            stops = [dict(platforms[object_id], map_object=object_id) for object_id in trip["stop_ids"]]
            legs = plan_platforms(timetable, stops, lanes, adjacency, anchors)
            for block in station_link_blocks(stops, legs, lanes):
                planned_links[link_pair(block.removeprefix("[StnLink]\r\n"))] = block
    for key, sequence in sorted(network["sequences"].items()):
        route, bound, service_type = key.split("|")
        stops = match_stops(sequence["stops"], kmb_stops, map_stops)
        if stops is None:
            continue

        schedule = network["timetables"].get(f"{route}|{bound}", {})
        if not schedule.get("result"):
            continue
        service_rows = [
            row
            for rows in schedule["data"].values()
            for row in rows
            if str(int(str(row["ServiceType"]).strip())) == str(int(service_type))
        ]
        if not service_rows:
            continue

        try:
            # Use the OMSI platform's coordinates so every service shares its lane position.
            legs = plan_platforms(timetable, [platforms[stop["map_object"]] for stop in stops],
                                  lanes, adjacency, anchors)
        except ValueError:
            continue

        trip_name = route_trip_name(route, bound, service_type)
        destination = catalogue[(route, bound, service_type)]["dest_en"]
        distance = sum(leg[2] for leg in legs)
        duration = distance / ROAD_SPEED_METRES_PER_MINUTE + max(0, len(stops) - 2) * STOP_DWELL_MINUTES
        pending[f"TTData/{trip_name}.ttp"] = crlf_bytes(trip_file(route, destination, stops, legs, duration))
        for block in station_link_blocks(stops, legs, lanes):
            planned_links[link_pair(block.removeprefix("[StnLink]\r\n"))] = block
        trips.append({
            "route": route,
            "bound": bound,
            "service_type": service_type,
            "name": trip_name,
            "destination": destination,
            "official_stops": len(stops),
            "road_km": round(distance / 1000, 3),
            "estimated_running_minutes": round(duration, 2),
            "stop_object_ids": [stop["map_object"] for stop in stops],
            "stop_matches": [{"official": stop["name_en"], "map_platform": stop["map_name"],
                              "distance_m": stop["map_distance_m"]} for stop in stops],
        })

        for day_type in sorted({str(row["DayType"]).strip() for row in service_rows}):
            if day_type not in DAY_MASKS:
                continue
            day_rows = [
                row for row in service_rows
                if str(row["DayType"]).strip() == day_type
            ]
            departures = expand_day_schedule(day_rows, "1" if bound == "O" else "2")
            if not departures:
                continue
            duties = vehicle_duties(departures, duration)
            for index, duty in enumerate(duties, 1):
                timetable_rows += ["[newtour]", f"{route} {bound}{service_type} {day_type} {index:02d}",
                                   DEPOT_NAME, DAY_MASKS[day_type], ""]
                for departure in duty:
                    timetable_rows += ["[addtrip]", trip_name, 0,
                                       format_minutes(departure["minute"]), ""]
            schedules.append({
                "route": route,
                "bound": bound,
                "service_type": service_type,
                "day_type": day_type,
                "day_mask": DAY_MASKS[day_type],
                "departure_count": len(departures),
                "vehicle_duties": len(duties),
                "departures": departures,
                "frequency_windows_preserved": True,
            })

        route_number = int(re.search(r"\d+", route).group())
        route_code = route_number * 100 + 1 + sum(
            item["route"] == route and item["bound"] == bound
            for item in route_hof
        )
        route_hof.append({
            "route": route,
            "bound": bound,
            "destination": destination,
            "stops": stops,
            "code": route_code,
        })

    if not trips:
        raise ValueError("No complete KMB route stop sequences matched the Tsing Yi map")
    timetable_rows += ["[end]"]
    pending["TTData/KMB_TsingYi.ttl"] = crlf_bytes(timetable_rows)
    previous_manifest = folder / "KMB_TsingYi_manifest.json"
    replaced_pairs = set(planned_links)
    if previous_manifest.is_file():
        previous_routes = json.loads(previous_manifest.read_text(encoding="utf-8"))["routes"]
        for route in previous_routes:
            ids = route["stop_object_ids"]
            replaced_pairs.update(zip(ids, ids[1:]))
    retained_links = ["[StnLink]\n" + block for block in existing_blocks if link_pair(block) not in replaced_pairs]
    new_links = [block.replace("\r\n", "\n") for block in planned_links.values()]
    pending["TTData/StnLinks.cfg"] = crlf_bytes((preamble + "".join(retained_links)).splitlines()
                                               + "\n".join(new_links).splitlines())

    hof = ["Generated from the official KMB route and timetable snapshot.", "", "[name]",
           "KMB_TsingYi", "[servicetrip]", "Out of Service", "",
           "stringcount_terminus", 8, "stringcount_busstop", 4, ""]
    for index, route in enumerate(route_hof, 1):
        destination = route["destination"]
        hof += ["[addterminus]", index, destination, destination,
                destination.upper()[:16], destination.upper()[:16],
                "BUS TERMINUS", destination.upper()[:16], "", destination[:20], "", "",
                "................", ""]
    unique_stops = {
        stop["map_name"]: stop
        for route in route_hof
        for stop in route["stops"]
    }
    for name in sorted(unique_stops):
        hof += ["[addbusstop]", name, name.upper()[:16], name[:16], "", name[:20],
                "................", ""]
    for index, route in enumerate(route_hof, 1):
        names = [stop["map_name"] for stop in route["stops"]]
        hof += ["[infosystem_trip]", route["code"], route["destination"].upper(),
                index, route["route"], "", "[infosystem_busstop_list]", len(names),
                *names, ""]
    pending["KMB_TsingYi.hof"] = crlf_bytes(hof)

    # The first eight bits are weekdays/public holidays. Bits 8/9 are seasonal flags.
    fleet_size = max(sum(service["vehicle_duties"] for service in schedules
                         if service["day_mask"] & (1 << bit)) for bit in range(8))
    vehicle_paths = vehicles or [DEFAULT_VEHICLE]
    ai = (folder / "ailists.cfg").read_text(encoding="ascii")
    # Replace only this generator's depot block on repeated builds.
    marker = "\n[aigroup_depot]\n" + DEPOT_NAME + "\n"
    before, separator, after = ("\n" + ai).partition(marker)
    if separator:
        following = re.search(r"\n\[aigroup(?:_depot)?(?:_2)?\]\n", after)
        suffix = after[following.start():] if following else ""
        ai = before.lstrip("\n") + suffix
    depot = ["", "[aigroup_depot]", DEPOT_NAME, "KMB_TsingYi", ""]
    for index, vehicle in enumerate(vehicle_paths):
        numbers = list(range(index, fleet_size, len(vehicle_paths)))
        if not numbers:
            continue
        depot += ["[aigroup_depot_typgroup_2]", vehicle]
        depot += [f"{820001 + number}\tSIM-{number + 1:03d}" for number in numbers]
        depot += ["[end]", ""]
    pending["ailists.cfg"] = crlf_bytes(ai.rstrip("\n").splitlines() + depot)

    manifest = {
        "generator": "Generate-KmbTsingYiTimetable.py",
        "source": network["timetable_source"],
        "snapshot_utc": network["downloaded_utc"],
        "runtime_tested": False,
        "road_speed_assumption_kmh": ROAD_SPEED_METRES_PER_MINUTE * 0.06,
        "stop_dwell_assumption_seconds": STOP_DWELL_MINUTES * 60,
        "layover_assumption_minutes": LAYOVER_MINUTES,
        "vehicle_paths": vehicle_paths,
        "derived_fleet_size": fleet_size,
        "departure_notes": [
            "Exact departures use the operator-published times.",
            "Frequency windows use representative departures at the midpoint of each published headway range.",
            "Every frequency window and original headway value is retained in this manifest.",
            "OMSI vehicle running times are estimated from route distance and stop dwell.",
            "Vehicle duties, fleet numbers and SIM registrations are generated with a five-minute layover allowance.",
            "Stop-platform matches and shortest road paths require an in-game route check.",
        ],
        "routes": trips,
        "timetable_services": schedules,
    }
    pending["KMB_TsingYi_manifest.json"] = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    validation = publish_bundle(folder, pending, trips, schedules)
    return {"routes": len(trips), "service_groups": len(schedules),
            "vehicle_duties": sum(row["vehicle_duties"] for row in schedules),
            "derived_fleet_size": fleet_size, "offline_validation": validation,
            "departures": sum(row["departure_count"] for row in schedules)}


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=root)
    parser.add_argument("--network", type=Path, default=root / "work/kmb-open-data/network.json")
    parser.add_argument("--vehicle", action="append", help="OMSI-root-relative .bus path for the generated fleet")
    parser.add_argument("--vehicles-root", type=Path, help="OMSI installation used to check supplied vehicle files")
    args = parser.parse_args()
    if args.vehicle:
        if args.vehicles_root is None:
            parser.error("--vehicle requires --vehicles-root to verify installed bus files")
        for vehicle in args.vehicle:
            validate_vehicle_files(args.vehicles_root, vehicle)
    result = generate(args.root, args.network, args.vehicle)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
