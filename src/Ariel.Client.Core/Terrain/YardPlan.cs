using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>
/// Moves the buildings of an improvement off the roads of its tile, engine-free. Every building has a usual place, which it
/// keeps when that is free. Otherwise the first of them, the main one, takes the nearest free ground, rather sideways than
/// forward, so it stays at the back of the tile; and the others stand by it as they usually do, or mirrored about it.
/// Buildings keep to one piece of the ground between the roads each, apart from one another, and face the camera: where a
/// road runs roughly across the screen they turn square to it, and otherwise they keep their usual turn.
/// </summary>
public static class YardPlan
{
    /// <summary>Clear ground kept round a building, beyond what the ground itself keeps from a road, and between two buildings.</summary>
    public const float Margin = 0.01f, Apart = 0.03f;
    /// <summary>The steepest line (radians from the screen's horizontal) of a road that buildings turn square to.</summary>
    private const float SteepestTurn = 0.5f;
    /// <summary>Places tried: one in this many of the ground's raster each way.</summary>
    private const int Every = 2;
    /// <summary>What a building's place costs, in world units strayed from its usual one: each unit further forward, a turn
    /// that is not square to the road, standing mirrored about the main building, and standing across a road from it.</summary>
    private const float Forward = 0.8f, Askew = 0.08f, Mirrored = 0.06f, Parted = 0.6f;
    /// <summary>What it costs to stand where the main building hides it from the camera, or in front of that one's door.</summary>
    private const float Hidden = 0.5f, InFront = 0.08f;
    /// <summary>The sizes the main building may be built at, largest first, and the cost of the square of the share it is
    /// smaller by: a little smaller is better than standing at the front of the tile, much smaller is not.</summary>
    private static readonly float[] Sizes = [1, 0.85f, 0.7f, 0.58f], Whole = [1];
    private const float Smaller = 9;
    /// <summary>How much a building's own usual place counts, once it stands by the main one.</summary>
    private const float Homing = 0.25f;

    private readonly record struct Spot(GroundBox Box, int Piece, float Cost);

    /// <summary>Where each building stands, in the order given, main one first, from the ground each usually covers: the
    /// main one smaller where that is all there is room for, and null for one that fits nowhere.</summary>
    public static IReadOnlyList<GroundBox?> Places(TileGround ground, IReadOnlyList<GroundBox> usual)
    {
        var places = new GroundBox?[usual.Count];
        if (usual.Count == 0) return places;
        var spots = usual.Select((box, i) => SpotsOf(ground, box, i == 0 ? Sizes : Whole)).ToArray();
        float best = float.MaxValue;
        var others = new GroundBox?[usual.Count];
        foreach (var main in spots[0])
        {
            // Cheapest first: no later one can do better than its own cost.
            if (main.Cost >= best) break;
            float cost = main.Cost;
            others[0] = main.Box;
            for (int i = 1; i < usual.Count && cost < best; i++)
            {
                (others[i], float more) = Beside(main, usual[i].Centre - usual[0].Centre, spots[i], others.AsSpan(0, i));
                cost += more;
            }
            if (cost >= best) continue;
            best = cost;
            others.CopyTo(places, 0);
        }
        return places;
    }

    /// <summary>The best free spot by the main building and clear of those already placed, and its cost: a spot
    /// <paramref name="apart"/> from it is the usual one. No spot costs a tile's width.</summary>
    private static (GroundBox? Box, float Cost) Beside(Spot main, Vector2 apart, List<Spot> spots, ReadOnlySpan<GroundBox?> placed)
    {
        GroundBox? found = null;
        float best = 2;
        foreach (var spot in spots)
        {
            if (spot.Cost * Homing >= best) break;
            var from = spot.Box.Centre - main.Box.Centre;
            float cost = MathF.Min(Vector2.Distance(from, apart), Vector2.Distance(from, apart * new Vector2(-1, 1)) + Mirrored)
                + spot.Cost * Homing + (spot.Piece == main.Piece ? 0 : Parted);
            float beside = (main.Box.Half.X + spot.Box.Half.X) * 0.8f;
            if (MathF.Abs(from.X) < beside) cost += from.Y < 0 ? Hidden : InFront;
            if (cost >= best) continue;
            bool clear = true;
            foreach (var other in placed)
                if (other is { } box && box.Wider(Apart).Overlaps(spot.Box)) clear = false;
            if (clear) (found, best) = (spot.Box, cost);
        }
        return (found, best);
    }

    /// <summary>The free spots for a building, cheapest first: its usual place, then every place of the raster, in each of
    /// its turns, at every size that fits.</summary>
    private static List<Spot> SpotsOf(TileGround ground, GroundBox usual, float[] sizes)
    {
        var turns = new List<(Vector2 Along, float Cost)>();
        foreach (var axis in ground.Axes)
            if (MathF.Abs(axis.Y) < MathF.Sin(SteepestTurn)) turns.Add((axis, 0));
        turns.Add((usual.Along, turns.Count > 0 ? Askew : 0));
        var spots = new List<Spot>();
        foreach (var at in ground.Places(Every).Prepend(usual.Centre))
        {
            var strayed = at - usual.Centre;
            float cost = strayed.Length() + Forward * MathF.Max(0, strayed.Y);
            foreach (var (along, turn) in turns)
            {
                int piece = -1;
                foreach (float size in sizes)
                {
                    var box = new GroundBox(at, along, usual.Half * size);
                    // Where a larger one fits so does a smaller, which may leave the others room beside it.
                    if (piece < 0) piece = PieceUnder(ground, box.Wider(Margin));
                    if (piece >= 0) spots.Add(new Spot(box, piece, cost + turn + Smaller * (1 - size) * (1 - size)));
                }
            }
        }
        // Stable, so equal costs fall the same way everywhere.
        return spots.OrderBy(s => s.Cost).ToList();
    }

    /// <summary>The one piece of ground all of a box lies on, or -1.</summary>
    private static int PieceUnder(TileGround ground, GroundBox box)
    {
        int piece = ground.PieceAt(box.Centre);
        if (piece < 0 || ground.PieceAt(box.At(1, 1)) != piece || ground.PieceAt(box.At(-1, -1)) != piece) return -1;
        // Closer together than the narrowest thing that could slip between: a road is wider than two of these steps.
        int along = Math.Max(1, (int)MathF.Ceiling(box.Half.X / 0.04f)), across = Math.Max(1, (int)MathF.Ceiling(box.Half.Y / 0.04f));
        for (int i = -along; i <= along; i++)
            for (int j = -across; j <= across; j++)
                if (ground.PieceAt(box.At((float)i / along, (float)j / across)) != piece) return -1;
        return piece;
    }
}
