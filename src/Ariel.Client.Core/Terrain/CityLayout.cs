using Ariel.Game;

namespace Ariel.Client.Terrain;

/// <summary>One building shape. The renderer has one model per kind.</summary>
public enum CityLotKind
{
    /// <summary>Round wattle walls under a conical thatch roof.</summary>
    RoundHut,
    /// <summary>A small rectangular hut under a thatched gable roof.</summary>
    Hut,
    /// <summary>A timber-framed house with two or more floors under a steep gable roof.</summary>
    TimberHouse,
    /// <summary>A detached brick house under a slate gable roof, with a chimney.</summary>
    House,
    /// <summary>A long row of joined brick houses under one slate roof, with chimneys.</summary>
    Terrace,
    /// <summary>A stone church with a tower and a spire.</summary>
    Church,
    /// <summary>A flat-roofed modern block.</summary>
    Block,
    /// <summary>A tower on a square lot: tall ones step back near the top.</summary>
    Tower,
    /// <summary>A long rectangular mid-rise slab, shorter than the towers around it.</summary>
    Slab,
    /// <summary>A raised station where a maglev or jumplane line enters the city, its deck at the line's height, Width
    /// along the line (CityLayout.Props.cs).</summary>
    ElevatedStation,
    /// <summary>A railway station where a railroad enters the city: the track runs in at ground level under a train
    /// shed to buffer stops facing the city's street, Width along the line (CityLayout.Props.cs).</summary>
    RailStation,
}

/// <summary>
/// One building, relative to the city tile centre in world units (+Z toward the camera). Width runs along the local X
/// axis and Depth along the local Z axis before the turn. Yaw turns about +Y, as Godot's <c>Basis(Vector3.Up, yaw)</c>
/// does, so local +X ends at (cos yaw, -sin yaw). Height is the wall height above the ground, without the roof.
/// Outside is true for a building that spills outside the city walls.
/// </summary>
public readonly record struct CityLot(CityLotKind Kind, double X, double Z, double Yaw, double Width, double Depth,
    double Height, int Floors, int Variant, bool Outside)
{
    /// <summary>The four footprint corners, in order around the rectangle.</summary>
    public (double X, double Z)[] Corners()
    {
        double c = Math.Cos(Yaw), s = Math.Sin(Yaw), hw = Width / 2, hd = Depth / 2, x = X, z = Z;
        (double, double) At(double lx, double lz) => (x + lx * c + lz * s, z - lx * s + lz * c);
        return [At(-hw, -hd), At(hw, -hd), At(hw, hd), At(-hw, hd)];
    }

    /// <summary>Half the footprint diagonal: every corner is this close to the centre.</summary>
    public double Reach => Math.Sqrt(Width * Width + Depth * Depth) / 2;

    /// <summary>How far the building's model reaches past its footprint on each side, along Width and along Depth: eaves,
    /// a jettied upper floor, a doorstep. Measured from tools/art/city_buildings.py's models at their nominal size, which
    /// a lot stretches only a little. The modern blocks stand on their footprints.</summary>
    public (double Width, double Depth) Overhang => Kind switch
    {
        CityLotKind.RoundHut => (0.022, 0.03),
        CityLotKind.Hut => (0.016, 0.026),
        CityLotKind.TimberHouse => (0.016, 0.027),
        CityLotKind.House => (0.012, 0.026),
        CityLotKind.Terrace => (0.007, 0.029),
        CityLotKind.Church => (0.012, 0.026),
        _ => (0, 0),
    };

    /// <summary>The whole building as seen from above: the footprint grown by its <see cref="Overhang"/>.</summary>
    public CityLot Extent => this with { Width = Width + 2 * Overhang.Width, Depth = Depth + 2 * Overhang.Depth };
}

/// <summary>
/// The city wall ring in tile-local coordinates (world units, tile centre at the origin), from
/// <see cref="CityWallPlan"/>. Outline is the wall line: a star-shaped polygon about the centre, counter-clockwise in
/// (x, z). Obstacles are the convex footprints of the wall parts (curtains, towers, gate, ditch). Outer is how far the
/// parts reach out of the outline. GateAngle is the direction of the gate from the centre (atan2 of z and x), or null
/// when the ring has no gate.
/// </summary>
public sealed record CityWalls(IReadOnlyList<(double X, double Z)> Outline, IReadOnlyList<(double X, double Z)[]> Obstacles,
    double? GateAngle, double Outer)
{
    /// <summary>Signed distance from the outline: positive outside the wall line, negative inside.</summary>
    public double Beyond(double x, double z) => Beyond(Outline, x, z);

    /// <summary>The largest hex distance of an outline corner.</summary>
    public double Reach => Outline.Max(p => CityLayout.HexDistance(p.X, p.Z));

    /// <summary>The mean hex distance of the outline corners: the ring's rough size.</summary>
    public double Size => Outline.Average(p => CityLayout.HexDistance(p.X, p.Z));

    /// <summary>Signed distance from a closed polygon: positive outside, negative inside (even-odd rule).</summary>
    public static double Beyond(IReadOnlyList<(double X, double Z)> polygon, double x, double z)
    {
        double nearest = double.MaxValue;
        bool inside = false;
        for (int i = 0, j = polygon.Count - 1; i < polygon.Count; j = i++)
        {
            var (ax, az) = polygon[j];
            var (bx, bz) = polygon[i];
            if ((bz > z) != (az > z) && x < ax + (z - az) * (bx - ax) / (bz - az)) inside = !inside;
            double dx = bx - ax, dz = bz - az, length = dx * dx + dz * dz;
            double t = length < 1e-12 ? 0 : Math.Clamp(((x - ax) * dx + (z - az) * dz) / length, 0, 1);
            double px = ax + dx * t - x, pz = az + dz * t - z;
            nearest = Math.Min(nearest, px * px + pz * pz);
        }
        return inside ? -Math.Sqrt(nearest) : Math.Sqrt(nearest);
    }
}

/// <summary>
/// The input for one city layout. Seed makes the layout repeatable. Roads is a bit mask in <c>Hex.Directions</c> order:
/// a set bit keeps a street clear from the centre toward that neighbour. Buildable says whether a tile-local point may
/// hold a building (dry, flat enough, not on a river). The renderer adds more rules for points on neighbour tiles.
/// </summary>
public sealed record CityLayoutInput(int Seed, int Population, CityStyle Style, CityWalls? Walls, int Roads,
    Func<double, double, bool> Buildable)
{
    /// <summary>What marks the city's streets (<see cref="CityPlan.Props"/>).</summary>
    public CityLandmark Landmark { get; init; }
    /// <summary>A bit mask in <c>Hex.Directions</c> order of the roads raised on a deck (maglev and jumplane lines), each
    /// ending in an elevated station.</summary>
    public int ElevatedStations { get; init; }
    /// <summary>A bit mask in <c>Hex.Directions</c> order of the roads that are railroads, each ending in a railway station.
    /// A direction in both masks takes the elevated station.</summary>
    public int RailStations { get; init; }
}

/// <summary>A planned city: its buildings and the outline the ground underlay must cover, a polygon star-shaped about
/// the tile centre: the wall line, or a hex round the buildings of a city without walls. A modern city also has a grid of
/// streets and open spaces (parks and plazas) between its blocks.</summary>
public sealed record CityPlan(IReadOnlyList<CityLot> Lots, IReadOnlyList<(double X, double Z)> Ground)
{
    public IReadOnlyList<CityStreet> Streets { get; init; } = [];
    public IReadOnlyList<CitySpace> Spaces { get; init; } = [];
    /// <summary>Where each road enters the city ground; the city draws its own street from the centre to each.</summary>
    public IReadOnlyList<CityEntry> Entries { get; init; } = [];
    /// <summary>The landmark or the street lamps of the city (<see cref="CityLayoutInput.Landmark"/>).</summary>
    public IReadOnlyList<CityProp> Props { get; init; } = [];
}

/// <summary>Where a road enters the city: the city's street toward neighbour <paramref name="Direction"/>
/// (<c>Hex.Directions</c> order) runs straight from the tile centre along <see cref="CityLayout.DirectionAngle"/> to the
/// ground outline, <paramref name="Reach"/> from the centre. A map route stops there and the city's street takes over.</summary>
public readonly record struct CityEntry(int Direction, double Reach)
{
    public (double X, double Z) Unit => (Math.Cos(CityLayout.DirectionAngle(Direction)), Math.Sin(CityLayout.DirectionAngle(Direction)));
}

/// <summary>A straight street of the city grid, from (X0, Z0) to (X1, Z1) along its centre line,
/// <see cref="CityLayout.GridStreetHalfWidth"/> wide on each side.</summary>
public readonly record struct CityStreet(double X0, double Z0, double X1, double Z1);

/// <summary>What fills an open grid block: a park of lawn and trees, or a paved plaza with a fountain.</summary>
public enum CitySpaceKind { Park, Plaza }

/// <summary>An open grid block: a square centred on (X, Z), Half across each way, its sides along the grid axes.</summary>
public readonly record struct CitySpace(CitySpaceKind Kind, double X, double Z, double Half, int Variant)
{
    public (double X, double Z)[] Corners() => [(X - Half, Z - Half), (X + Half, Z - Half), (X + Half, Z + Half), (X - Half, Z + Half)];
}

/// <summary>
/// Places the buildings of a city on its tile. The placement is procedural and repeatable: the same input always gives
/// the same layout. Walls come first: no building overlaps a wall part, and buildings stay inside the ring unless the
/// city is large enough to spill outside. City size sets how many buildings there are, how close they stand and how
/// tall they are:
/// <list type="bullet">
/// <item>Size 1-5: a few scattered buildings near the centre.</item>
/// <item>Size 6-10: more buildings, closer together.</item>
/// <item>Size 11-15: a very dense town. A few buildings spill outside the walls.</item>
/// <item>Size 16 and up: very dense, with multi-storey buildings. More buildings spill outside the walls.</item>
/// </list>
/// Buildings never stand in a street (from the centre toward each road and toward the gate). Modern cities are laid out
/// on a street grid instead, with parks and a plaza (CityLayout.Grid.cs).
/// </summary>
public static partial class CityLayout
{
    /// <summary>Hex distance that buildings keep to when the city has no walls.</summary>
    public const double OpenEdge = 0.78;
    /// <summary>Half the width of a street.</summary>
    public const double StreetHalfWidth = 0.04;
    /// <summary>Clearance between a building and a wall part.</summary>
    public const double WallGap = 0.025;
    /// <summary>Every building size and storey height is multiplied by this. The Blender city models are built at this
    /// scale (tools/art/city_buildings.py, city_towers.py), so a storey of a model is a storey here.</summary>
    public const double BuildingScale = 1.6;
    /// <summary>The storey height per style, in world units: one storey-high piece of the modern kit
    /// (<see cref="TowerStack"/>), and the storeys the residence models are built with.</summary>
    public static double StoreyHeight(CityStyle style) => BuildingScale * style switch
    {
        CityStyle.Huts => 0.04,
        CityStyle.Victorian => 0.036,
        _ => 0.03,
    };

    /// <summary>Density tier 1-4 from city size.</summary>
    public static int Tier(int population) => population switch
    {
        <= 5 => 1,
        <= 10 => 2,
        <= 15 => 3,
        _ => 4,
    };

    /// <summary>Hex distance from the tile centre: the largest projection on the three edge normals of a pointy-top hex
    /// (0, 60 and 120 degrees). A point on the edge of a hex with inradius r has a hex distance of r.</summary>
    public static double HexDistance(double x, double z)
    {
        const double S = 0.8660254037844386;
        return Math.Max(Math.Abs(x), Math.Max(Math.Abs(0.5 * x + S * z), Math.Abs(-0.5 * x + S * z)));
    }

    /// <summary>Direction of neighbour <paramref name="direction"/> (Hex.Directions order) as an angle atan2(z, x).</summary>
    public static double DirectionAngle(int direction) => direction switch
    {
        0 => 0,
        1 => -Math.PI / 3,
        2 => -2 * Math.PI / 3,
        3 => Math.PI,
        4 => 2 * Math.PI / 3,
        _ => Math.PI / 3,
    };

    /// <summary>How many buildings stand inside the city (or on its tile when it has no walls).</summary>
    public static int InsideCount(int population)
    {
        int p = Math.Max(1, population);
        return Tier(p) switch
        {
            1 => 1 + p,
            2 => 7 + 2 * (p - 6),
            3 => 17 + 2 * (p - 11),
            _ => 27 + 2 * Math.Min(p - 16, 12),
        };
    }

    /// <summary>How many buildings spill outside the walls. Zero below size 11 and for cities without walls.</summary>
    public static int OutsideCount(int population, bool walls)
    {
        if (!walls) return 0;
        return Tier(population) switch
        {
            3 => 2 + (population - 11),
            4 => 7 + Math.Min(population - 16, 10),
            _ => 0,
        };
    }

    /// <summary>The city's buildings, ground and streets, with an entry for each road (<see cref="CityEntry"/>). A grid
    /// street the street of an entry runs along is left out, so the two never draw over each other.</summary>
    public static CityPlan Plan(CityLayoutInput input)
    {
        var plan = input.Style == CityStyle.Modern ? GridPlan(input) : ScatteredPlan(input);
        var entries = Entries(input.Roads, plan.Ground);
        plan = plan with { Entries = entries, Streets = plan.Streets.Where(s => !entries.Any(e => Along(e, s))).ToList() };
        plan = WithStations(input, plan);
        return plan with { Props = Props(input, plan) };
    }

    /// <summary>An entry for each road direction, reaching the ground outline.</summary>
    private static List<CityEntry> Entries(int roads, IReadOnlyList<(double X, double Z)> ground)
    {
        var entries = new List<CityEntry>();
        for (int d = 0; d < 6; d++)
            if ((roads & (1 << d)) != 0)
            {
                var entry = new CityEntry(d, 0);
                entries.Add(entry with { Reach = RayReach(ground, entry.Unit) });
            }
        return entries;
    }

    /// <summary>How far a ray from the centre along unit vector <paramref name="u"/> runs before it leaves a polygon that
    /// is star-shaped about the centre.</summary>
    public static double RayReach(IReadOnlyList<(double X, double Z)> polygon, (double X, double Z) u)
    {
        double reach = 0;
        for (int k = 0; k < polygon.Count; k++)
        {
            var a = polygon[k];
            var b = polygon[(k + 1) % polygon.Count];
            double dx = b.X - a.X, dz = b.Z - a.Z;
            double denominator = u.X * dz - u.Z * dx;
            if (Math.Abs(denominator) < 1e-12) continue;
            double t = (a.X * dz - a.Z * dx) / denominator, s = (a.X * u.Z - a.Z * u.X) / denominator;
            if (s >= -1e-9 && s <= 1 + 1e-9 && t > reach) reach = t;
        }
        return reach;
    }

    /// <summary>True when a grid street lies on an entry's street: on its line, within its length.</summary>
    private static bool Along(CityEntry entry, CityStreet street)
    {
        var u = entry.Unit;
        bool On(double x, double z) => Math.Abs(u.X * z - u.Z * x) < 1e-6
            && x * u.X + z * u.Z is var along && along > -GridStreetHalfWidth - 1e-6 && along < entry.Reach + GridStreetHalfWidth;
        return On(street.X0, street.Z0) && On(street.X1, street.Z1);
    }

    private static CityPlan ScatteredPlan(CityLayoutInput input)
    {
        var random = new Random(input.Seed);
        int tier = Tier(input.Population);
        var streets = Streets(input);
        var lots = new List<CityLot>();
        double edge = InnerEdge(input);
        double reach = tier == 1 ? Math.Min(edge, 0.3 + 0.07 * input.Population) : input.Walls?.Reach ?? edge;
        // Between the buildings' extents (eaves to eaves), not their walls.
        double gap = tier switch { 1 => 0.05, 2 => 0.02, 3 => 0.007, _ => 0.004 };
        var inside = new Zone(false, 0, 0);

        if (tier >= 2 && input.Style == CityStyle.Victorian)
            Place(lots, random, input, streets, CityLotKind.Church, edge, Math.Min(reach, 0.4), gap, 1, inside);
        Place(lots, random, input, streets, null, edge, reach, gap, InsideCount(input.Population) - lots.Count, inside);
        if (input.Walls is { } walls)
        {
            double from = walls.Outer + WallGap;
            double band = tier == 3 ? 0.18 : 0.32;
            Place(lots, random, input, streets, null, edge, walls.Reach + from + band, gap,
                OutsideCount(input.Population, true), new Zone(true, from, from + band));
        }
        if (input.Walls is { } ring) return new CityPlan(lots, ring.Outline);
        double ground = Math.Min(OpenEdge + 0.04,
            lots.Where(l => !l.Outside).Select(MaxHexDistance).DefaultIfEmpty(0.2).Max() + 0.06);
        return new CityPlan(lots, Hexagon(ground));
    }

    /// <summary>Where buildings go: inside the city, or outside the walls with their centres between
    /// <paramref name="From"/> and <paramref name="To"/> out of the wall line.</summary>
    private readonly record struct Zone(bool Outside, double From, double To);

    /// <summary>The corners of a hex whose edges lie at hex distance <paramref name="edge"/>, counter-clockwise.</summary>
    public static (double X, double Z)[] Hexagon(double edge)
    {
        double corner = edge / 0.8660254037844386;
        return Enumerable.Range(0, 6).Select(k => (Math.Cos((30 + 60 * k) * Math.PI / 180) * corner,
            Math.Sin((30 + 60 * k) * Math.PI / 180) * corner)).ToArray();
    }

    /// <summary>The rough hex distance of the city's edge, for scaling building size and kind from the centre out:
    /// the ring's size inside walls, else <see cref="OpenEdge"/>.</summary>
    private static double InnerEdge(CityLayoutInput input) =>
        input.Walls is { } walls ? walls.Size - WallGap : OpenEdge;

    private static double MaxHexDistance(CityLot lot) => lot.Corners().Max(c => HexDistance(c.X, c.Z));

    /// <summary>Street directions as unit vectors: one per road, plus the gate.</summary>
    private static List<(double X, double Z)> Streets(CityLayoutInput input)
    {
        var angles = new List<double>();
        for (int d = 0; d < 6; d++)
            if ((input.Roads & (1 << d)) != 0) angles.Add(DirectionAngle(d));
        if (input.Walls?.GateAngle is { } gate && !angles.Any(a => Math.Abs(Math.IEEERemainder(a - gate, Math.Tau)) < 0.2))
            angles.Add(gate);
        return angles.Select(a => (Math.Cos(a), Math.Sin(a))).ToList();
    }

    /// <summary>Try random spots until <paramref name="count"/> buildings fit or the attempts run out. Centres lie within
    /// hex distance <paramref name="reach"/>, and inside the zone: within the walls (or within <paramref name="edge"/>
    /// without walls), or outside the walls between the zone's distances from the wall line.</summary>
    private static void Place(List<CityLot> lots, Random random, CityLayoutInput input, List<(double X, double Z)> streets,
        CityLotKind? kind, double edge, double reach, double gap, int count, Zone zone)
    {
        int placed = 0;
        bool outside = zone.Outside;
        for (int attempt = 0; attempt < 60 * count && placed < count; attempt++)
        {
            double x = (random.NextDouble() * 2 - 1) * reach / 0.8660254037844386;
            double z = (random.NextDouble() * 2 - 1) * reach;
            double d = HexDistance(x, z);
            if (d > reach) continue;
            if (outside && input.Walls!.Beyond(x, z) is var beyond && (beyond < zone.From || beyond > zone.To)) continue;
            var lot = Shape(random, input, kind ?? KindAt(random, input, d / Math.Max(edge, 0.01), outside), x, z, d / edge, outside);
            // A long terrace that does not fit becomes a single house on the same spot, so dense towns stay full.
            if (!Fits(lot, lots, input, streets, edge, gap, outside)
                && (lot.Kind != CityLotKind.Terrace
                    || !Fits(lot = Shape(random, input, CityLotKind.House, x, z, d / edge, outside), lots, input, streets, edge, gap, outside)))
                continue;
            lots.Add(lot);
            placed++;
        }
    }

    private static CityLotKind KindAt(Random random, CityLayoutInput input, double rim, bool outside)
    {
        int tier = Tier(input.Population);
        double roll = random.NextDouble();
        return input.Style switch
        {
            CityStyle.Huts => tier == 4 && !outside ? (roll < 0.7 ? CityLotKind.TimberHouse : CityLotKind.Hut)
                : tier >= 3 && roll < 0.3 ? CityLotKind.TimberHouse
                : roll < 0.5 ? CityLotKind.RoundHut : CityLotKind.Hut,
            CityStyle.Victorian => tier >= 2 && roll < 0.55 && !outside ? CityLotKind.Terrace : CityLotKind.House,
            _ => outside || tier < 2 ? CityLotKind.Block
                : rim < 0.35 + 0.1 * tier && roll < 0.1 * tier ? CityLotKind.Tower
                : tier >= 3 && roll > 1 - 0.1 * tier ? CityLotKind.Slab : CityLotKind.Block,
        };
    }

    /// <summary>The size, turn and height of one building. <paramref name="rim"/> is 0 at the centre and 1 at the edge.</summary>
    private static CityLot Shape(Random random, CityLayoutInput input, CityLotKind kind, double x, double z, double rim, bool outside)
    {
        int tier = Tier(input.Population);
        double storey = StoreyHeight(input.Style);
        double Range(double a, double b) => a + random.NextDouble() * (b - a);
        int Floors(int a, int b) => random.Next(a, b + 1);
        // Town buildings face the nearest street axis (a multiple of 60 degrees); huts turn any way.
        double axis = Math.Round(Math.Atan2(-z, x) / (Math.PI / 3)) * (Math.PI / 3) + Math.PI / 2;
        double yaw = kind is CityLotKind.RoundHut or CityLotKind.Hut ? random.NextDouble() * Math.Tau : axis + Range(-0.04, 0.04);
        int variant = random.Next(1 << 16);
        int floors;
        double w, d;
        switch (kind)
        {
            case CityLotKind.RoundHut:
                w = d = Range(0.055, 0.075);
                floors = 1;
                break;
            case CityLotKind.Hut:
                (w, d, floors) = (Range(0.07, 0.1), Range(0.05, 0.065), 1);
                break;
            case CityLotKind.TimberHouse:
                (w, d, floors) = (Range(0.075, 0.1), Range(0.06, 0.075), tier == 4 ? Floors(2, 3) : 2);
                break;
            case CityLotKind.House:
                (w, d, floors) = (Range(0.07, 0.09), Range(0.06, 0.075), tier == 4 && !outside ? Floors(2, 3) : 2);
                break;
            case CityLotKind.Terrace:
                (w, d, floors) = (Range(0.14, 0.22), Range(0.065, 0.08), tier == 4 ? Floors(3, 4) : 2);
                break;
            case CityLotKind.Church:
                (w, d, floors) = (0.1, 0.2, 3);
                break;
            case CityLotKind.Tower:
                w = d = Range(0.08, 0.11);
                // Downtown: the tallest towers stand nearest the centre.
                double peak = (tier switch { 2 => 6, 3 => 10, _ => 24 }) * (1.1 - 0.6 * rim);
                floors = Math.Max(4, (int)Math.Round(peak * Range(0.7, 1.0)));
                break;
            case CityLotKind.Slab:
                (w, d) = (Range(0.12, 0.15), Range(0.068, 0.082));
                floors = tier == 4 ? Floors(8, 14) : Floors(5, 8);
                break;
            default:
                (w, d) = (Range(0.08, 0.13), Range(0.07, 0.11));
                floors = outside ? Floors(1, 2) : tier switch { 1 => Floors(1, 2), 2 => Floors(1, 3), 3 => Floors(2, 4), _ => Floors(4, 9) };
                break;
        }
        return new CityLot(kind, x, z, yaw, w * BuildingScale, d * BuildingScale, floors * storey, floors, variant, outside);
    }

    private static bool Fits(CityLot lot, List<CityLot> lots, CityLayoutInput input, List<(double X, double Z)> streets,
        double edge, double gap, bool outside)
    {
        var corners = lot.Corners();
        foreach (var (cx, cz) in corners)
        {
            // Inside walls every corner keeps WallGap within the wall line, outside it WallGap beyond it; the wall
            // parts themselves are obstacles below.
            if (input.Walls is { } ring ? (outside ? ring.Beyond(cx, cz) < WallGap : ring.Beyond(cx, cz) > -WallGap)
                : HexDistance(cx, cz) > edge) return false;
        }
        if (InStreet(lot, streets)) return false;
        if (input.Walls is { } walls && walls.Obstacles.Any(o => Overlaps(Grow(lot, WallGap), o))) return false;
        // Whole buildings keep the gap apart, so neither eaves nor a jettied floor reach into a neighbour.
        var extent = lot.Extent;
        foreach (var other in lots)
        {
            var theirs = other.Extent;
            double reach = extent.Reach + theirs.Reach + gap;
            if ((lot.X - other.X) * (lot.X - other.X) + (lot.Z - other.Z) * (lot.Z - other.Z) >= reach * reach) continue;
            if (Overlaps(Grow(extent, gap), theirs.Corners())) return false;
        }
        if (!input.Buildable(lot.X, lot.Z)) return false;
        foreach (var (cx, cz) in corners)
            if (!input.Buildable(cx, cz)) return false;
        return true;
    }

    /// <summary>True when the footprint comes within a street's half width of a street's centre line.</summary>
    private static bool InStreet(CityLot lot, List<(double X, double Z)> streets)
    {
        foreach (var (ux, uz) in streets)
        {
            double along = lot.X * ux + lot.Z * uz;
            if (along < -lot.Reach) continue;
            double across = Math.Abs(lot.X * uz - lot.Z * ux);
            if (across < StreetHalfWidth + lot.Reach) return true;
        }
        return false;
    }

    /// <summary>The footprint grown outward by <paramref name="margin"/> on every side.</summary>
    private static (double X, double Z)[] Grow(CityLot lot, double margin) =>
        (lot with { Width = lot.Width + 2 * margin, Depth = lot.Depth + 2 * margin }).Corners();

    /// <summary>Separating-axis test for two convex polygons.</summary>
    public static bool Overlaps(IReadOnlyList<(double X, double Z)> a, IReadOnlyList<(double X, double Z)> b) =>
        !Separated(a, b) && !Separated(b, a);

    private static bool Separated(IReadOnlyList<(double X, double Z)> a, IReadOnlyList<(double X, double Z)> b)
    {
        for (int i = 0; i < a.Count; i++)
        {
            var p = a[i];
            var q = a[(i + 1) % a.Count];
            double nx = q.Z - p.Z, nz = p.X - q.X;
            double minA = double.MaxValue, maxA = double.MinValue, minB = double.MaxValue, maxB = double.MinValue;
            foreach (var v in a) { double t = v.X * nx + v.Z * nz; minA = Math.Min(minA, t); maxA = Math.Max(maxA, t); }
            foreach (var v in b) { double t = v.X * nx + v.Z * nz; minB = Math.Min(minB, t); maxB = Math.Max(maxB, t); }
            if (maxA < minB || maxB < minA) return true;
        }
        return false;
    }
}
