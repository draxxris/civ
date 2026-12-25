using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>How a crop is set out: the distance between two rows and between two plants of a row, and whether the cells
/// of a row join into one piece (a ridge, a trellis) rather than being plants that stand by themselves. Hides is how far
/// behind it, away from the camera, a plant hides the ground: tall crops keep that far off the front of a building. A joined crop that bends follows
/// the curves of a road beside it (<see cref="ContourRows"/>); Most is the most cells a tile takes of it there, 0 for as
/// many as fit.</summary>
public readonly record struct CropRows(float Gap, float Step, bool Joined, float Hides = 0, bool Bends = false, int Most = 0);

/// <summary>One place in a crop's rows: its middle, the unit vector along its row, whether it is the last
/// of an unbroken run (as every plant that stands by itself is) and a seed for its looks.</summary>
public readonly record struct CropCell(Vector2 Centre, Vector2 Along, bool Closes, uint Seed)
{
    /// <summary>The unit vector across the row, toward the camera on a model that has not been turned.</summary>
    public Vector2 Across => new(-Along.Y, Along.X);
}

/// <summary>
/// Lays out a crop in straight rows over its tile, engine-free. The rows are cut into cells, and a cell is kept only when all
/// of it lies inside the tile on ground that is free: so rows end at the tile's edge, stop short of a building, a river
/// or a road, and carry on past it. The rows may start at one of a few offsets, and the one that keeps the most cells
/// wins, so a road through the middle moves the rows over rather than costing the tile a row on either side.
/// </summary>
public static class CropPlan
{
    /// <summary>Clear ground between a crop and its tile's edge.</summary>
    public const float Margin = 0.03f;
    /// <summary>The share of half its cell a plant needs clear on every side: leaf tips may hang over a road's verge.</summary>
    private const float PlantShare = 0.75f;
    /// <summary>The same across a joined row, whose ridge or trellis is narrow for its spacing.</summary>
    private const float RowShare = 0.4f;
    /// <summary>The fewest cells a joined row is worth: less of a ridge or a trellis is litter.</summary>
    public const int ShortestRow = 3;
    /// <summary>Offsets tried along the rows and across them, evenly over one spacing: how many rows fit before a house
    /// hangs on the latter.</summary>
    private const int Slides = 3, Shifts = 6;
    private static readonly float InnerRadius = MathF.Sqrt(3) / 2;

    /// <summary>The cells of the tile at <paramref name="centre"/>, whose rows run along <paramref name="along"/> (a unit
    /// vector). <paramref name="taken"/> says whether a point of the ground is not free for a crop.</summary>
    public static IReadOnlyList<CropCell> Cells(Vector2 centre, Vector2 along, CropRows rows, uint seed, Func<Vector2, bool> taken)
    {
        var across = new Vector2(-along.Y, along.X);
        int lines = (int)MathF.Ceiling(1 / rows.Gap) + 1, places = (int)MathF.Ceiling(1 / rows.Step) + 1;
        List<CropCell> best = [];
        var found = new List<CropCell>();
        var free = new bool[2 * places + 1];
        for (int offset = 0; offset < Slides * Shifts; offset++)
        {
            float slide = (float)(offset % Slides) / Slides, shift = (float)(offset / Slides) / Shifts;
            found.Clear();
            for (int line = -lines; line <= lines; line++)
            {
                Vector2 At(int place) => centre + along * ((place + slide) * rows.Step) + across * ((line + shift) * rows.Gap);
                for (int place = -places; place <= places; place++) free[place + places] = IsFree(At(place), centre, along, across, rows, taken);
                for (int first = 0; first < free.Length; first++)
                {
                    if (!free[first]) continue;
                    int end = first + 1;
                    while (rows.Joined && end < free.Length && free[end]) end++;
                    if (!rows.Joined || end - first >= ShortestRow)
                        for (int i = first; i < end; i++)
                            found.Add(new CropCell(At(i - places), along, i == end - 1,
                                Hash32.Mix(seed ^ (unchecked((uint)line) * 0x9E3779B9u) ^ (unchecked((uint)i) * 0x85EBCA6Bu))));
                    first = end - 1;
                }
            }
            if (found.Count > best.Count) (best, found) = (found, best);
        }
        return best;
    }

    /// <summary>Whether a cell lies inside its tile on free ground: checked at its middle, the middles of its sides and,
    /// for a joined row, its corners.</summary>
    private static bool IsFree(Vector2 at, Vector2 centre, Vector2 along, Vector2 across, CropRows rows, Func<Vector2, bool> taken)
    {
        float round = Math.Min(rows.Gap, rows.Step) / 2 * PlantShare;
        var l = along * (rows.Joined ? rows.Step / 2 : round);
        var w = across * (rows.Joined ? rows.Gap / 2 * RowShare : round);
        for (int i = -1; i <= 1; i++)
            for (int j = -1; j <= 1; j++)
            {
                if (!rows.Joined && i != 0 && j != 0) continue;
                var p = at + l * i + w * j;
                if (!Inside(p - centre) || taken(p)) return false;
            }
        return true;
    }

    /// <summary>Whether a point, from its tile's centre, lies in the tile by the margin.</summary>
    internal static bool Inside(Vector2 p)
    {
        for (int edge = 0; edge < 3; edge++)
        {
            float a = edge * MathF.PI / 3;
            if (Math.Abs(p.X * MathF.Cos(a) + p.Y * MathF.Sin(a)) > InnerRadius - Margin) return false;
        }
        return true;
    }
}
