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
    public const float Margin = 0.01f, Apart = 0.01f;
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

    /// <summary>One way a building may stand: which of its places, turns and sizes (<see cref="Building"/>), the piece of
    /// ground it stands on and what it costs. Small, since there are thousands.</summary>
    private readonly record struct Spot(float Cost, short Place, sbyte Turn, sbyte Size, sbyte Piece) : IComparable<Spot>
    {
        /// <summary>Cheapest first; equal ones in a fixed order, so they fall the same way everywhere.</summary>
        public int CompareTo(Spot other)
        {
            int order = Cost.CompareTo(other.Cost);
            if (order == 0) order = Place.CompareTo(other.Place);
            if (order == 0) order = Turn.CompareTo(other.Turn);
            return order == 0 ? Size.CompareTo(other.Size) : order;
        }
    }

    /// <summary>A building's choices: the ground it usually covers, the places and lines it may take, its sizes and the free
    /// spots among all of them, cheapest first.</summary>
    private sealed record Building(GroundBox Usual, Vector2[] Places, Vector2[] Turns, float[] Sizes, List<Spot> Spots)
    {
        public GroundBox BoxOf(Spot spot) => new(Places[spot.Place], Turns[spot.Turn], Usual.Half * Sizes[spot.Size]);
    }

    /// <summary>Where each building stands, in the order given, main one first, from the ground each usually covers: the
    /// main one smaller where that is all there is room for, and null for one that fits nowhere.</summary>
    public static IReadOnlyList<GroundBox?> Places(TileGround ground, IReadOnlyList<GroundBox> usual)
    {
        var chosen = new GroundBox?[usual.Count];
        if (usual.Count == 0) return chosen;
        var places = ground.Places(Every).ToArray();
        var buildings = usual.Select((box, i) => ChoicesOf(ground, box, places, i == 0 ? Sizes : Whole)).ToArray();
        float best = float.MaxValue;
        var tried = new GroundBox?[usual.Count];
        foreach (var main in buildings[0].Spots)
        {
            // Cheapest first: no later one can do better than its own cost.
            if (main.Cost >= best) break;
            float cost = main.Cost;
            var box = buildings[0].BoxOf(main);
            tried[0] = box;
            for (int i = 1; i < buildings.Length && cost < best; i++)
            {
                (tried[i], float more) = Beside(box, main.Piece, usual[i].Centre - usual[0].Centre, buildings[i], tried.AsSpan(0, i));
                cost += more;
            }
            if (cost >= best) continue;
            best = cost;
            tried.CopyTo(chosen, 0);
        }
        return chosen;
    }

    /// <summary>The best free spot for a building by the main one, which stands on ground piece <paramref name="piece"/>, clear
    /// of those already placed, and its cost: a spot <paramref name="apart"/> from the main one is the usual one. No spot
    /// costs a tile's width.</summary>
    private static (GroundBox? Box, float Cost) Beside(GroundBox main, int piece, Vector2 apart, Building building,
        ReadOnlySpan<GroundBox?> placed)
    {
        GroundBox? found = null;
        float best = 2;
        foreach (var spot in building.Spots)
        {
            if (spot.Cost * Homing >= best) break;
            var from = building.Places[spot.Place] - main.Centre;
            float cost = MathF.Min(Vector2.Distance(from, apart), Vector2.Distance(from, apart * new Vector2(-1, 1)) + Mirrored)
                + spot.Cost * Homing + (spot.Piece == piece ? 0 : Parted);
            if (MathF.Abs(from.X) < (main.Half.X + building.Usual.Half.X) * 0.8f) cost += from.Y < 0 ? Hidden : InFront;
            if (cost >= best) continue;
            var box = building.BoxOf(spot);
            bool clear = true;
            foreach (var other in placed)
                if (other is { } standing && standing.Wider(Apart).Overlaps(box)) clear = false;
            if (clear) (found, best) = (box, cost);
        }
        return (found, best);
    }

    /// <summary>The choices of a building: its usual place and every one of <paramref name="places"/>, in each of its turns, at
    /// every size that fits.</summary>
    private static Building ChoicesOf(TileGround ground, GroundBox usual, Vector2[] places, float[] sizes)
    {
        Vector2[] turns = [.. ground.Axes.Where(axis => MathF.Abs(axis.Y) < MathF.Sin(SteepestTurn)), usual.Along];
        var building = new Building(usual, [usual.Centre, .. places], turns, sizes, new List<Spot>(256));
        for (int place = 0; place < building.Places.Length; place++)
        {
            var strayed = building.Places[place] - usual.Centre;
            float cost = strayed.Length() + Forward * MathF.Max(0, strayed.Y);
            for (int turn = 0; turn < turns.Length; turn++)
            {
                float askew = turns.Length > 1 && turn == turns.Length - 1 ? Askew : 0;
                int piece = -1;
                for (int size = 0; size < sizes.Length; size++)
                {
                    float less = 1 - sizes[size];
                    var spot = new Spot(cost + askew + Smaller * less * less, (short)place, (sbyte)turn, (sbyte)size, 0);
                    // Where a larger one fits so does a smaller, which may leave the others room beside it.
                    if (piece < 0) piece = PieceUnder(ground, building.BoxOf(spot).Wider(Margin));
                    if (piece >= 0) building.Spots.Add(spot with { Piece = (sbyte)piece });
                }
            }
        }
        building.Spots.Sort();
        return building;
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
