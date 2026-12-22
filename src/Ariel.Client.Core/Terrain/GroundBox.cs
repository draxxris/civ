using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>The ground something covers, seen from above: a rectangle about its middle, its first half size measured along
/// <paramref name="Along"/> (a unit vector) and its second across it. With no size at all it is a point.</summary>
public readonly record struct GroundBox(Vector2 Centre, Vector2 Along, Vector2 Half)
{
    public Vector2 Across => new(-Along.Y, Along.X);

    /// <summary>The point at a share of the half sizes along and across, each in [-1, 1].</summary>
    public Vector2 At(float along, float across) => Centre + Along * (Half.X * along) + Across * (Half.Y * across);

    /// <summary>The same rectangle, larger by a margin on every side.</summary>
    public GroundBox Wider(float margin) => this with { Half = Half + new Vector2(margin) };

    /// <summary>The square of the distance from a point to the rectangle, 0 inside it.</summary>
    public float DistanceSquared(Vector2 p)
    {
        var from = p - Centre;
        var outside = new Vector2(MathF.Max(0, MathF.Abs(Vector2.Dot(from, Along)) - Half.X),
            MathF.Max(0, MathF.Abs(Vector2.Dot(from, Across)) - Half.Y));
        return outside.LengthSquared();
    }

    /// <summary>Whether two rectangles share any ground: no side of either parts them.</summary>
    public bool Overlaps(GroundBox other) => !Parts(this, other) && !Parts(other, this);

    private static bool Parts(GroundBox a, GroundBox b)
    {
        var apart = b.Centre - a.Centre;
        float Reach(Vector2 axis) => b.Half.X * MathF.Abs(Vector2.Dot(b.Along, axis)) + b.Half.Y * MathF.Abs(Vector2.Dot(b.Across, axis));
        return MathF.Abs(Vector2.Dot(apart, a.Along)) >= a.Half.X + Reach(a.Along)
            || MathF.Abs(Vector2.Dot(apart, a.Across)) >= a.Half.Y + Reach(a.Across);
    }
}
