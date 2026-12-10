using Godot;

namespace Ariel.Client;

/// <summary>
/// The icon shown for content that ships no art of its own: an empty plate in the content icons' frame (a rounded
/// square with a light bevelled rim) holding a dim question mark, so a missing picture reads as a placeholder rather
/// than as a gap in the row. It is painted once from distance functions, so it needs no asset and stays smooth at any
/// size it is drawn at.
/// </summary>
internal static class MissingIcon
{
    private const int Size = 64;
    private static ImageTexture? _texture;

    public static Texture2D Texture => _texture ??= ImageTexture.CreateFromImage(Paint());

    public static Image Paint()
    {
        var image = Image.CreateEmpty(Size, Size, false, Image.Format.Rgba8);
        var rimTop = new Color(0.86f, 0.87f, 0.90f);
        var rimBottom = new Color(0.42f, 0.44f, 0.50f);
        var fillTop = new Color(0.20f, 0.25f, 0.32f);
        var fillBottom = new Color(0.10f, 0.13f, 0.17f);
        var glyph = new Color(0.62f, 0.66f, 0.74f);
        for (int y = 0; y < Size; y++)
        for (int x = 0; x < Size; x++)
        {
            var p = new Vector2(x + 0.5f, y + 0.5f);
            float v = p.Y / Size;
            float plate = RoundedSquare(p, 1f, 9f);
            float inner = RoundedSquare(p, 4f, 6f);
            var colour = rimTop.Lerp(rimBottom, v);
            colour = colour.Lerp(fillTop.Lerp(fillBottom, v), Cover(inner));
            colour = colour.Lerp(glyph, Cover(Question(p)) * 0.85f);
            image.SetPixel(x, y, new Color(colour, Cover(plate)));
        }
        return image;
    }

    /// <summary>Pixel coverage of a shape from its signed distance: 1 inside, 0 outside, a one-pixel ramp at the edge.</summary>
    private static float Cover(float distance) => Mathf.Clamp(0.5f - distance, 0f, 1f);

    /// <summary>Signed distance to a square inset by <paramref name="inset"/> with corners of <paramref name="radius"/>.</summary>
    private static float RoundedSquare(Vector2 p, float inset, float radius)
    {
        float half = Size / 2f - inset - radius;
        var q = (p - new Vector2(Size / 2f, Size / 2f)).Abs() - new Vector2(half, half);
        return q.Max(Vector2.Zero).Length() + Mathf.Min(Mathf.Max(q.X, q.Y), 0f) - radius;
    }

    /// <summary>Signed distance to a question mark: a round-capped hook, its stem and the dot under it.</summary>
    private static float Question(Vector2 p)
    {
        const float stroke = 3.2f, radius = 9.5f;
        var centre = new Vector2(32f, 24f);
        // The hook runs from the left, over the top, round to straight below its centre (screen angles, y down).
        float start = Mathf.DegToRad(165f), end = Mathf.DegToRad(90f + 360f);
        var d = p - centre;
        float angle = Mathf.PosMod(d.Angle() - start, Mathf.Tau) + start;
        float hook = angle <= end
            ? Mathf.Abs(d.Length() - radius) - stroke
            : Mathf.Min(p.DistanceTo(centre + Vector2.FromAngle(start) * radius), p.DistanceTo(centre + Vector2.FromAngle(end) * radius)) - stroke;
        float stem = Segment(p, new Vector2(32f, 24f + radius), new Vector2(32f, 39f)) - stroke;
        float dot = p.DistanceTo(new Vector2(32f, 48f)) - 3.8f;
        return Mathf.Min(hook, Mathf.Min(stem, dot));
    }

    private static float Segment(Vector2 p, Vector2 a, Vector2 b)
    {
        var ab = b - a;
        float t = Mathf.Clamp((p - a).Dot(ab) / ab.LengthSquared(), 0f, 1f);
        return p.DistanceTo(a + ab * t);
    }
}
