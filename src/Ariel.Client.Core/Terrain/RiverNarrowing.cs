namespace Ariel.Client.Terrain;

/// <summary>Slow, natural narrowing of a river's water along its course. The river's width at a sample is its relief
/// width (see <see cref="RiverNetwork"/>) times <see cref="Share"/>, which never exceeds 1, so the unvaried width is the
/// widest the water ever gets. The share is a pure function of world position and seed, so curves meeting at a node
/// (which share its position) agree on it, and it repeats across the wrap seam because <see cref="PeriodicNoise"/> does.
/// Mouths, ponds, sources and the nodes a fall or a cliff foot is fixed to keep their full width (see <see cref="Hold"/>).</summary>
internal static class RiverNarrowing
{
    /// <summary>Narrowest share of its full width the water drops to.</summary>
    public const double Least = 0.55;
    /// <summary>Lattice cells per world unit of the narrowing noise: one swell every couple of tiles.</summary>
    private const double Frequency = 0.5;
    /// <summary>How far, along a river from a node that keeps its full width, the narrowing takes to ease back in.</summary>
    public const double EaseReach = 0.6;

    /// <summary>Share of its full width the water keeps at a point, in [<see cref="Least"/>, 1]. Value noise sits near the
    /// middle of its range, so the noise is stretched to reach both ends.</summary>
    public static double Share(PeriodicNoise noise, double x, double z)
    {
        double narrow = Math.Clamp(0.5 + 0.75 * noise.Value(x, z, Frequency, salt: 22), 0, 1);
        narrow = narrow * narrow * (3 - 2 * narrow);
        return 1 - (1 - Least) * narrow;
    }

    /// <summary>The share a sample keeps once the nodes that must stay full width are eased in: <paramref name="hold"/> is 1
    /// where the river keeps its full width, 0 where it narrows freely.</summary>
    public static double Apply(double share, double hold) => 1 - (1 - share) * (1 - hold);

    /// <summary>How firmly a sample is held at full width, in [0, 1], at distance <paramref name="fromStart"/> and
    /// <paramref name="fromEnd"/> along the curve from its ends, where an end is held when <paramref name="holdStart"/> or
    /// <paramref name="holdEnd"/> is set.</summary>
    public static double Hold(bool holdStart, bool holdEnd, double fromStart, double fromEnd)
    {
        double hold = 0;
        if (holdStart) hold = Math.Max(hold, Ease(fromStart));
        if (holdEnd) hold = Math.Max(hold, Ease(fromEnd));
        return hold;
    }

    private static double Ease(double distance)
    {
        double t = Math.Clamp(1 - distance / EaseReach, 0, 1);
        return t * t * (3 - 2 * t);
    }
}
