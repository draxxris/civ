using Ariel.Content;
using Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>A whole globe whose land is a fixed silhouette cut from fractal elevation, which thins toward the poles.
/// The silhouette reads each tile's position, normalized to -1000..1000 on each axis (so circles become ellipses on
/// rectangular maps), and the elevation noise around 0 (-500..500) that roughens its shores.</summary>
internal sealed class SilhouetteShape(Func<int, int, int, bool> silhouette, ReliefProfile? relief = null) : IWorldShape
{
    public PolarCaps Poles => PolarCaps.Globe;

    public ReliefProfile Relief(HexOverridesDef tuning) => relief ?? new(tuning.HillsPercent, tuning.PeaksPercent);

    public (int[] Elevation, bool[] Land) BuildLand(HexGrid grid, DeterministicRng rng, HexOverridesDef tuning,
        MapOptionValues options)
    {
        var elevation = FractalNoise.Generate(grid, rng, tuning.NoiseScale, tuning.NoiseOctaves);
        foreach (var tile in grid.Tiles) elevation[tile.Value] -= Poles.Polarity(grid, tile) * tuning.PolarPenalty / 90;
        var land = new bool[grid.Count];
        foreach (var tile in grid.Tiles)
        {
            var (col, row) = grid.OffsetOf(tile);
            int x = Coordinate(col, grid.Spec.Width), y = Coordinate(row, grid.Spec.Height);
            land[tile.Value] = silhouette(x, y, Math.Clamp(elevation[tile.Value] - 500, -500, 500));
        }
        return (elevation, land);
    }

    private static int Coordinate(int value, int length) =>
        length == 1 ? 0 : (int)(2000L * value / (length - 1) - 1000);
}

/// <summary>The silhouettes of the shaped layouts. All share climate, relief and placement rules.</summary>
internal static class LandLayouts
{
    /// <summary>Land around one central sea that holds about a fifth of the map.</summary>
    internal static bool InlandSea(int x, int y, int noise)
    {
        int shore = 530 + noise / 8;
        return x * x + y * y >= shore * shore;
    }

    /// <summary>A solid hub and outer rim joined by eight broad spokes, with water between them.</summary>
    internal static bool Wheel(int x, int y, int noise)
    {
        int distanceSquared = x * x + y * y;
        int shore = 930 + noise / 20;
        if (distanceSquared > shore * shore) return false;
        if (distanceSquared <= 230 * 230 || distanceSquared >= 780 * 780) return true;
        return Math.Abs(x) <= 75 || Math.Abs(y) <= 75 || Math.Abs(Math.Abs(x) - Math.Abs(y)) <= 100;
    }

    /// <summary>Land everywhere but three lakes.</summary>
    internal static bool Plains(int x, int y, int noise)
    {
        int shore = 100 + noise / 25;
        return !Ellipse(x + 500, y + 300, shore, 140)
            && !Ellipse(x - 400, y - 300, shore, 120)
            && !Ellipse(x - 100, y + 550, shore, 90);
    }

    private static bool Ellipse(int x, int y, int width, int height) =>
        (long)x * x * height * height + (long)y * y * width * width <= (long)width * width * height * height;
}
