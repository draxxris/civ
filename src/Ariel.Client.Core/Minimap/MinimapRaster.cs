namespace Ariel.Client;

/// <summary>Paints a minimap into an RGBA8 buffer: tiles and borders, then markers at a size of their own, so they stay
/// readable on maps whose tiles are barely a pixel wide.</summary>
public sealed partial class MinimapRaster
{
    private static readonly Rgb Unexplored = Rgb.Hex(0x12141a);
    private static readonly Rgb MutedLand = Rgb.Hex(0x8d8a80);
    private static readonly Rgb MutedWater = Rgb.Hex(0x34465f);
    /// <summary>How much of its brightness a remembered tile keeps.</summary>
    private const float FogShade = 0.6f;

    private uint[] _fill = [];
    private uint[] _edge = [];

    /// <summary>The colour of a player or its side in a view.</summary>
    public static Rgb ColorOf(MinimapModel model, MinimapView view, int player) =>
        view != MinimapView.Diplomacy ? MapStyle.PlayerColor(player) : model.SideOf(player) switch
        {
            MinimapSide.Self => Rgb.Hex(0x3f8cff),
            MinimapSide.Ally => Rgb.Hex(0x45d0c8),
            MinimapSide.War => Rgb.Hex(0xe5403a),
            MinimapSide.Untamed => Rgb.Hex(0x9c4a1a),
            _ => Rgb.Hex(0xd8d4c4),
        };

    /// <param name="markerScale">Size of the markers against their size on the small map.</param>
    public void Paint(MinimapModel model, MinimapOptions options, MinimapGeometry geometry, byte[] rgba, float markerScale = 1)
    {
        if (rgba.Length != geometry.Tiles.Length * 4) throw new ArgumentException("The buffer does not fit the picture.", nameof(rgba));
        int count = model.Sight.Length;
        if (_fill.Length != count) { _fill = new uint[count]; _edge = new uint[count]; }
        for (int i = 0; i < count; i++)
        {
            var sight = model.Sight[i];
            if (sight == Sight.Hidden) { _fill[i] = _edge[i] = Pack(Unexplored); continue; }
            var color = model.Ground[i];
            int owner = model.Owner[i] - 1;
            if (options.View != MinimapView.Terrain)
            {
                color = color.Lerp(model.Water[i] ? MutedWater : MutedLand, 0.7f);
                if (owner >= 0) color = color.Lerp(ColorOf(model, options.View, owner), 0.82f);
            }
            float shade = sight == Sight.Fogged ? FogShade : 1f;
            _fill[i] = Pack(color.Scale(shade));
            // A political map already fills territory with the owner's colour, so its borders are drawn dark.
            _edge[i] = owner < 0 ? _fill[i]
                : Pack((options.View == MinimapView.Political ? color.Scale(0.45f) : ColorOf(model, options.View, owner)).Scale(shade));
        }

        var tiles = geometry.Tiles;
        int width = geometry.PixelWidth, height = geometry.PixelHeight;
        bool wrap = geometry.Map.Wrap;
        // Each side of a border paints this many pixels, about one screen unit on each side.
        int reach = Math.Max(1, geometry.Samples / 2);
        for (int y = 0; y < height; y++)
            for (int x = 0; x < width; x++)
            {
                int at = y * width + x, tile = tiles[at];
                uint color = 0;
                if (tile >= 0)
                {
                    color = _fill[tile];
                    int owner = model.Owner[tile];
                    if (options.Borders && owner != 0
                        && (Differs(x - reach, y, owner) || Differs(x + reach, y, owner)
                            || Differs(x, y - reach, owner) || Differs(x, y + reach, owner)))
                        color = _edge[tile];
                }
                int to = at * 4;
                rgba[to] = (byte)color;
                rgba[to + 1] = (byte)(color >> 8);
                rgba[to + 2] = (byte)(color >> 16);
                rgba[to + 3] = (byte)(color >> 24);
            }

        PaintMarkers(model, options, geometry, rgba, geometry.Samples * markerScale);

        bool Differs(int x, int y, int owner)
        {
            if (wrap) x = ((x % width) + width) % width;
            if ((uint)x >= (uint)width || (uint)y >= (uint)height) return false;
            int tile = tiles[y * width + x];
            return tile >= 0 && model.Sight[tile] != Sight.Hidden && model.Owner[tile] != owner;
        }
    }

    private static uint Pack(Rgb c) => Tone(c.R) | Tone(c.G) << 8 | Tone(c.B) << 16 | 0xff000000u;

    private static uint Tone(float value) => (uint)Math.Clamp((int)(value * 255 + 0.5f), 0, 255);
}
