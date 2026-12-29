#!/usr/bin/env python3
"""Snapshot-independent, coordinate-driven tunnel restoration for HK_Full.

Chains omitted OSM ``tunnel=yes`` ways, matches open road spline endpoints by
world coordinates (never hardcoded spline IDs), computes straight or safely
dipped vertical profiles (clearing crossing roads by >= 6.1 m and keeping subsea
bores beneath the -0.4 m upward-facing water plane), adds seamless -2.0 m
seabed water tiles when needed, emits profile-matched panel linings, and lifts
overlapping portal podium buildings by geometry overlap.

This produces estimated tunnel heights with open-cut terrain slots (OMSI 2
heightfield limitation) and non-colliding panel linings. It does not prove
runtime drivability without testing in OMSI 2 / openOMSI.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import runpy
import struct

import osmium
import shapely as sh

HERE = Path(__file__).resolve().parent
WATER_Z = -0.4
SEABED_Z = -2.0
MIN_ROAD_CLEARANCE = 6.1
TARGET_UNDERPASS_CLEARANCE = 7.5
HEADROOM_PODIUM = 6.3
SHELL_HEIGHT = 5.88
SHELL_MARGIN = 0.38
DEFAULT_MAX_GRADE = 0.065
HARD_GRADE_CAP = 0.085
MIN_LAND_PROFILE_Z = 0.25  # Keeps 0.25 m terrain cut at >= 0.0 m (above WATER_Z = -0.4 m)
LANE_PROFILES = {
    '1': r'Splines\HK_Full\road_3.8_1_1_1.sli',
    '2': r'Splines\HK_Full\road_7.0_2_2_1.sli',
    '3': r'Splines\HK_Full\road_10.2_3_3_1.sli',
    '4': r'Splines\HK_Full\road_13.5_4_4_1.sli',
}


def split_at_tiles(points, tile_size=300.0):
    """Yield (start, end, (tx, ty)) segments split cleanly on tile borders."""
    for a, b in zip(points, points[1:]):
        cuts = {0.0, 1.0}
        for u, v in zip(a, b):
            if u == v:
                continue
            for i in range(math.floor(min(u, v) / tile_size) + 1, math.ceil(max(u, v) / tile_size)):
                cuts.add((tile_size * i - u) / (v - u))
        pts = [(a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])) for t in sorted(cuts)]
        for p, q in zip(pts, pts[1:]):
            if math.dist(p, q) > 1e-6:
                yield p, q, (math.floor((p[0] + q[0]) / (2 * tile_size)),
                             math.floor((p[1] + q[1]) / (2 * tile_size)))


def chain_tunnel_ways(ways):
    """Merge connected degree-1->1 one-way OSM tunnel ways sharing orientation."""
    starts = defaultdict(list)
    ends = defaultdict(list)
    for wid, w in ways.items():
        starts[w['nodes'][0]].append(wid)
        ends[w['nodes'][-1]].append(wid)

    used = set()
    chains = []
    for wid in sorted(ways):
        if wid in used:
            continue
        cur = wid
        seen = {cur}
        while len(ends[ways[cur]['nodes'][0]]) == 1 and len(starts[ways[cur]['nodes'][0]]) == 1:
            prv = ends[ways[cur]['nodes'][0]][0]
            if prv in seen or prv in used or ways[prv]['oneway'] != ways[cur]['oneway']:
                break
            cur = prv
            seen.add(cur)
        chain = [cur]
        used.add(cur)
        while len(starts[ways[cur]['nodes'][-1]]) == 1 and len(ends[ways[cur]['nodes'][-1]]) == 1:
            nxt = starts[ways[cur]['nodes'][-1]][0]
            if nxt in used or ways[nxt]['oneway'] != ways[cur]['oneway']:
                break
            cur = nxt
            chain.append(cur)
            used.add(cur)
        chains.append(chain)
    return chains


def eval_profile(knots, d):
    if d <= knots[0][0]:
        return knots[0][1]
    for (d0, z0), (d1, z1) in zip(knots, knots[1:]):
        if d <= d1:
            span = d1 - d0
            return z0 + (z1 - z0) * ((d - d0) / span) if span > 0 else z1
    return knots[-1][1]


def _solve_lipschitz_profile(total_len, za, zb, constraints, clearance, max_grade, min_z):
    """Exact feasible piecewise-linear upper envelope for |z'(d)| <= max_grade."""
    if abs(zb - za) > max_grade * total_len:
        return None
    pts = [(0.0, za)] + [(d, oz - clearance) for d, oz in constraints] + [(total_len, zb)]

    def upper(d):
        return min(val + max_grade * abs(d - pd) for pd, val in pts)

    if upper(0.0) < za - 1e-6 or upper(total_len) < zb - 1e-6:
        return None

    ds = sorted({0.0, total_len} | {d for d, _ in constraints if 0.0 < d < total_len})
    raw = []
    for d in ds:
        u = upper(d)
        lo = max(za - max_grade * d, zb - max_grade * (total_len - d), min_z)
        if u < lo - 1e-6:
            return None
        raw.append((d, u))

    # Clamp tiny floating-point overshoot at endpoints.
    raw[0] = (0.0, za)
    raw[-1] = (total_len, zb)

    # Prune unnecessary interior knots while keeping every constraint satisfied.
    pruned = [raw[0]]
    i = 0
    while i < len(raw) - 1:
        best = i + 1
        d0, z0 = raw[i]
        for j in range(len(raw) - 1, i + 1, -1):
            d1, z1 = raw[j]
            if d1 <= d0:
                continue
            if abs((z1 - z0) / (d1 - d0)) > max_grade + 1e-9:
                continue
            if all(
                raw[m][1] >= (z0 + (z1 - z0) * ((raw[m][0] - d0) / (d1 - d0))) - 1e-6
                for m in range(i + 1, j)
            ):
                best = j
                break
        pruned.append(raw[best])
        i = best
    return pruned


def solve_vertical_profile(total_len, za, zb, constraints, *, is_subsea=False,
                           max_grade=DEFAULT_MAX_GRADE, subsea_z=-12.0,
                           min_land_z=MIN_LAND_PROFILE_Z, allow_hard_grade=True):
    """Return piecewise-linear knots [(d, z), ...] clearing constraints >= 6.1 m.

    ``constraints`` is a list of ``(dist_m, overhead_road_z)`` tuples along the
    bore. Returns ``None`` if no feasible profile exists within allowed grades.
    """
    if total_len <= 0.1:
        return None
    if is_subsea:
        target = subsea_z
        for slope in (0.06, 0.065, 0.075):
            if slope > HARD_GRADE_CAP:
                continue
            d_down = max(0.0, (za - target) / slope)
            d_up = max(0.0, (zb - target) / slope)
            if d_down + d_up <= total_len:
                knots = [(0.0, za)]
                if d_down > 1.0:
                    knots.append((d_down, target))
                if d_up > 1.0 and total_len - d_up > knots[-1][0] + 1.0:
                    knots.append((total_len - d_up, target))
                knots.append((total_len, zb))
                if all(abs((z1 - z0) / (d1 - d0)) <= HARD_GRADE_CAP
                       for (d0, z0), (d1, z1) in zip(knots, knots[1:])):
                    return knots
        return None

    straight = [(0.0, za), (total_len, zb)]
    straight_grade = abs((zb - za) / total_len)
    if straight_grade <= max_grade and all(
        oz - eval_profile(straight, d) >= MIN_ROAD_CLEARANCE for d, oz in constraints
    ):
        return straight

    grades = [max_grade]
    if allow_hard_grade and HARD_GRADE_CAP > max_grade:
        grades.append(HARD_GRADE_CAP)

    # Prefer gentle grade & generous 7.5 m clearance; fall back safely to 8.5% / 6.1 m.
    for grade in grades:
        if straight_grade <= grade and all(
            oz - eval_profile(straight, d) >= MIN_ROAD_CLEARANCE for d, oz in constraints
        ):
            return straight
        for clearance in (TARGET_UNDERPASS_CLEARANCE, MIN_ROAD_CLEARANCE):
            knots = _solve_lipschitz_profile(
                total_len, za, zb, constraints, clearance, grade, min_land_z
            )
            if knots is not None:
                return knots
    return None


def _corridor(r):
    a, b, dx, dy = r['a'], r['b'], r['dx'], r['dy']
    return sh.Polygon([(p[0] + dy * w, p[1] - dx * w)
                       for p in (a, b) for w in (r['left'] - 0.03, r['right'] + 0.03)]).convex_hull


def _parse_building_blocks(path):
    lines = path.read_text('ascii').splitlines()
    n = int(lines[6][:-1])
    verts = [list(map(float, row.split(';')[:3])) for row in lines[7:7 + n]]
    blocks = []
    i = 0
    while i < n:
        j = i + 1
        while j < n and verts[j][2] == verts[i][2]:
            j += 1
        cnt = j - i
        if j + cnt <= n and all(a[:2] == b[:2] for a, b in zip(verts[i:j], verts[j:j + cnt])):
            blocks.append((i, j, cnt, verts[i:j], verts[j:j + cnt]))
            i = j + cnt
        else:
            break
    return lines, verts, blocks


def restore_tunnels(root, pbf, *, min_length=150.0, allow_subsea=True,
                    include_building_clearance=True, skip_repair=False):
    builder = runpy.run_path(str(HERE / 'Build-TsingYi.py'))
    contact = runpy.run_path(str(HERE / 'Repair-TsingYi-Roads.py'))
    root = Path(root).resolve()
    pbf = Path(pbf).resolve()
    folder = root / 'maps' / 'HK_Full'
    objects = root / 'Sceneryobjects' / 'HK_Full'
    manifest = json.loads((folder / 'build_manifest.json').read_text('utf8'))
    if 'auto_tunnel_pass' in manifest:
        raise ValueError('auto_tunnel_pass already applied to this build')
    if hashlib.sha256(pbf.read_bytes()).hexdigest() != manifest['source_sha256'][pbf.name]:
        raise ValueError('PBF SHA256 does not match build_manifest.json')
    if not (objects / 'texture' / 'tunnel_panels.bmp').is_file():
        write_tunnel_texture(objects / 'texture' / 'tunnel_panels.bmp')

    issues = json.loads((folder / 'authoring_issues.json').read_text('utf8'))
    omitted_ids = {item['osm_way'] for item in issues if item['issue'] == 'tunnel_not_generated'}
    area = builder['Area'](manifest['bounds_wgs84'])
    ways = {}

    class Handler(osmium.SimpleHandler):
        def way(self, way):
            if way.id not in omitted_ids:
                return
            if way.tags.get('tunnel') != 'yes':
                return
            if way.tags.get('oneway') not in ('yes', '-1'):
                return
            if way.tags.get('access') in ('no', 'private') and way.tags.get('bus') not in ('yes', 'designated'):
                return
            if not all(n.location.valid() for n in way.nodes) or len(way.nodes) < 2:
                return
            nodes = [n.ref for n in way.nodes]
            pts = [area.project(n.lat, n.lon) for n in way.nodes]
            if way.tags.get('oneway') == '-1':
                nodes.reverse()
                pts.reverse()
            ways[way.id] = dict(
                id=way.id,
                name=way.tags.get('name:en', way.tags.get('name', '')),
                oneway=way.tags.get('oneway', ''),
                lanes=way.tags.get('lanes', ''),
                nodes=nodes,
                pts=pts,
                length=sum(math.dist(a, b) for a, b in zip(pts, pts[1:])),
            )

    Handler().apply_file(str(pbf), locations=True)
    chains = [c for c in chain_tunnel_ways(ways)
              if sum(ways[wid]['length'] for wid in c) >= min_length]
    chains.sort(key=lambda c: -sum(ways[wid]['length'] for wid in c))

    cfg = (folder / 'global.cfg').read_text('utf-16')
    cfg_lines = cfg.splitlines()
    preview = json.loads((folder / 'preview_data.json').read_text('utf8'))
    next_id = int(re.search(r'\[NextIDCode\]\s*\n(\d+)', cfg)[1])
    tile_map = {(int(x), int(y)): n
                for x, y, n in re.findall(r'\[map\]\s*\n(-?\d+)\s*\n(-?\d+)\s*\n([^\r\n]+)', cfg)}

    # Collect tiles touched by candidate chains (with 1-tile halo for portal lookup)
    candidate_tiles = set()
    chain_segs = []
    for ws in chains:
        segs = []
        ok = True
        for wid in ws:
            w = ways[wid]
            prof = LANE_PROFILES.get(w['lanes'])
            if prof is None:
                ok = False
                break
            for p, q, tk in split_at_tiles(w['pts']):
                segs.append((p, q, tk, prof, wid))
        if not ok or not segs:
            continue
        name = next((ways[wid]['name'] for wid in ws if ways[wid]['name']), f'tunnel_{ws[0]}')
        chain_segs.append((name, ws, segs))
        for _, _, tk, _, _ in segs:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    candidate_tiles.add((tk[0] + dx, tk[1] + dy))

    sli_hw = {}
    for prof in LANE_PROFILES.values():
        p = root / prof.replace('\\', '/')
        if p.is_file():
            hp = re.search(r'\[heightprofile\]\s*\n([^\n]+)\n([^\n]+)\n', p.read_text('ascii'))
            sli_hw[prof] = (float(hp[1]), float(hp[2]))

    tile_data = {}
    records = {}
    roads = {}
    end_in = defaultdict(list)
    end_out = defaultdict(list)

    def bkey(pt):
        return round(pt[0] * 2), round(pt[1] * 2)

    for tk in sorted(candidate_tiles):
        nm = tile_map.get(tk)
        if not nm:
            continue
        tx, ty = tk
        lines = (folder / nm).read_text('utf-16').splitlines()
        tile_data[tk] = (folder / nm, lines)
        for i, s in enumerate(lines):
            if s != '[spline]':
                continue
            r = lines[i + 1:i + 19]
            rid, prev, nxt = int(r[2]), int(r[3]), int(r[4])
            prof = r[1]
            if prof not in sli_hw:
                hp = re.search(r'\[heightprofile\]\s*\n([^\n]+)\n([^\n]+)\n',
                               (root / prof.replace('\\', '/')).read_text('ascii'))
                sli_hw[prof] = (float(hp[1]), float(hp[2]))
            left, right = sli_hw[prof]
            ax, az, ay = tx * 300 + float(r[5]), float(r[6]), ty * 300 + float(r[7])
            ang = math.radians(float(r[8])); ln = float(r[9]); gr = float(r[11]) / 100
            dx, dy = math.sin(ang), math.cos(ang)
            bx, by, bz = ax + dx * ln, ay + dy * ln, az + gr * ln
            records[rid] = (lines, i + 1)
            road = dict(id=rid, a=(ax, ay, az), b=(bx, by, bz), dx=dx, dy=dy,
                        grade=gr, left=left, right=right, prof=prof, length=ln)
            roads[rid] = road
            if nxt == 0:
                end_in[bkey((bx, by))].append(rid)
            if prev == 0:
                end_out[bkey((ax, ay))].append(rid)

    road_list = list(roads.values())
    shapes = [_corridor(r) for r in road_list]
    tree = sh.STRtree(shapes)

    def match_open(tbl, pt, coord_field):
        kx, ky = bkey(pt)
        hits = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for rid in tbl.get((kx + dx, ky + dy), ()):
                    if math.dist(roads[rid][coord_field][:2], pt) < 0.05:
                        hits.append(rid)
        return hits

    shells = defaultdict(list)
    added = []
    skipped = []
    added_segs = []
    dirty_tiles = set()
    used_portals = set()
    new_sea_tiles = set()
    restored_way_ids = set()

    for label, ws, segs in chain_segs:
        inc_hits = match_open(end_in, segs[0][0], 'b')
        out_hits = match_open(end_out, segs[-1][1], 'a')
        if len(inc_hits) != 1 or len(out_hits) != 1:
            skipped.append(dict(name=label, ways=ws, reason=f'portal_match=({len(inc_hits)},{len(out_hits)})'))
            continue
        inc, out = inc_hits[0], out_hits[0]
        if inc in used_portals or out in used_portals:
            skipped.append(dict(name=label, ways=ws, reason='portal_already_used'))
            continue
        # Ensure all touched tiles either exist or are valid seamless seabed tiles
        touched_tks = sorted({tk for _, _, tk, _, _ in segs})
        missing_tks = [tk for tk in touched_tks if tk not in tile_map]
        is_subsea = bool(missing_tks)
        if not is_subsea:
            for p, q, tk, _, _ in segs:
                nm = tile_map[tk]
                raw = (folder / (nm + '.terrain')).read_bytes()
                for t in (0.0, 0.5, 1.0):
                    x, y = p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])
                    ii = min(60, max(0, round((x - tk[0] * 300) / 5)))
                    jj = min(60, max(0, round((y - tk[1] * 300) / 5)))
                    if struct.unpack_from('<f', raw, 4 + 4 * (jj * 61 + ii))[0] < 0.0:
                        is_subsea = True
                        break
                if is_subsea:
                    break
        if is_subsea and not allow_subsea:
            skipped.append(dict(name=label, ways=ws, reason='subsea_disabled'))
            continue
        if missing_tks:
            bad_border = False
            for tx, ty in missing_tks:
                for dx, dy, side in ((1, 0, 'R'), (-1, 0, 'L'), (0, 1, 'N'), (0, -1, 'S')):
                    nm = tile_map.get((tx + dx, ty + dy))
                    if not nm:
                        continue
                    raw = (folder / (nm + '.terrain')).read_bytes()
                    vals = struct.unpack('<3721f', raw[4:])
                    edge = ([vals[j * 61] for j in range(61)] if side == 'R' else
                            [vals[j * 61 + 60] for j in range(61)] if side == 'L' else
                            [vals[i] for i in range(61)] if side == 'N' else
                            [vals[60 * 61 + i] for i in range(61)])
                    if max(abs(v - SEABED_Z) for v in edge) > 0.001:
                        bad_border = True
                        break
                if bad_border:
                    break
            if bad_border:
                skipped.append(dict(name=label, ways=ws, reason='non_sea_missing_tile_border'))
                continue

        total_len = math.fsum(math.dist(p, q) for p, q, _, _, _ in segs)
        za, zb = roads[inc]['b'][2], roads[out]['a'][2]
        constraints = []
        if not is_subsea:
            d = 0.0
            for p, q, tk, prof, _ in segs:
                sz = math.dist(p, q)
                dx, dy = (q[0] - p[0]) / sz, (q[1] - p[1]) / sz
                left, right = sli_hw[prof]
                fp = sh.Polygon([(pt[0] + dy * w, pt[1] - dx * w)
                                 for pt in (p, q) for w in (left - 0.53, right + 0.53)]).convex_hull
                for j in tree.query(fp, predicate='intersects'):
                    other = road_list[j]
                    if other['id'] in (inc, out):
                        continue
                    ov = fp.intersection(shapes[j])
                    if ov.area > 0.001 and ov.geom_type == 'Polygon':
                        ox, oy = ov.centroid.x, ov.centroid.y
                        od = d + (ox - p[0]) * dx + (oy - p[1]) * dy
                        oz = min(other['a'][2] + other['grade'] * ((x - other['a'][0]) * other['dx'] + (y - other['a'][1]) * other['dy'])
                                 for x, y in ov.exterior.coords)
                        constraints.append((od, oz))
                d += sz

        subsea_target = -13.0 if 'Eastern Harbour' in label else -12.0
        knots = solve_vertical_profile(total_len, za, zb, constraints,
                                       is_subsea=is_subsea, subsea_z=subsea_target)
        if knots is None:
            skipped.append(dict(name=label, ways=ws, reason='no_feasible_profile',
                                is_subsea=is_subsea, crossings=len(constraints)))
            continue

        # Check all profiles exist in this build
        if any(prof not in sli_hw for _, _, _, prof, _ in segs):
            skipped.append(dict(name=label, ways=ws, reason='missing_spline_profile'))
            continue

        # Instantiate any new seamless seabed tiles before adding splines
        use_native_water = (folder / 'texture' / 'water.tga').is_file()
        for tx, ty in missing_tks:
            nm = f'tile_{tx}_{ty}.map'
            lines = ['[version]', '14', '[terrain]', '', '[variable_terrain]', '']
            if not use_native_water:
                lines += ['[object]', '0', r'Sceneryobjects\HK_Full\water.sco', str(next_id),
                          '0.00000', '0.00000', '0.00000', '0.000000', '0', '0', '0', '']
                next_id += 1
            else:
                (folder / (nm + '.water')).write_bytes(struct.pack('<I4f', 1, -0.4, -0.4, -0.4, -0.4))
            tile_map[(tx, ty)] = nm
            tile_data[(tx, ty)] = (folder / nm, lines)
            (folder / (nm + '.terrain')).write_bytes(struct.pack('<I3721f', 60, *([SEABED_Z] * 3721)))
            cfg_lines.extend(['[map]', str(tx), str(ty), nm])
            new_sea_tiles.add((tx, ty))
            dirty_tiles.add((tx, ty))

        before, k = records[inc]
        after, h = records[out]
        first_id = next_id
        before[k + 4] = str(first_id)
        after[h + 3] = str(first_id + len(segs) - 1)
        for tk, (_, lines_ref) in tile_data.items():
            if lines_ref is before or lines_ref is after:
                dirty_tiles.add(tk)

        offset = float(before[k + 17]) + float(before[k + 9])
        distance = 0.0
        max_abs_grade = 0.0
        for i, (p, q, tk, prof, _) in enumerate(segs):
            size = math.dist(p, q)
            dx, dy = (q[0] - p[0]) / size, (q[1] - p[1]) / size
            z0 = eval_profile(knots, distance)
            z1 = eval_profile(knots, distance + size)
            grade = (z1 - z0) / size
            max_abs_grade = max(max_abs_grade, abs(grade))
            left, right = sli_hw[prof]
            half_w = max(abs(left), abs(right))
            seg = dict(id=next_id, a=(*p, z0), b=(*q, z1), dx=dx, dy=dy,
                       grade=grade, left=left, right=right, surface=0.08, length=size)
            x, y = p[0] - 300 * tk[0], p[1] - 300 * tk[1]
            rec = [0, prof, next_id, next_id - 1 if i else inc,
                   next_id + 1 if i + 1 < len(segs) else out, f'{x:.6f}', f'{z0:.6f}', f'{y:.6f}',
                   f'{math.degrees(math.atan2(dx, dy)) % 360:.6f}', f'{size:.6f}', 0,
                   f'{grade * 100:.6f}', f'{grade * 100:.6f}', 0, 0, 0, 0, f'{offset + distance:.6f}']
            tile_data[tk][1].extend(['', '[spline]', *map(str, rec), ''])
            dirty_tiles.add(tk)
            preview['roads'].append(dict(start=p, end=q, name=label, bridge=False, tunnel=True))
            shells[tk].append((seg, distance, half_w + SHELL_MARGIN))
            added_segs.append(seg)
            next_id += 1
            distance += size

        used_portals.update((inc, out))
        restored_way_ids.update(ws)
        added.append(dict(name=label, ways=ws, metres=round(total_len, 2), sections=len(segs),
                          is_subsea=is_subsea, dipped=len(knots) > 2,
                          max_abs_grade_percent=round(max_abs_grade * 100, 3)))
        print(f'Restored {label}: {total_len:.1f}m, {len(segs)} secs, subsea={is_subsea}, max_grade={max_abs_grade*100:.2f}%', flush=True)

    # Emit tunnel wall/ceiling linings (unique suffix if a tile already had a shell)
    for i, ((tx, ty), sections) in enumerate(sorted(shells.items())):
        verts, faces = [], []
        for road, off, wall_w in sections:
            dx, dy = road['dx'], road['dy']
            for side in (-1, 1, 0):
                k = len(verts)
                for s in (-0.35, road['length'] + 0.35):
                    for j in (0, 1):
                        w = side * wall_w if side else (2 * j - 1) * wall_w
                        z = road['a'][2] + road['grade'] * s + (SHELL_HEIGHT if j or not side else -0.15)
                        x = road['a'][0] - tx * 300 + dx * s + dy * w
                        y = road['a'][1] - ty * 300 + dy * s - dx * w
                        v = (0.748 - 0.746 * j) if side else (0.752 + 0.246 * j)
                        verts.append((x, y, z, 0, 0, 0, (off + s) / 8, v))
                faces.extend([(k, k + 1, k + 2), (k + 1, k + 3, k + 2),
                              (k, k + 2, k + 1), (k + 1, k + 2, k + 3)])
        stem = f'tunnel_{tx}_{ty}'
        if (objects / (stem + '.sco')).exists():
            stem = f'tunnel_{tx}_{ty}_auto'
        builder['mesh'](objects / 'model' / (stem + '.x'), verts, faces, 'tunnel_panels.bmp')
        sco_lines = ['[friendlyname]', stem, '[groups]', 2,
                     'Hong Kong', 'Tunnels', '[fixed]', '[absheight]', '[nocollision]']
        if (objects / 'texture' / 'night' / 'tunnel_panels.bmp').is_file():
            sco_lines += ['[NightMapMode]', 0]
        sco_lines += ['[mesh]', 'model\\' + stem + '.x']
        if (objects / 'texture' / 'night' / 'tunnel_panels.bmp').is_file():
            sco_lines += ['[matl]', 'tunnel_panels.bmp', 0, '[matl_nightmap]', r'night\tunnel_panels.bmp']
        builder['text'](objects / (stem + '.sco'), sco_lines)
        tile_data[(tx, ty)][1].extend(['', '[object]', '0', 'Sceneryobjects\\HK_Full\\' + stem + '.sco',
                                       str(next_id + i), '0', '0', '0', '0', '0', '0', '0', ''])
        dirty_tiles.add((tx, ty))
    next_id += len(shells)

    cleared = []
    if include_building_clearance and added_segs:
        cleared = clear_overlapping_podiums(objects, added_segs, builder['text'])

    for tk in sorted(dirty_tiles):
        path, lines = tile_data[tk]
        builder['text'](path, lines, 'utf-16')
    cfg_lines[cfg_lines.index('[NextIDCode]') + 1] = str(next_id)
    builder['text'](folder / 'global.cfg', cfg_lines, 'utf-16')

    manifest['tiles'] += len(new_sea_tiles)
    manifest['road_splines'] += len(added_segs)
    manifest['road_ways'] += len(restored_way_ids)
    manifest['road_km'] = round(manifest['road_km'] + sum(b['metres'] for b in added) / 1000, 3)
    manifest['omitted_tunnel_ways'] -= len(restored_way_ids)
    manifest['auto_tunnel_pass'] = dict(
        bores_restored=len(added),
        ways_restored=len(restored_way_ids),
        sections_added=len(added_segs),
        added_sea_tiles=[list(tk) for tk in sorted(new_sea_tiles)],
        cleared_portal_podiums=len(cleared),
        bores=added,
        skipped_count=len(skipped),
        skipped=skipped[:80],
        estimated_heights=True,
        runtime_tested=False,
    )
    for item in issues:
        if item['osm_way'] in restored_way_ids:
            item['issue'] = 'tunnel_height_estimated'
    (folder / 'build_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf8')
    (folder / 'authoring_issues.json').write_text(json.dumps(issues, indent=2) + '\n', encoding='utf8')
    preview['manifest'] = manifest
    (folder / 'preview_data.json').write_text(json.dumps(preview, ensure_ascii=False), encoding='utf8')

    if not skip_repair:
        print('Rebuilding road contact and terrain cuts ...', flush=True)
        contact['repair'](root, asset='HK_Full')
    return manifest['auto_tunnel_pass']


def clear_overlapping_podiums(objects, roads_list, text_writer, *, tiles=None):
    """Raise base vertices of building extrusions blocking road/tunnel corridors."""
    by_tile = defaultdict(list)
    for r in roads_list:
        tx = math.floor((r['a'][0] + r['b'][0]) / 600)
        ty = math.floor((r['a'][1] + r['b'][1]) / 600)
        poly = _corridor(r).buffer(0.5, join_style=2)
        minx, miny, maxx, maxy = poly.bounds
        for btx in range(math.floor((minx - 30) / 300), math.floor((maxx + 30) / 300) + 1):
            for bty in range(math.floor((miny - 30) / 300), math.floor((maxy + 30) / 300) + 1):
                if tiles is not None and (btx, bty) not in tiles:
                    continue
                if abs(btx - tx) <= 1 and abs(bty - ty) <= 1:
                    by_tile[(btx, bty)].append((r, poly, min(r['a'][2], r['b'][2]), max(r['a'][2], r['b'][2]) + 6.0))

    cleared = []
    for (tx, ty), segs in sorted(by_tile.items()):
        for path in sorted((objects / 'model').glob(f'buildings_{tx}_{ty}_*.x')):
            lines, verts, blocks = _parse_building_blocks(path)
            modified = False
            for first, stop, cnt, base, top in blocks:
                bpoly = sh.Polygon([(x + 300 * tx, y + 300 * ty) for x, y, _ in base])
                if not bpoly.is_valid:
                    bpoly = bpoly.buffer(0)
                bz0, bz1 = base[0][2], top[0][2]
                high = None
                for r, spoly, sz0, sz1 in segs:
                    if bz0 < sz1 and bz1 > sz0 and bpoly.intersects(spoly) and bpoly.intersection(spoly).area > 0.1:
                        zmax = max(r['a'][2], r['b'][2])
                        high = zmax if high is None else max(high, zmax)
                if high is None:
                    continue
                floor = max(bz0, high + HEADROOM_PODIUM)
                if floor <= bz0 + 0.01:
                    continue
                for idx in range(first, stop + cnt):
                    x, y, z = verts[idx]
                    z = floor if idx < stop else max(floor + 1.2, z)
                    verts[idx][2] = z
                    lines[idx + 7] = f'{x:.5f};{y:.5f};{z:.5f};' + lines[idx + 7][-1]
                modified = True
                cleared.append(dict(mesh=path.stem, first_vertex=first, floor_m=round(floor, 2)))
            if modified:
                text_writer(path, lines)
    return cleared


def write_tunnel_texture(path):
    from PIL import Image, ImageDraw
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new('RGB', (512, 512), (95, 99, 101))
    draw = ImageDraw.Draw(image)
    for y in range(0, 384, 32):
        for x in range(0, 512, 64):
            tone = 161 + ((x // 64 + 3 * y // 32) % 5) * 3
            draw.rectangle((x + 1, y + 1, x + 63, y + 31), (tone, tone + 3, tone + 2))
    draw.rectangle((0, 317, 511, 328), (46, 114, 119))
    draw.rectangle((0, 359, 511, 383), (72, 75, 76))
    for y in (404, 487):
        draw.rectangle((0, y - 4, 511, y + 4), (52, 55, 57))
        draw.rectangle((48, y - 2, 193, y + 2), (255, 249, 211))
    image.save(path)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--pbf', type=Path, required=True)
    parser.add_argument('--min-length', type=float, default=150.0)
    parser.add_argument('--no-subsea', action='store_true')
    parser.add_argument('--skip-repair', action='store_true')
    args = parser.parse_args()
    summary = restore_tunnels(args.root, args.pbf, min_length=args.min_length,
                              allow_subsea=not args.no_subsea, skip_repair=args.skip_repair)
    print(json.dumps({k: v for k, v in summary.items() if k not in ('bores', 'skipped')}, indent=2))
