using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>
/// Lays out a crop on a tile that roads run through, engine-free (<see cref="CropPlan"/> does the open tile). Each piece of ground
/// between the roads (<see cref="TileGround"/>) is a field of its own, with straight rows along one of the tile's roads:
/// whichever fills it best, with a preference for the line that serves the whole tile best, so the fields match, and for
/// rows that run across the screen, which show their front to the camera. A row is as long as the free ground on its
/// line allows and lies in the middle of it, so rows follow the road, the building and the tile's edge.
/// </summary>
public static class RoadsideRows
{
    /// <summary>The share of half its cell a plant needs clear on every side, and the same across a joined row.</summary>
    private const float PlantShare = 0.65f, RowShare = 0.4f;
    /// <summary>What closes a joined row (a ridge's end, a post) reaches this far past its last cell.</summary>
    private const float RowEnd = 0.02f;
    /// <summary>The fewest cells a joined row is worth: a road leaves less room than an open tile
    /// (<see cref="CropPlan.ShortestRow"/>). Where a piece has no room for even that, a single one has to do.</summary>
    private const int ShortestRow = 2;
    private const float StubScore = 0.05f;
    /// <summary>Rows, and plants that stand by themselves, are set this much closer than on an open tile: there is less
    /// ground, and it is cut up.</summary>
    private const float Closer = 0.88f;
    /// <summary>Plants of a row stand up to this much further apart than their step to fill their line.</summary>
    private const float Spread = 1.25f;
    /// <summary>Rows may lie at places this far apart, and a line is looked at this often.</summary>
    private const float Shift = 0.04f, Look = 0.03f;
    /// <summary>How much the tile's best line is preferred, and rows that run straight across the screen over upright ones.</summary>
    private const float Matching = 1.15f, Facing = 1.3f;

    /// <summary>An unbroken stretch of free ground on a line, on one piece: where it begins and ends along the line.</summary>
    private readonly record struct Stretch(int Piece, float From, float To);

    /// <summary>How rows are set here: the crop's own, and how far either side of its line a row or a plant needs clear.</summary>
    private readonly record struct Setting(float Gap, float Step, bool Joined, float Side);

    /// <summary>The cells of a crop on the free ground of a tile.</summary>
    public static IReadOnlyList<CropCell> Cells(TileGround ground, CropRows rows, uint seed)
    {
        float gap = rows.Gap * Closer, step = rows.Step * (rows.Joined ? 1 : Closer);
        return Fill(ground, new Setting(gap, step, rows.Joined, rows.Joined ? gap / 2 * RowShare : Math.Min(gap, step) / 2 * PlantShare), seed);
    }

    /// <summary>The fields of a farm on the free ground of a tile: rows of them along its roads, each a rectangle of two or
    /// three lengths, a few left fallow (<see cref="FieldPlan"/> does the open tile).</summary>
    public static IReadOnlyList<FieldPlot> Fields(TileGround ground, uint seed)
    {
        const float depth = 0.22f, length = 0.16f;
        var cells = Fill(ground, new Setting(depth, length, true, depth / 2), seed);
        var fields = new List<FieldPlot>();
        for (int first = 0; first < cells.Count;)
        {
            int left = 1;
            while (!cells[first + left - 1].Closes) left++;
            while (left > 0)
            {
                // Two or three, but never such that one is left over.
                int take = left is 2 or 4 ? 2 : left < 4 ? left : 2 + (int)(cells[first].Seed & 1);
                uint own = Hash32.Mix(cells[first].Seed);
                var middle = (cells[first].Centre + cells[first + take - 1].Centre) / 2;
                if (Hash32.Unit(own, 3) >= FieldPlan.Fallow)
                    fields.Add(new FieldPlot(middle, cells[first].Along, take * length / 2 - FieldPlan.Verge, depth / 2 - FieldPlan.Verge, own));
                first += take;
                left -= take;
            }
        }
        return fields;
    }

    private static List<CropCell> Fill(TileGround ground, Setting rows, uint seed)
    {
        int shifts = (int)MathF.Ceiling(rows.Gap / Shift);
        var stretches = new List<Stretch>();
        // For each axis and piece, how well its best shift fills the piece, and which one that is.
        var fill = new (float Score, int Shift)[ground.Axes.Count, ground.Pieces];
        var score = new float[ground.Pieces, shifts];
        int lines = (int)MathF.Ceiling(1 / rows.Gap) * shifts;
        for (int a = 0; a < ground.Axes.Count; a++)
        {
            Array.Clear(score);
            for (int line = -lines; line <= lines; line++)
            {
                FindStretches(ground, ground.Axes[a], line * rows.Gap / shifts, rows, stretches);
                // A little for the length left over, so of two shifts with as many plants the roomier wins; and next to
                // nothing for a row too short to be worth it.
                foreach (var s in stretches)
                    if (Count(rows, s.To - s.From) is > 0 and var cells)
                        score[s.Piece, Slot(line, shifts)] += IsStub(rows, cells) ? StubScore : cells + 0.2f * (s.To - s.From);
            }
            for (int piece = 0; piece < ground.Pieces; piece++)
                for (int shift = 0; shift < shifts; shift++)
                    if (score[piece, shift] > fill[a, piece].Score) fill[a, piece] = (score[piece, shift], shift);
        }

        float Worth(int axis, int piece) => fill[axis, piece].Score * (1 + (Facing - 1) * ground.Axes[axis].X);
        int main = 0;
        float most = 0;
        for (int a = 0; a < ground.Axes.Count; a++)
        {
            float all = 0;
            for (int piece = 0; piece < ground.Pieces; piece++) all += Worth(a, piece);
            if (all > most) (main, most) = (a, all);
        }

        var found = new List<CropCell>();
        for (int piece = 0; piece < ground.Pieces; piece++)
        {
            int axis = main;
            for (int a = 0; a < ground.Axes.Count; a++)
                if (Worth(a, piece) * (a == main ? Matching : 1) > Worth(axis, piece) * (axis == main ? Matching : 1)) axis = a;
            var (filled, shift) = fill[axis, piece];
            if (filled <= 0) continue;
            for (int line = -lines; line <= lines; line++)
            {
                if (Slot(line, shifts) != shift) continue;
                FindStretches(ground, ground.Axes[axis], line * rows.Gap / shifts, rows, stretches);
                foreach (var s in stretches)
                    if (s.Piece == piece && (filled < 1 || !IsStub(rows, Count(rows, s.To - s.From)))) Plant(ground, ground.Axes[axis], line * rows.Gap / shifts, rows, s, unchecked(seed + (uint)(line * 31 + piece)), found);
            }
        }
        return found;
    }

    private static int Slot(int line, int shifts) => ((line % shifts) + shifts) % shifts;

    /// <summary>The unbroken stretches of free ground on which the middle of a plant or of a joined row may lie, on the line <paramref name="off"/> across from the
    /// tile's centre.</summary>
    private static void FindStretches(TileGround ground, Vector2 along, float off, Setting rows, List<Stretch> stretches)
    {
        stretches.Clear();
        var across = new Vector2(-along.Y, along.X);
        // No further than the circle round the tile reaches on this line.
        int steps = (int)MathF.Ceiling(MathF.Sqrt(MathF.Max(0, 1 - off * off)) / Look), from = 0, piece = -1;
        for (int i = -steps; i <= steps + 1; i++)
        {
            int here = PieceUnder(ground, ground.Centre + across * off + along * (i * Look), along, across, rows);
            if (here == piece) continue;
            if (piece >= 0) AddStretch(new Stretch(piece, from * Look, (i - 1) * Look), rows, stretches);
            (piece, from) = (here, i);
        }
    }

    /// <summary>Adds the next stretch of a line, unless it lies so near the one before it that plants on both would crowd:
    /// then the longer of the two stays.</summary>
    private static void AddStretch(Stretch next, Setting rows, List<Stretch> stretches)
    {
        if (stretches.Count > 0 && stretches[^1] is var last && last.Piece == next.Piece && next.From - last.To < (rows.Joined ? 2 * RowEnd : rows.Step))
        {
            if (next.To - next.From > last.To - last.From) stretches[^1] = next;
            return;
        }
        stretches.Add(next);
    }

    /// <summary>The piece that all the ground a plant, or the width of a joined row, needs about a point lies on, or -1.</summary>
    private static int PieceUnder(TileGround ground, Vector2 p, Vector2 along, Vector2 across, Setting rows)
    {
        int piece = ground.PieceAt(p);
        if (piece < 0) return -1;
        bool Free(float a, float b) => ground.PieceAt(p + along * a + across * b) == piece;
        if (rows.Joined)
            return Free(0, rows.Side) && Free(0, -rows.Side) && Free(0, rows.Side / 2) && Free(0, -rows.Side / 2) ? piece : -1;
        float round = rows.Side, slant = round * 0.7072f;
        return Free(round, 0) && Free(-round, 0) && Free(0, round) && Free(0, -round)
            && Free(slant, slant) && Free(slant, -slant) && Free(-slant, slant) && Free(-slant, -slant) ? piece : -1;
    }

    /// <summary>How many cells a stretch of ground this long holds.</summary>
    private static int Count(Setting rows, float length)
    {
        // A plant's stretch is of places for its middle.
        if (!rows.Joined) return 1 + (int)(length / rows.Step);
        return Math.Max(0, (int)((length - 2 * RowEnd) / rows.Step));
    }

    /// <summary>Whether a row of so many cells is too short to be worth it where the piece has a longer one.</summary>
    private static bool IsStub(Setting rows, int cells) => rows.Joined && cells < ShortestRow;

    private static void Plant(TileGround ground, Vector2 along, float off, Setting rows, Stretch stretch, uint seed, List<CropCell> found)
    {
        float length = stretch.To - stretch.From;
        int count = Count(rows, length);
        if (count == 0) return;
        float step = rows.Joined || count == 1 ? rows.Step : MathF.Min(rows.Step * Spread, length / (count - 1));
        var middle = ground.Centre + new Vector2(-along.Y, along.X) * off + along * ((stretch.From + stretch.To) / 2);
        for (int i = 0; i < count; i++)
            found.Add(new CropCell(middle + along * ((i - (count - 1) / 2f) * step), along, !rows.Joined || i == count - 1,
                Hash32.Mix(seed ^ (unchecked((uint)i) * 0x85EBCA6Bu))));
    }
}
