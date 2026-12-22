namespace Ariel.Client.Terrain;

/// <summary>
/// How a mound of rock with an opening in its front (a mine's, a quarry's) sits in a hill instead of standing on it. Its foot is level with
/// the ground at the opening, so the hill behind stands in for most of it, and what would still tower over the hill is let down into the
/// ground: rock away from the opening goes down whole and keeps its shape, and what stands over the opening is
/// pressed down onto it, so the opening stays framed and covered. Low rocks stay as they are, and on level ground so does all of it.
/// Lengths are the model's own; the opening is at its origin and looks along +Z.
/// </summary>
public sealed class DugIn
{
    /// <summary>How far the rock may stand out of a hill's ground away from the opening, as a share of its full height.</summary>
    public const double Proud = 0.16;
    /// <summary>What stands over the opening is pressed into this share of the full height.</summary>
    private const double Brow = 0.05;
    /// <summary>Rock no higher above the foot than this share of what frames the opening is never let down.</summary>
    private const double Low = 0.65;
    /// <summary>What is let down keeps its foot this high above the mound's, so no ground opens between rocks; where the hill stands higher it is buried.</summary>
    private const double Foot = 0.03;
    /// <summary>How far beside the framed width the rock comes down to the hill.</summary>
    private const double Shoulder = 0.24;
    /// <summary>The ground is compared here, behind the opening and before it.</summary>
    private const double Behind = 0.4, Before = 0.55;
    /// <summary>The fall from behind to before that counts as level ground, and as a hill.</summary>
    private const double Level = 0.05, Steep = 0.14;
    /// <summary>The mound's height is known by cells this wide, each the highest within two of it, smoothed.</summary>
    private const double Cell = 0.05;
    private const int Reach = 2;

    private readonly double _halfWidth, _height, _full;
    private readonly double _left, _back;
    private readonly double[,] _heights;

    /// <param name="points">The mound's points, on level ground.</param>
    /// <param name="halfWidth">Half the width of what the rock frames, the opening with its posts.</param>
    /// <param name="height">How high the rock must reach to cover the opening.</param>
    public DugIn(IReadOnlyCollection<(double X, double Y, double Z)> points, double halfWidth, double height)
    {
        (_halfWidth, _height, _full) = (halfWidth, height, Math.Max(points.Max(p => p.Y), height + 1e-3));
        _left = points.Min(p => p.X) - 2 * Reach * Cell;
        _back = points.Min(p => p.Z) - 2 * Reach * Cell;
        int wide = (int)((points.Max(p => p.X) - _left) / Cell) + 2 * Reach + 2, deep = (int)((points.Max(p => p.Z) - _back) / Cell) + 2 * Reach + 2;
        var highest = new double[wide, deep];
        foreach (var p in points)
        {
            int i = (int)((p.X - _left) / Cell), k = (int)((p.Z - _back) / Cell);
            highest[i, k] = Math.Max(highest[i, k], p.Y);
        }
        _heights = Gathered(Gathered(highest, (a, b) => Math.Max(a, b), _ => 1), (a, b) => a + b, count => count);
    }

    /// <summary>Each cell joined with those within <see cref="Reach"/> of it, over a number made of how many they are.</summary>
    private static double[,] Gathered(double[,] cells, Func<double, double, double> join, Func<int, int> over)
    {
        int wide = cells.GetLength(0), deep = cells.GetLength(1);
        var joined = new double[wide, deep];
        for (int i = 0; i < wide; i++)
            for (int k = 0; k < deep; k++)
            {
                double all = 0;
                for (int a = Math.Max(i - Reach, 0); a <= Math.Min(i + Reach, wide - 1); a++)
                    for (int b = Math.Max(k - Reach, 0); b <= Math.Min(k + Reach, deep - 1); b++) all = join(all, cells[a, b]);
                joined[i, k] = all / over((2 * Reach + 1) * (2 * Reach + 1));
            }
        return joined;
    }

    /// <summary>About how high the mound is at (x, z).</summary>
    private double HeightAt(double x, double z)
    {
        double u = Math.Clamp((x - _left) / Cell - 0.5, 0, _heights.GetLength(0) - 1.001), v = Math.Clamp((z - _back) / Cell - 0.5, 0, _heights.GetLength(1) - 1.001);
        int i = (int)u, k = (int)v;
        (u, v) = (u - i, v - k);
        return (_heights[i, k] * (1 - u) + _heights[i + 1, k] * u) * (1 - v) + (_heights[i, k + 1] * (1 - u) + _heights[i + 1, k + 1] * u) * v;
    }

    /// <summary>How far the ground is a hill to a mound at (x, z) that looks along <paramref name="ahead"/>: 0 on level ground, 1 on a
    /// slope that falls away before it.</summary>
    public static double Hill(Func<double, double, double> ground, double x, double z, (double X, double Z) ahead)
    {
        double At(double far) => ground(x + ahead.X * far, z + ahead.Z * far);
        return Smooth(Level, Steep, Math.Max(At(0), Math.Max(At(-Behind / 2), At(-Behind))) - At(Before));
    }

    /// <summary>The height a point of the mound at (x, z) takes that is <paramref name="y"/> high on level ground, and how much what
    /// lies about it is pressed (1: not at all). <paramref name="over"/> is how far the ground there stands above the mound's foot.</summary>
    public (double Y, double Pressed) Settle(double x, double y, double z, double over, double hill)
    {
        if (hill <= 0) return (y, 1);
        double beside = Math.Max(Math.Abs(x) - _halfWidth, 0);
        double near = 1 - Smooth(0, Shoulder, Math.Sqrt(beside * beside + z * z));
        double top = Math.Max(over + Proud * _full, _height * (Low + (1 - Low) * near) + Brow * _full * near);
        double down = hill * Math.Max(HeightAt(x, z) - top, 0);
        double keep = _height * near, share = Math.Clamp((y - keep) / (_full - keep), 0, 1);
        return (Math.Max(y - down * (1 - near + near * share), Math.Min(y, Foot)), 1 - (share > 0 ? near * Math.Min(down / (_full - keep), 1) : 0));
    }

    private static double Smooth(double low, double high, double v)
    {
        double t = Math.Clamp((v - low) / (high - low), 0, 1);
        return t * t * (3 - 2 * t);
    }
}
