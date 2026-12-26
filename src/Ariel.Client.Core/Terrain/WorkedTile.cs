using System.Numerics;
using Ariel.Game;

namespace Ariel.Client.Terrain;

/// <summary>The ground the buildings of a worked tile take: under each, with how far round it the building reaches, and
/// the yard of its house, if it has one.</summary>
internal sealed record WorkedBuildings(IReadOnlyList<(GroundBox Ground, float Reach)> Standing, HouseYard? House)
{
    public bool Equals(WorkedBuildings? other) => ReferenceEquals(this, other)
        || (other != null && House == other.House && Standing.SequenceEqual(other.Standing));

    public override int GetHashCode() => HashCode.Combine(Standing.Count, House);
}

/// <summary>
/// One worked tile with everything its layout depends on, and the planning of that layout from it. Whatever the planning
/// reads is a member here or, by the sea or a river, the height field it is handed, so comparing these members is enough to tell
/// whether a layout still holds (<see cref="WorkedGround"/>, which keeps them up to date). Arrays over the tiles round it
/// have the tile itself first and then its neighbours in <c>Hex.Directions</c> order.
/// </summary>
internal sealed class WorkedTile
{
    public const int Places = 7;

    /// <summary>Clear ground kept round a building's footprint, and between a route and what is planted or built beside it:
    /// outside the middle of its verge, or outside all of a route on supports.</summary>
    private const float YardMargin = 0.03f, RouteMargin = 0.02f;
    /// <summary>The height at or under which the ground is sea.</summary>
    private const float SeaLevel = 0.0005f;

    /// <summary>The tiles round this one, and what moves each beside it where the map wraps; null beyond the map's edge.</summary>
    public readonly (TileId Tile, Vector2 Move)?[] Around = new (TileId, Vector2)?[Places];
    private readonly Vector2 _middle;
    /// <summary>The unwrapped centres of the six neighbours, so a tile across the wrap seam lies beside this one.</summary>
    private readonly Vector2[] _centres = new Vector2[Places - 1];

    /// <summary>The site itself.</summary>
    public WorkedSite Site;
    /// <summary>The routes on each tile, or null.</summary>
    public readonly RouteTilePlan?[] Routes = new RouteTilePlan?[Places];
    /// <summary>Whether the sea or a river may take ground here, so the height field has to be asked.</summary>
    public bool Wet;
    /// <summary>The buildings of each worked tile, or null.</summary>
    public readonly WorkedBuildings?[] Buildings = new WorkedBuildings?[Places];
    /// <summary>Whether each tile is worked in fields rather than rows, so a field may lie across the edge to it.</summary>
    public readonly bool[] Farmed = new bool[Places];
    /// <summary>The fields already laid on each neighbour, which those along a road here keep off.</summary>
    public readonly IReadOnlyList<FieldPlot>[] FieldsBeside = Enumerable.Repeat<IReadOnlyList<FieldPlot>>([], Places).ToArray();

    public WorkedTile(HexGrid grid, TileId tile, double period)
    {
        var hex = grid.HexOf(tile);
        _middle = CentreOf(hex);
        Around[0] = (tile, Vector2.Zero);
        for (int d = 0; d < 6; d++)
        {
            _centres[d] = CentreOf(hex.Neighbor(d));
            if (grid.Neighbor(tile, d) is not TileId near || near == tile) continue;
            float apart = _middle.X - CentreOf(grid.HexOf(near)).X;
            bool wraps = grid.Spec.Wrap && Math.Abs(apart) > period / 2;
            Around[d + 1] = (near, new Vector2(wraps ? (float)(Math.Round(apart / period) * period) : 0, 0));
        }
    }

    private static Vector2 CentreOf(Hex hex)
    {
        var (x, z) = hex.ToPixel(1);
        return new Vector2((float)x, (float)z);
    }

    /// <summary>The tile's own routes, which cut its ground up, or null.</summary>
    public RouteTilePlan? Road => Routes[0];

    /// <summary>Whether two route plans take the same ground and lead the same way: all that is read of one here.</summary>
    public static bool SameRoutes(RouteTilePlan? a, RouteTilePlan? b)
    {
        if (ReferenceEquals(a, b)) return true;
        if (a == null || b == null || a.Look != b.Look || a.Centre != b.Centre || a.Paths.Count != b.Paths.Count) return false;
        for (int i = 0; i < a.Paths.Count; i++)
        {
            var (p, q) = (a.Paths[i], b.Paths[i]);
            if (p.Own != q.Own || p.Samples.Count != q.Samples.Count) return false;
            for (int s = 0; s < p.Samples.Count; s++)
                if (p.Samples[s].Position != q.Samples[s].Position) return false;
        }
        return true;
    }

    /// <summary>The ground between the tile's roads, before anything is built or planted.</summary>
    public TileGround Ground(TerrainField field) => new(Road!, Site.Along, GroundTaken(field, TileGround.Error));

    /// <summary>The ground the buildings stand on once they keep off the roads that leave <paramref name="ground"/>. Linked
    /// parts (<see cref="IWorkedModels.LinksOf"/>) keep their places against one another (<see cref="LinkedParts"/>).</summary>
    public IReadOnlyList<GroundBox?>? MovedYard(TileGround ground, TerrainField field, IWorkedModels models)
    {
        var yard = models.UsualYard(Site).ToArray();
        int house = models.HousePart(Site);
        var links = models.LinksOf(Site);
        // The house first, and first within its own group, so that the group turns as the house does.
        var groups = Enumerable.Range(0, yard.Length).Where(i => yard[i] != null).OrderBy(i => i != house)
            .GroupBy(i => links.Count == 0 ? i : links[i]).Select(g => g.ToArray()).ToArray();
        if (!Site.Farmland)
        {
            var shapes = models.ShapesOf(Site);
            var units = groups.Select(g => new ClearedUnit(LinkedParts.Around(g.Select(i => yard[i]!.Value).ToArray()),
                g.SelectMany(i => shapes[i]).ToArray())).ToArray();
            // A river or the sea is where some models belong, so only a road moves them.
            if (RoadClearing.Cleared(ground, GroundTaken(field, water: false), units) is not { } cleared) return null;
            for (int k = 0; k < groups.Length; k++)
                if (cleared[k] is { } to)
                    foreach (int i in groups[k]) yard[i] = LinkedParts.Carried(yard[i]!.Value, units[k].Around, to);
            return yard;
        }
        var usual = groups.Select(g => LinkedParts.Around(g.Select(i => yard[i]!.Value).ToArray())).ToArray();
        var places = YardPlan.Places(ground, usual);
        for (int k = 0; k < groups.Length; k++)
            foreach (int i in groups[k])
                yard[i] = places[k] is not { } place ? null
                    : groups[k].Length == 1 ? place : LinkedParts.Carried(yard[i]!.Value, usual[k], place);
        return yard;
    }

    /// <summary>The ground the buildings take: moved parts (<paramref name="yard"/>) cover their whole box, and those at their usual places
    /// a disc about as wide as their foot.</summary>
    public WorkedBuildings BuildingsOf(IReadOnlyList<GroundBox?>? yard, IWorkedModels models)
    {
        int house = models.HousePart(Site);
        var home = house >= 0 ? (yard ?? models.UsualYard(Site))[house] : null;
        return new WorkedBuildings(yard != null ? yard.Where(box => box != null).Select(box => (box!.Value, 0f)).ToArray()
            : models.UsualFootprints(Site).ToArray(), home is { } box ? new HouseYard(box) : null);
    }

    /// <summary>The rows of the crop, on the ground between the roads (null for an open tile). They keep to their own tile.</summary>
    public IReadOnlyList<CropCell> Cells(TileGround? ground, CropRows rows, TerrainField field, ContourRows bent)
    {
        var built = YardsTaken(rows.Hides, ground);
        if (ground != null)
        {
            ground.Clear(built);
            return rows.Bends ? bent.Cells(ground, Road!, rows, Site.Seed)
                : RoadsideRows.Cells(ground, rows, Site.Seed);
        }
        var taken = GroundTaken(field);
        return CropPlan.Cells(_middle, Site.Along, rows, Site.Seed, p => taken(p) || built(p));
    }

    /// <summary>The fields of an open tile, which are part of the patchwork that farms side by side share.</summary>
    public IReadOnlyList<FieldPlot> Patchwork(TerrainField field)
    {
        var (taken, built) = (GroundTaken(field), YardsTaken(0));
        return FieldPlan.Plots(_middle, _centres.Select((centre, d) => (centre, Farmed[d + 1])).ToArray(), 1f, p => taken(p) || built(p));
    }

    /// <summary>The fields along the roads of the tile, off the patchwork that reaches in from the farms round it.</summary>
    public IReadOnlyList<FieldPlot> RoadsideFields(TileGround ground)
    {
        ground.Clear(YardsTaken(0, ground));
        ground.Clear(FieldsTaken());
        return RoadsideRows.Fields(ground, Site.Seed);
    }

    /// <summary>Whether a point on or beside the tile is not free ground: the sea, a river, or a route or
    /// <paramref name="more"/> beside one.</summary>
    private Func<Vector2, bool> GroundTaken(TerrainField field, float more = 0, bool water = true)
    {
        // Asking the height field is slow, and only worth it by the sea or a river.
        bool wet = water && Wet;
        // Each with the corners of the ground it can reach, which most points lie outside.
        var lines = new List<(Vector2[] Line, float Reach, Vector2 Least, Vector2 Most)>();
        void Add(Vector2[] line, float reach) =>
            lines.Add((line, reach, line.Aggregate(Vector2.Min) - new Vector2(reach), line.Aggregate(Vector2.Max) + new Vector2(reach)));
        for (int i = 0; i < Places; i++)
        {
            if (Routes[i] is not { } plan) continue;
            var move = Around[i]!.Value.Move;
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

    /// <summary>Whether a point on or beside the tile lies under a building of a worked tile, on this tile or any round it,
    /// or in the yard of a house there (<see cref="HouseYard"/>). <paramref name="front"/> is how far toward the camera (+Z)
    /// the ground before a building counts as under it, and <paramref name="ground"/> the tile's ground when roads cut
    /// it up: only the piece its house stands on is the house's own.</summary>
    private Func<Vector2, bool> YardsTaken(float front, TileGround? ground = null)
    {
        var buildings = new List<(GroundBox Ground, float Reach)>();
        var yards = new List<HouseYard>();
        for (int i = 0; i < Places; i++)
        {
            if (Buildings[i] is not { } there) continue;
            var move = Around[i]!.Value.Move;
            foreach (var (under, reach) in there.Standing) buildings.Add((under with { Centre = under.Centre + move }, reach + YardMargin));
            if (i > 0 && there.House is { } yard) yards.Add(new HouseYard(yard.House with { Centre = yard.House.Centre + move }));
        }
        var own = Buildings[0]!.House;
        int home = own is { } house && ground != null ? ground.PieceAt(house.House.Centre) : -1;
        return p =>
        {
            if (own is { } mine && mine.Holds(p, ground == null || ground.PieceAt(p) == home)) return true;
            foreach (var yard in yards)
                if (yard.Holds(p, own: false)) return true;
            foreach (var (under, reach) in buildings)
                if (under.DistanceSquared(p - new Vector2(0, Math.Clamp(p.Y - under.Centre.Y, 0, front))) < reach * reach) return true;
            return false;
        };
    }

    /// <summary>Whether a point lies on a field of a tile round this one, or on the path beside it.</summary>
    private Func<Vector2, bool> FieldsTaken()
    {
        var fields = new List<GroundBox>();
        for (int i = 1; i < Places; i++)
            foreach (var plot in FieldsBeside[i])
                fields.Add(new GroundBox(plot.Centre + Around[i]!.Value.Move, plot.Along, new Vector2(plot.HalfLength, plot.HalfWidth)).Wider(FieldPlan.Verge + TileGround.Error));
        return p =>
        {
            foreach (var field in fields)
                if (field.DistanceSquared(p) == 0) return true;
            return false;
        };
    }
}
