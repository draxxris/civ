using Ariel.Game;

namespace Ariel.Client;

// Routes, resource marks, units and cities, stamped into the picture over the tiles.
public sealed partial class MinimapRaster
{
    private static readonly Rgb RouteColor = Rgb.Hex(0x331f0f);
    private static readonly Rgb ResourceColor = Rgb.Hex(0xffffff);

    private readonly Dictionary<(MinimapShape Shape, float Radius, float Rim), MinimapStamp> _stamps = new();

    /// <summary>The owner's colour; where territory is filled with that same colour, shaded away from it so the marker
    /// still stands out on its own ground.</summary>
    private static Rgb MarkerColor(MinimapModel model, MinimapView view, int player)
    {
        var color = ColorOf(model, view, player);
        if (view == MinimapView.Terrain) return color;
        float luminance = 0.2126f * color.R + 0.7152f * color.G + 0.0722f * color.B;
        return luminance > 0.6f ? color.Scale(0.45f) : color.Lerp(Rgb.Hex(0xffffff), 0.6f);
    }

    /// <param name="unit">Pixels per screen unit of marker size.</param>
    private void PaintMarkers(MinimapModel model, MinimapOptions options, MinimapGeometry geometry, byte[] rgba, float unit)
    {
        if (options.Routes) PaintRoutes(model, geometry, rgba, unit);
        if (options.Resource is { } resource)
        {
            var mark = Stamp(MinimapShape.Diamond, 3.5f * unit, unit);
            for (int tile = 0; tile < model.Resource.Length; tile++)
                if (model.Resource[tile] == resource) At(mark, geometry, rgba, tile, ResourceColor);
        }
        if (options.Military || options.Civilian)
        {
            var military = Stamp(MinimapShape.Dot, 2f * unit, 0.8f * unit);
            var civilian = Stamp(MinimapShape.Ring, 3f * unit, 0.5f * unit);
            foreach (var marker in model.Units)
                if (marker.Military ? options.Military : options.Civilian)
                    At(marker.Military ? military : civilian, geometry, rgba, marker.Tile,
                        MarkerColor(model, options.View, marker.Owner));
        }
        if (!options.Cities) return;
        foreach (var city in model.Cities)
        {
            float half = (city.Population <= 5 ? 2.5f : city.Population <= 12 ? 3.2f : 4f) * unit;
            var stamp = city.Capital ? Stamp(MinimapShape.Star, half * 1.4f, unit) : Stamp(MinimapShape.Square, half, unit);
            At(stamp, geometry, rgba, city.Tile, MarkerColor(model, options.View, city.Owner));
        }
    }

    private void PaintRoutes(MinimapModel model, MinimapGeometry geometry, byte[] rgba, float unit)
    {
        var brush = Stamp(MinimapShape.Brush, 0.5f * unit, 0);
        var grid = geometry.Grid;
        int width = geometry.PixelWidth, height = geometry.PixelHeight;
        bool wrap = geometry.Map.Wrap;
        for (int tile = 0; tile < model.Route.Length; tile++)
        {
            if (!model.Route[tile]) continue;
            var hex = grid.HexOf(new TileId(tile));
            var (x, y) = geometry.CentreOf(tile);
            bool joined = false;
            for (int d = 0; d < 6; d++)
            {
                if (!grid.TryTile(hex + Hex.Directions[d], out var next) || !model.Route[next.Value]) continue;
                joined = true;
                // Each pair once: the lower tile draws the line.
                if (next.Value < tile) continue;
                var (nx, ny) = geometry.CentreOf(next.Value);
                // A neighbour across the seam is reached over the edge, not back across the whole map.
                if (wrap && nx - x > width / 2.0) nx -= width;
                else if (wrap && x - nx > width / 2.0) nx += width;
                int steps = Math.Max(1, (int)Math.Ceiling(Math.Max(Math.Abs(nx - x), Math.Abs(ny - y))));
                for (int i = 0; i <= steps; i++)
                {
                    int px = (int)(x + (nx - x) * i / steps);
                    if (wrap) px = ((px % width) + width) % width;
                    brush.Paint(rgba, width, height, wrap, px, (int)(y + (ny - y) * i / steps), RouteColor);
                }
            }
            if (!joined) brush.Paint(rgba, width, height, wrap, (int)x, (int)y, RouteColor);
        }
    }

    private static void At(MinimapStamp stamp, MinimapGeometry geometry, byte[] rgba, int tile, Rgb color)
    {
        var (x, y) = geometry.CentreOf(tile);
        stamp.Paint(rgba, geometry.PixelWidth, geometry.PixelHeight, geometry.Map.Wrap, (int)x, (int)y, color);
    }

    private MinimapStamp Stamp(MinimapShape shape, float radius, float rim)
    {
        if (!_stamps.TryGetValue((shape, radius, rim), out var stamp))
            _stamps[(shape, radius, rim)] = stamp = new(shape, radius, rim);
        return stamp;
    }
}
