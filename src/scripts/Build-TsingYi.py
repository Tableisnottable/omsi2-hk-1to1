#!/usr/bin/env python3
"""Build Tsing Yi or a selected Hong Kong area from OSM and Skadi DEM.

No third-party OMSI meshes or textures are copied. Assets are authored here.
The default Tsing Yi build includes a provisional 248M test timetable.
Run with --help. Requires requirements-tsingyi.txt; no network access at build time.
"""
import argparse
import gzip
import hashlib
import importlib.util
import json
import math
import re
import shutil
import struct
import tempfile
import heapq
import statistics
from bisect import bisect_right
from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import osmium

TSING_YI_BOUNDS = (114.074, 22.315, 114.119, 22.368)
TILE = 300.
ASSET = 'HK_TsingYi'
FULL_ASSET = 'HK_Full'
FULL_SPAWNS = [
    ('Central', 22.283, 114.158), ('Kennedy Town', 22.282, 114.129),
    ('Aberdeen', 22.248, 114.153), ('Chai Wan', 22.264, 114.239),
    ('Tsim Sha Tsui', 22.294, 114.171), ('Kowloon East', 22.313, 114.225),
    ('Sham Shui Po', 22.331, 114.161), ('Tsing Yi', 22.3586, 114.1074),
    ('Tsuen Wan', 22.370, 114.114), ('Sha Tin', 22.383, 114.188),
    ('Ma On Shan', 22.425, 114.232), ('Tai Po', 22.452, 114.167),
    ('Fanling', 22.494, 114.140), ('Yuen Long', 22.445, 114.033),
    ('Tuen Mun', 22.391, 113.976), ('Sai Kung', 22.381, 114.272),
    ('Tseung Kwan O', 22.307, 114.258), ('Tung Chung', 22.289, 113.940),
    ('Airport', 22.312, 113.936), ('Mui Wo', 22.264, 114.000),
    ('Tai O', 22.254, 113.865),
]
ROAD_TYPES = {
    'motorway': 10.2, 'motorway_link': 7., 'trunk': 10.2, 'trunk_link': 7.,
    'primary': 10.2, 'primary_link': 7., 'secondary': 7., 'secondary_link': 7.,
    'tertiary': 7., 'tertiary_link': 7., 'residential': 6., 'unclassified': 6.,
    'living_street': 4.5, 'service': 4.5,
}


class Area:
    def __init__(self, bounds):
        self.west, self.south, self.east, self.north = bounds
        self.mx = 111320 * math.cos(math.radians((self.south + self.north) / 2))
        self.my = 110574.
        self.xmax, self.ymax = self.project(self.north, self.east)

    def project(self, lat, lon):
        return (lon - self.west) * self.mx + TILE, (lat - self.south) * self.my + TILE

    def unproject(self, x, y):
        return self.south + (y - TILE) / self.my, self.west + (x - TILE) / self.mx

    def contains(self, lat, lon):
        return self.south <= lat <= self.north and self.west <= lon <= self.east

    def intersects(self, points):
        lats, lons = zip(*points)
        return (min(lats) <= self.north and max(lats) >= self.south
                and min(lons) <= self.east and max(lons) >= self.west)


def in_polygon(x, y, polygon):
    hit = False
    ax, ay = polygon[-1]
    for bx, by in polygon:
        if (ay > y) != (by > y) and x < (bx - ax) * (y - ay) / (by - ay) + ax:
            hit = not hit
        ax, ay = bx, by
    return hit


def text(path, lines, encoding='ascii'):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(('\r\n'.join(map(str, lines)) + '\r\n').encode(encoding, errors='replace'))


def mesh(path, vertices, triangles, texture=None):
    """Native DirectX text mesh, avoiding undocumented binary O3D assumptions."""
    if not vertices or not triangles:
        raise ValueError('Empty mesh')
    # OMSI's stock .x assets transform authored Z-up coordinates into DirectX
    # Y-up coordinates at the root frame. Keep the same native convention.
    lines = ['xof 0303txt 0032', 'Frame RootFrame {', 'FrameTransformMatrix {',
             '1,0,0,0, 0,0,1,0, 0,1,0,0, 0,0,0,1;;', '}', 'Mesh {', f'{len(vertices)};']
    lines += [f'{v[0]:.5f};{v[1]:.5f};{v[2]:.5f};' + (',' if i < len(vertices)-1 else ';')
              for i, v in enumerate(vertices)]
    lines += [f'{len(triangles)};']
    lines += [f'3;{a},{b},{c};' + (',' if i < len(triangles)-1 else ';')
              for i, (a, b, c) in enumerate(triangles)]
    # .x is left-handed; reverse winding is supplied by callers for outward faces.
    if texture:
        lines += ['MeshTextureCoords {', f'{len(vertices)};']
        lines += [f'{v[6] if len(v)>6 else v[0]/8:.5f};{v[7] if len(v)>7 else v[1]/8:.5f};' +
                  (',' if i < len(vertices)-1 else ';') for i,v in enumerate(vertices)]
        lines += ['}', 'MeshMaterialList {', '1;', f'{len(triangles)};',
                  ','.join('0' for _ in triangles) + ';;', 'Material {',
                  '1.0;1.0;1.0;1.0;;', '0.0;', '0.0;0.0;0.0;;', '0.0;0.0;0.0;;',
                  'TextureFilename {', f'"{texture}";', '}', '}', '}']
    lines += ['}', '}']
    text(path, lines)


NON_BUS_TRANSIT_KEYS = ('train', 'subway', 'light_rail', 'tram', 'ferry', 'monorail')


def _is_non_bus_transit(tags):
    return any(tags.get(k) == 'yes' for k in NON_BUS_TRANSIT_KEYS)


def classify_bus_stop_node(tags, full=False):
    """Return (include, is_primary, dedup_radius_m) for an OSM node."""
    if tags.get('highway') == 'bus_stop':
        return True, True, 0.0
    if not full:
        return False, False, 0.0
    if tags.get('public_transport') in ('platform', 'stop_position') and tags.get('bus') in ('yes', 'designated'):
        return True, False, 6.0
    if (tags.get('amenity') == 'bus_station' and tags.get('bus') != 'no'
            and not _is_non_bus_transit(tags)):
        return True, False, 25.0
    return False, False, 0.0


def is_bus_platform_way(tags, full=False):
    """Return True if an OSM way represents a bus platform or bus station."""
    if not full:
        return False
    if tags.get('access') in ('no', 'private') and tags.get('bus') != 'designated':
        return False
    if _is_non_bus_transit(tags):
        return False
    if tags.get('highway') == 'bus_stop':
        return True
    if tags.get('public_transport') in ('platform', 'stop_position') and tags.get('bus') in ('yes', 'designated'):
        return True
    if tags.get('amenity') == 'bus_station' and tags.get('bus') != 'no':
        return True
    return False


def way_bus_stop_centroid(points):
    """Compute centroid (lat, lon) ignoring duplicate closing vertex on closed ways."""
    ring = points[:-1] if len(points) >= 4 and points[0] == points[-1] else points
    return (sum(p[0] for p in ring) / len(ring), sum(p[1] for p in ring) / len(ring))


class Source(osmium.SimpleHandler):
    def __init__(self, area, regional, full=False):
        super().__init__()
        self.selection = area
        self.regional = regional
        self.full = full
        self.roads=[]; self.buildings=[]; self.stops={}; self.coasts=[]; self.routes=[]
        self.osm_trees=[]; self.osm_lamps=[]; self.osm_signals=[]
        self.forest_polys=[]; self.beach_polys=[]

    def node(self, node):
        if not node.location.valid() or not self.selection.contains(node.lat, node.lon):
            return
        tags = node.tags
        include_stop, is_bus_stop, dedup_m = classify_bus_stop_node(tags, self.full)
        if include_stop:
            self.stops[node.id] = {'osm_id':node.id, 'lat':node.lat, 'lon':node.lon,
                                   'tags':dict(tags), 'primary_stop':is_bus_stop, 'dedup_m':dedup_m}
        elif tags.get('natural') == 'tree':
            self.osm_trees.append(self.selection.project(node.lat, node.lon))
        elif tags.get('highway') == 'street_lamp':
            self.osm_lamps.append(self.selection.project(node.lat, node.lon))
        elif tags.get('highway') == 'traffic_signals':
            self.osm_signals.append(self.selection.project(node.lat, node.lon))

    def way(self, way):
        tags = dict(way.tags)
        is_forest = (tags.get('natural') in ('wood', 'scrub')
                     or tags.get('landuse') in ('forest', 'grass', 'meadow', 'recreation_ground')
                     or tags.get('leisure') in ('park', 'garden'))
        is_beach = tags.get('natural') in ('beach', 'sand', 'shingle')
        is_bus_stop_way = is_bus_platform_way(tags, self.full)
        relevant = (tags.get('highway') in ROAD_TYPES or 'building' in tags
                    or tags.get('natural') == 'coastline' or is_forest or is_beach or is_bus_stop_way)
        if not relevant or not all(n.location.valid() for n in way.nodes):
            return
        points = [(n.lat, n.lon) for n in way.nodes]
        if is_bus_stop_way and len(points) >= 2:
            clat, clon = way_bus_stop_centroid(points)
            if self.selection.contains(clat, clon):
                dedup_m = 25.0 if tags.get('amenity') == 'bus_station' and tags.get('highway') != 'bus_stop' else 6.0
                self.stops[f'way:{way.id}'] = {'osm_id':way.id, 'osm_type':'way', 'lat':clat, 'lon':clon,
                                               'tags':tags, 'primary_stop':False, 'dedup_m':dedup_m}
        if tags.get('natural') == 'coastline':
            self.coasts.append([(n.ref, *self.selection.project(n.lat,n.lon)) for n in way.nodes])
        if not points:
            return
        overlaps = (self.selection.intersects(points) if self.regional
                    else any(self.selection.contains(*p) for p in points))
        if not overlaps:
            return
        item = {'id':way.id,'tags':tags,'points':[self.selection.project(*p) for p in points],
                'nodes':[n.ref for n in way.nodes]}
        if tags.get('highway') in ROAD_TYPES:
            self.roads.append(item)
        if 'building' in tags and tags['building'] not in ('no','construction'):
            self.buildings.append(item)
        if len(points) >= 4 and points[0] == points[-1]:
            if is_forest:
                self.forest_polys.append(item['points'])
            elif is_beach:
                self.beach_polys.append(item['points'])

    def relation(self, relation):
        if self.regional and not self.full:
            return
        if relation.tags.get('route') == 'bus' and (self.full or relation.tags.get('ref') in ('248M','249M')):
            self.routes.append({'osm_id':relation.id, 'tags':dict(relation.tags),
                                'members':[(m.type,m.ref,m.role) for m in relation.members]})


def island_ring(chains, centre):
    """Join directed OSM coastline ways; select the closed Tsing Yi island ring."""
    remaining = {i:chain for i,chain in enumerate(chains) if len(chain)>1}
    starts = defaultdict(list)
    for i,chain in remaining.items():
        starts[chain[0][0]].append(i)
    rings=[]
    while remaining:
        _, chain = remaining.popitem()
        chain = list(chain)
        while chain[-1][0] != chain[0][0]:
            matches=[i for i in starts.get(chain[-1][0],[]) if i in remaining]
            if not matches:
                break
            chain.extend(remaining.pop(matches[0])[1:])
        if chain[-1][0] == chain[0][0]:
            rings.append([(p[1],p[2]) for p in chain])
    matches=[p for p in rings if in_polygon(*centre,p)]
    if not matches:
        raise RuntimeError('A complete Tsing Yi coastline ring is required; source may be incomplete')
    return max(matches,key=len)


def coast_mask(chains, dem):
    """Use the land-left direction of OSM coastline ways, including open ends."""
    edges = [(ax, ay, bx, by) for chain in chains
             for (_, ax, ay), (_, bx, by) in zip(chain, chain[1:]) if ay != by]

    @lru_cache(maxsize=4096)
    def crossings(y):
        values = sorted(((bx-ax)*(y-ay)/(by-ay)+ax, by > ay)
                        for ax, ay, bx, by in edges if (ay > y) != (by > y))
        return tuple(x for x, _ in values), tuple(north for _, north in values)

    def on_land(x, y):
        positions, northbound = crossings(round(y, 6))
        index = bisect_right(positions, x)
        west_land = not northbound[index-1] if index else None
        east_land = northbound[index] if index < len(positions) else None
        if west_land == east_land or east_land is None:
            return west_land if west_land is not None else dem.at(x, y) > 0.
        if west_land is None:
            return east_land
        # Clipped coastline or inconsistent directions leave this interval
        # ambiguous. Use the terrain estimate only in that case.
        return dem.at(x, y) > 0.

    return on_land


class DEM:
    def __init__(self,path,unproject,*,dtm=None):
        self.unproject = unproject
        self.dtm = dtm
        with gzip.open(path,'rb') as f:
            self.data=f.read()
        self.n=math.isqrt(len(self.data)//2)
        if self.n*self.n*2 != len(self.data) or self.n not in (1201,3601):
            raise ValueError('Expected a 1 or 3 arcsecond HGT tile')

    def at(self,x,y):
        lat,lon=self.unproject(x,y)
        if self.dtm is not None:
            dh = self.dtm.sample_latlon(lat, lon)
            if dh is not None:
                return dh
        fx=max(0.,min(self.n-1.000001,(lon-114)*(self.n-1)))
        fy=max(0.,min(self.n-1.000001,(23-lat)*(self.n-1)))
        ix,iy=int(fx),int(fy); u,v=fx-ix,fy-iy
        values=[struct.unpack_from('>h',self.data,2*(row*self.n+col))[0]
                for row,col in ((iy,ix),(iy,ix+1),(iy+1,ix),(iy+1,ix+1))]
        if min(values) <= -32768:
            raise ValueError('DEM void in build area')
        return max(0.,(values[0]*(1-u)+values[1]*u)*(1-v)+(values[2]*(1-u)+values[3]*u)*v)


def road_profile(tags):
    try:
        lanes=max(0,min(8,int(tags.get('lanes','0'))))
    except ValueError:
        lanes=0
    oneway=tags.get('oneway') in ('yes','1','true','-1') or tags.get('junction') == 'roundabout'
    if not lanes:
        lanes=max(1,round(ROAD_TYPES[tags['highway']]/3.25))
        if oneway and tags['highway'] in ('service','residential'):
            lanes=1
    try:
        width=float(tags.get('width','').replace(' m',''))
    except ValueError:
        width=lanes*3.25+0.5
    width=round(max(3.5,min(30.,width)),1)
    forward=lanes if oneway else (lanes+1)//2
    try:
        if not oneway:
            forward=max(1,min(lanes-1,int(tags.get('lanes:forward',forward))))
    except ValueError:
        pass
    return width,lanes,forward,oneway


def spline_file(path,width,lanes,forward,oneway,*,v3=False,bridge=False,highway=''):
    half=width/2
    if not v3:
        lines=['[heightprofile]',-half,half,'0.08','0.08','', '[texture]','asphalt.bmp','',
               '[profile]',0,'[profilepnt]',-half,'0.08',0,'0.125',
               '[profilepnt]',half,'0.08',1,'0.125','']
    else:
        is_exp = highway in ('motorway','motorway_link','trunk','trunk_link')
        tex0 = 'asphalt.bmp'
        # Slot 0: carriageway asphalt (+[wet] for rain reflections in openOMSI 0.3.52)
        # Slot 1: HK brick sidewalk paving
        # Slot 2: concrete kerb / Jersey barrier / bridge box girder
        lines=['[heightprofile]',-half,half,'0.08','0.08','',
               '[texture]',tex0,'[wet]','',
               '[texture]','hk_sidewalk.bmp','',
               '[texture]','hk_concrete.bmp','',
               '[profile]',0,
               '[profilepnt]',-half,'0.08',0,'0.125',
               '[profilepnt]',half,'0.08',1,'0.125','']
        if bridge:
            # Solid concrete bridge deck parapet + fascia + closed underside box girder
            pw = 0.42
            ph = 1.12
            gd = -1.55
            for sign in (-1, 1):
                a, b = sign * half, sign * (half + pw)
                if sign > 0:
                    pts = [(a,'0.08',0.0),(a,f'{ph:.2f}',0.18),(b,f'{ph:.2f}',0.26),(b,f'{gd:.2f}',0.65)]
                else:
                    pts = [(b,f'{gd:.2f}',0.65),(b,f'{ph:.2f}',0.26),(a,f'{ph:.2f}',0.18),(a,'0.08',0.0)]
                lines += ['[profile]',2]
                for x,z,u in pts:
                    lines += ['[profilepnt]',f'{x:.3f}',z,f'{u:.3f}','0.125']
                lines += ['']
            # Underside soffit closing the box girder bottom (visible from underneath flyovers!)
            lines += ['[profile]',2,
                      '[profilepnt]',f'{half+pw:.3f}',f'{gd:.2f}',0.0,'0.125',
                      '[profilepnt]',f'{-(half+pw):.3f}',f'{gd:.2f}',1.0,'0.125','']
        elif is_exp:
            # Expressway marginal shoulder + concrete Jersey barrier + foundation skirt
            sh_w = 0.55
            for sign in (-1, 1):
                e0 = sign * half
                e1 = sign * (half + sh_w)
                e2 = sign * (half + sh_w + 0.16)
                e3 = sign * (half + sh_w + 0.46)
                if sign > 0:
                    pts = [(e0,'0.08',0.0),(e1,'0.08',0.12),(e2,'0.98',0.32),(e3,'0.98',0.42),(e3,'-0.65',0.75)]
                else:
                    pts = [(e3,'-0.65',0.75),(e3,'0.98',0.42),(e2,'0.98',0.32),(e1,'0.08',0.12),(e0,'0.08',0.0)]
                lines += ['[profile]',2]
                for x,z,u in pts:
                    lines += ['[profilepnt]',f'{x:.3f}',z,f'{u:.3f}','0.125']
                lines += ['']
        elif highway != 'service':
            # Urban road: raised granite kerbstone + tiled HK brick footpath + drop skirt
            kerb_w = 0.20
            sw_w = 1.45 if width >= 6.8 else 1.05
            for sign in (-1, 1):
                k0 = sign * half
                k1 = sign * (half + 0.04)
                k2 = sign * (half + kerb_w)
                s1 = sign * (half + kerb_w + sw_w)
                # Concrete kerbstone face & top edge
                if sign > 0:
                    kpts = [(k0,'0.08',0.0),(k1,'0.23',0.2),(k2,'0.23',0.4)]
                    spts = [(k2,'0.23',0.0),(s1,'0.23',sw_w/2.2)]
                    dpts = [(s1,'0.23',0.0),(s1,'-0.65',0.35)]
                else:
                    kpts = [(k2,'0.23',0.4),(k1,'0.23',0.2),(k0,'0.08',0.0)]
                    spts = [(s1,'0.23',sw_w/2.2),(k2,'0.23',0.0)]
                    dpts = [(s1,'-0.65',0.35),(s1,'0.23',0.0)]
                lines += ['[profile]',2]
                for x,z,u in kpts:
                    lines += ['[profilepnt]',f'{x:.3f}',z,f'{u:.3f}','0.18']
                lines += ['', '[profile]',1]
                for x,z,u in spts:
                    lines += ['[profilepnt]',f'{x:.3f}',z,f'{u:.3f}','0.42']
                lines += ['', '[profile]',2]
                for x,z,u in dpts:
                    lines += ['[profilepnt]',f'{x:.3f}',z,f'{u:.3f}','0.18']
                lines += ['']
        else:
            # Narrow service road: subtle concrete lip & drop skirt
            for sign in (-1, 1):
                e0, e1 = sign * half, sign * (half + 0.35)
                pts = [(e0,'0.08',0.0),(e1,'0.14',0.2),(e1,'-0.55',0.5)] if sign > 0 else [(e1,'-0.55',0.5),(e1,'0.14',0.2),(e0,'0.08',0.0)]
                lines += ['[profile]',2]
                for x,z,u in pts:
                    lines += ['[profilepnt]',f'{x:.3f}',z,f'{u:.3f}','0.18']
                lines += ['']
    lane_width=width/lanes
    for lane in range(lanes):
        # Along a forward OSM way the left side is negative spline x.
        direction=0 if oneway or lane<forward else 1
        lines += ['[path]',0,f'{-half+(lane+.5)*lane_width:.4f}','0.08',f'{lane_width:.4f}',direction,'']
    if lanes == 1 and not oneway:
        # Keep path 0 stable for existing schedules. Both directions share the
        # same narrow carriageway. Passing places still need manual authoring.
        lines += ['[path]',0,'0.0000','0.08',f'{lane_width:.4f}',1,'']
    text(path,lines)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2])
    parser.add_argument('--inputs',type=Path,help='Folder with hong-kong-latest.osm.pbf and N22E114.hgt.gz')
    parser.add_argument('--bounds',nargs=4,type=float,metavar=('WEST','SOUTH','EAST','NORTH'),
                        help='Build a separate region within the cached DEM tile')
    parser.add_argument('--region',help='Regional map suffix, using ASCII letters, digits and underscores')
    parser.add_argument('--full-hk',action='store_true',help='Build one Hong Kong-wide map from the administrative boundary and both Skadi tiles')
    parser.add_argument('--with-tunnels',action='store_true',help='Restore coordinate-matched tunnel=yes bores (land & subsea) inside --full-hk')
    parser.add_argument('--v3-visuals',action='store_true',help='Build HK v3 PBR materials, kerbs/sidewalks/viaducts, 12 facades+nightmaps, terrain splatting, native water & streetscape')
    parser.add_argument('--max-forest-trees',type=int,default=8500,help='Cap scattered forest/park trees for --v3-visuals')
    parser.add_argument('--dtm-dir',type=Path,help='Optional LandsD 5m DTM directory containing hk_dtm_5m.npy/.json (auto-used with --v3-visuals when present)')
    parser.add_argument('--official-data',type=Path,help='Optional work/hk-open-data directory with CSDI LandsD buildings, HyD lampposts, trees, gantries & CEDD piers (auto-used with --v3-visuals when present)')
    parser.add_argument('--asphalt-material',type=Path,help='Folder with asphalt.bmp, asphalt_normal_gl.png and asphalt_rough.png')
    args=parser.parse_args()
    root=args.root.resolve(); inputs=(args.inputs or root/'work'/'tsingyi-inputs').resolve()
    if (args.bounds is not None) != (args.region is not None):
        parser.error('--bounds and --region must be supplied together')
    full = args.full_hk
    if full and args.region is not None:
        parser.error('--full-hk cannot be combined with --bounds or --region')
    regional = args.bounds is not None or full
    bounds = args.bounds or TSING_YI_BOUNDS
    dem_paths = [inputs/'N22E114.hgt.gz']
    if full:
        from hong_kong_extent import BOUNDARY_FILE, DEM_FILES, Terrain, read_boundary
        boundary_path = inputs/BOUNDARY_FILE
        dem_paths = [inputs/name for name in DEM_FILES]
        for path in (boundary_path,*dem_paths):
            if not path.is_file():
                parser.error(f'Missing {path}; run Fetch-TsingYi.py --full-hk first')
        boundary,boundary_version = read_boundary(boundary_path)
        bounds = boundary.bounds
    area = Area(bounds)
    asset = ASSET
    label = 'Tsing Yi'
    if full:
        asset = FULL_ASSET
        label = 'Hong Kong'
        root = root/'work'/'hk-full'
    elif regional:
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_]{0,39}', args.region):
            parser.error('Invalid --region name')
        if not (114 <= area.west < area.east <= 115 and 22 <= area.south < area.north <= 23):
            parser.error('Bounds must be an ordered rectangle within the N22E114 terrain tile')
        asset = f'HK_Region_{args.region}'
        label = args.region.replace('_', ' ')
        root = root/'work'/'hk-regions'/asset
    project, unproject = area.project, area.unproject
    source_path=inputs/'hong-kong-latest.osm.pbf'
    for path in (source_path,*dem_paths):
        if not path.is_file():
            parser.error(f'Missing {path}; run Fetch-TsingYi.py first')
    spec=importlib.util.spec_from_file_location('geometry',Path(__file__).with_name('Convert-OsmToMap.py'))
    geometry=importlib.util.module_from_spec(spec); spec.loader.exec_module(geometry)
    print('Reading territory-wide OSM source ...',flush=True)
    dtm = None
    dtm_dir = args.dtm_dir or (Path(__file__).resolve().parents[2]/'work'/'landsd-dtm' if args.v3_visuals else None)
    if dtm_dir and (dtm_dir/'hk_dtm_5m.npy').is_file() and (dtm_dir/'hk_dtm_5m.json').is_file():
        from hk_dtm import LandsDDTM
        dtm = LandsDDTM(dtm_dir)
        print(f'Using official LandsD 5m bare-earth DTM from {dtm_dir}', flush=True)
    official_dir = args.official_data or (Path(__file__).resolve().parents[2]/'work'/'hk-open-data' if args.v3_visuals else None)
    if official_dir and not (official_dir/'csdi_buildings.jsonl').is_file():
        official_dir = None
    if official_dir:
        print(f'Using official HKSAR CSDI/HyD open data from {official_dir}', flush=True)
    source=Source(area,regional,full); source.apply_file(str(source_path),locations=True,idx='flex_mem')
    dem=Terrain(inputs,area,source.coasts,boundary,TILE,dtm=dtm) if full else DEM(dem_paths[0],unproject,dtm=dtm)
    coast=[] if regional else island_ring(source.coasts,project(22.345,114.100))
    print(f'{label}: {len(source.roads)} candidate road ways',flush=True)
    work=root/'work'; work.mkdir(parents=True,exist_ok=True)
    stage=Path(tempfile.mkdtemp(prefix='tsingyi-build-',dir=work))
    mapdir=stage/'maps'/asset; objects=stage/'Sceneryobjects'/asset
    models=objects/'model'; textures=objects/'texture'; splines=stage/'Splines'/asset
    for p in (mapdir/'TTData',models,textures,splines/'texture'):
        p.mkdir(parents=True,exist_ok=True)
    geometry.write_bmp(splines/'texture'/'asphalt.bmp',128,128,
                       lambda x,y:(75+(x*17+y*13)%15,76+(x*17+y*13)%15,77+(x*17+y*13)%15))
    if args.asphalt_material:
        for name in ('asphalt.bmp','asphalt_normal_gl.png','asphalt_rough.png'):
            for folder in (splines/'texture',textures):
                shutil.copyfile(args.asphalt_material/name,folder/name)
    geometry.write_bmp(textures/'grass.bmp',128,128,lambda x,y:(48+(x*7+y*13)%20,77+(x*7+y*13)%24,38+(x*7+y*13)%16))
    geometry.write_bmp(textures/'grass_detail.bmp',64,64,lambda x,y:(100+(x*11+y*17)%25,110+(x*11+y*17)%25,95+(x*11+y*17)%25))
    # Seed the existing procedural texture helper consistently across Python processes.
    for name in ('residential','glass','retail','concrete'):
        def facade(x,y,kind=name):
            noise=(x*37+y*19)%13-6
            window=6<x%24<19 and 6<y%24<20
            if kind=='glass':
                return (64+noise,91+noise,110+noise) if window else (150,156,160)
            if kind=='concrete': return (155+noise,155+noise,151+noise)
            if window: return (60+noise,74+noise,87+noise)
            return (196+noise,187+noise,172+noise)
        geometry.write_bmp(textures/f'facade_{name}.bmp',128,128,facade)
    tiles={}; nextid=1; road_segments=[]; profiles={}; diagnostics=[]
    # Include hills and sea between roads, not just cells with placed objects.
    # Give regional selections a tile of terrain around their clipped roads.
    if full:
        for key in dem.tiles():
            tiles[key]={'roads':[],'objects':[],'buildings':defaultdict(list)}
    else:
        padding = int(regional)
        for tx in range(1-padding,math.ceil(area.xmax/TILE)+padding):
            for ty in range(1-padding,math.ceil(area.ymax/TILE)+padding):
                tiles[(tx,ty)]={'roads':[],'objects':[],'buildings':defaultdict(list)}
    def tile_for(x,y):
        key=(math.floor(x/TILE),math.floor(y/TILE))
        return key,tiles.setdefault(key,{'roads':[],'objects':[],'buildings':defaultdict(list)})
    def object_at(x,y,z,file,labels=(),heading=0.):
        nonlocal nextid
        key,tile=tile_for(x,y); oid=nextid; nextid+=1
        tile['objects'].append({'id':oid,'file':file,'x':x-key[0]*TILE,'y':y-key[1]*TILE,
                                'z':z,'labels':list(labels),'heading':heading})
        return oid,key
    # Coastal polygon edges are indexed per 300m cell, avoiding a full polygon scan
    # for every DEM vertex. This preserves the same classification at tile borders.
    coast_rows={}
    def land_row(y):
        key=round(y,6)
        if key not in coast_rows:
            intersections=[]
            ax,ay=coast[-1]
            for bx,by in coast:
                if (ay>y)!=(by>y):
                    intersections.append((bx-ax)*(y-ay)/(by-ay)+ax)
                ax,ay=bx,by
            coast_rows[key]=sorted(intersections)
        return coast_rows[key]
    if full:
        on_land = dem.land
    else:
        on_land = coast_mask(source.coasts, dem) if regional else lambda x,y: in_polygon(x,y,coast)
    def terrain_height(x,y):
        land=on_land(x,y) if regional else bisect_right(land_row(y),x)%2 == 1
        return dem.at(x,y) if land else -2.

    def selected_segment(a,b,is_bridge):
        if full:
            if dem.inside((a[0]+b[0])/2,(a[1]+b[1])/2):
                return a,b
            return None
        if regional:
            return geometry.clip_segment(a,b,TILE,area.xmax,(TILE,area.ymax))
        mid=((a[0]+b[0])/2,(a[1]+b[1])/2)
        if area.contains(*unproject(*mid)) and (is_bridge or on_land(*mid)):
            return a,b

    # Surface DEMs include roofs and vegetation rather than surveyed road
    # grades. Average upper/lower 8.5% Lipschitz envelopes on the road graph
    # to smooth heights while preserving common elevations at shared nodes.
    graph=defaultdict(list); initial={}; bridge_nodes=set()
    for way in source.roads:
        tags=way['tags']
        tunnel_val = tags.get('tunnel')
        if tunnel_val not in (None, 'no') and not (full and tunnel_val in ('building_passage', 'covered')):
            continue
        if tags.get('access') in ('no','private') and tags.get('bus') not in ('yes','designated'): continue
        is_bridge=tags.get('bridge') not in (None,'no')
        for (ax,ay),(bx,by) in zip(way['points'],way['points'][1:]):
            if selected_segment((ax,ay),(bx,by),is_bridge) is None: continue
            a=(round(ax,6),round(ay,6)); b=(round(bx,6),round(by,6))
            distance=math.dist(a,b)
            if distance<.01: continue
            graph[a].append((b,distance*.085)); graph[b].append((a,distance*.085))
            if is_bridge: bridge_nodes.update((a,b))
    for x,y in graph:
        if dtm is not None:
            initial[(x,y)]=statistics.median(dem.at(x+dx,y+dy) for dx in (-8.,0.,8.) for dy in (-8.,0.,8.))+.12
            if (x,y) in bridge_nodes:
                over_sea = not on_land(x,y)
                initial[(x,y)]=max(initial[(x,y)]+(12.0 if over_sea else 6.2), 14.0 if over_sea else 8.2)
        else:
            initial[(x,y)]=statistics.median(dem.at(x+dx,y+dy) for dx in (-25.,0.,25.) for dy in (-25.,0.,25.))+.12
            if (x,y) in bridge_nodes: initial[(x,y)]=max(initial[(x,y)]+3.,12.)
    # DEM noise and abrupt changes in OSM vertex spacing can still force a
    # full grade-cap reversal between adjacent short splines. Low-pass the
    # target elevations over connected road nodes before applying the hard
    # grade envelope; this preserves shared junction heights and the cap.
    smoothed=dict(initial)
    for _ in range(32):
        updated={}
        for point,height in smoothed.items():
            neighbors=graph[point]
            if not neighbors:
                updated[point]=height
                continue
            weights=[1/max(distance,5.) for _,distance in neighbors]
            mean=sum(smoothed[other]*weight for (other,_),weight in zip(neighbors,weights))/sum(weights)
            updated[point]=height*.65+mean*.35
        smoothed=updated
    initial=smoothed
    def envelope(sign):
        distances={p:sign*z for p,z in initial.items()}
        queue=[(z,p) for p,z in distances.items()]; heapq.heapify(queue)
        while queue:
            z,p=heapq.heappop(queue)
            if z>distances[p]: continue
            for q,cost in graph[p]:
                candidate=z+cost
                if candidate<distances[q]:
                    distances[q]=candidate; heapq.heappush(queue,(candidate,q))
        return distances
    upper=envelope(1); lower=envelope(-1)
    # The negative-seed search returns the negated lower estimate. Restore
    # its sign before averaging so a level road retains its DEM elevation.
    road_heights={p:(upper[p]-lower[p])/2 for p in initial}

    # Native road splines are linked only within their real OSM way, including
    # across tile boundaries. Unrelated streets never receive arbitrary links.
    retained_ways=set(); elevated=0; tunnel_count=0
    for way in sorted(source.roads,key=lambda w:w['id']):
        tags=way['tags']; pts=way['points']
        if tags.get('access') in ('no','private') and tags.get('bus') not in ('yes','designated'):
            continue
        if tags.get('oneway') == '-1':
            pts=list(reversed(pts))
        width,lanes,forward,oneway=road_profile(tags)
        is_bridge=tags.get('bridge') not in (None,'no')
        hw_tag=tags.get('highway','')
        if args.v3_visuals:
            if is_bridge:
                name=f'road_{width:.1f}_{lanes}_{forward}_{int(oneway)}_br.sli'
                profiles[name]=(width,lanes,forward,oneway,True,True,hw_tag)
            elif hw_tag in ('motorway','motorway_link','trunk','trunk_link'):
                name=f'road_{width:.1f}_{lanes}_{forward}_{int(oneway)}_ex.sli'
                profiles[name]=(width,lanes,forward,oneway,True,False,hw_tag)
            elif hw_tag == 'service':
                name=f'road_{width:.1f}_{lanes}_{forward}_{int(oneway)}_sv.sli'
                profiles[name]=(width,lanes,forward,oneway,True,False,hw_tag)
            else:
                name=f'road_{width:.1f}_{lanes}_{forward}_{int(oneway)}.sli'
                profiles[name]=(width,lanes,forward,oneway,True,False,hw_tag)
        else:
            name=f'road_{width:.1f}_{lanes}_{forward}_{int(oneway)}.sli'
            profiles[name]=(width,lanes,forward,oneway,False,False,hw_tag)
        segments=[]
        tunnel_val=tags.get('tunnel')
        is_tunnel=tunnel_val not in (None,'no')
        is_passage=full and tunnel_val in ('building_passage','covered')
        if is_tunnel and not is_passage:
            tunnel_count+=1
            # True enclosed tunnel=yes bores are handled by build_tunnels.py with
            # coordinate-matched dipped profiles, linings, and seabed checks.
            diagnostics.append({'osm_way':way['id'],'issue':'tunnel_not_generated','name':tags.get('name:en',tags.get('name',''))})
            continue
        # Bridge decks need surveyed profiles. An estimated level is explicitly
        # recorded; it cannot be mistaken for DEM-derived bridge geometry.
        min_piece = 0.025 if full else 0.15
        for original_a,original_b in zip(pts,pts[1:]):
            selected=selected_segment(original_a,original_b,is_bridge)
            if selected is None or math.dist(*selected)<min_piece:
                continue
            (ax,ay),(bx,by)=selected
            za=road_heights[tuple(round(v,6) for v in original_a)]
            zb=road_heights[tuple(round(v,6) for v in original_b)]
            original_length=math.dist(original_a,original_b)
            pieces=[]
            for tx in range(math.floor(min(ax,bx)/TILE),math.floor(max(ax,bx)/TILE)+1):
                for ty in range(math.floor(min(ay,by)/TILE),math.floor(max(ay,by)/TILE)+1):
                    seg=geometry.clip_segment((ax-tx*TILE,ay-ty*TILE),(bx-tx*TILE,by-ty*TILE),0.,TILE)
                    if seg is None: continue
                    (x0,y0),(x1,y1)=seg; length=math.hypot(x1-x0,y1-y0)
                    if length<min_piece: continue
                    gx,gy=tx*TILE+x0,ty*TILE+y0
                    t0=math.dist((gx,gy),original_a)/original_length
                    t1=math.dist((tx*TILE+x1,ty*TILE+y1),original_a)/original_length
                    z0=za+(zb-za)*t0; z1=za+(zb-za)*t1
                    road={'id':nextid,'prev':0,'next':0,'file':f'Splines\\{asset}\\{name}',
                          'x':x0,'y':y0,'z':z0,'heading':math.degrees(math.atan2(x1-x0,y1-y0))%360,
                          'length':length,'grade':max(-8.5,min(8.5,(z1-z0)/length*100)) if full else (z1-z0)/length*100,'tile':(tx,ty),'end':(tx*TILE+x1,ty*TILE+y1),
                          'start':(gx,gy),'osm_way':way['id'],'name':tags.get('name:en',tags.get('name','')),
                          'bridge':is_bridge,'passage':is_passage,'width':width,'z1':z1,'highway':hw_tag}
                    nextid+=1
                    _,tile=tile_for(gx+(x1-x0)/2,gy+(y1-y0)/2)
                    tile['roads'].append(road); pieces.append((t0,road)); road_segments.append(road)
                    retained_ways.add(way['id'])
            if regional:
                pieces.sort(key=lambda piece:piece[0])
            segments.extend(road for _,road in pieces)
        for before,after in zip(segments,segments[1:]):
            if math.dist(before['end'],after['start'])<.02:
                before['next']=after['id']; after['prev']=before['id']
        if is_bridge and segments:
            elevated+=1
            diagnostics.append({'osm_way':way['id'],'issue':'bridge_height_estimated','name':tags.get('name:en',tags.get('name',''))})
    if full and args.with_tunnels and args.v3_visuals:
        # Ensure standard tunnel bore lane profiles always exist even when surface roads use _ex.sli
        for w, ln in ((3.8, 1), (7.0, 2), (10.2, 3), (13.5, 4)):
            pname = f'road_{w:.1f}_{ln}_{ln}_1.sli'
            profiles.setdefault(pname, (w, ln, ln, True, True, False, 'service'))
    for name,prof in profiles.items():
        w,ln,fw,ow,use_v3,is_br,hw_t=prof
        spline_file(splines/name,w,ln,fw,ow,v3=use_v3,bridge=is_br,highway=hw_t)
    # Compute texture offset phase in memory (avoids re-reading 17k UTF-16 tiles later).
    by_road_id = {r['id']: r for r in road_segments}
    for r in road_segments:
        if r['prev']:
            continue
        phase = 0.0
        cur = r
        while cur:
            cur['texture_offset'] = phase
            phase += cur['length']
            nxt = cur['next']
            cur = by_road_id.get(nxt) if nxt else None
    passage_ways = len({r['osm_way'] for r in road_segments if r.get('passage')})
    print(f'Roads: {len(road_segments)} segments from {len(retained_ways)} ways (passages: {passage_ways} ways)',flush=True)
    if not road_segments: raise RuntimeError('No roads generated')
    # Fit terrain to each ground-level carriageway, fading over a 4 m verge.
    # Leave land/seabed below bridges at its original elevation.
    road_cells=defaultdict(list)
    for r in road_segments:
        if r['bridge']: continue
        radius=r['width']/2+4.
        for cx in range(math.floor((min(r['start'][0],r['end'][0])-radius)/50),math.floor((max(r['start'][0],r['end'][0])+radius)/50)+1):
            for cy in range(math.floor((min(r['start'][1],r['end'][1])-radius)/50),math.floor((max(r['start'][1],r['end'][1])+radius)/50)+1):
                road_cells[(cx,cy)].append(r)
    def road_surface(x,y):
        best=None
        for r in road_cells.get((math.floor(x/50),math.floor(y/50)),()):
            ax,ay=r['start']; bx,by=r['end']; dx=bx-ax; dy=by-ay
            t=max(0.,min(1.,((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy)))
            distance=math.hypot(x-ax-t*dx,y-ay-t*dy)
            edge=max(0.,distance-r['width']/2)
            if edge<4. and (best is None or distance<best[0]):
                best=(distance,edge,r['z']+(r['z1']-r['z'])*t)
        return best
    unmodified_terrain=terrain_height
    def terrain_height(x,y):
        raw=unmodified_terrain(x,y); hit=road_surface(x,y)
        if hit:
            blend=1.-hit[1]/4.
            return raw*(1.-blend)+(hit[2]-.08)*blend
        return raw

    # Buildings may cross tile edges; retaining the complete footprint avoids
    # deleting every building that happens to straddle an artificial tile grid.
    building_count=0
    cleared_passage_podiums=0
    passage_cells=defaultdict(list)
    if args.v3_visuals:
        from hk_buildings import build_building_geometry, classify_building_facade, write_tile_buildings
        from shapely.geometry import Polygon as _ShPoly, LineString as _ShLine
        for r in road_segments:
            if r.get('passage'):
                pp = _ShLine([r['start'], r['end']]).buffer(r['width']/2+0.5, cap_style=2)
                pz = max(r['z'], r['z1'])+5.5
                minx, miny, maxx, maxy = pp.bounds
                for bx in range(math.floor(minx/50), math.floor(maxx/50)+1):
                    for by in range(math.floor(miny/50), math.floor(maxy/50)+1):
                        passage_cells[(bx,by)].append((pp, pz))
    landsd_buildings = []
    hyd_lamps = None; hyd_trees = None; hyd_gantries = None; cedd_piers = None
    if args.v3_visuals and official_dir:
        from hk_open_data import (
            classify_landsd_building, load_cedd_piers, load_hyd_gantries,
            load_hyd_lampposts, load_hyd_trees, load_landsd_buildings,
        )
        landsd_buildings = load_landsd_buildings(official_dir, area)
        hyd_lamps = load_hyd_lampposts(official_dir, area)
        hyd_trees = load_hyd_trees(official_dir, area)
        hyd_gantries = load_hyd_gantries(official_dir, area)
        cedd_piers = load_cedd_piers(official_dir, area)
        print(f'Loaded official layers: {len(landsd_buildings)} LandsD buildings, '
              f'{len(hyd_lamps)} HyD lamps, {len(hyd_trees)} HyD trees, '
              f'{len(hyd_gantries)} HyD gantries, {len(cedd_piers)} CEDD piers', flush=True)
    active_buildings = landsd_buildings if landsd_buildings else source.buildings
    for b_idx, building in enumerate(active_buildings, 1):
        if b_idx % 25000 == 0:
            print(f'  processed {b_idx}/{len(active_buildings)} buildings ...', flush=True)
        pts=building['points']; cx=sum(p[0] for p in pts)/len(pts); cy=sum(p[1] for p in pts)/len(pts)
        if full and not dem.inside(cx,cy): continue
        if regional and not area.contains(*unproject(cx,cy)): continue
        is_csdi = building.get('source') == 'landsd_csdi'
        barea=building['area'] if is_csdi else geometry.polygon_area(pts)
        if not on_land(cx,cy) or barea<9: continue
        if is_csdi:
            height = building['height']
            dtm_z = min(dem.at(x,y) for x,y in pts)
            bh = building.get('base_h')
            # Keep surveyed TopHeight while anchoring BaseHeight safely into sloped terrain
            if bh is not None and abs(bh - dtm_z) <= 18.0:
                z = min(dtm_z, bh)
                height = max(2.8, (bh + height) - z)
            else:
                z = dtm_z
        else:
            tags=building['tags']; height=10.
            try:
                height=float(tags['height'].replace(' m','')) if 'height' in tags else float(tags.get('building:levels',3))*3.2
            except ValueError: pass
            height=max(3.,min(500.,height))
            z=min(dem.at(x,y) for x,y in pts)
        key,tile=tile_for(cx,cy)
        local=[(x-key[0]*TILE,y-key[1]*TILE) for x,y in pts]
        if args.v3_visuals:
            # Clear building podium bases intersecting building_passage roads via 50m spatial index
            if passage_cells:
                xs_b = [p[0] for p in pts]; ys_b = [p[1] for p in pts]
                candidates = []
                seen_pp = set()
                for bx in range(math.floor(min(xs_b)/50), math.floor(max(xs_b)/50)+1):
                    for by in range(math.floor(min(ys_b)/50), math.floor(max(ys_b)/50)+1):
                        for item in passage_cells.get((bx,by), ()):
                            if id(item) not in seen_pp:
                                seen_pp.add(id(item))
                                candidates.append(item)
                if candidates:
                    bp=_ShPoly(pts)
                    if not bp.is_valid:
                        bp=bp.buffer(0)
                    for pp, pz in candidates:
                        if bp.intersects(pp) and bp.intersection(pp).area > 0.1 and z < pz:
                            delta = pz - z
                            z = pz
                            height = max(2.5, height - delta)
                            cleared_passage_podiums += 1
                            break
            if is_csdi:
                wall_tex, add_podium = classify_landsd_building(
                    building.get('block_type'), building.get('name_en'), height, barea, building['id']
                )
            else:
                wall_tex, add_podium = classify_building_facade(building['tags'], height, barea, building['id'])
            geom = build_building_geometry(local, z, height, wall_tex, add_podium)
            if not geom: continue
            for tex_name, parts in geom.items():
                tile['buildings'][tex_name].extend(parts)
            building_count+=1
        else:
            vertices,triangles=geometry.building_footprint_mesh(local,height)
            if not triangles: continue
            vertices=[(v[0],v[1],v[2]+z,*v[3:]) for v in vertices]
            _,texture=geometry.BUILDING_MATERIALS.get(building['tags'].get('building'),geometry.DEFAULT_BUILDING_MATERIAL)
            tile['buildings'][texture].append((vertices,triangles))
            building_count+=1
    for key,tile in list(tiles.items()):
        if args.v3_visuals:
            if tile['buildings']:
                filename = write_tile_buildings(objects, models, key, label, tile['buildings'])
                tile['buildings'].clear()
                if filename:
                    object_at(key[0]*TILE+.001,key[1]*TILE+.001,0,f'Sceneryobjects\\{asset}\\{filename}')
                    tile['objects'][-1]['x']=tile['objects'][-1]['y']=0.
        else:
            sco=['[friendlyname]',f'{label} buildings {key[0]} {key[1]}','[groups]',2,'Hong Kong',label,'[absheight]']
            for i,(texture,parts) in enumerate(sorted(tile['buildings'].items())):
                vertices=[]; triangles=[]
                for verts,tris in parts:
                    offset=len(vertices); vertices.extend(verts)
                    triangles.extend((a+offset,c+offset,b+offset) for a,b,c in tris)
                filename=f'buildings_{key[0]}_{key[1]}_{i}.x'
                mesh(models/filename,vertices,triangles,texture)
                sco+=['[mesh]',f'model\\{filename}','[collision_mesh]',f'model\\{filename}']
            if tile['buildings']:
                filename=f'buildings_{key[0]}_{key[1]}.sco'; text(objects/filename,sco)
                object_at(key[0]*TILE+.001,key[1]*TILE+.001,0,f'Sceneryobjects\\{asset}\\{filename}')
                tile['objects'][-1]['x']=tile['objects'][-1]['y']=0.
    if full and passage_ways and not args.v3_visuals:
        from build_tunnels import clear_overlapping_podiums
        passage_roads = [
            dict(a=(*r['start'], r['z']), b=(*r['end'], r['z1']),
                 dx=math.sin(math.radians(r['heading'])), dy=math.cos(math.radians(r['heading'])),
                 grade=r['grade']/100, left=-r['width']/2, right=r['width']/2)
            for r in road_segments if r.get('passage')
        ]
        cleared_passage_podiums = len(clear_overlapping_podiums(objects, passage_roads, text))
    if cleared_passage_podiums:
        print(f'Cleared {cleared_passage_podiums} building podiums over {passage_ways} building_passage ways', flush=True)

    # A visible custom pole is also a native bus-stop object. Use English names
    # in legacy ANSI TTData; preserve original Chinese names in UTF-8 source data.
    verts,tris,_=geometry.building_box_mesh(.12,.12,2.8)
    sign_v,sign_t,_=geometry.building_box_mesh(.5,.12,.6)
    offset=len(verts); verts += [(x,y,z+2.2) for x,y,z in sign_v]
    tris += [(a+offset,b+offset,c+offset) for a,b,c in sign_t]
    mesh(models/'bus_stop.x',verts,[(a,c,b) for a,b,c in tris])
    text(objects/'bus_stop.sco',['[friendlyname]',f'{label} Bus Stop','[groups]',2,'Hong Kong',label,
                            '[absheight]','[busstop]','[mesh]','model\\bus_stop.x'])
    stop_records=[]; stop_ids={}; primary_grid=defaultdict(list); pt_added=0
    ordered_stops = sorted(
        source.stops.items(),
        key=lambda kv: (0 if kv[1].get('primary_stop', True) else 1,
                        0 if kv[1].get('dedup_m', 6.0) <= 6.0 else 1,
                        str(kv[0])),
    )
    for sid,stop in ordered_stops:
        if not stop.get('primary_stop', True):
            continue
        px,py=project(stop['lat'],stop['lon'])
        primary_grid[(math.floor(px/20),math.floor(py/20))].append((px,py))
    for sid,stop in ordered_stops:
        x,y=project(stop['lat'],stop['lon'])
        if full and not dem.inside(x,y): continue
        if not on_land(x,y): continue
        if not stop.get('primary_stop', True):
            dedup_m = float(stop.get('dedup_m', 6.0))
            cell_r = max(1, math.ceil(dedup_m / 20.0))
            gx,gy=math.floor(x/20),math.floor(y/20)
            if any(math.hypot(x-px,y-py) <= dedup_m
                   for dx in range(-cell_r, cell_r+1) for dy in range(-cell_r, cell_r+1)
                   for px,py in primary_grid.get((gx+dx,gy+dy),())):
                continue
            pt_added+=1
            primary_grid[(gx,gy)].append((x,y))
        name=stop['tags'].get('name:en') or stop['tags'].get('ref') or f'{label} stop {sid}'
        name=name.encode('ascii','replace').decode()
        surface=road_surface(x,y)
        z=surface[2] if surface else terrain_height(x,y)
        oid,key=object_at(x,y,z,f'Sceneryobjects\\{asset}\\bus_stop.sco',[name,'30','0','0'])
        stop_ids[sid]=oid; stop_records.append({**stop,'name':name,'x':x,'y':y,'object_id':oid,'tile':key})
    if full and pt_added:
        print(f'Recovered {pt_added} additional public_transport/bus_station stops', flush=True)

    # Place spawn points on actual road centre lines near useful local landmarks.
    # Full vehicle-width clearance remains an editor/in-game check.
    mesh(models/'spawn.x',[(0,0,0),(.01,0,0),(0,.01,0)],[(0,2,1)])
    text(objects/'spawn.sco',['[friendlyname]',f'{label} Entry Point','[groups]',2,'Hong Kong',label,
                            '[absheight]','[entrypoint]','[onlyeditor]','[mesh]','model\\spawn.x'])
    entries=[]
    landmarks=[('Tsing Yi Station',22.3586,114.1074),('Cheung On',22.3616,114.1035),
               ('Cheung Hong',22.3501,114.0996),('Tsing Yi Estate',22.3477,114.1053),
               ('Tsing Yi South',22.335,114.107),('Tsing Yi West',22.349,114.084)]
    candidates=[r for r in road_segments if not r['bridge'] and r['length']>=12 and r['width']>=6 and abs(r['grade'])<12]
    if full:
        landmarks=FULL_SPAWNS
    elif regional:
        midpoint=unproject((TILE+area.xmax)/2,(TILE+area.ymax)/2)
        landmarks=[(f'{label} road spawn',*midpoint)]
    if not candidates:
        raise ValueError('Selection has no suitable ground-level road for a bus spawn')
    if full:
        # Give roads and land a tile of coastline and junction context.
        footprints = set(tiles)
        for tx,ty in footprints:
            for dx,dy in ((-1,0),(1,0),(0,-1),(0,1)):
                tiles.setdefault((tx+dx,ty+dy),{'roads':[],'objects':[],'buildings':defaultdict(list)})
    for name,lat,lon in landmarks:
        px,py=project(lat,lon)
        road=min(candidates,key=lambda r:math.dist((px,py),r['start']))
        x=(road['start'][0]+road['end'][0])/2; y=(road['start'][1]+road['end'][1])/2
        z=(road['z']+road['z1'])/2+.15
        oid,key=object_at(x,y,z,f'Sceneryobjects\\{asset}\\spawn.sco',[name],road['heading'])
        entries.append((name,oid,key,road['heading']))

    # Ocean is an explicit horizontal mesh. Seabed terrain is below it, using
    # the actual OSM coastline rather than turning the whole rectangle into grass.
    def write_water(stem):
        filename=f'{stem}.x'
        mesh(models/filename,[(0,0,-.4),(TILE,0,-.4),(TILE,TILE,-.4),(0,TILE,-.4)],[(0,2,1),(0,3,2)])
        # A project-authored blue material; no water simulation is claimed.
        p=models/filename
        data=p.read_text(); data=data.replace('\r','')
        # Insert a material inside Mesh, retaining the root transform frame.
        data=data.rsplit('}',2)[0]+'MeshMaterialList {\n1;\n2;\n0,0;;\nMaterial {\n0.08;0.29;0.39;1.0;;\n16.0;\n0.15;0.15;0.15;;\n0.0;0.0;0.0;;\n}\n}\n}\n}\n'
        p.write_text(data,encoding='ascii')
        sco=f'{stem}.sco'
        text(objects/sco,['[friendlyname]',f'{label} Water','[groups]',2,'Hong Kong',label,
                          '[absheight]','[nocollision]','[mesh]',f'model\\{filename}'])
        return sco
    if args.v3_visuals:
        from hk_materials import build_all_materials
        from hk_streetscape import author_streetscape_assets, place_streetscape
        from hk_terrain_paint import groundtex_cfg_lines, paint_terrain_and_water
        print('Building v3 CC0-backed PBR materials, facades & nightmaps ...', flush=True)
        v3_mat_info = build_all_materials(stage, asset, set(profiles), r'road_([\d.]+)_(\d+)_(\d+)_[01]\.sli')
        # Rewrite each v3 .sli texture slot 0 to its full-1K marked asphalt texture when generated
        for pname in profiles:
            base_stem = pname.replace('_br.sli','.sli').replace('_ex.sli','.sli').replace('_sv.sli','.sli')
            marked_name = Path(base_stem).stem + '_marked.bmp'
            if (splines/'texture'/marked_name).is_file():
                sp = splines/pname
                slines = sp.read_text(encoding='ascii').splitlines()
                idx_t = slines.index('[texture]') + 1
                slines[idx_t] = marked_name
                sp.write_bytes(('\r\n'.join(slines)+'\r\n').encode('ascii'))
        print('Authoring and placing HK v3 streetscape, trees, shelters & bridge piers ...', flush=True)
        author_streetscape_assets(stage, asset, label)
        # Re-add terrain tiles touched by streetscape before writing
        street_stats = place_streetscape(
            road_segments, stop_records,
            source.osm_trees, source.osm_lamps, source.osm_signals, source.forest_polys,
            terrain_height, object_at, asset,
            max_forest_trees=args.max_forest_trees,
            hyd_lamps=hyd_lamps, hyd_trees=hyd_trees,
            hyd_gantries=hyd_gantries, cedd_piers=cedd_piers,
        )
        print(f'Streetscape placed: {street_stats}', flush=True)
    else:
        shared_water=write_water('water') if full else None
        for key,tile in list(tiles.items()):
            sco=shared_water or write_water(f'water_{key[0]}_{key[1]}')
            object_at(key[0]*TILE+.001,key[1]*TILE+.001,0,f'Sceneryobjects\\{asset}\\{sco}')
            tile['objects'][-1]['x']=tile['objects'][-1]['y']=0.
    order=sorted(tiles); indices={key:i for i,key in enumerate(order)}
    print(f'Writing {len(order)} tiles, {building_count} buildings, {len(stop_records)} stops ...',flush=True)
    for number,key in enumerate(order,1):
        tile=tiles[key]; lines=['[version]',14,'[terrain]','','[variable_terrain]','']
        for r in tile['roads']:
            # Matches stock OMSI v14 [spline] field count: final value is texture
            # offset, not delta-height. Height comes from the two grade fields.
            lines+=['[spline]',0,r['file'],r['id'],r['prev'],r['next'],
                    f"{r['x']:.6f}",f"{r['z']:.6f}",f"{r['y']:.6f}",f"{r['heading']:.6f}",
                    f"{r['length']:.6f}",0,f"{r['grade']:.6f}",f"{r['grade']:.6f}",0,0,0,0,
                    f"{r.get('texture_offset',0.):.6f}",'']
        for o in tile['objects']:
            lines+=['[object]',0,o['file'],o['id'],f"{o['x']:.5f}",f"{o['y']:.5f}",f"{o['z']:.5f}",
                    f"{o['heading']:.6f}",0,0,len(o['labels']),*o['labels'],'']
        text(mapdir/f'tile_{key[0]}_{key[1]}.map',lines,'utf-16')
        if full:
            terrain=struct.pack('<I',60)+dem.lattice(*key)
            if number%1000==0:
                print(f'  {number}/{len(order)} tiles',flush=True)
        else:
            heights=[terrain_height(key[0]*TILE+i*5.,key[1]*TILE+j*5.) for j in range(61) for i in range(61)]
            terrain=struct.pack('<I3721f',60,*heights)
        (mapdir/f'tile_{key[0]}_{key[1]}.map.terrain').write_bytes(terrain)
    if args.v3_visuals:
        roads_by_tile=defaultdict(list)
        for r in road_segments:
            roads_by_tile[r['tile']].append(r)
        print('Painting multi-layer PBR terrain masks & native .map.water ...', flush=True)
        paint_stats = paint_terrain_and_water(
            mapdir, order, roads_by_tile,
            [b['points'] for b in active_buildings],
            source.forest_polys, source.beach_polys,
            water_level=-0.4,
        )
        print(f'Terrain paint & water: {paint_stats}', flush=True)
    gl=['[name]',asset,'[friendlyname]',f'{label} 1:1 - development','[description]',
        f'Real OSM road and building foundation. Free-drive development map; see {"README.md" if regional else "TSING_YI.md"}.','[end]',
        '[version]',14,'[NextIDCode]',nextid,'[LHT]',
        '[moneysystem]','Money\\DM\\DM.cfg','[ticketpack]','TicketPacks\\Berlin_1\\Berlin_1.otp',
        '[years]',1988,2099,'[standarddepot]',f'{label} Test']
    if args.v3_visuals:
        gl += groundtex_cfg_lines(asset)
    else:
        gl += ['[groundtex]',f'Sceneryobjects\\{asset}\\texture\\grass.bmp',f'Sceneryobjects\\{asset}\\texture\\grass_detail.bmp',0,1,60]
    gl += ['[entrypoints]',len(entries)]
    for name,oid,key,heading in entries:
        tile=tiles[key]; index=next(i for i,o in enumerate(tile['objects']) if o['id']==oid); obj=tile['objects'][index]
        angle=math.radians(heading)/2
        gl += [index,oid,0,f"{obj['x']:.5f}",f"{obj['z']:.5f}",f"{obj['y']:.5f}",
               0,f'{math.sin(angle):.6f}',0,f'{math.cos(angle):.6f}',indices[key],name]
    spawn_id=entries[0][1]; spawn_key=entries[0][2]
    spawn_obj=next(o for o in tiles[spawn_key]['objects'] if o['id']==spawn_id)
    gl+=['[mapcam]',spawn_key[0],spawn_key[1],spawn_obj['x'],spawn_obj['z']+12,
         spawn_obj['y'],spawn_obj['heading'],-25,80]
    for tx,ty in order: gl+=['[map]',tx,ty,f'tile_{tx}_{ty}.map']
    text(mapdir/'global.cfg',gl,'utf-16')
    text(mapdir/'drivers.txt',['humans\\axyz\\man01.hum'])
    text(mapdir/'ailists.cfg',['[aigroup_2]','NormalCars','','[end]'])
    busstops=['Time Table BusStopList File','']
    for st in stop_records:
        busstops+=['[busstop]',st['name'],indices[st['tile']],st['object_id'],'30.0',0,0,'']
    text(mapdir/'TTData'/'Busstops.cfg',busstops)
    # Publish exact OSM route memberships as authoring references. Do not create
    # plausible-looking .ttl/.ttp service schedules without road-track validation.
    route_refs=[]
    for r in source.routes:
        members=[{'osm_node':ref,'role':role,'map_object':stop_ids.get(ref)}
                 for typ,ref,role in r['members'] if typ=='n' and role.startswith(('stop','platform'))]
        if full and not any(s['map_object'] for s in members): continue
        route_refs.append({'osm_relation':r['osm_id'],'tags':r['tags'],'stop_members':members,
                           'all_stops_present':bool(members) and all(s['map_object'] for s in members),
                           'runtime_service_ready':False})
    (mapdir/'route_references.json').write_text(json.dumps(route_refs,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (mapdir/'bus_stops.json').write_text(json.dumps(stop_records,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (mapdir/'authoring_issues.json').write_text(json.dumps(diagnostics,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    manifest={'generator':'Build-TsingYi.py','map':asset,'status':'development_free_drive_foundation',
              'bounds_wgs84':list(bounds),'tile_size_metres':TILE,'tiles':len(order),
              'road_ways':len(retained_ways),'road_splines':len(road_segments),'buildings':building_count,
              'bus_stops':len(stop_records),'entrypoints':len(entries),'estimated_bridge_ways':elevated,
              'omitted_tunnel_ways':tunnel_count,'dem_grid_samples_per_degree':dem.n-1,
              'maximum_engineered_road_grade_percent':8.5,
              'source_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (source_path,*dem_paths)},
              'limitations':['No authored junction AI connectors or signal control','Bridge deck elevations are estimated',
                             'Tunnel roads omitted until portals and terrain cuts are authored',
                             'No scheduled passenger routes',
                             'Road profiles are engineered from DEM with an 8.5% cap, not surveyed elevations',
                             'Generic building extrusions; OSM multipolygon buildings not imported',
                             'Runtime driving and performance validation pending']}
    if full:
        manifest['source_sha256'][boundary_path.name]=hashlib.sha256(boundary_path.read_bytes()).hexdigest()
        manifest['osm_boundary_version']=boundary_version
        manifest['road_km']=round(sum(r['length'] for r in road_segments)/1000,3)
        manifest['route_references']=len(route_refs)
        manifest['limitations'] += [
            'Road segments selected by midpoint in the administrative boundary',
            'Land, occupied tiles and coastal padding are generated; distant open water is omitted',
            'Terrain road-contact caps applied without the regional verge blend',
        ]
        manifest['building_passage_ways']=passage_ways
        manifest['cleared_passage_podiums']=cleared_passage_podiums
        manifest['recovered_pt_stops']=pt_added
        if args.v3_visuals:
            manifest['visual_assets'] = {**v3_mat_info, 'streetscape': street_stats, 'terrain_paint': paint_stats}
            manifest['elevation_source'] = 'LandsD 5m DTM (Whole_HK_DTM_5m.asc, HK1980 Grid/HKPD)' if dtm is not None else 'AWS Skadi DEM'
            if official_dir:
                manifest['official_data_layers'] = {
                    'buildings_landsd': len(landsd_buildings),
                    'lampposts_hyd': len(hyd_lamps or ()),
                    'trees_hyd': len(hyd_trees or ()),
                    'gantries_hyd': len(hyd_gantries or ()),
                    'piers_cedd': len(cedd_piers or ()),
                }
        else:
            from hong_kong_visuals import upgrade
            print('Applying shared Hong Kong road and streetscape materials ...',flush=True)
            manifest['visual_assets'] = upgrade(stage, mesh, geometry.building_box_mesh,
                                                skip_offsets=True, used_profiles=set(profiles),
                                                road_segments=road_segments)
        if args.asphalt_material and (args.asphalt_material/'material-manifest.json').is_file():
            shutil.copyfile(args.asphalt_material/'material-manifest.json', mapdir/'asphalt-material-source.json')
    elif regional:
        manifest['limitations'] += [
            'Coastline gaps use DEM land classification',
            'Roads end at the selected bounds and need connections to adjoining areas',
            'Terrain-only padding surrounds the selected road area']
    (mapdir/'build_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    # Compact geographic review data, also used by the standalone local viewer.
    preview={'coast':coast,'roads':[{'start':r['start'],'end':r['end'],'bridge':r['bridge'],'name':r['name']} for r in road_segments],
             'stops':[{'x':project(s['lat'],s['lon'])[0],'y':project(s['lat'],s['lon'])[1],'name':s['name']} for s in stop_records],
             'manifest':manifest}
    (mapdir/'preview_data.json').write_text(json.dumps(preview,ensure_ascii=False),encoding='utf-8')
    if not regional:
        timetable_spec=importlib.util.spec_from_file_location('tsingyi_timetable',Path(__file__).with_name('Generate-TsingYi-Timetable.py'))
        timetable_module=importlib.util.module_from_spec(timetable_spec)
        timetable_spec.loader.exec_module(timetable_module)
        timetable_module.generate(stage)
    if full and args.with_tunnels:
        from build_tunnels import restore_tunnels
        print('Restoring coordinate-matched tunnels (land & subsea) ...',flush=True)
        restore_tunnels(stage, source_path, skip_repair=True)
    road_spec=importlib.util.spec_from_file_location('tsingyi_road_contact',Path(__file__).with_name('Repair-TsingYi-Roads.py'))
    road_module=importlib.util.module_from_spec(road_spec)
    road_spec.loader.exec_module(road_module)
    print('Repairing road contact and joins ...',flush=True)
    road_module.repair(stage, asset=asset)
    if regional:
        validator_spec=importlib.util.spec_from_file_location('regional_validator',Path(__file__).with_name('Validate-TsingYi.py'))
        validator=importlib.util.module_from_spec(validator_spec)
        validator_spec.loader.exec_module(validator)
        print('Validating native map and assets ...',flush=True)
        report=validator.validate(stage, asset=asset)
        (mapdir/'offline_validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        if not report['passed']:
            raise ValueError('Map validation failed: '+str(report['errors'][:10]))
    manifest=json.loads((mapdir/'build_manifest.json').read_text(encoding='utf-8'))
    publish(stage,root,asset)
    print(json.dumps(manifest,indent=2),flush=True)


def publish(stage,root,asset):
    # Replace only the three dedicated generated folders. Preserve the previous
    # build under work/ instead of deleting it or touching any prototype map.
    backup=root/'work'/('tsingyi-previous-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f'))
    moved=[]; published=[]
    try:
        for category in ('maps','Sceneryobjects','Splines'):
            target=(root/category/asset).resolve()
            if not target.is_relative_to(root):
                raise ValueError(f'Output escapes the build root: {target}')
            if target.exists():
                (backup/category).mkdir(parents=True,exist_ok=True)
                saved=backup/category/asset
                shutil.move(str(target),str(saved))
                moved.append((target,saved))
            target.parent.mkdir(parents=True,exist_ok=True)
            pending=stage/category/asset
            shutil.move(str(pending),str(target))
            published.append((target,pending))
    except BaseException:
        for target,pending in reversed(published):
            shutil.move(str(target),str(pending))
        for target,saved in reversed(moved):
            shutil.move(str(saved),str(target))
        raise


if __name__ == '__main__':
    main()
