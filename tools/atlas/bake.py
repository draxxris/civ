"""Bake the world atlases the Earth and Europe generators draw from.

Reads Natural Earth (public domain, naturalearthdata.com) land, lakes, river centrelines and named mountain ranges,
and writes one JSON per region of tools/atlas/regions.json into src/Ariel.Rules/World/data/atlas/:

- a land raster over the region's window, cellsPerDegree cells to a degree, one row of run-length text per cell row:
  '.' water, 'l' land, 'm' land inside a named mountain range (lakes larger than minLakeArea are water, and so are the
  cells any named strait touches, so a sea joined to the ocean by a strait narrower than a cell, such as the Black Sea at
  the Bosporus, stays joined edge to edge);
- a biome raster over the same cells, one run-length row per cell row, naming the biome each cell lies in (the
  named regions of the region's biomes, later kinds over earlier): '.' none, 'p' plains, 'g' grassland, 't' tundra,
  'd' desert, 'w' wetland, 'j' rainforest;
- each named river as one course from source to mouth, in tenths of a cell from the window's north-west corner, and
  whether it is a tributary, its mouth in another river rather than at open water;
- for a region with a warp, where each whole degree of longitude lies across the columns (Columns): the oceans
  narrow and the land widens, by longitude alone, so the map wastes fewer tiles on open sea;
- each people's homeland (tools/atlas/homelands.json) that lies in the window, as a point in tenths of a cell, for the
  historical starts. A homeland on land at full detail may fall just offshore on a coarse map; the game settles the
  nearest start that fits.

Floating point stays here: the game reads only the integers this writes, so every machine draws the same world.
Run through mise: mise run world:atlas [-- --cache DIR].
"""

import argparse
import heapq
import json
import math
import pathlib
import urllib.request

import numpy as np
import shapely
from shapely.affinity import translate
from shapely.geometry import LineString, Point, box, shape
from shapely.ops import unary_union

SOURCE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
LAYERS = {
    "land": "ne_50m_land.geojson",
    "lakes": "ne_50m_lakes.geojson",
    "rivers": "ne_50m_rivers_lake_centerlines.geojson",
    "regions": "ne_10m_geography_regions_polys.geojson",
    "marine": "ne_10m_geography_marine_polys.geojson",
}
# Endpoints of river segments closer than this, in degrees, are one junction.
SNAP = 0.02
# River courses are simplified to this tolerance, in degrees, before writing.
SIMPLIFY = 0.03
# A river's mouth is the end of its course nearest open water: water that runs on past the window's edge, or a body at
# least this large, in square degrees (the Caspian), never the lakes a river rises from or flows through (Victoria,
# Baikal).
MOUTH_WATER_AREA = 20
# A river whose mouth lies farther than this from open water, in degrees, ends in another river (the Missouri in the
# Mississippi, 3.9 degrees from the sea): a tributary, which the game never leads on to the water. A course that stops
# at the head of its delta (the Nile, the Tigris and the Lena, a degree or so inland) is not one.
TRIBUTARY_DISTANCE = 2.5


def load(cache: pathlib.Path, layer: str) -> list[dict]:
    path = cache / LAYERS[layer]
    if not path.exists():
        cache.mkdir(parents=True, exist_ok=True)
        print(f"downloading {LAYERS[layer]}")
        urllib.request.urlretrieve(SOURCE + LAYERS[layer], path)
    return json.loads(path.read_text(encoding="utf-8"))["features"]


def prop(feature: dict, key: str):
    props = feature["properties"]
    return props.get(key, props.get(key.upper(), props.get(key.lower())))


def shifted(geometry, shift: dict | None):
    """The geometry moved north when its centre lies in the shift's band of longitudes (the New World) and north of its
    latMin (not Antarctica). With a slide, the part of it inside slide.area also moves east by slide.eastDegrees (west
    when negative): South America cut from Central America at the Panama border and slid under North America, so
    Panama stays in line with Central America and joins whatever part of South America now lies beneath it."""
    if not shift:
        return geometry
    centre = geometry.representative_point()
    if not (shift["lonMin"] <= centre.x <= shift["lonMax"] and centre.y >= shift.get("latMin", -90)):
        return geometry
    if slide := shift.get("slide"):
        area = shapely.Polygon(slide["area"])
        inside = geometry.intersection(area)
        if not inside.is_empty:
            geometry = unary_union([geometry.difference(area), translate(inside, xoff=slide["eastDegrees"])])
    return translate(geometry, yoff=shift["northDegrees"])


class Columns:
    """Where each longitude lies across the raster's columns. Evenly spaced unless the region has a warp: then each
    degree of longitude gets columns in proportion to warp.floor plus the share of its cells that are land (smoothed over
    warp.smooth degrees), so the oceans narrow and the continents widen while every latitude stays where it is; the
    longitudes warp.hold lists (an island alone in an ocean, such as New Zealand) keep at least their true width. The
    warp is monotone and depends on longitude alone, so north and south stay true and coasts keep their shape across
    rows."""

    def __init__(self, region: dict, land):
        cpd, west, east = region["cellsPerDegree"], region["west"], region["east"]
        degrees = east - west
        self.width = degrees * cpd
        self.warp = region.get("warp")
        weights = np.ones(degrees)
        if self.warp:
            height = (region["north"] - region["south"]) * cpd
            x, y = np.meshgrid(west + (np.arange(self.width) + 0.5) / cpd, region["north"] - (np.arange(height) + 0.5) / cpd)
            self.share = shapely.contains_xy(land, x, y).mean(axis=0).reshape(degrees, cpd).mean(axis=1)
            smooth = self.warp["smooth"]
            pad = (np.concatenate([self.share[-smooth:], self.share, self.share[:smooth]]) if degrees == 360
                   else np.pad(self.share, smooth, mode="edge"))
            weights = self.warp["floor"] + np.convolve(pad, np.ones(smooth) / smooth, "same")[smooth:-smooth]
            true_width = weights.mean()
            for lon_min, lon_max in self.warp.get("hold", []):
                held = slice(lon_min - west, lon_max - west)
                weights[held] = np.maximum(weights[held], true_width)
        self.degrees = west + np.arange(degrees + 1, dtype=float)
        cumulative = np.concatenate([[0.0], np.cumsum(weights)])
        self.cells = cumulative / cumulative[-1] * self.width
        # How much wider than true each degree is drawn.
        self.stretch = weights / weights.mean()

    def x(self, lon):
        """The raster column position (in cells, from the west edge) of a longitude."""
        return np.interp(lon, self.degrees, self.cells)

    def lon(self, x):
        """The longitude at a raster column position."""
        return np.interp(x, self.cells, self.degrees)

    def knots(self) -> list[int] | None:
        """Where each whole degree of longitude lies, in tenths of a cell from the west edge, for a warped region."""
        return [int(round(c * 10)) for c in self.cells] if self.warp else None


def parts(geometry):
    return list(getattr(geometry, "geoms", [geometry]))


def run_length(row: np.ndarray) -> str:
    out, i = [], 0
    while i < len(row):
        j = i
        while j < len(row) and row[j] == row[i]:
            j += 1
        out.append(f"{j - i}{row[i]}")
        i = j
    return "".join(out)


def raster(region: dict, columns: Columns, land, ranges, channels) -> tuple[np.ndarray, int, int]:
    cpd = region["cellsPerDegree"]
    width = columns.width
    height = (region["north"] - region["south"]) * cpd
    lons = columns.lon(np.arange(width) + 0.5)
    lats = region["north"] - (np.arange(height) + 0.5) / cpd
    x, y = np.meshgrid(lons, lats)
    is_land = shapely.contains_xy(land, x, y)
    in_range = shapely.contains_xy(ranges, x, y) if ranges is not None else np.zeros_like(is_land)
    cells = np.full((height, width), ".", dtype="<U1")
    cells[is_land] = "l"
    cells[is_land & in_range] = "m"
    if channels is not None:
        # Every cell a strait touches is water, not just those whose centre it covers: a strait running diagonally across
        # the cells (the Dardanelles) would otherwise join its seas only corner to corner, which is no join at all.
        rows, cols = np.nonzero(cells != ".")
        boxes = shapely.box(columns.lon(cols), lats[rows] - 0.5 / cpd, columns.lon(cols + 1), lats[rows] + 0.5 / cpd)
        wet = shapely.intersects(channels, boxes)
        cells[rows[wet], cols[wet]] = "."
    return cells, width, height


# Each biome kind's code in the biome raster, in the order they are laid (later kinds over earlier where they overlap).
BIOMES = {"plains": "p", "grassland": "g", "tundra": "t", "desert": "d", "wetland": "w", "rainforest": "j"}


def biome_raster(region: dict, columns: Columns, regions: dict) -> np.ndarray:
    cpd = region["cellsPerDegree"]
    width = columns.width
    height = (region["north"] - region["south"]) * cpd
    lons = columns.lon(np.arange(width) + 0.5)
    lats = region["north"] - (np.arange(height) + 0.5) / cpd
    x, y = np.meshgrid(lons, lats)
    cells = np.full((height, width), ".", dtype="<U1")
    for kind, code in BIOMES.items():
        names = region.get("biomes", {}).get(kind, [])
        shapes = [g for name in names for g in regions.get(name, [])]
        for missing in sorted(set(names) - set(regions)):
            print(f"  {kind} not found: {missing}")
        if shapes:
            cells[shapely.contains_xy(unary_union(shapes), x, y)] = code
    return cells


def course(name: str, segments: list[LineString], water_edge) -> list[tuple[float, float]] | None:
    """The river's longest course from its mouth up to its farthest source, through the junctions of its segments."""
    nodes: dict[tuple[int, int], int] = {}
    points: list[tuple[float, float]] = []

    def node(p):
        key = (round(p[0] / SNAP), round(p[1] / SNAP))
        if key not in nodes:
            nodes[key] = len(points)
            points.append(p)
        return nodes[key]

    edges: dict[int, list[tuple[int, float, list]]] = {}
    for seg in segments:
        coords = list(seg.coords)
        a, b = node(coords[0]), node(coords[-1])
        if a == b:
            continue
        edges.setdefault(a, []).append((b, seg.length, coords))
        edges.setdefault(b, []).append((a, seg.length, coords[::-1]))
    if not edges:
        return None
    # Keep the longest connected network: a name may also label a separate delta branch or a stray piece.
    seen, best, best_length = set(), set(), -1.0
    for start in edges:
        if start in seen:
            continue
        group, stack, length = {start}, [start], 0.0
        while stack:
            n = stack.pop()
            for other, piece, _ in edges[n]:
                length += piece / 2
                if other not in group:
                    group.add(other)
                    stack.append(other)
        seen |= group
        if length > best_length:
            best, best_length = group, length
    leaves = [n for n in best if len(edges[n]) == 1] or sorted(best)
    # The mouth: the leaf nearest a sea.
    mouth = min(leaves, key=lambda n: Point(points[n]).distance(water_edge))
    dist, back = {mouth: 0.0}, {}
    queue = [(0.0, mouth)]
    while queue:
        d, n = heapq.heappop(queue)
        if d > dist[n]:
            continue
        for other, length, coords in edges[n]:
            if d + length < dist.get(other, math.inf):
                dist[other] = d + length
                back[other] = (n, coords)
                heapq.heappush(queue, (dist[other], other))
    source = max(dist, key=dist.get)
    path: list[tuple[float, float]] = []
    n = source
    while n != mouth:
        prev, coords = back[n]
        # coords run from prev to n; walking from the source we need n to prev.
        piece = coords[::-1]
        path.extend(piece if not path else piece[1:])
        n = prev
    if len(path) < 2:
        print(f"  {name}: too short")
        return None
    return list(LineString(path).simplify(SIMPLIFY).coords)


def bake(region: dict, cache: pathlib.Path, out: pathlib.Path, homelands: dict) -> None:
    print(f"{region['id']}:")
    shift = region.get("shift")
    window = box(region["west"], region["south"], region["east"], region["north"])
    land = unary_union([shifted(shape(f["geometry"]), shift) for f in load(cache, "land")])
    lakes = [shifted(shape(f["geometry"]), shift) for f in load(cache, "lakes")]
    lakes = unary_union([g for g in lakes if g.area >= region["minLakeArea"]])
    straits = {prop(f, "name"): shifted(shape(f["geometry"]), shift) for f in load(cache, "marine")
               if prop(f, "name") in set(region.get("straits", []))}
    for missing in sorted(set(region.get("straits", [])) - set(straits)):
        print(f"  strait not found: {missing}")
    channels = unary_union(list(straits.values())) if straits else None
    land = land.difference(lakes).intersection(window)
    if channels is not None:
        land = land.difference(channels)
    range_names = set(region["ranges"])
    found = {}
    for f in load(cache, "regions"):
        if prop(f, "featurecla") == "Range/mtn" and prop(f, "name") in range_names:
            found.setdefault(prop(f, "name"), []).append(shifted(shape(f["geometry"]), shift))
    for missing in sorted(range_names - set(found)):
        print(f"  range not found: {missing}")
    ranges = unary_union([g for gs in found.values() for g in gs]) if found else None
    named: dict[str, list] = {}
    for f in load(cache, "regions"):
        named.setdefault(prop(f, "name"), []).append(shifted(shape(f["geometry"]), shift))
    columns = Columns(region, land)
    biomes = biome_raster(region, columns, named)
    cells, width, height = raster(region, columns, land, ranges, channels)
    print(f"  raster {width} x {height}, land {np.mean(cells != '.') * 100:.1f}%")
    if columns.warp:
        # How much wider than true the land is drawn, weighted by where the land lies: divide the true aspect by it to keep
        # the continents' proportions.
        land_stretch = float(np.sum(columns.share * columns.stretch) / np.sum(columns.share))
        true_aspect = (region["east"] - region["west"]) / (region["north"] - region["south"]) * 100
        print(f"  warp: degrees drawn {columns.stretch.min():.2f}..{columns.stretch.max():.2f} wide, land "
              f"{land_stretch:.2f}; true aspect {true_aspect:.0f}%, with the land true {true_aspect / land_stretch:.0f}%")

    water = window.difference(land)
    open_water = [g for g in parts(water) if g.area >= MOUTH_WATER_AREA or g.intersects(window.exterior)]
    water_edge = unary_union([g.boundary.difference(window.exterior) for g in open_water])
    by_name: dict[str, list[LineString]] = {}
    for f in load(cache, "rivers"):
        by_name.setdefault(prop(f, "name") or "", []).append(f)
    cpd = region["cellsPerDegree"]
    rivers = []
    for name, aliases in region["rivers"].items():
        segments = []
        for alias in aliases:
            for f in by_name.get(alias, []):
                for line in parts(shifted(shape(f["geometry"]), shift).intersection(window)):
                    if isinstance(line, LineString) and len(line.coords) >= 2:
                        segments.append(line)
        if not segments:
            print(f"  river not found: {name}")
            continue
        path = course(name, segments, water_edge)
        if path is None:
            continue
        rivers.append({
            "name": name,
            "tributary": Point(path[-1]).distance(water_edge) > TRIBUTARY_DISTANCE,
            "points": [[round(float(columns.x(lon)) * 10), round((region["north"] - lat) * cpd * 10)]
                       for lon, lat in path],
        })
    places = {}
    for people, (lon, lat) in sorted(homelands.items()):
        point = shifted(Point(lon, lat), shift)
        if window.contains(point):
            places[people] = [round(float(columns.x(point.x)) * 10), round((region["north"] - point.y) * cpd * 10)]
    print(f"  {len(places)} homelands")
    atlas = {
        "id": region["id"],
        "source": "Made with Natural Earth (public domain), baked by tools/atlas/bake.py",
        # How the game draws a map from it (Ariel.Rules.World.AtlasMap).
        "map": region["map"],
        "west": region["west"], "east": region["east"], "north": region["north"], "south": region["south"],
        "cellsPerDegree": cpd, "width": width, "height": height,
        # The game gives land moved north the climate of where it really lies.
        "shift": shift,
        # Where each whole degree of longitude lies across the columns, when the region is warped.
        "columns": columns.knots(),
        "land": [run_length(row) for row in cells],
        "biomes": [run_length(row) for row in biomes],
        "rivers": rivers,
        "homelands": places,
    }
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{region['id']}.json"
    target.write_text(json.dumps(atlas, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"  {len(rivers)} rivers, wrote {target} ({target.stat().st_size // 1024} KiB)")


def main() -> None:
    root = pathlib.Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--cache", type=pathlib.Path, default=pathlib.Path("/var/tmp/ariel/natural-earth"))
    parser.add_argument("--out", type=pathlib.Path, default=root / "src/Ariel.Rules/World/data/atlas")
    parser.add_argument("--config", type=pathlib.Path, default=root / "tools/atlas/regions.json")
    parser.add_argument("--homelands", type=pathlib.Path, default=root / "tools/atlas/homelands.json")
    args = parser.parse_args()
    homelands = json.loads(args.homelands.read_text(encoding="utf-8"))["homelands"]
    for region in json.loads(args.config.read_text(encoding="utf-8"))["regions"]:
        bake(region, args.cache, args.out, homelands)


if __name__ == "__main__":
    main()
