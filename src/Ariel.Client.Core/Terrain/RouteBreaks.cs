using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>A stretch of an elevated deck that has fallen out, from From to To in the path's along
/// (<see cref="RouteSample.Along"/>). Seed varies how its broken ends and the fallen span are drawn.</summary>
public readonly record struct RouteBreak(float From, float To, uint Seed)
{
    public float Length => To - From;

    /// <summary>A number in [0, 1) for one detail of this break, the same on every launch.</summary>
    public float Chance(uint salt) => RouteBreaks.Unit(Seed, salt);
}

/// <summary>
/// Where the deck of an elevated route in disrepair has fallen out, engine-free. A worn half path loses at most one
/// stretch of deck, and only some do, so a line in disrepair is broken at uneven distances. The stretch is hashed from the
/// path's two ends, so it is the same on every launch. It keeps clear of everything another path or tile draws: the
/// shared edge (the neighbour's half has its own wear), the crossfade into another look, and the inner end, where a
/// through curve's partner or the hub meets it, and wherever another deck of a junction runs close by (decks that
/// overlap are cut against each other, <see cref="RouteJunction"/>). A path that merges into a junction or ends at a
/// city's station keeps its whole deck.
/// </summary>
public static class RouteBreaks
{
    /// <summary>The share of worn half paths that lose a stretch of deck.</summary>
    public const float Share = 0.55f;
    /// <summary>The deck stays whole this far from the shared edge and beyond the crossfade into another look.</summary>
    public const float EdgeMargin = 0.18f;
    /// <summary>The deck stays whole this far from the inner end.</summary>
    public const float InnerMargin = 0.26f;
    /// <summary>The deck stays whole where the centre line of another path of the tile is nearer than this: a deck's
    /// width and the reach of a broken end.</summary>
    public const float Clearance = 0.2f;
    public const float MinLength = 0.2f, MaxLength = 0.34f;
    private const float Step = 0.02f;

    /// <summary>The stretch of deck a half path of a tile has lost, or null: when sound (wear 0), not elevated, or left
    /// whole.</summary>
    public static RouteBreak? Of(RouteTilePlan plan, RoutePath path, float wear)
    {
        if (wear <= 0 || !RouteLooks.Elevated(path.Own) || path.End is RouteEnd.Merge or RouteEnd.Mouth) return null;
        uint seed = Seed(path);
        if (Unit(seed, 1) >= Share) return null;
        float from = EdgeMargin;
        foreach (var s in path.Samples)
            if (s.Blend > 0) from = Math.Max(from, s.Along + EdgeMargin);
        float to = path.Length - InnerMargin;
        var others = RouteJunction.Others(plan, path);
        if (others.Count > 0)
            foreach (var s in RouteJunction.Resample(path, Step))
                if (s.Along < to && RouteJunction.Distance(others, s.Position) < Clearance)
                {
                    to = s.Along - Step;
                    break;
                }
        float room = to - from;
        if (room < MinLength) return null;
        float length = Math.Min(room, MinLength + (MaxLength - MinLength) * Unit(seed, 2));
        from += (room - length) * Unit(seed, 3);
        return new RouteBreak(from, from + length, seed);
    }

    private static uint Seed(RoutePath path)
    {
        static uint Cell(float v) => unchecked((uint)(int)MathF.Round(v * 64));
        Vector2 a = path.Samples[0].Position, b = path.Samples[^1].Position;
        uint h = 2166136261;
        foreach (uint v in (ReadOnlySpan<uint>)[Cell(a.X), Cell(a.Y), Cell(b.X), Cell(b.Y)])
            h = Mix(h ^ v);
        return h;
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
