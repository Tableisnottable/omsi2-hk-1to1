"""Hong Kong boundary, coast classification and two-tile Skadi terrain."""

import gzip
import json
import math
from bisect import bisect_right
from collections import defaultdict
from functools import lru_cache

import numpy as np
import shapely
from shapely.geometry import LineString, box
from shapely.ops import polygonize_full, unary_union

DEM_FILES = ("N22E113.hgt.gz", "N22E114.hgt.gz")
BOUNDARY_FILE = "hong-kong-boundary.json"
BOUNDARY_ID = 913110


def read_boundary(path):
    elements = json.loads(path.read_text(encoding="utf-8"))["elements"]
    relation = next(e for e in elements if e["type"] == "relation" and e["id"] == BOUNDARY_ID)
    ways = {e["id"]: e["nodes"] for e in elements if e["type"] == "way"}
    nodes = {e["id"]: (e["lon"], e["lat"]) for e in elements if e["type"] == "node"}

    def rings(role):
        lines = [LineString([nodes[node] for node in ways[m["ref"]]])
                 for m in relation["members"] if m["type"] == "way" and m["role"] == role]
        polygons, cuts, dangles, invalid = polygonize_full(lines)
        if any(not g.is_empty for g in (cuts, dangles, invalid)):
            raise ValueError(f"Incomplete Hong Kong {role} boundary")
        return unary_union(polygons.geoms)

    boundary = rings("outer").difference(rings("inner"))
    if boundary.is_empty or not boundary.is_valid:
        raise ValueError("Invalid Hong Kong boundary")
    return boundary, relation.get("version")


class Terrain:
    def __init__(self, folder, area, coast, boundary, tile_size, *, dtm=None):
        self.area = area
        self.tile_size = tile_size
        self.dtm = dtm
        self.boundary = shapely.transform(
            boundary, lambda xy: np.column_stack(((xy[:, 0] - area.west) * area.mx + tile_size,
                                                   (xy[:, 1] - area.south) * area.my + tile_size)))
        shapely.prepare(self.boundary)
        self.dem = []
        for filename in DEM_FILES:
            with gzip.open(folder / filename, "rb") as stream:
                values = np.frombuffer(stream.read(), dtype=">i2")
            size = math.isqrt(values.size)
            if size not in (1201, 3601) or size * size != values.size:
                raise ValueError(f"Invalid Skadi DEM: {filename}")
            self.dem.append(values.reshape(size, size))
        if self.dem[0].shape != self.dem[1].shape:
            raise ValueError("Skadi tiles have different sample spacing")
        self.n = self.dem[0].shape[0]
        self.edges = defaultdict(list)
        self.coast_tiles = set()
        for chain in coast:
            for (_, ax, ay), (_, bx, by) in zip(chain, chain[1:]):
                left, right = sorted((math.floor(ax / tile_size), math.floor(bx / tile_size)))
                south, north = sorted((math.floor(ay / tile_size), math.floor(by / tile_size)))
                for ty in range(south, north + 1):
                    if ay != by:
                        self.edges[ty].append((ax, ay, bx, by))
                    self.coast_tiles.update((tx, ty) for tx in range(left, right + 1))

    def inside(self, x, y):
        return bool(shapely.intersects_xy(self.boundary, x, y))

    @lru_cache(maxsize=16384)
    def crossings(self, y):
        values = sorted(((bx - ax) * (y - ay) / (by - ay) + ax, by > ay)
                        for ax, ay, bx, by in self.edges[math.floor(y / self.tile_size)]
                        if (ay > y) != (by > y))
        positions = tuple(p for p, _ in values)
        flags = tuple(f for _, f in values)
        return positions, flags, np.asarray(positions), np.asarray(flags, dtype=bool)

    def elevations(self, x, y):
        lat, lon = self.area.unproject(x, y)
        if np.any((lon < 113) | (lon > 115) | (lat < 22) | (lat > 23)):
            raise ValueError("Hong Kong sample is outside the two cached DEM tiles")
        result = np.empty(lon.shape)
        for tile, dem in enumerate(self.dem, 113):
            mask = (lon < 114) if tile == 113 else (lon >= 114)
            fx = np.clip((lon[mask] - tile) * (self.n - 1), 0, self.n - 1.000001)
            fy = np.clip((23 - lat[mask]) * (self.n - 1), 0, self.n - 1.000001)
            ix, iy = fx.astype(int), fy.astype(int)
            u, v = fx - ix, fy - iy
            corners = dem[iy, ix], dem[iy, ix+1], dem[iy+1, ix], dem[iy+1, ix+1]
            if any(np.any(c == -32768) for c in corners):
                raise ValueError("Skadi void in Hong Kong terrain")
            a, b, c, d = corners
            result[mask] = np.maximum(0, (a*(1-u) + b*u)*(1-v) + (c*(1-u) + d*u)*v)
        if getattr(self, "dtm", None) is not None:
            dtm_h, dtm_ok = self.dtm.sample_latlon_array(lat, lon)
            result = np.where(dtm_ok, dtm_h, result)
        return result

    @staticmethod
    def classify(positions, flags, x, height):
        if not len(positions):
            return height > 0
        index = np.searchsorted(positions, x, side="right")
        west = ~flags[np.maximum(index - 1, 0)]
        east = flags[np.minimum(index, len(flags) - 1)]
        return np.where(index == 0, east,
                        np.where((index == len(flags)) | (west == east), west, height > 0))

    def land_row(self, x, y, height):
        _, _, positions, flags = self.crossings(y)
        return self.classify(positions, flags, x, height)

    def land(self, x, y):
        positions, flags, _, _ = self.crossings(y)
        if positions:
            index = bisect_right(positions, x)
            if index == 0:
                return flags[0]
            if index == len(flags) or flags[index - 1] != flags[index]:
                return not flags[index - 1]
        return self.at(x, y) > 0

    def at(self, x, y):
        lat, lon = self.area.unproject(x, y)
        if getattr(self, "dtm", None) is not None:
            dh = self.dtm.sample_latlon(lat, lon)
            if dh is not None:
                return dh
        if not 113 <= lon <= 115 or not 22 <= lat <= 23:
            raise ValueError("Hong Kong sample is outside the two cached DEM tiles")
        tile = 113 if lon < 114 else 114
        dem = self.dem[tile - 113]
        fx = min(self.n-1.000001, (lon-tile)*(self.n-1))
        fy = min(self.n-1.000001, (23-lat)*(self.n-1))
        ix, iy = int(fx), int(fy)
        u, v = fx-ix, fy-iy
        a, b, c, d = (int(dem[iy,ix]), int(dem[iy,ix+1]),
                      int(dem[iy+1,ix]), int(dem[iy+1,ix+1]))
        if min(a,b,c,d) == -32768:
            raise ValueError("Skadi void in Hong Kong terrain")
        return max(0., (a*(1-u)+b*u)*(1-v)+(c*(1-u)+d*u)*v)

    def samples(self, tx, ty, step=5):
        size = int(self.tile_size)
        x = tx * size + np.arange(0, size + 1, step, dtype=float)
        y = ty * size + np.arange(0, size + 1, step, dtype=float)
        xx, yy = np.meshgrid(x, y)
        z = self.elevations(xx, yy)
        land = np.array([self.land_row(x, row, height) for row, height in zip(y, z)])
        return xx, yy, z, land

    def tiles(self):
        size = self.tile_size
        min_x, min_y, max_x, max_y = self.boundary.bounds
        for tx in range(math.floor(min_x/size), math.ceil(max_x/size)):
            for ty in range(math.floor(min_y/size), math.ceil(max_y/size)):
                square = box(tx*size, ty*size, (tx+1)*size, (ty+1)*size)
                if not self.boundary.intersects(square):
                    continue
                if (tx, ty) in self.coast_tiles:
                    yield tx, ty
                    continue
                x, y, _, land = self.samples(tx, ty, step=75)
                if np.any(land & shapely.intersects_xy(self.boundary, x, y)):
                    yield tx, ty

    def lattice(self, tx, ty):
        _, _, z, land = self.samples(tx, ty)
        return np.where(land, z, -2.).astype("<f4").tobytes()
