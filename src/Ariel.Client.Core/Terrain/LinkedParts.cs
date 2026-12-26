using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>
/// Parts of an improvement that may never be moved apart, such as a water tower and the pump house its pipe runs to. A road
/// moves them as one: <see cref="YardPlan"/> places the rectangle round them all, and each part is carried with it.
/// </summary>
public static class LinkedParts
{
    /// <summary>The smallest rectangle round <paramref name="parts"/> that lies along the first of them.</summary>
    public static GroundBox Around(IReadOnlyList<GroundBox> parts)
    {
        var first = parts[0];
        if (parts.Count == 1) return first;
        Vector2 least = new(float.MaxValue), most = new(float.MinValue);
        foreach (var part in parts)
            for (int corner = 0; corner < 4; corner++)
            {
                var from = part.At((corner & 1) * 2 - 1, (corner & 2) - 1) - first.Centre;
                var at = new Vector2(Vector2.Dot(from, first.Along), Vector2.Dot(from, first.Across));
                (least, most) = (Vector2.Min(least, at), Vector2.Max(most, at));
            }
        var middle = (least + most) / 2;
        return new GroundBox(first.Centre + first.Along * middle.X + first.Across * middle.Y, first.Along, (most - least) / 2);
    }

    /// <summary>Where <paramref name="part"/> of a group stands once the rectangle round the group has gone from
    /// <paramref name="from"/> to <paramref name="to"/>: shifted, turned and built smaller with it.</summary>
    public static GroundBox Carried(GroundBox part, GroundBox from, GroundBox to)
    {
        float scale = to.Half.X / from.Half.X, cos = Vector2.Dot(from.Along, to.Along),
            sin = from.Along.X * to.Along.Y - from.Along.Y * to.Along.X;
        Vector2 Turned(Vector2 v) => new(v.X * cos - v.Y * sin, v.X * sin + v.Y * cos);
        return new GroundBox(to.Centre + Turned(part.Centre - from.Centre) * scale, Turned(part.Along), part.Half * scale);
    }
}
