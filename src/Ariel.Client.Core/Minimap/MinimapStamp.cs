namespace Ariel.Client;

internal enum MinimapShape { Dot, Ring, Square, Star, Diamond, Brush }

/// <summary>
/// One marker shape at one size, smoothed once: how much of each pixel its fill and its dark rim cover. Painting it is a
/// blend over a few dozen pixels, so thousands of markers cost less than asking the engine to draw each one.
/// </summary>
internal sealed class MinimapStamp
{
    private const int Sub = 4;

    private readonly int _size;
    private readonly byte[] _fill;
    private readonly byte[] _rim;

    /// <param name="radius">Outer radius of the coloured part, in pixels.</param>
    /// <param name="rim">Width of the dark edge round it, in pixels.</param>
    public MinimapStamp(MinimapShape shape, float radius, float rim)
    {
        float reach = radius * (shape == MinimapShape.Star ? 1.2f : 1f) + rim;
        Half = (int)Math.Ceiling(reach);
        _size = Half * 2 + 1;
        _fill = new byte[_size * _size];
        _rim = new byte[_size * _size];
        for (int y = 0; y < _size; y++)
            for (int x = 0; x < _size; x++)
            {
                int fill = 0, edge = 0;
                for (int sy = 0; sy < Sub; sy++)
                    for (int sx = 0; sx < Sub; sx++)
                    {
                        float dx = x - Half - 0.5f + (sx + 0.5f) / Sub, dy = y - Half - 0.5f + (sy + 0.5f) / Sub;
                        float outside = Distance(shape, dx, dy, radius);
                        if (outside <= 0) fill++;
                        else if (outside <= rim) edge++;
                    }
                _fill[y * _size + x] = (byte)(fill * 255 / (Sub * Sub));
                _rim[y * _size + x] = (byte)(edge * 255 / (Sub * Sub));
            }
    }

    /// <summary>Pixels from the middle to the stamp's edge.</summary>
    public int Half { get; }

    /// <summary>How far a point lies outside the coloured part; zero or less inside it.</summary>
    private static float Distance(MinimapShape shape, float x, float y, float radius)
    {
        float ax = Math.Abs(x), ay = Math.Abs(y), length = MathF.Sqrt(x * x + y * y);
        switch (shape)
        {
            case MinimapShape.Dot or MinimapShape.Brush:
                return length - radius;
            case MinimapShape.Ring:
                // A band over the outer part of the circle, leaving the ground to show through the middle.
                return Math.Abs(length - radius * 0.8f) - radius * 0.2f;
            case MinimapShape.Square:
                return Math.Max(ax, ay) - radius;
            case MinimapShape.Diamond:
                return (ax + ay - radius) * 0.7071f;
            default:
                // Five points: fold the angle onto one half-arm and measure from the edge between tip and notch.
                const float Arm = MathF.PI * 2 / 5;
                float angle = MathF.Atan2(x, -y);
                angle = Math.Abs(angle - Arm * MathF.Round(angle / Arm));
                float tip = radius * 1.2f, notch = tip * 0.48f;
                float px = length * MathF.Sin(angle), py = length * MathF.Cos(angle);
                float ex = notch * MathF.Sin(Arm / 2), ey = notch * MathF.Cos(Arm / 2) - tip;
                return (ex * (py - tip) - ey * px) / MathF.Sqrt(ex * ex + ey * ey);
        }
    }

    /// <summary>Blend the shape into an opaque RGBA8 picture, centred on a pixel. Columns wrap round a wrapping
    /// picture and are cut off otherwise.</summary>
    public void Paint(byte[] rgba, int width, int height, bool wrap, int cx, int cy, Rgb color)
    {
        int r = (int)(color.R * 255 + 0.5f), g = (int)(color.G * 255 + 0.5f), b = (int)(color.B * 255 + 0.5f);
        for (int y = 0; y < _size; y++)
        {
            int py = cy + y - Half;
            if ((uint)py >= (uint)height) continue;
            for (int x = 0; x < _size; x++)
            {
                int at = y * _size + x, fill = _fill[at], rim = _rim[at];
                if ((fill | rim) == 0) continue;
                int px = cx + x - Half;
                if (wrap) px = px < 0 ? px + width : px >= width ? px - width : px;
                if ((uint)px >= (uint)width) continue;
                int to = (py * width + px) * 4, keep = 255 - fill - rim;
                if (keep < 0) keep = 0;
                // The rim is black, so it only takes away.
                rgba[to] = (byte)((rgba[to] * keep + r * fill) / 255);
                rgba[to + 1] = (byte)((rgba[to + 1] * keep + g * fill) / 255);
                rgba[to + 2] = (byte)((rgba[to + 2] * keep + b * fill) / 255);
                rgba[to + 3] = 255;
            }
        }
    }
}
