using Godot;

namespace Ariel.Client;

/// <summary>A flat sheet of water round a waterline, for foam to be drawn on (shaders/lapping.gdshaderinc): how far each
/// point of it lies from the line is baked into a small texture, 0 on it and 1 out of reach. A ship has one round its hull
/// (<see cref="ShipLapping"/>), and so has each part of a model that stands in the sea (ImprovementRenderer.Lapping.cs).</summary>
internal sealed record LappingSheet(QuadMesh Mesh, ImageTexture Field, Vector3 Centre)
{
    /// <summary>World units after which the foam's noise repeats. Such a sheet has no seam to meet, unlike a coast.</summary>
    public const float NoisePeriod = 64f;

    /// <summary>The sheet reaching <paramref name="reach"/> out from <paramref name="outline"/>'s lines (seen from above),
    /// its distances baked at <paramref name="texel"/>.</summary>
    public static LappingSheet Bake(IReadOnlyList<(Vector3, Vector3)> outline, float reach, float texel)
    {
        Vector2 low = Vector2.Inf, high = -Vector2.Inf;
        foreach (var (a, b) in outline)
        {
            low = low.Min(new Vector2(a.X, a.Z)).Min(new Vector2(b.X, b.Z));
            high = high.Max(new Vector2(a.X, a.Z)).Max(new Vector2(b.X, b.Z));
        }
        if (outline.Count == 0) low = high = Vector2.Zero;
        low -= Vector2.One * reach;
        high += Vector2.One * reach;
        var size = high - low;
        int width = Mathf.CeilToInt(size.X / texel), depth = Mathf.CeilToInt(size.Y / texel);
        var far = new float[width * depth];
        Array.Fill(far, 1f);
        foreach (var (start, end) in outline)
        {
            Vector2 a = new(start.X, start.Z), b = new(end.X, end.Z);
            // Only the texels within reach of this line.
            var from = ((a.Min(b) - Vector2.One * reach - low) / size * new Vector2(width, depth)).Floor();
            var to = ((a.Max(b) + Vector2.One * reach - low) / size * new Vector2(width, depth)).Ceil();
            for (int y = Math.Max(0, (int)from.Y); y < Math.Min(depth, (int)to.Y); y++)
                for (int x = Math.Max(0, (int)from.X); x < Math.Min(width, (int)to.X); x++)
                {
                    var at = low + new Vector2((x + 0.5f) / width, (y + 0.5f) / depth) * size;
                    float distance = at.DistanceTo(Geometry2D.GetClosestPointToSegment(at, a, b)) / reach;
                    far[y * width + x] = Mathf.Min(far[y * width + x], distance);
                }
        }
        var bytes = new byte[far.Length * sizeof(float)];
        Buffer.BlockCopy(far, 0, bytes, 0, bytes.Length);
        var field = ImageTexture.CreateFromImage(Image.CreateFromData(width, depth, false, Image.Format.Rf, bytes));
        var centre = (low + high) / 2;
        var mesh = new QuadMesh { Size = size, Orientation = PlaneMesh.OrientationEnum.Y };
        return new LappingSheet(mesh, field, new Vector3(centre.X, 0, centre.Y));
    }

    /// <summary>A material drawing this sheet's foam with <paramref name="shader"/>.</summary>
    public ShaderMaterial Material(Shader shader)
    {
        var material = new ShaderMaterial { Shader = shader, RenderPriority = DrawOrder.Falls };
        material.SetShaderParameter("period", NoisePeriod);
        material.SetShaderParameter("field", Field);
        return material;
    }
}
