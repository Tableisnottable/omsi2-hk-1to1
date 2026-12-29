#!/usr/bin/env python3
"""Build service-day templates for complete directed HK_Full bus paths from TD GTFS."""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import datetime
import hashlib
import heapq
import io
import json
import math
from pathlib import Path
import re
import runpy
import zipfile

base = Path(__file__).parent
roads = runpy.run_path(str(base / 'Generate-TsingYi-Timetable.py'))
kmb = runpy.run_path(str(base / 'Generate-KmbTsingYiTimetable.py'))
write = roads['write']
TITLE = 'HK Full - Hong Kong 1:1 (TD Timetable)'
DEPOT = 'HK_Full_TD'
SOURCE = 'https://static.data.gov.hk/td/pt-headway-en/gtfs.zip'
LAYOVER = 300


def clock(s):
    h, m, sec = map(int, s.split(':'))
    return h*3600 + m*60 + sec


def masks(calendar, dates):
    exceptions = defaultdict(dict)
    for row in dates:
        exceptions[row['date']][row['service_id']] = row['exception_type'] == '1'
    result = {}
    for row in calendar:
        service = row['service_id']
        days = [int(row[d]) for d in 'monday tuesday wednesday thursday friday saturday sunday'.split()]
        values = {changes.get(service, days[datetime.strptime(day, '%Y%m%d').weekday()])
                  for day, changes in exceptions.items() if row['start_date'] <= day <= row['end_date']}
        if len(values) > 1:
            raise ValueError(f'Non-uniform holiday service {service} requires dated overrides')
        days.append(int(next(iter(values), days[6])))
        result[service] = sum(v << i for i, v in enumerate(days))
    return result, sorted(exceptions)


def feed(path):
    with zipfile.ZipFile(path) as archive:
        def rows(name):
            with archive.open(name+'.txt') as stream:
                yield from csv.DictReader(io.TextIOWrapper(stream, encoding='utf-8-sig'))

        services, holidays = masks(rows('calendar'), rows('calendar_dates'))
        routes = {r['route_id']: r for r in rows('routes') if r['route_type'] == '3'}
        trips = {r['trip_id']: (r['route_id'], services[r['service_id']])
                 for r in rows('trips') if r['route_id'] in routes}
        stops = {r['stop_id']: r for r in rows('stops')}
        windows = defaultdict(list)
        for r in rows('frequencies'):
            if r['trip_id'] in trips:
                interval = int(r['headway_secs'])
                if interval <= 0:
                    raise ValueError('Non-positive headway')
                windows[r['trip_id']].extend(range(clock(r['start_time']), clock(r['end_time']), interval))
        times = defaultdict(list)
        for r in rows('stop_times'):
            if r['trip_id'] in trips:
                times[r['trip_id']].append((int(r['stop_sequence']), r['stop_id'],
                                            r['arrival_time'], r['departure_time']))
    patterns = defaultdict(list)
    invalid = []
    for tid, (rid, mask) in trips.items():
        sequence = sorted(times[tid])
        if len(sequence) < 2 or not sequence[0][3] or not sequence[-1][2] or not mask:
            invalid.append(tid)
            continue
        start = clock(sequence[0][3])
        timing = tuple((clock(a or d)-start, clock(d or a)-start) if a or d else None
                       for _, _, a, d in sequence)
        if timing[-1][0] <= 0:
            invalid.append(tid)
            continue
        ids = tuple(row[1] for row in sequence)
        for t in windows.get(tid, [start]):
            patterns[rid, ids].append((t, timing, mask, tid in windows))
    return routes, stops, patterns, holidays, invalid


def cell(p):
    return math.floor(p[0]/80), math.floor(p[1]/80)


def nearby(grid, point):
    x, y = cell(point)
    for i in range(x-1, x+2):
        for j in range(y-1, y+2):
            yield from grid.get((i, j), ())


def stitch(lanes, adj):
    """Resolve centimetre-scale tile clipping gaps within the native validator tolerance."""
    cells = defaultdict(list)
    for point in adj:
        cells[round(point[0]), round(point[1])].append(point)
    additions = {}
    for lane in lanes:
        x, y, z = end = lane['end']
        if end in additions:
            continue
        # Only tile boundaries where clipping can split a road.
        if min(abs(x-round(x/300)*300), abs(y-round(y/300)*300)) > .04:
            continue
        for u in {round(x-.04), round(x+.04)}:
            for v in {round(y-.04), round(y+.04)}:
                for start in cells.get((u,v), ()):
                    if start != end and math.dist(start,end) <= .03:
                        additions.setdefault(end, []).extend(adj[start])
    for end, indices in additions.items():
        adj.setdefault(end, []).extend(indices)
    print('Boundary joins:', len(additions), flush=True)


def platform_lookup(folder, stops, lanes):
    west, south, _, north = json.loads((folder/'build_manifest.json').read_text())['bounds_wgs84']
    mx = 111320*math.cos(math.radians((south+north)/2))

    def project(lat, lon):
        return (float(lon)-west)*mx+300, (float(lat)-south)*110574+300

    grid, links, platforms, cache = defaultdict(list), defaultdict(list), {}, {}
    for i, lane in enumerate(lanes):
        x, y = cell(lane['a'])
        u, v = cell(lane['b'])
        for a in range(min(x,u), max(x,u)+1):
            for b in range(min(y,v), max(y,v)+1):
                links[a,b].append(i)
    for p in json.loads((folder/'bus_stops.json').read_text('utf8')):
        oid = p['object_id']
        p['point'] = project(p['lat'], p['lon'])
        p['map_object'] = oid
        grid[cell(p['point'])].append(oid)
        platforms[oid] = p

    def match(sid):
        if sid in cache:
            return cache[sid]
        r = stops[sid]
        point = project(r['stop_lat'], r['stop_lon'])
        options = []
        for oid in nearby(grid, point):
            p = platforms[oid]
            dist = math.dist(point, p['point'])
            if dist <= 65:
                name = p['name'].upper().removesuffix(' BUS TERMINUS')
                penalty = 0 if name in r['stop_name'].upper() else 20
                options.append((dist + penalty, oid, dist))
        for _, oid, dist in sorted(options):
            p = platforms[oid]
            if 'anchors' not in p:
                choices = roads['candidates'](p, lanes, point=p['point'],
                    indices=set(nearby(links, p['point'])), limit=50)
                p['anchors'] = [a for a in choices if -20 <= a[3] <= 5
                                and a[0] - (30 if a[3] > 1 else 0) <= 24][:12]
            if p['anchors']:
                cache[sid] = oid, round(dist, 1)
                return cache[sid]
        cache[sid] = None
        return None

    return platforms, match


def connect(left, right, options, targets, lanes, adj):
    """Multi-source A* over incoming lanes, retaining continuity through each stop."""
    direct = math.dist(left['point'], right['point'])
    cap = min(35000, 3*direct+700)
    dest = {b[1]: b for b in targets}
    costs, queue, prev, found = {}, [], {}, {}
    x, y = right['point']

    def accept(b, score, a, steps, length, history):
        if 8 < length <= cap and (b not in found or score < found[b][0]):
            found[b] = score, history + [(a, b, length, steps)]

    for a, (score, history) in options.items():
        li = a[1]
        b = dest.get(li)
        if b:
            length = b[2]-a[2]
            accept(b, score+length+6*b[0], a, [li], length, history)
        cost = score+lanes[li]['length']-a[2]
        costs[li] = cost, a
        prev[li] = None
        heapq.heappush(queue, (cost, cost, li))
    bound = min(t[0] for t in options.values()) + cap + 300
    while queue and len(costs) < 60000:
        estimate, cost, li = heapq.heappop(queue)
        if estimate > bound:
            break
        if cost != costs[li][0]:
            continue
        a = costs[li][1]
        old, history = options[a]
        current = lanes[li]
        for ni in adj.get(current['end'], ()):
            nxt = lanes[ni]
            if nxt['id'] == current['id'] or math.dist(current['b'], nxt['a']) > .03:
                continue
            b = dest.get(ni)
            if b:
                score = cost+b[2]+6*b[0]
                if b not in found or score < found[b][0]:
                    steps = [ni]
                    k = li
                    while k is not None:
                        steps.append(k)
                        k = prev[k]
                    accept(b, score, a, steps[::-1], cost-old+b[2], history)
                    if b in found:
                        bound = min(bound, score+350)
            new = cost+nxt['length']
            if ni in costs and new >= costs[ni][0]:
                continue
            u, v, _ = nxt['end']
            h = new+math.hypot(u-x, v-y)
            if h <= bound:
                prev[ni] = li
                costs[ni] = new, a
                heapq.heappush(queue, (h, new, ni))
    return found


def route_all(folder, lanes, adj, routes, stops, patterns):
    stitch(lanes, adj)
    platforms, match = platform_lookup(folder, stops, lanes)
    anchors, links, accepted, excluded = {}, {}, [], []

    def order(key):
        rid, ids = key
        return (rid != '1085', routes[rid]['agency_id'] == 'GMB', len(ids), rid, ids)

    for index, key in enumerate(sorted(patterns, key=order)):
        rid, ids = key
        meta = dict(route_id=rid, operator=routes[rid]['agency_id'],
                    line=routes[rid]['route_short_name'], stop_ids=ids)
        matches = [match(sid) for sid in ids]
        if None in matches:
            excluded.append(dict(meta, reason='missing platform or lane', at=ids[matches.index(None)]))
            continue
        objects = [p[0] for p in matches]
        if any(a == b for a,b in zip(objects, objects[1:])):
            excluded.append(dict(meta, reason='ambiguous consecutive platforms'))
            continue
        choices = [[anchors[i]] if i in anchors else platforms[i]['anchors'] for i in objects]
        options = {a: (6*a[0], []) for a in choices[0]}
        for j, (u,v) in enumerate(zip(objects, objects[1:])):
            if (u,v) in links:
                leg = links[u,v]
                s, history = options[leg[0]]
                options = {leg[1]: (s+leg[2], history+[leg])}
            else:
                options = connect(platforms[u], platforms[v], options, choices[j+1], lanes, adj)
            if not options:
                excluded.append(dict(meta, reason='no bounded directed path', at=ids[j:j+2]))
                break
        if not options:
            continue
        # A repeated pole (including the end of a loop) must retain the same lane.
        for _, legs in sorted(options.values(), key=lambda item: item[0]):
            points = [legs[0][0]]+[leg[1] for leg in legs]
            if len(set(zip(objects, points))) == len(set(objects)):
                break
        else:
            excluded.append(dict(meta, reason='inconsistent repeated pole'))
            continue
        km = sum(leg[2] for leg in legs)/1000
        if km*3600 > 85*max(t[1][-1][0] for t in patterns[key]):
            excluded.append(dict(meta, reason='implausible average speed'))
            continue
        anchors.update(zip(objects, points))
        for u,v,leg in zip(objects, objects[1:], legs):
            links[u,v] = leg
        accepted.append(dict(meta, objects=objects, km=round(km,3),
                             match_metres=[p[1] for p in matches]))
        if len(accepted) % 50 == 1:
            print(index, len(accepted), meta['line'], len(links), flush=True)
    print(len(accepted), Counter(r['reason'] for r in excluded), flush=True)
    return platforms, links, accepted, excluded



def destination(r, stop, loop):
    if loop:
        name = r['route_long_name'].split(' - ', 1)[-1]
    else:
        variants = stop['stop_name'].split('|')
        name = next((v for v in variants if v.startswith('['+r['agency_id']+']')), variants[0])
    name = re.sub(r'\[[^\]]+\]', '', name).split('<BR>')[0].strip(' /')
    name = name.replace('–', '-')
    if not name.isascii():
        name = name.split(',')[-1]
    return ' '.join(name.encode('ascii', 'replace').decode().split())


def station_spawn(folder, cfg, accepted, links, lanes):
    """Provide a road-level start just behind the Tsing Yi Station pole."""
    label = 'Tsing Yi Station - 248M'
    entry = next((r for r in accepted if r['route_id'] == '1085' and r['stop_ids'][0] == '9434'), None)
    if not entry:
        return
    anchor = links[tuple(entry['objects'][:2])][0]
    lane = lanes[anchor[1]]
    if anchor[2] < 18 or lane['offset'] != 0:
        return
    ti = lane['tile']
    i = cfg.index('[map]') + 4*ti
    tile = folder/cfg[i+3]
    if label in cfg:
        if label not in roads['read'](tile):
            raise ValueError('Rebuild the base map before moving a station spawn')
        return
    f = (anchor[2]-9)/lane['length']
    x,y,z = [a+f*(b-a) for a,b in zip(lane['a'],lane['b'])]
    x, y, z = f'{x-300*int(cfg[i+1]):.5f}', f'{y-300*int(cfg[i+2]):.5f}', f'{z+.15:.5f}'
    angle = (lane['heading']+180*lane['direction']) % 360
    half = math.radians(angle)/2
    index = cfg.index('[NextIDCode]')+1
    oid = cfg[index]
    cfg[index] = str(int(oid)+1)
    content = roads['read'](tile).splitlines()
    count = cfg.index('[entrypoints]')+1
    cfg[count] = str(int(cfg[count])+1)
    pos = cfg.index('[mapcam]')
    cfg[pos:pos] = [str(content.count('[object]')),oid,'0',x,z,y,'0',f'{math.sin(half):.6f}',
                    '0',f'{math.cos(half):.6f}',str(ti),label]
    content += ['', '[object]', '0', r'Sceneryobjects\HK_Full\spawn.sco', oid, x,y,z,
                f'{angle:.6f}', '0', '0', '1', label, '']
    tile.write_bytes(('\r\n'.join(content)+'\r\n').encode('utf-16'))


def profile(times, lengths):
    """Preserve all supplied timepoints. Fill blanks by network distance."""
    result = list(times)
    last = 0
    for i in range(1, len(times)):
        if times[i] is None:
            continue
        begin, end = times[last][1], times[i][0]
        if end < begin or times[i][1] < end:
            raise ValueError('Timepoints out of order')
        total = sum(lengths[last:i])
        for j in range(last+1, i):
            t = begin + (end-begin)*sum(lengths[last:j])/total
            result[j] = t, t
        last = i
    return result


def duties(jobs):
    """Group identical runs across days, with a minimum layover at the same pole."""
    masks_by_tour = defaultdict(int)
    for day in range(8):
        pending = defaultdict(list)
        tours = []
        for dep, stem, index, secs, origin, end, mask in sorted(jobs):
            if not mask & (1 << day):
                continue
            waiting = pending[origin]
            if waiting and waiting[0][0] <= dep:
                _, tour = heapq.heappop(waiting)
            else:
                tour = len(tours)
                tours.append([])
            tours[tour].append((dep, stem, index))
            heapq.heappush(pending[end], (dep+secs+LAYOVER, tour))
        for tour in tours:
            masks_by_tour[tuple(tour)] |= 1 << day
    return sorted(masks_by_tour.items())


def export(folder, gtfs, data, plans, lanes):
    routes, stops, patterns, holidays, invalid = data
    platforms, links, accepted, excluded = plans
    if not accepted:
        raise ValueError('No connected trips')
    tt = folder/'TTData'
    # Build only into an empty or previously generated timetable directory.
    report_path = folder/'td_services.json'
    old = json.loads(report_path.read_text('utf8')) if report_path.exists() else {}
    owned = set(old.get('files', []))
    for f in tt.iterdir():
        if f.name != 'Busstops.cfg' and f.name not in owned:
            raise ValueError(f'Unexpected timetable content: {f}')
    files = set()

    def save(name, lines):
        files.add(name)
        write(tt/name, lines)

    blocks = ['Time Table StnLinkList File', 'HK_Full directed road paths', '']
    for (u,v), leg in sorted(links.items()):
        a,b,length,seq = leg
        if any(math.dist(lanes[i]['b'], lanes[j]['a']) > .03 or lanes[i]['id'] == lanes[j]['id']
               for i,j in zip(seq,seq[1:])):
            raise ValueError(f'Disconnected road {u} to {v}')
        metres = sum(lanes[i]['length'] for i in seq[:-1])+b[2]-a[2]
        if abs(metres-length) > .001 or seq[0] != a[1] or seq[-1] != b[1]:
            raise ValueError(f'Inconsistent distance {u} to {v}')
        blocks.extend(kmb['station_link_blocks']([platforms[u],platforms[v]], [leg], lanes))
    save('StnLinks.cfg', blocks)
    hof = ['TD GTFS / Hong Kong, simulated duties', '', '[name]', DEPOT, '[servicetrip]',
           'Out of Service', '', 'stringcount_terminus', 8, 'stringcount_busstop', 4, '']
    names = set()
    infos = []
    jobs = defaultdict(list)
    targets = {}
    codes = Counter()
    counts = Counter()
    for n, item in enumerate(accepted, 1):
        ids, obj, rid = item['stop_ids'], item['objects'], item['route_id']
        route = routes[rid]
        line = item['line']
        group = item['operator']+' '+line
        if not re.fullmatch(r'[A-Za-z0-9+ ]+', group):
            raise ValueError(group)
        stem = f'TD_{rid}_{n:04d}'
        target = destination(route, stops[ids[-1]], ids[0] == ids[-1])
        if target not in targets:
            targets[target] = len(targets)+1
            hof += ['[addterminus]', targets[target], target, target, target[:16], target[:16],
                    target[16:32], target[:16], '', target[:20], '', '', '................', '']
        number = int(re.search(r'\d+', line).group())
        codes[number] += 1
        if codes[number] > 99:
            raise ValueError('Too many IBIS variants')
        code = number*100+codes[number]
        labels = [platforms[i]['name'] for i in obj]
        names.update(labels)
        infos += ['[infosystem_trip]', code, target, targets[target], line, '',
                  '[infosystem_busstop_list]', len(labels), *labels, '']
        item.update(trip=stem, destination=target, ziel=targets[target], ibis=code, menu=group)
        lines = ['Time Table Trip File', '', '[trip]', '', target, line, '']
        for oid in obj:
            lines += ['[station_typ2]', oid, '']
        lengths = [links[u,v][2] for u,v in zip(obj,obj[1:])]
        profiles, booked = {}, defaultdict(int)
        for dep, times, mask, modeled in sorted(patterns[rid, ids], key=lambda t: (t[3],t[0])):
            mask &= ~booked[dep]
            if not mask:
                continue
            booked[dep] |= mask
            counts['headway' if modeled else 'individual'] += 1
            duration = times[-1][0]
            if times not in profiles:
                profiles[times] = len(profiles)
                lines += ['[profile]', f'TD {duration}s', f'{duration/60:.6f}', '']
                for i,(arr,leave) in enumerate(profile(times, lengths)):
                    lines += ['[profile_man_arr_time]', i, f'{arr/60:.6f}', '',
                              '[profile_man_dep_time]', i, f'{leave/60:.6f}', '']
            jobs[group].append((dep, stem, profiles[times], duration, obj[0], obj[-1], mask))
        item['durations_seconds'] = [t[-1][0] for t in profiles]
        save(stem+'.ttp', lines)
    for name in sorted(names):
        hof += ['[addbusstop]', name, name.upper()[:16], name[:16], '', name[:20], '................', '']
    write(folder/(DEPOT+'.hof'), hof+infos)
    daily = [0]*8
    fleet = [0]*8
    for group, rows in sorted(jobs.items()):
        lines = ['Time Table Line File', 'TD GTFS, simulated vehicle duties', '',
                 '[userallowed]', '', '[priority]', 1, '']
        for n, (tour, mask) in enumerate(duties(rows), 1):
            counts['tours'] += 1
            for day in range(8):
                if mask & (1 << day):
                    fleet[day] += 1
                    daily[day] += len(tour)
            lines += ['[newtour]', f'{n:03d}', DEPOT, 768 | mask, '']
            for dep, stem, index in tour:
                lines += ['[addtrip]', stem, index, f'{dep/60:.6f}', '']
                counts['trip_records'] += 1
        save(group+'.ttl', lines+['[end]'])
    for f in tt.iterdir():
        if f.name in owned-files and f.suffix in ('.ttl','.ttp'):
            f.unlink()
    write(folder/'ailists.cfg', ['[aigroup_2]', 'NormalCars', '', '[end]', '',
          '[aigroup_depot]', DEPOT, DEPOT, '', '[aigroup_depot_typgroup_2]', kmb['DEFAULT_VEHICLE'],
          *[f'{800001+i}\tHK-{i+1:04d}' for i in range(max(fleet))], '[end]'])
    write(folder/'Holidays.txt', [v for date in holidays for v in ['[holiday]', date, 'HK public holiday', '']])
    cfg = folder/'global.cfg'
    lines = roads['read'](cfg).splitlines()
    station_spawn(folder, lines, accepted, links, lanes)
    for tag, value in [('friendlyname', TITLE), ('standarddepot', DEPOT),
                       ('description', 'HK_Full development map. TD GTFS and simulated duties. See FULL_HK.md.')]:
        lines[lines.index('['+tag+']')+1] = value
    cfg.write_bytes(('\r\n'.join(lines)+'\r\n').encode('utf-16'))
    stats = dict(lines=len(jobs), patterns=len(accepted), station_links=len(links),
                 excluded_patterns=len(excluded), **counts, departures_mon_to_sun_holiday=daily,
                 layover_seconds=LAYOVER, simulated_fleet=max(fleet), runtime_tested=False,
                 source=SOURCE, gtfs_sha256=hashlib.sha256(gtfs.read_bytes()).hexdigest())
    report_path.write_text(json.dumps(dict(summary=stats, files=sorted(files), holidays=holidays,
        skipped_trips=invalid, services=accepted, excluded=excluded), indent=2)+'\n', encoding='utf8')
    manifest_path = folder/'build_manifest.json'
    manifest = json.loads(manifest_path.read_text('utf8'))
    manifest['status'] = 'development_td_timetable'
    manifest['entrypoints'] = int(lines[lines.index('[entrypoints]')+1])
    manifest['td_timetable'] = stats
    manifest['limitations'] = [s for s in manifest['limitations'] if s != 'No scheduled passenger routes']
    manifest_path.write_text(json.dumps(manifest, indent=2)+'\n', encoding='utf8')
    preview = folder/'preview_data.json'
    if preview.exists():
        contents = json.loads(preview.read_text('utf8'))
        contents['manifest'] = manifest
        preview.write_text(json.dumps(contents, ensure_ascii=False), encoding='utf8')
    return stats


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('work/hk-full'))
    parser.add_argument('--gtfs', type=Path, required=True)
    args = parser.parse_args()
    folder = args.root/'maps/HK_Full'
    data = feed(args.gtfs)
    lanes, adj = roads['network'](args.root, 'HK_Full')
    plans = route_all(folder, lanes, adj, *data[:3])
    print(json.dumps(export(folder, args.gtfs, data, plans, lanes), indent=2))
