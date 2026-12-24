using Ariel.Game;

namespace Ariel.Client;

/// <summary>
/// The flat, north-up projection of a map into a box: which tile each pixel shows, and where a world position lands.
/// World coordinates are those of <see cref="Hex.ToPixel"/> with a hex size of one. Sizes and positions are in screen
/// units; the pixel image is <see cref="Samples"/> times as fine, so scaling it down smooths the hex edges. On a
/// wrapping map the picture is exactly one period wide, so it can scroll endlessly.
/// </summary>
public sealed class MinimapGeometry
{
    private static readonly double Sqrt3 = Math.Sqrt(3);
    private readonly double _spanX, _spanY;

    public MinimapGeometry(MapSpec map, int maxWidth, int maxHeight, int samples)
    {
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(maxWidth);
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(maxHeight);
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(samples);
        Map = map;
        Samples = samples;
        // Without wrapping, the odd rows' half-column shift sticks out on the right.
        _spanX = Sqrt3 * map.Width + (map.Wrap || map.Height <= 1 ? 0 : Sqrt3 / 2);
        _spanY = 1.5 * (map.Height - 1) + 2;
        double scale = Math.Min(maxWidth / _spanX, maxHeight / _spanY);
        Width = Math.Max(1, (int)Math.Round(_spanX * scale));
        Height = Math.Max(1, (int)Math.Round(_spanY * scale));
        PixelWidth = Width * samples;
        PixelHeight = Height * samples;

        var grid = Grid = new HexGrid(map);
        Tiles = new int[PixelWidth * PixelHeight];
        for (int y = 0; y < PixelHeight; y++)
            for (int x = 0; x < PixelWidth; x++)
            {
                var (wx, wz) = ToWorld((x + 0.5) / samples, (y + 0.5) / samples);
                Tiles[y * PixelWidth + x] = grid.TryTile(Hex.FromPixel(wx, wz, 1), out var tile) ? tile.Value : -1;
            }
    }

    public MapSpec Map { get; }
    public HexGrid Grid { get; }
    public int Width { get; }
    public int Height { get; }
    public int Samples { get; }
    public int PixelWidth { get; }
    public int PixelHeight { get; }
    /// <summary>The tile under each image pixel, row-major, or -1 beyond the map edges.</summary>
    public int[] Tiles { get; }

    /// <summary>Screen units per world unit, along x.</summary>
    public double ScaleX => Width / _spanX;
    public double ScaleY => Height / _spanY;

    /// <summary>Where a world position lands, in screen units from the picture's left and top; on a wrapping map, on the
    /// copy inside the picture.</summary>
    public (double X, double Y) FromWorld(double x, double z)
    {
        double px = (x + Sqrt3 / 2) * ScaleX;
        if (Map.Wrap) px = Wrapped(px);
        return (px, (z + 1) * ScaleY);
    }

    /// <summary>A tile's middle in image pixels.</summary>
    public (double X, double Y) CentreOf(int tile)
    {
        var (x, z) = Grid.HexOf(new TileId(tile)).ToPixel(1);
        var (px, py) = FromWorld(x, z);
        return (px * Samples, py * Samples);
    }

    public (double X, double Z) ToWorld(double x, double y) => (x / ScaleX - Sqrt3 / 2, y / ScaleY - 1);

    /// <summary>A screen x brought into the picture by whole widths.</summary>
    public double Wrapped(double x) => ((x % Width) + Width) % Width;

    /// <summary>How far the picture scrolls left so that world x stands in its middle; zero on a map that does not
    /// wrap.</summary>
    public double ScrollFor(double worldX) => Map.Wrap ? Wrapped((worldX + Sqrt3 / 2) * ScaleX - Width / 2.0) : 0;
}
