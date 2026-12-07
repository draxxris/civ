using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>One field of a farm: a rectangle on the ground, its long side along <paramref name="Along"/> (a unit
/// vector). Seed varies what grows on it.</summary>
public readonly record struct FieldPlot(Vector2 Centre, Vector2 Along, float HalfLength, float HalfWidth, uint Seed)
{
    public Vector2 Across => new(-Along.Y, Along.X);

    /// <summary>The point at a share of the half sizes along and across, each in [-1, 1].</summary>
    public Vector2 At(float along, float across) => Centre + Along * (HalfLength * along) + Across * (HalfWidth * across);

    /// <summary>A number in [0, 1) for one detail of this field, the same on every launch.</summary>
    public float Chance(uint salt) => FieldPlan.Unit(Seed, salt);
}

/// <summary>
/// Lays out the fields of a farm tile, engine-free. The fields of the whole map lie on one lattice fixed to the map itself:
/// rows of even depth, each cut into fields of the row's own width and shifted by its own amount, like bricks. A tile
/// owns the fields whose middle lies nearer its centre than any neighbour's, so farms side by side join into one
/// patchwork with no field drawn twice and no seam between them. A field is kept only whole: it is dropped if any part
/// of it reaches onto a tile that is not farmed or onto ground the caller says is taken (a river, a road, water, the
/// farm's own buildings). So the edge of a farm is made of the edges of fields, and its shape follows what is on the
/// tile. A few fields lie fallow, left to the ground.
/// </summary>
public static class FieldPlan
{
    /// <summary>The turn of the lattice against the map's axes, so fields line up with neither the tiles nor the screen.</summary>
    public const float Turn = 0.3f;
    /// <summary>The depth of a row of fields, and the least and most a field is wide.</summary>
    public const float RowDepth = 0.23f, MinWidth = 0.3f, MaxWidth = 0.46f;
    /// <summary>The strip of ground left round every field: half the path between two fields.</summary>
    public const float Verge = 0.01f;
    /// <summary>The share of fields that lie fallow.</summary>
    public const float Fallow = 0.06f;

    private static readonly Vector2 AlongRows = new(MathF.Cos(Turn), MathF.Sin(Turn));
    private static readonly Vector2 AcrossRows = new(-MathF.Sin(Turn), MathF.Cos(Turn));

    /// <summary>The fields of the tile at <paramref name="centre"/>. <paramref name="neighbours"/> are the centres of
    /// the tiles round it (unwrapped, so they lie beside it) and whether each is farmed too; <paramref name="reach"/>
    /// is how far from the centre a field's middle may lie at most (the tile's corner distance);
    /// <paramref name="taken"/> says whether a point of the ground is not free for a field.</summary>
    public static IReadOnlyList<FieldPlot> Plots(Vector2 centre, IReadOnlyList<(Vector2 Centre, bool Farmed)> neighbours, float reach,
        Func<Vector2, bool> taken)
    {
        var plots = new List<FieldPlot>();
        float middle = Vector2.Dot(centre, AcrossRows);
        int firstRow = (int)MathF.Floor((middle - reach) / RowDepth), lastRow = (int)MathF.Floor((middle + reach) / RowDepth);
        for (int row = firstRow; row <= lastRow; row++)
        {
            uint rowSeed = Mix(unchecked((uint)row) * 0x9E3779B9u + 0x51u);
            float width = MinWidth + (MaxWidth - MinWidth) * Unit(rowSeed, 1);
            float shift = width * Unit(rowSeed, 2);
            float along = Vector2.Dot(centre, AlongRows);
            int first = (int)MathF.Floor((along - reach - shift) / width), last = (int)MathF.Floor((along + reach - shift) / width);
            for (int cell = first; cell <= last; cell++)
            {
                uint seed = Mix(rowSeed ^ (unchecked((uint)cell) * 0x85EBCA6Bu));
                if (Unit(seed, 3) < Fallow) continue;
                var at = AlongRows * (shift + (cell + 0.5f) * width) + AcrossRows * ((row + 0.5f) * RowDepth);
                var plot = new FieldPlot(at, AlongRows, width / 2 - Verge, RowDepth / 2 - Verge, seed);
                if (Owner(at, centre, neighbours) >= 0 || !Free(plot, centre, neighbours, taken)) continue;
                plots.Add(plot);
            }
        }
        return plots;
    }

    /// <summary>The neighbour whose centre is nearest a point, or -1 when the tile's own centre is nearer (or as near).</summary>
    private static int Owner(Vector2 p, Vector2 centre, IReadOnlyList<(Vector2 Centre, bool Farmed)> neighbours)
    {
        int owner = -1;
        float nearest = Vector2.DistanceSquared(p, centre) - 1e-5f;
        for (int i = 0; i < neighbours.Count; i++)
        {
            float d = Vector2.DistanceSquared(p, neighbours[i].Centre);
            if (d < nearest) (owner, nearest) = (i, d);
        }
        return owner;
    }

    /// <summary>Whether the whole field, with its verge, lies on farmed tiles and on ground that is not taken: checked
    /// at its corners, the middles of its sides and its middle.</summary>
    private static bool Free(FieldPlot plot, Vector2 centre, IReadOnlyList<(Vector2 Centre, bool Farmed)> neighbours, Func<Vector2, bool> taken)
    {
        float l = 1 + Verge / plot.HalfLength, w = 1 + Verge / plot.HalfWidth;
        for (int i = -1; i <= 1; i++)
            for (int j = -1; j <= 1; j++)
            {
                var p = plot.At(i * l, j * w);
                int owner = Owner(p, centre, neighbours);
                if ((owner >= 0 && !neighbours[owner].Farmed) || taken(p)) return false;
            }
        return true;
    }

    internal static float Unit(uint seed, uint salt) => (Mix(seed ^ (salt * 0x9E3779B9u)) >> 8) / (float)(1 << 24);

    private static uint Mix(uint h)
    {
        h ^= h >> 16;
        h *= 0x7FEB352Du;
        h ^= h >> 15;
        h *= 0x846CA68Bu;
        h ^= h >> 16;
        return h;
    }
}
