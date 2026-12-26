using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>Something a road may have to move: a part of an improvement, or parts that stay as they are to one another.
/// Around is the rectangle round it (<see cref="LinkedParts.Around"/>) and Ground the points it really covers, at its usual
/// place, about <see cref="RoadClearing.Cell"/> apart.</summary>
public readonly record struct ClearedUnit(GroundBox Around, IReadOnlyList<Vector2> Ground);

/// <summary>
/// Takes what a road covers off it, engine-free, leaving everything else where it is. A unit goes by the ground it really
/// covers, not by the rectangle round it, so that a round hut fits where its corners would not and a shack may stand in the
/// bend of a rock pile. One on a road moves to the nearest free ground that holds it whole, turned any way if need be, clear
/// of the others, and a little smaller only if no spot holds it at its size; one with nowhere to go stays.
/// </summary>
public static class RoadClearing
{
    /// <summary>The spacing of the points that say what ground a unit covers.</summary>
    public const float Cell = 0.03f;
    /// <summary>Sizes are set by hand, so a unit is shrunk only when it has to be, and only a little.</summary>
    private static readonly float[] Sizes = [1, 0.85f];
    /// <summary>The turns tried, and what each radian of turn costs, in world units strayed: a short way round is better
    /// than a long walk, and between like places the front stays toward the camera.</summary>
    private const int Turns = 24;
    private const float Turning = 0.12f;
    /// <summary>Places tried: one in this many of the ground's raster each way.</summary>
    private const int Every = 3;

    /// <summary>The cells each way from the tile's centre that note where the others stand: past any model's reach.</summary>
    private const int Reach = 64, Side = 2 * Reach + 1;
    private static readonly Vector2[] Turned = Enumerable.Range(0, Turns)
        .Select(turn => new Vector2(MathF.Cos(AngleOf(turn)), MathF.Sin(AngleOf(turn)))).ToArray();

    /// <summary>The spots one unit may try, kept from call to call: a new list each time would go to the large object heap.</summary>
    [ThreadStatic] private static List<(float Cost, int Place, int Turn)>? _spots;

    /// <summary>The points of a rectangle's ground, for whoever has no better account of a part.</summary>
    public static IEnumerable<Vector2> PointsOf(GroundBox box)
    {
        int along = Math.Max(1, (int)MathF.Ceiling(box.Half.X * 2 / Cell)), across = Math.Max(1, (int)MathF.Ceiling(box.Half.Y * 2 / Cell));
        for (int i = 0; i <= along; i++)
            for (int j = 0; j <= across; j++)
                yield return box.At(2f * i / along - 1, 2f * j / across - 1);
    }

    /// <summary>Where the rectangle round each unit ends up (<see cref="LinkedParts.Carried"/> takes its parts with it), null
    /// for a unit that stays; or null when none moved. <paramref name="road"/> says whether a point is on one.</summary>
    public static GroundBox?[]? Cleared(TileGround ground, Func<Vector2, bool> road, IReadOnlyList<ClearedUnit> units)
    {
        var blocked = Enumerable.Range(0, units.Count).Where(i => units[i].Ground.Any(road))
            .OrderByDescending(i => units[i].Ground.Count).ThenBy(i => i).ToArray();
        if (blocked.Length == 0) return null;
        var places = ground.Places(Every).ToArray();
        var now = units.Select(unit => unit.Ground.ToArray()).ToArray();
        var moved = new GroundBox?[units.Count];
        var spots = _spots ??= [];
        var taken = new bool[Side * Side];
        foreach (int unit in blocked)
        {
            var around = units[unit].Around;
            // The cells the others stand in, and those beside them, so that nothing touches.
            Array.Clear(taken);
            for (int other = 0; other < units.Count; other++)
            {
                if (other == unit) continue;
                foreach (var p in now[other])
                {
                    for (int i = -1; i <= 1; i++)
                        for (int j = -1; j <= 1; j++)
                            if (CellOf(p - ground.Centre + new Vector2(i, j) * Cell) is >= 0 and var cell) taken[cell] = true;
                }
            }
            spots.Clear();
            for (int place = 0; place < places.Length; place++)
            {
                float strayed = Vector2.Distance(places[place], around.Centre);
                for (int turn = 0; turn < Turns; turn++)
                    spots.Add((strayed + Turning * MathF.Abs(AngleOf(turn)), place, turn));
            }
            spots.Sort();
            var trial = new Vector2[now[unit].Length];
            foreach (float size in Sizes)
            {
                foreach (var (_, place, turn) in spots)
                {
                    var (cos, sin) = (Turned[turn].X, Turned[turn].Y);
                    if (!Fits(ground, taken, units[unit].Ground, around.Centre, places[place], Turned[turn] * size, trial)) continue;
                    var along = new Vector2(around.Along.X * cos - around.Along.Y * sin, around.Along.X * sin + around.Along.Y * cos);
                    moved[unit] = new GroundBox(places[place], along, around.Half * size);
                    now[unit] = trial;
                    break;
                }
                if (moved[unit] != null) break;
            }
        }
        return moved.Any(box => box != null) ? moved : null;
    }

    /// <summary>The <paramref name="turn"/>th turn, the shorter way round (radians).</summary>
    private static float AngleOf(int turn) => (turn <= Turns / 2 ? turn : turn - Turns) * MathF.Tau / Turns;

    /// <summary>The cell a point lies in, from the tile's centre, or -1 past the cells kept.</summary>
    private static int CellOf(Vector2 from)
    {
        int x = (int)MathF.Round(from.X / Cell) + Reach, y = (int)MathF.Round(from.Y / Cell) + Reach;
        return (uint)x < Side && (uint)y < Side ? y * Side + x : -1;
    }

    /// <summary>Carries a unit's ground from <paramref name="from"/> to <paramref name="to"/>, turned and scaled by
    /// <paramref name="turned"/> (cosine and sine times the size), into <paramref name="trial"/>, and says whether all of it lies on
    /// one piece of ground there, clear of what is taken.</summary>
    private static bool Fits(TileGround ground, bool[] taken, IReadOnlyList<Vector2> points, Vector2 from, Vector2 to,
        Vector2 turned, Vector2[] trial)
    {
        int piece = -1;
        for (int i = 0; i < trial.Length; i++)
        {
            var at = points[i] - from;
            trial[i] = to + new Vector2(at.X * turned.X - at.Y * turned.Y, at.X * turned.Y + at.Y * turned.X);
            int under = ground.PieceAt(trial[i]);
            if (under < 0 || piece >= 0 && under != piece) return false;
            int cell = CellOf(trial[i] - ground.Centre);
            if (cell >= 0 && taken[cell]) return false;
            piece = under;
        }
        return true;
    }
}
