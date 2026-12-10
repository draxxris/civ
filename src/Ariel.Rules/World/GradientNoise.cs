namespace Ariel.Rules.World;

/// <summary>Perlin gradient noise in integer fixed point, sampled at true hex centres. Unlike
/// <see cref="FractalNoise"/>, which blends random heights in straight lines and leaves visible cell edges, it blends
/// random slopes through a smooth fade, so its contours run as soft curves: what a coastline drawn from it needs.
/// Octaves halve the cell each time, and on a wrapping map every octave has a whole number of cells around the world,
/// so the field joins seamlessly across the east-west edge. All arithmetic is on integers, so every machine draws the
/// same world from a seed.</summary>
internal static class GradientNoise
{
    /// <summary>Fixed-point unit: one tile width, or one cell, is <see cref="One"/>.</summary>
    internal const int One = 1024;
    /// <summary>Row spacing of pointy-top hexes, sqrt(3)/2 of a tile width, in <see cref="One"/> units.</summary>
    internal const int RowHeight = 887;

    // Sixteen evenly spaced unit gradients, scaled by One. Written out rather than computed so no platform's
    // trigonometry can change a world.
    private static readonly int[] Cos = [1024, 946, 724, 392, 0, -392, -724, -946, -1024, -946, -724, -392, 0, 392, 724, 946];
    private static readonly int[] Sin = [0, 392, 724, 946, 1024, 946, 724, 392, 0, -392, -724, -946, -1024, -946, -724, -392];

    /// <summary>A tile's centre in <see cref="One"/> units: odd rows sit half a tile east.</summary>
    internal static (long X, long Y) Centre(HexGrid grid, TileId tile)
    {
        var (col, row) = grid.OffsetOf(tile);
        return ((long)col * One + (row & 1) * (One / 2), (long)row * RowHeight);
    }

    /// <summary>Fractal gradient noise in 0..999 per tile. The first octave's cells are about <paramref name="cell"/>
    /// (in <see cref="One"/> units) across; each further octave halves them at half the weight.</summary>
    internal static int[] Generate(HexGrid grid, DeterministicRng rng, long cell, int octaves)
    {
        if (octaves < 1) throw new ArgumentOutOfRangeException(nameof(octaves), octaves, "Gradient noise needs at least one octave.");
        var sum = new long[grid.Count];
        long period = (long)grid.Spec.Width * One;
        int columns = (int)Math.Max(1, (period + cell / 2) / Math.Max(1, cell));
        int weight = 1 << (octaves - 1), total = 0;
        for (int octave = 0; octave < octaves; octave++, columns *= 2, weight = Math.Max(1, weight / 2))
        {
            AddOctave(grid, rng, columns, weight, sum);
            total += weight;
        }
        // One octave of Perlin noise stays within about +-0.71 of a unit; fBm sums rarely reach that, so a span of
        // +-0.6 fills 0..999 without clipping much.
        long span = 6L * One * One / 10 * total;
        var result = new int[grid.Count];
        for (int i = 0; i < result.Length; i++)
            result[i] = (int)Math.Clamp(500 + sum[i] * 500 / span, 0, 999);
        return result;
    }

    private static void AddOctave(HexGrid grid, DeterministicRng rng, int columns, int weight, long[] sum)
    {
        int width = grid.Spec.Width;
        bool wrap = grid.Spec.Wrap;
        // A cell is width / columns tiles across in both directions, so the noise is not stretched.
        long maxV = (long)(grid.Spec.Height - 1) * RowHeight * columns / width;
        int rows = (int)(maxV / One) + 2;
        int stride = wrap ? columns : columns + 1;
        var gradients = new int[stride * rows];
        for (int i = 0; i < gradients.Length; i++) gradients[i] = rng.Next(Cos.Length);
        foreach (var tile in grid.Tiles)
        {
            var (x, y) = Centre(grid, tile);
            long u = x * columns / width, v = y * columns / width;
            int cx = (int)(u / One), cy = (int)(v / One);
            int fx = (int)(u % One), fy = (int)(v % One);
            int cx1 = wrap ? (cx + 1) % columns : cx + 1;
            int g00 = gradients[cy * stride + cx], g10 = gradients[cy * stride + cx1];
            int g01 = gradients[(cy + 1) * stride + cx], g11 = gradients[(cy + 1) * stride + cx1];
            long n00 = Dot(g00, fx, fy), n10 = Dot(g10, fx - One, fy);
            long n01 = Dot(g01, fx, fy - One), n11 = Dot(g11, fx - One, fy - One);
            long sx = Fade(fx), sy = Fade(fy);
            long top = n00 + (n10 - n00) * sx / One, bottom = n01 + (n11 - n01) * sx / One;
            sum[tile.Value] += weight * (top + (bottom - top) * sy / One);
        }
    }

    private static long Dot(int gradient, int dx, int dy) => (long)Cos[gradient] * dx + (long)Sin[gradient] * dy;

    /// <summary>Perlin's fade, 6t^5 - 15t^4 + 10t^3, for t in 0..<see cref="One"/>: flat at both ends, so the slopes
    /// of neighbouring cells meet without a crease.</summary>
    private static long Fade(long t)
    {
        long t3 = t * t / One * t / One;
        long inner = t * (6 * t - 15 * One) / One + 10 * One;
        return t3 * inner / One;
    }
}
