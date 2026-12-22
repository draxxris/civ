using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;
using Flat = System.Numerics.Vector2;

namespace Ariel.Client;

/// <summary>How worked ground is laid out: the patchwork of fields of a plain farm (<see cref="FieldPlan"/>), the rows of a
/// crop (<see cref="CropPlan"/>), both kept off whatever else stands or runs on the tile, and, on a tile with a road, the
/// buildings moved off it (<see cref="YardPlan"/>) and the crop set in the pieces of ground between the roads
/// (<see cref="RoadsideRows"/>).</summary>
internal sealed partial class MapRenderer
{
    /// <summary>Clear ground kept round a building's footprint, and between a route and what is planted or built beside it:
    /// outside the middle of its verge, or outside all of a route on supports.</summary>
    private const float YardMargin = 0.03f, RouteMargin = 0.02f;
    /// <summary>The height at or under which the ground is sea.</summary>
    private const float SeaLevel = 0.0005f;

    /// <summary>Lays out the buildings, fields and crop of every worked tile and hands them to its site. Fields and crops
    /// keep off the sea, rivers, the routes of the tile and the tiles round it, and the buildings of any worked tile there.
    /// Farms side by side share one patchwork, but one with a road has fields of its own along it; a crop keeps to its own tile.</summary>
    private void WorkGround(List<ImprovementSite> sites, Dictionary<TileId, int> worked, Dictionary<TileId, RouteTilePlan> routeOf)
    {
        var grid = _session.Sim.State.Grid;
        // The buildings first, on every tile: a crop keeps off those of the tiles beside it too.
        var grounds = new Dictionary<TileId, TileGround>();
        foreach (var (tile, index) in worked)
        {
            if (!routeOf.TryGetValue(tile, out var roads)) continue;
            var ground = new TileGround(roads, AlongOf(sites[index]), GroundTaken(tile, routeOf, TileGround.Error));
            grounds[tile] = ground;
            sites[index] = sites[index] with { Yard = MovedYard(ground, sites[index]) };
        }
        foreach (var (tile, index) in worked)
        {
            var site = sites[index];
            var hex = grid.HexOf(tile);
            var centre = PositionOf(hex);
            var middle = new Flat(centre.X, centre.Z);
            if (site.Crop is { } crop)
            {
                var rows = _improvements.RowsOf(crop);
                uint seed = Hash32.Mix((uint)Hash(tile.Value, 13));
                IReadOnlyList<CropCell> cells;
                if (grounds.TryGetValue(tile, out var ground))
                {
                    ground.Clear(YardsTaken(tile, sites, worked, rows.Hides, ground));
                    cells = RoadsideRows.Cells(ground, rows, seed);
                }
                else
                {
                    var (taken, built) = (GroundTaken(tile, routeOf), YardsTaken(tile, sites, worked, rows.Hides));
                    cells = CropPlan.Cells(middle, AlongOf(site), rows, seed, p => taken(p) || built(p));
                }
                sites[index] = site with { Cells = cells };
                continue;
            }
            // Fields along a road come last: they keep off the patchwork, which reaches in from the farms round it.
            if (grounds.ContainsKey(tile)) continue;
            var neighbours = new List<(Flat Centre, bool Farmed)>();
            for (int d = 0; d < 6; d++)
            {
                // Unwrapped neighbour centre, so a tile across the wrap seam lies beside this one.
                var other = PositionOf(hex.Neighbor(d));
                bool farmed = grid.Neighbor(tile, d) is TileId n && n != tile && worked.TryGetValue(n, out int beside)
                    && sites[beside].Crop == null;
                neighbours.Add((new Flat(other.X, other.Z), farmed));
            }
            var (blocked, yards) = (GroundTaken(tile, routeOf), YardsTaken(tile, sites, worked, 0));
            sites[index] = site with { Fields = FieldPlan.Plots(middle, neighbours, 1f, p => blocked(p) || yards(p)) };
        }
        foreach (var (tile, ground) in grounds)
        {
            int index = worked[tile];
            if (sites[index].Crop != null) continue;
            ground.Clear(YardsTaken(tile, sites, worked, 0, ground));
            ground.Clear(FieldsTaken(tile, sites, worked));
            sites[index] = sites[index] with { Fields = RoadsideRows.Fields(ground, Hash32.Mix((uint)Hash(tile.Value, 13))) };
        }
    }

    /// <summary>The line a site's rows run along on an open tile, turned with its buildings: Basis(Up, yaw) turns +X to
    /// (cos yaw, 0, -sin yaw).</summary>
    private static Flat AlongOf(ImprovementSite site) => new(MathF.Cos(site.Yaw), -MathF.Sin(site.Yaw));

    /// <summary>The ground the buildings of a site stand on once they keep off the roads.</summary>
    private GroundBox?[] MovedYard(TileGround ground, ImprovementSite site)
    {
        var yard = _improvements.UsualYard(site).ToArray();
        int[] standing = Enumerable.Range(0, yard.Length).Where(i => yard[i] != null)
            .OrderBy(i => i != _improvements.HousePart(site)).ToArray();
        var places = YardPlan.Places(ground, standing.Select(i => yard[i]!.Value).ToArray());
        for (int k = 0; k < standing.Length; k++) yard[standing[k]] = places[k];
        return yard;
    }

    /// <summary>A tile and the tiles round it, each with what moves it beside the first where the map wraps.</summary>
    private IEnumerable<(TileId Tile, Flat Move)> Around(TileId tile)
    {
        var grid = _session.Sim.State.Grid;
        yield return (tile, Flat.Zero);
        double period = TerrainField.Period;
        float x = PositionOf(grid.HexOf(tile)).X;
        for (int d = 0; d < 6; d++)
        {
            if (grid.Neighbor(tile, d) is not TileId near || near == tile) continue;
            float apart = x - PositionOf(grid.HexOf(near)).X;
            bool wraps = grid.Spec.Wrap && Math.Abs(apart) > period / 2;
            yield return (near, new Flat(wraps ? (float)(Math.Round(apart / period) * period) : 0, 0));
        }
    }

    /// <summary>Whether a point on or beside a tile is not free ground: the sea, a river, or a route or
    /// <paramref name="more"/> beside one.</summary>
    private Func<Flat, bool> GroundTaken(TileId tile, Dictionary<TileId, RouteTilePlan> routeOf, float more = 0)
    {
        var field = TerrainField;
        // Asking the height field is slow, and only worth it by the sea or a river.
        var land = field.Snapshot;
        bool wet = Around(tile).Any(t => land.Relief[t.Tile.Value] is not (ReliefClass.Flat or ReliefClass.Hills or ReliefClass.Peak)
            || land.Rivers[t.Tile.Value] != 0);
        // Each with the corners of the ground it can reach, which most points lie outside.
        var lines = new List<(Flat[] Line, float Reach, Flat Least, Flat Most)>();
        void Add(Flat[] line, float reach) =>
            lines.Add((line, reach, line.Aggregate(Flat.Min) - new Flat(reach), line.Aggregate(Flat.Max) + new Flat(reach)));
        foreach (var (t, move) in Around(tile))
        {
            if (!routeOf.TryGetValue(t, out var plan)) continue;
            // A route that leads nowhere is a round piece of road.
            if (plan.Paths.Count == 0) Add([plan.Centre + move, plan.Centre + move], Reach(plan.Look));
            foreach (var path in plan.Paths) Add(path.Samples.Select(s => s.Position + move).ToArray(), Reach(path.Own));
        }
        return p =>
        {
            foreach (var (line, reach, least, most) in lines)
                if (p.X > least.X && p.X < most.X && p.Y > least.Y && p.Y < most.Y && RouteJunction.Distance(line, p) < reach) return true;
            return wet && (field.SurfaceHeightAt(p.X, p.Y) <= SeaLevel || field.Rivers.Near(p.X, p.Y));
        };
        float Reach(RouteLook look)
        {
            var style = RouteLooks.Style(look);
            return (style.Elevated ? style.Ribbon : (style.Ribbon + style.Surface) / 2) + RouteMargin + more;
        }
    }

    /// <summary>Whether a point on or beside a tile lies under a building of a worked tile, on this tile or any round it,
    /// or in the yard of a house there (<see cref="HouseYard"/>). <paramref name="front"/> is how far toward the camera (+Z)
    /// the ground before a building counts as under it, and <paramref name="ground"/> the tile's ground when roads cut
    /// it up: only the piece its house stands on is the house's own.</summary>
    private Func<Flat, bool> YardsTaken(TileId tile, List<ImprovementSite> sites, Dictionary<TileId, int> worked, float front,
        TileGround? ground = null)
    {
        var buildings = new List<(GroundBox Ground, float Reach)>();
        var yards = new List<HouseYard>();
        HouseYard? own = null;
        foreach (var (t, move) in Around(tile))
        {
            if (!worked.TryGetValue(t, out int site)) continue;
            foreach (var (under, reach) in _improvements.Footprints(sites[site]))
                buildings.Add((under with { Centre = under.Centre + move }, reach + YardMargin));
            if (_improvements.YardOf(sites[site]) is not { } yard) continue;
            if (t == tile) own = yard;
            else yards.Add(new HouseYard(yard.House with { Centre = yard.House.Centre + move }));
        }
        int home = own is { } house && ground != null ? ground.PieceAt(house.House.Centre) : -1;
        return p =>
        {
            if (own is { } mine && mine.Holds(p, ground == null || ground.PieceAt(p) == home)) return true;
            foreach (var yard in yards)
                if (yard.Holds(p, own: false)) return true;
            foreach (var (under, reach) in buildings)
                if (under.DistanceSquared(p - new Flat(0, Math.Clamp(p.Y - under.Centre.Y, 0, front))) < reach * reach) return true;
            return false;
        };
    }

    /// <summary>Whether a point lies on a field of a tile round this one, or on the path beside it.</summary>
    private Func<Flat, bool> FieldsTaken(TileId tile, List<ImprovementSite> sites, Dictionary<TileId, int> worked)
    {
        var fields = new List<GroundBox>();
        foreach (var (t, move) in Around(tile))
            if (t != tile && worked.TryGetValue(t, out int site))
                foreach (var plot in sites[site].Fields)
                    fields.Add(new GroundBox(plot.Centre + move, plot.Along, new Flat(plot.HalfLength, plot.HalfWidth)).Wider(FieldPlan.Verge + TileGround.Error));
        return p =>
        {
            foreach (var field in fields)
                if (field.DistanceSquared(p) == 0) return true;
            return false;
        };
    }
}
