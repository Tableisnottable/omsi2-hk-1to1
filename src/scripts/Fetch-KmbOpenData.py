#!/usr/bin/env python3
"""Fetch KMB route, stop, route-stop and published timetable data.

Writes a local snapshot for OMSI map authoring. KMB publishes day-type service
periods, departure intervals and some exact departure times. The route data does
not include a vehicle fleet inventory.
Generated data belongs under work/ and is not committed to Git.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import tempfile
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


API_ROOT = "https://data.etabus.gov.hk/v1/transport/kmb"
SCHEDULE_ROOT = "https://search.kmb.hk/KMBWebSite/Function/FunctionRequest.ashx"
USER_AGENT = "omsi2-hk-1to1 KMB open-data importer"
RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_WORKERS = 4


def get_json(path: str, *, retries: int = 4) -> dict:
    url = f"{API_ROOT}/{path.lstrip('/')}"
    request = Request(url, headers={"Accept": "application/json", "User-Agent": USER_AGENT})
    for attempt in range(retries):
        try:
            with urlopen(request, timeout=30) as response:
                result = json.load(response)
            if not isinstance(result, dict) or "data" not in result:
                raise ValueError(f"Unexpected KMB API response at {url}")
            return result
        except HTTPError as error:
            if error.code not in RETRYABLE_STATUS or attempt + 1 == retries:
                raise
            retry_after = error.headers.get("Retry-After", "")
            try:
                delay = min(30.0, max(1.0, float(retry_after)))
            except ValueError:
                delay = 2.0 ** attempt
        except (TimeoutError, URLError):
            if attempt + 1 == retries:
                raise
            delay = 2.0 ** attempt
        time.sleep(delay)
    raise RuntimeError(f"KMB API retry limit reached at {url}")


def stop_sequence_path(route: dict) -> str:
    direction = {"O": "outbound", "I": "inbound"}.get(route.get("bound"))
    if direction is None:
        raise ValueError(f"Unsupported KMB route direction: {route!r}")
    number = quote(str(route["route"]), safe="")
    service_type = quote(str(route["service_type"]), safe="")
    return f"route-stop/{number}/{direction}/{service_type}"


def timetable_url(route: str, bound: str) -> str:
    from urllib.parse import urlencode
    direction = {"O": "1", "I": "2"}.get(bound)
    if direction is None:
        raise ValueError(f"Unsupported KMB timetable direction: {bound}")
    query = urlencode({"action": "getschedule", "route": route, "bound": direction})
    return f"{SCHEDULE_ROOT}?{query}"


def get_timetable(route: str, bound: str, *, retries: int = 4) -> dict:
    url = timetable_url(route, bound)
    request = Request(url, headers={
        "Accept": "application/json",
        "Referer": f"https://search.kmb.hk/KMBWebSite/?action=routesearch&route={quote(route, safe='')}&lang=en",
        "User-Agent": USER_AGENT,
        "X-Requested-With": "XMLHttpRequest",
    })
    for attempt in range(retries):
        try:
            with urlopen(request, timeout=30) as response:
                result = json.load(response)
            if not isinstance(result, dict) or not isinstance(result.get("data"), dict):
                raise ValueError(f"Unexpected KMB timetable response at {url}")
            return {
                "result": bool(result.get("result")),
                "data": result["data"],
                "message": result.get("message", ""),
            }
        except HTTPError as error:
            if error.code not in RETRYABLE_STATUS or attempt + 1 == retries:
                raise
            retry_after = error.headers.get("Retry-After", "")
            try:
                delay = min(30.0, max(1.0, float(retry_after)))
            except ValueError:
                delay = 2.0 ** attempt
        except (TimeoutError, URLError):
            if attempt + 1 == retries:
                raise
            delay = 2.0 ** attempt
        time.sleep(delay)
    raise RuntimeError(f"KMB timetable retry limit reached at {url}")


def fetch_snapshot() -> dict:
    route_response = get_json("route/")
    stop_response = get_json("stop/")
    routes = route_response["data"]
    stops = stop_response["data"]
    if not isinstance(routes, list) or not isinstance(stops, list) or not routes or not stops:
        raise ValueError("KMB API returned an empty or invalid route/stop catalogue")

    sequences = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as workers:
        futures = {workers.submit(get_json, stop_sequence_path(route)): route for route in routes}
        for future in futures:
            route = futures[future]
            response = future.result()
            key = (str(route["route"]), str(route["bound"]), str(route["service_type"]))
            if "|".join(key) in sequences:
                raise ValueError(f"Duplicate route direction in KMB catalogue: {key}")
            sequence = response["data"]
            if not isinstance(sequence, list) or not sequence:
                raise ValueError(f"Empty KMB stop sequence: {key}")
            sequence = sorted(sequence, key=lambda row: int(row["seq"]))
            for index, row in enumerate(sequence, 1):
                actual_key = (str(row["route"]), str(row["bound"]), str(row["service_type"]))
                if actual_key != key or int(row["seq"]) != index:
                    raise ValueError(f"Inconsistent KMB stop sequence: {key}")
            sequences["|".join(key)] = {
                "generated_timestamp": response.get("generated_timestamp", ""),
                "stops": sequence,
            }

    route_bounds = sorted({
        (str(route["route"]), str(route["bound"]))
        for route in routes
    })
    timetables = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as workers:
        futures = {
            workers.submit(get_timetable, route, bound): (route, bound)
            for route, bound in route_bounds
        }
        for future in futures:
            route, bound = futures[future]
            timetables[f"{route}|{bound}"] = future.result()

    stop_ids = {str(stop["stop"]) for stop in stops}
    missing = sorted({
        str(row["stop"])
        for sequence in sequences.values()
        for row in sequence["stops"]
        if str(row.get("stop", "")) not in stop_ids
    })
    if missing:
        raise ValueError(f"KMB stop sequences reference {len(missing)} missing stops")

    return {
        "source": API_ROOT,
        "timetable_source": SCHEDULE_ROOT,
        "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "route_catalogue_timestamp": route_response.get("generated_timestamp", ""),
        "stop_catalogue_timestamp": stop_response.get("generated_timestamp", ""),
        "counts": {
            "route_directions": len(routes),
            "unique_route_numbers": len({str(route["route"]) for route in routes}),
            "stops": len(stops),
            "route_stop_sequences": len(sequences),
            "stop_sequence_entries": sum(len(value["stops"]) for value in sequences.values()),
            "timetable_directions": len(timetables),
            "timetable_records": sum(
                len(records)
                for response in timetables.values()
                for records in response["data"].values()
            ),
            "directions_without_timetable": sum(
                not response["result"] for response in timetables.values()
            ),
        },
        "routes": routes,
        "stops": stops,
        "sequences": sequences,
        "timetables": timetables,
    }


def write_snapshot(path: Path, snapshot: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.",
            suffix=".tmp", delete=False,
        ) as output:
            temporary = Path(output.name)
            json.dump(snapshot, output, ensure_ascii=False, separators=(",", ":"))
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        temporary.replace(path)
    finally:
        if temporary and temporary.exists():
            temporary.unlink()


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=root / "work/kmb-open-data/network.json")
    args = parser.parse_args()
    snapshot = fetch_snapshot()
    write_snapshot(args.output.resolve(), snapshot)
    print(json.dumps({"output": str(args.output.resolve()), **snapshot["counts"]}, indent=2))


if __name__ == "__main__":
    main()
