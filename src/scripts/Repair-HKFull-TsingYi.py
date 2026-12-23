"""Offline Tsing Yi road pass for a fresh, generated HK_Full staging copy."""
import argparse
import hashlib
import json
import math
import re
import runpy
from collections import defaultdict
from pathlib import Path

import osmium
import shapely as sh

HERE = Path(__file__).resolve().parent
builder = runpy.run_path(str(HERE / 'Build-TsingYi.py'))
contact = runpy.run_path(str(HERE / 'Repair-TsingYi-Roads.py'))
# The reviewed bores each have one approach and one exit with the same profile.
BORES = {23358342: (275101, 275099), 24561555: (275100, 102559),
         151705884: (275097, 102729), 151705885: (194936, 275098)}
DECKS = [list(range(116470, 116479)), list(range(312014, 312025))]
PROFILE = r'Splines\HK_Full\road_10.2_3_3_1.sli'


def split_at_tiles(points):
    for a, b in zip(points, points[1:]):
        cuts = {0., 1.}
        for u, v in zip(a, b):
            for i in range(math.floor(min(u, v)/300)+1, math.ceil(max(u, v)/300)):
                cuts.add((300*i-u)/(v-u))
        pts = [(a[0]+t*(b[0]-a[0]), a[1]+t*(b[1]-a[1])) for t in sorted(cuts)]
        for p, q in zip(pts, pts[1:]):
            if math.dist(p, q) > 1e-6:
                yield p, q, tuple(math.floor((x+y)/600) for x, y in zip(p, q))


def deck_height(x):
    # Estimated smooth longitudinal grade above both sides of the interchange.
    return 26.8 - .026*(x-29660) - .012*max(0., x-29800)


def adjust_decks(roads, records, preview):
    for group in DECKS:
        for j, oid in enumerate(group):
            road = roads[oid]
            meta = preview[oid-1]
            if not meta['bridge'] or meta['name'] != 'Tsing Tsuen Road' or math.dist(
                    meta['start'], road['a'][:2]) > .001:
                raise ValueError('Unexpected bridge layout')
            a, b = road['a'], road['b']
            z0 = a[2] if j == 0 else deck_height(a[0])
            z1 = b[2] if j == len(group)-1 else deck_height(b[0])
            grade = (z1-z0)/road['length']
            if abs(grade) > .085 or min(z0-a[2], z1-b[2]) < -.001:
                raise ValueError((oid, grade, z0, z1))
            road.update(a=(*a[:2], z0), b=(*b[:2], z1), grade=grade)
            data, k = records[oid]
            data[k+6] = f'{z0:.6f}'
            data[k+11] = data[k+12] = f'{grade*100:.6f}'


def read_bores(pbf, manifest):
    if hashlib.sha256(pbf.read_bytes()).hexdigest() != manifest['source_sha256'][pbf.name]:
        raise ValueError('PBF differs from map source')
    area = builder['Area'](manifest['bounds_wgs84'])
    result = {}

    class Handler(osmium.SimpleHandler):
        def way(self, way):
            if way.id not in BORES:
                return
            if way.tags.get('tunnel') != 'yes' or way.tags.get('lanes') != '3' or way.tags.get('oneway') != 'yes':
                raise ValueError('Unreviewed tunnel geometry')
            result[way.id] = way.tags['name:en'], [area.project(n.lat, n.lon) for n in way.nodes]

    Handler().apply_file(str(pbf), locations=True)
    return result


def height(road, x, y):
    ax, ay, z = road['a']
    return z + road['grade']*((x-ax)*road['dx']+(y-ay)*road['dy'])


def gap(top, bottom, overlap):
    return min(height(top, x, y)-height(bottom, x, y) for x, y in overlap.exterior.coords)


def build(root, pbf):
    folder = root/'maps/HK_Full'
    objects = root/'Sceneryobjects/HK_Full'
    manifest = json.loads((folder/'build_manifest.json').read_text('utf8'))
    if manifest['road_splines'] != 408346 or 'td_timetable' not in manifest:
        raise ValueError('Use a clean HK_Full timetable build from the reviewed source snapshot')
    alignments = read_bores(pbf, manifest)
    cfg = (folder/'global.cfg').read_text('utf-16')
    preview = json.loads((folder/'preview_data.json').read_text('utf8'))
    issues = json.loads((folder/'authoring_issues.json').read_text('utf8'))
    next_id = int(re.search(r'\[NextIDCode\]\n(\d+)', cfg)[1])
    tilelist = re.findall(r'\[map\]\n(\d+)\n(\d+)\n([^\n]+)', cfg)

    class Local:
        @staticmethod
        def read(path):
            if path.name == 'global.cfg':
                return ''.join(f'[map]\n{x}\n{y}\n{n}\n' for x, y, n in tilelist
                               if 94 <= int(x) <= 104 and 73 <= int(y) <= 88)
            return contact['load_helper']().read(path)

    _, tiles, roadlist, _ = contact['inventory'](root, Local, 'HK_Full')
    roads = {a['id']: a for a in roadlist}
    content = {(x, y): data for x, y, _, data in tiles}
    records = {int(data[k+3]): (data, k+1) for data in content.values()
               for k, s in enumerate(data) if s == '[spline]'}
    adjust_decks(roads, records, preview['roads'])
    shapes = [sh.Polygon(contact['corridor'](a)) for a in roadlist]
    index = sh.STRtree(shapes)
    decks = set(sum(DECKS, []))
    checks = {}
    for oid in decks:
        top = roads[oid]
        shape = sh.Polygon(contact['corridor'](top))
        for j in index.query(shape, predicate='intersects'):
            bottom = roadlist[j]
            if bottom['id'] in decks or preview['roads'][bottom['id']-1]['bridge']:
                continue
            overlap = shape.intersection(shapes[j])
            if overlap.area > .01 and not any(math.dist(p, q) < .03 for p in
                    (top['a'], top['b']) for q in (bottom['a'], bottom['b'])):
                checks[oid, bottom['id']] = gap(top, bottom, overlap)
    print('Deck checks', checks, flush=True)
    if not checks or min(checks.values()) < 5.3:
        raise ValueError('Deck clearance')
    shells = defaultdict(list)
    added = []
    for way, (incoming, outgoing) in BORES.items():
        name, pts = alignments[way]
        a, b = roads[incoming]['b'], roads[outgoing]['a']
        if math.dist(a[:2], pts[0]) > .001 or math.dist(b[:2], pts[-1]) > .001:
            raise ValueError('Portal alignment')
        before, k = records[incoming]
        after, h = records[outgoing]
        if before[k+4] != '0' or after[h+3] != '0' or before[k+1] != PROFILE or after[h+1] != PROFILE:
            raise ValueError('Unexpected portal connection')
        parts = list(split_at_tiles(pts))
        length = math.fsum(math.dist(p, q) for p, q, _ in parts)
        grade = (b[2]-a[2])/length
        if abs(grade) > .04 or min(a[2], b[2]) < 1:
            raise ValueError('Tunnel grade or elevation')
        before[k+4] = str(next_id)
        after[h+3] = str(next_id+len(parts)-1)
        distance = 0.
        offset = float(before[k+17])+float(before[k+9])
        clearance = []
        for i, (p, q, tile) in enumerate(parts):
            size = math.dist(p, q)
            dx, dy = (q[0]-p[0])/size, (q[1]-p[1])/size
            z = a[2]+grade*distance
            new = dict(id=next_id, a=(*p, z), b=(*q, z+grade*size), dx=dx, dy=dy,
                       grade=grade, left=-5.1, right=5.1, surface=.08, length=size)
            footprint = sh.Polygon(contact['corridor'](new)).buffer(.5, join_style=2)
            for j in index.query(footprint, predicate='intersects'):
                other = roadlist[j]
                if other['id'] in (incoming, outgoing):
                    continue
                overlap = footprint.intersection(shapes[j])
                if overlap.area > .001:
                    clearance.append(gap(other, new, overlap))
            x, y = p[0]-300*tile[0], p[1]-300*tile[1]
            rec = [0, PROFILE, next_id, next_id-1 if i else incoming,
                   next_id+1 if i+1 < len(parts) else outgoing, f'{x:.6f}', f'{z:.6f}', f'{y:.6f}',
                   f'{math.degrees(math.atan2(dx,dy))%360:.6f}', f'{size:.6f}', 0,
                   f'{grade*100:.6f}', f'{grade*100:.6f}', 0, 0, 0, 0, f'{offset+distance:.6f}']
            content[tile] += ['', '[spline]', *map(str, rec), '']
            preview['roads'].append(dict(start=p, end=q, name=name, bridge=False, tunnel=True))
            shells[tile].append((new, distance))
            next_id += 1
            distance += size
        print(name, way, length, min(clearance), flush=True)
        if min(clearance) < 6.1:
            raise ValueError('Tunnel roof clearance')
        added.append(dict(way=way, metres=length, sections=len(parts), clearance=min(clearance)))
    write_shells(objects, shells, content, next_id)
    next_id += len(shells)
    clear_buildings(objects, roadlist + [r for parts in shells.values() for r, _ in parts])
    for x, y, path, lines in tiles:
        if lines != path.read_text('utf-16').splitlines():
            builder['text'](path, lines, 'utf-16')
    cfg = re.sub(r'(\[NextIDCode\]\n)\d+', lambda m: m[1]+str(next_id), cfg)
    builder['text'](folder/'global.cfg', cfg.splitlines(), 'utf-16')
    manifest['road_splines'] += sum(w['sections'] for w in added)
    manifest['road_ways'] += len(added)
    manifest['road_km'] = round(manifest['road_km'] + sum(w['metres'] for w in added)/1000, 3)
    manifest['omitted_tunnel_ways'] -= len(added)
    manifest['tsing_yi_pass'] = dict(bores=added, deck_checks=len(checks), minimum_gap_m=min(checks.values()),
                                      estimated_heights=True, runtime_tested=False)
    manifest['limitations'] = [s for s in manifest['limitations'] if not s.startswith('Tunnel roads omitted')]
    manifest['limitations'].append('Only Cheung Tsing and Nam Wan bores have estimated tunnel roads and linings')
    for item in issues:
        if item['osm_way'] in BORES:
            item['issue'] = 'tunnel_height_estimated'
    for name, data in [('build_manifest', manifest), ('authoring_issues', issues)]:
        (folder/(name+'.json')).write_text(json.dumps(data, indent=2)+'\n', encoding='utf8')
    preview['manifest'] = manifest
    (folder/'preview_data.json').write_text(json.dumps(preview, ensure_ascii=False), encoding='utf8')


def clear_buildings(objects, roads):
    # The generator extrudes the entire podium down to ground under the bus
    # station and four portals. Retain the upper storeys above the road deck.
    reviewed = [('100_83_2', 0), ('101_78_0', 496), ('96_77_0', 0),
                ('100_74_0', 0), ('96_76_0', 28)]
    shapes = [sh.Polygon(contact['corridor'](r)) for r in roads]
    index = sh.STRtree(shapes)
    for key, first in reviewed:
        path = objects/'model'/f'buildings_{key}.x'
        lines = path.read_text('ascii').splitlines()
        tx, ty, _ = map(int, key.split('_'))
        verts = [list(map(float, row.split(';')[:3])) for row in lines[7:7+int(lines[6][:-1])]]
        stop = first+1
        while verts[stop][2] == verts[first][2]:
            stop += 1
        count = stop-first
        base = verts[first:stop]
        top = verts[stop:stop+count]
        if len(top) != count or any(a[:2] != b[:2] for a, b in zip(base, top)):
            raise ValueError('Unexpected building geometry')
        shape = sh.Polygon([(x+300*tx, y+300*ty) for x, y, _ in base]).buffer(.5)
        high = max(max(roads[i]['a'][2], roads[i]['b'][2]) for i in
                   index.query(shape, predicate='intersects'))
        floor = high+6.3
        print('Podium', key, floor, flush=True)
        for i in range(first, stop+count):
            x, y, z = verts[i]
            z = floor if i < stop else max(floor+1.2, z)
            lines[i+7] = f'{x:.5f};{y:.5f};{z:.5f};'+lines[i+7][-1]
        builder['text'](path, lines)


def write_shells(objects, shells, content, next_id):
    from PIL import Image, ImageDraw
    # Tileable panels with a reflective band at kerb level and ceiling lamps.
    image = Image.new('RGB', (512, 512), (95, 99, 101))
    draw = ImageDraw.Draw(image)
    for y in range(0, 384, 32):
        for x in range(0, 512, 64):
            tone = 161 + ((x//64+3*y//32) % 5)*3
            draw.rectangle((x+1, y+1, x+63, y+31), (tone, tone+3, tone+2))
    draw.rectangle((0, 317, 511, 328), (46, 114, 119))
    draw.rectangle((0, 359, 511, 383), (72, 75, 76))
    for y in (404, 487):
        draw.rectangle((0, y-4, 511, y+4), (52, 55, 57))
        draw.rectangle((48, y-2, 193, y+2), (255, 249, 211))
    image.save(objects/'texture/tunnel_panels.bmp')
    for i, ((tx, ty), sections) in enumerate(sorted(shells.items())):
        verts, faces = [], []
        for road, offset in sections:
            dx, dy = road['dx'], road['dy']
            # Extend joints slightly to cover the outside of bends.
            for side in (-1, 1, 0):
                k = len(verts)
                for s in (-.35, road['length']+.35):
                    for j in (0, 1):
                        w = side*5.48 if side else (2*j-1)*5.48
                        z = road['a'][2]+road['grade']*s+(5.88 if j or not side else -.15)
                        x = road['a'][0]-tx*300+dx*s+dy*w
                        y = road['a'][1]-ty*300+dy*s-dx*w
                        v = (.748-.746*j) if side else (.752+.246*j)
                        verts.append((x, y, z, 0, 0, 0, (offset+s)/8, v))
                faces.extend([(k, k+1, k+2), (k+1, k+3, k+2),
                              (k, k+2, k+1), (k+1, k+2, k+3)])
        stem = f'tunnel_{tx}_{ty}'
        builder['mesh'](objects/'model'/(stem+'.x'), verts, faces, 'tunnel_panels.bmp')
        builder['text'](objects/(stem+'.sco'), ['[friendlyname]', stem, '[groups]', 2,
                        'Hong Kong', 'Tsing Yi', '[fixed]', '[absheight]', '[nocollision]',
                        '[mesh]', 'model\\'+stem+'.x'])
        content[tx, ty] += ['', '[object]', '0', 'Sceneryobjects\\HK_Full\\'+stem+'.sco',
                            str(next_id+i), '0', '0', '0', '0', '0', '0', '0', '']



def kerb_position(record, path, along):
    """Map the timetable's travel direction and distance to the left kerb."""
    offset, width, direction = float(path[1]), float(path[3]), int(path[4])
    sign = 1 if direction == 0 else -1
    a = math.radians(float(record[8]))
    dx, dy = math.sin(a), math.cos(a)
    distance = along if direction == 0 else float(record[9])-along
    lateral = -(width/2+.55)
    right = offset + sign*lateral
    return (float(record[5])+distance*dx+right*dy,
            float(record[7])+distance*dy-right*dx,
            float(record[6])+distance*float(record[11])/100+.08, lateral)


def position_stops(root):
    folder = root/'maps/HK_Full'
    td = json.loads((folder/'td_services.json').read_text('utf8'))
    route = next(r for r in td['services'] if r['route_id'] == '1085' and r['line'] == '248M')
    wanted = set(route['objects'])
    cfg = (folder/'global.cfg').read_text('utf-16')
    tiles = re.findall(r'\[map\]\n-?\d+\n-?\d+\n([^\n]+)', cfg)
    linkfile = folder/'TTData/StnLinks.cfg'
    blocks = linkfile.read_text('ascii').split('[StnLink]\n')
    edits, cache = {}, {}
    for n in range(1, len(blocks)):
        lines = blocks[n].split('\n')
        for side in (0, 1):
            oid = int(lines[1+side])
            if oid not in wanted:
                continue
            pos = [i for i, token in enumerate(lines) if token == '[StnLink_entry]'][-side]
            rid, lane, ti = map(int, lines[pos+1:pos+4])
            tile = folder/tiles[ti]
            if tile not in cache:
                cache[tile] = tile.read_text('utf-16').splitlines()
            data = cache[tile]
            k = next(i+1 for i, token in enumerate(data) if token == '[spline]' and int(data[i+3]) == rid)
            record = data[k:k+18]
            path = (root/record[1].replace('\\', '/')).read_text('ascii').split('[path]\n')[lane+1]
            x, y, z, lateral = kerb_position(record, path.splitlines(), float(lines[5+side]))
            if not (0 <= x <= 300 and 0 <= y <= 300):
                raise ValueError('Kerb outside stop tile')
            stop = next(i for i, token in enumerate(data) if token == '[object]' and int(data[i+3]) == oid)
            coord = [f'{v:.5f}' for v in (x, y, z)]
            if edits.setdefault(oid, coord) != coord:
                raise ValueError('Conflicting stop anchors')
            data[stop+4:stop+7] = coord
            lines[3+side] = f'{lateral:.6f}'
        blocks[n] = '\n'.join(lines)
    if set(edits) != wanted:
        raise ValueError('Incomplete platform updates')
    for tile, data in cache.items():
        builder['text'](tile, data, 'utf-16')
    linkfile.write_bytes('[StnLink]\n'.join(blocks).replace('\n', '\r\n').encode('ascii'))
    print('Positioned at kerb:', edits)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--pbf', type=Path, default=Path('work/tsingyi-inputs/hong-kong-latest.osm.pbf'))
    args = parser.parse_args()
    build(args.root, args.pbf)
    print('Rebuilding road contact and terrain', flush=True)
    report = contact['repair'](args.root, asset='HK_Full')
    print({k: v for k, v in report.items() if k != 'surface_object_ids'})
    position_stops(args.root)
