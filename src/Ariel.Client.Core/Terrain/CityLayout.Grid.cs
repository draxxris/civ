using Ariel.Game;

namespace Ariel.Client.Terrain;

/// <summary>
/// The modern city: a street grid instead of scattered buildings. Square blocks <see cref="GridPitch"/> apart, with a
/// street crossing at the tile centre, fill from the centre out: each holds one tower, one slab, or two low blocks side
/// by side, sized as the building kits are modelled so nothing is squeezed. A big city opens a paved plaza on one of the
/// four central blocks and turns some blocks further out into parks. Streets run round every block in use, cut short at
/// the city's edge or wall. A road or gate along a grid axis runs down a grid street; one across the grid keeps its own clear
/// street through it.
/// </summary>
public static partial class CityLayout
{
    /// <summary>Distance between grid street centre lines.</summary>
    public const double GridPitch = 0.34;
    /// <summary>Half the width of a grid street.</summary>
    public const double GridStreetHalfWidth = 0.025;
    /// <summary>Pavement between a grid street and the buildings of its block: with the street's half width, at least a road
    /// street's half width (<see cref="StreetHalfWidth"/>), so a road down a grid street stays clear.</summary>
    public const double Sidewalk = 0.016;

    /// <summary>Half the buildable square inside a block.</summary>
    public static double BlockHalf => GridPitch / 2 - GridStreetHalfWidth - Sidewalk;

    /// <summary>Parks in a city of each density tier (1 to 4).</summary>
    private static int Parks(int tier) => tier switch { 1 => 0, 2 => 1, 3 => 1, _ => 2 };

    private static CityPlan GridPlan(CityLayoutInput input)
    {
        var random = new Random(input.Seed);
        int tier = Tier(input.Population);
        // A road along a grid axis runs down a grid street already; only roads across the grid cut their own.
        var streets = Streets(input).Where(u => Math.Abs(u.X) > 1e-6 && Math.Abs(u.Z) > 1e-6).ToList();
        double edge = InnerEdge(input);
        double gap = 0.014;
        int insideLeft = InsideCount(input.Population), outsideLeft = OutsideCount(input.Population, input.Walls != null);
        double band = tier == 3 ? 0.18 : 0.32;
        double reach = (input.Walls?.Reach ?? edge) + (input.Walls is { } w ? w.Outer + WallGap + band : 0);
        int span = (int)Math.Ceiling(reach / GridPitch) + 1;

        // Blocks centred between the grid lines, nearest the centre first; a little jitter breaks ties between rings.
        var cells = new List<(double X, double Z, double Order)>();
        for (int i = -span; i < span; i++)
            for (int j = -span; j < span; j++)
            {
                double x = (i + 0.5) * GridPitch, z = (j + 0.5) * GridPitch;
                if (HexDistance(x, z) > reach + GridPitch / 2) continue;
                cells.Add((x, z, Math.Sqrt(x * x + z * z) + 0.06 * random.NextDouble()));
            }
        cells.Sort((a, b) => a.Order.CompareTo(b.Order));

        // Open spaces first: a plaza on one of the four central blocks, then parks on blocks of the ring the city's
        // buildings reach (about two buildings to a block), never on the central four.
        var spaces = new List<CitySpace>();
        var plazas = tier >= 3 ? cells.Take(4).Where(c => SpaceFits(input, streets, edge, c.X, c.Z)).Take(1).ToList() : [];
        foreach (var c in plazas) spaces.Add(new CitySpace(CitySpaceKind.Plaza, c.X, c.Z, BlockHalf, random.Next(1 << 16)));
        int reached = 4 + (insideLeft + 1) / 2 + Parks(tier);
        var candidates = cells.Skip(4).Take(Math.Max(0, reached - 4)).Where(c => SpaceFits(input, streets, edge, c.X, c.Z))
            .OrderBy(_ => random.Next()).Take(Parks(tier)).ToList();
        foreach (var c in candidates) spaces.Add(new CitySpace(CitySpaceKind.Park, c.X, c.Z, BlockHalf, random.Next(1 << 16)));

        var lots = new List<CityLot>();
        var used = spaces.Select(s => (s.X, s.Z)).ToList();
        foreach (var (x, z, _) in cells)
        {
            if (insideLeft <= 0 && outsideLeft <= 0) break;
            if (spaces.Any(s => s.X == x && s.Z == z)) continue;
            int before = lots.Count;
            foreach (var lot in BlockLots(random, input, x, z, edge))
            {
                if (lot.Outside ? outsideLeft <= 0 : insideLeft <= 0) continue;
                if (lot.Outside && input.Walls!.Beyond(lot.X, lot.Z) is var beyond
                    && (beyond < input.Walls.Outer + WallGap || beyond > input.Walls.Outer + WallGap + band)) continue;
                if (!Fits(lot, lots, input, streets, edge, gap, lot.Outside)) continue;
                lots.Add(lot);
                if (lot.Outside) outsideLeft--; else insideLeft--;
            }
            if (lots.Count > before) used.Add((x, z));
        }

        var runs = GridStreets(input, edge, used);
        if (input.Walls is { } ring) return new CityPlan(lots, ring.Outline) { Streets = runs, Spaces = spaces };
        double ground = Math.Min(OpenEdge + 0.04, lots.Select(MaxHexDistance)
            .Concat(spaces.SelectMany(s => s.Corners()).Select(c => HexDistance(c.X, c.Z)))
            .Concat(runs.SelectMany(r => new[] { HexDistance(r.X0, r.Z0), HexDistance(r.X1, r.Z1) }))
            .DefaultIfEmpty(0.2).Max() + 0.06);
        return new CityPlan(lots, Hexagon(ground)) { Streets = runs, Spaces = spaces };
    }

    /// <summary>The buildings of one block centred on (x, z): a tower, a slab turned along either axis, or two low blocks
    /// split across the block, each no bigger than its share of the block.</summary>
    private static IEnumerable<CityLot> BlockLots(Random random, CityLayoutInput input, double x, double z, double edge)
    {
        double rim = HexDistance(x, z) / Math.Max(edge, 0.01);
        bool outside = input.Walls is { } walls && walls.Beyond(x, z) > 0;
        var kind = KindAt(random, input, rim, outside);
        double half = BlockHalf, room = 2 * half;
        if (kind is CityLotKind.Tower or CityLotKind.Slab)
        {
            var lot = Shape(random, input, kind, x, z, rim, outside);
            double yaw = kind == CityLotKind.Slab && random.Next(2) == 0 ? Math.PI / 2 : 0;
            yield return lot with { X = x, Z = z, Yaw = yaw, Width = Math.Min(lot.Width, room), Depth = Math.Min(lot.Depth, room) };
            yield break;
        }
        // Two blocks side by side across the block: along x or along z.
        bool alongX = random.Next(2) == 0;
        double share = (room - 0.014) / 2;
        foreach (int side in new[] { -1, 1 })
        {
            double cx = alongX ? x : x + side * (share + 0.014) / 2, cz = alongX ? z + side * (share + 0.014) / 2 : z;
            var lot = Shape(random, input, CityLotKind.Block, cx, cz, rim, outside);
            // Each block's width runs along the street it faces; its depth fits its half of the block.
            yield return lot with { X = cx, Z = cz, Yaw = alongX ? 0 : Math.PI / 2, Width = Math.Min(lot.Width, room), Depth = Math.Min(lot.Depth, share) };
        }
    }

    /// <summary>True when a whole block centred on (x, z) is inside the city and buildable, clear of walls and road
    /// streets: a park or plaza must not be cut by anything.</summary>
    private static bool SpaceFits(CityLayoutInput input, List<(double X, double Z)> streets, double edge, double x, double z)
    {
        var block = new CityLot(CityLotKind.Block, x, z, 0, 2 * BlockHalf, 2 * BlockHalf, 0, 0, 0, false);
        foreach (var (cx, cz) in block.Corners())
        {
            if (input.Walls is { } ring ? ring.Beyond(cx, cz) > -WallGap : HexDistance(cx, cz) > edge) return false;
            if (!input.Buildable(cx, cz)) return false;
        }
        if (input.Walls is { } walls && walls.Obstacles.Any(o => Overlaps(Grow(block, WallGap), o))) return false;
        return !InStreet(block, streets) && input.Buildable(x, z);
    }

    /// <summary>The streets round every block in use: each side of each block once, reaching across the crossings, cut
    /// back to where the city ground is (inside the wall line or the open edge).</summary>
    private static List<CityStreet> GridStreets(CityLayoutInput input, double edge, List<(double X, double Z)> used)
    {
        var sides = new HashSet<(long, long, long, long)>();
        var runs = new List<CityStreet>();
        double h = GridPitch / 2, over = GridStreetHalfWidth;
        foreach (var (x, z) in used)
        {
            var corners = new[] { (x - h, z - h), (x + h, z - h), (x + h, z + h), (x - h, z + h) };
            for (int k = 0; k < 4; k++)
            {
                var a = corners[k];
                var b = corners[(k + 1) % 4];
                var key = Key(a, b);
                if (!sides.Add(key)) continue;
                double dx = Math.Sign(b.Item1 - a.Item1) * over, dz = Math.Sign(b.Item2 - a.Item2) * over;
                if (Clip(input, edge, (a.Item1 - dx, a.Item2 - dz), (b.Item1 + dx, b.Item2 + dz)) is { } run) runs.Add(run);
            }
        }
        return runs;

        static (long, long, long, long) Key((double, double) a, (double, double) b)
        {
            long ax = (long)Math.Round(a.Item1 * 1000), az = (long)Math.Round(a.Item2 * 1000);
            long bx = (long)Math.Round(b.Item1 * 1000), bz = (long)Math.Round(b.Item2 * 1000);
            return (ax, az).CompareTo((bx, bz)) <= 0 ? (ax, az, bx, bz) : (bx, bz, ax, az);
        }
    }

    /// <summary>The part of a street from a to b that lies on city ground, or null when too little does.</summary>
    private static CityStreet? Clip(CityLayoutInput input, double edge, (double X, double Z) a, (double X, double Z) b)
    {
        bool On(double x, double z) => input.Walls is { } ring ? ring.Beyond(x, z) < -WallGap - GridStreetHalfWidth
            : HexDistance(x, z) <= edge + 0.02;
        const int steps = 24;
        int first = -1, last = -1, bestFirst = -1, bestLast = -1;
        for (int s = 0; s <= steps; s++)
        {
            double t = s / (double)steps;
            if (On(a.X + (b.X - a.X) * t, a.Z + (b.Z - a.Z) * t))
            {
                if (first < 0) first = s;
                last = s;
                if (last - first > bestLast - bestFirst) (bestFirst, bestLast) = (first, last);
            }
            else first = -1;
        }
        if (bestFirst < 0 || bestLast - bestFirst < 3) return null;
        double t0 = bestFirst / (double)steps, t1 = bestLast / (double)steps;
        return new CityStreet(a.X + (b.X - a.X) * t0, a.Z + (b.Z - a.Z) * t0, a.X + (b.X - a.X) * t1, a.Z + (b.Z - a.Z) * t1);
    }
}
