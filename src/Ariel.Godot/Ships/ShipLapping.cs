using Godot;

namespace Ariel.Client;

/// <summary>The foam round a ship that lies still, whatever it is doing: a sheet of water under it, on which
/// shaders/ship_lap.gdshader draws the coast's surf round the hull. How far each point of it lies from the hull's
/// waterline is baked into a small texture, once a model. It allocates nothing once built.</summary>
internal sealed class ShipLapping
{
    private const float FadeSeconds = 0.7f;
    private static readonly StringName Strength = "strength";
    /// <summary>How far out from the hull the foam and ripples reach.</summary>
    private const float Reach = 0.16f;
    /// <summary>The distance texture's texel, in world units.</summary>
    private const float Texel = 0.01f;
    /// <summary>World units after which the foam's noise repeats. A ship's foam has no seam to meet, unlike a coast's.</summary>
    private const float NoisePeriod = 64f;

    private sealed record Sheet(QuadMesh Mesh, ImageTexture Field, Vector3 Centre);

    private static readonly Dictionary<ShipWaterline, Sheet> Sheets = new();
    private static Shader? _shader;

    private readonly MeshInstance3D _sheet;
    private float _foam;

    public ShipLapping(Node3D actor, Node3D model, ShipWaterline hull)
    {
        float height = SeaEffects.FoamLift - SeaEffects.WaterBelowAnchor;
        if (!Sheets.TryGetValue(hull, out var sheet)) Sheets[hull] = sheet = Bake(ShipWaterline.Outline(model, height));
        var material = new ShaderMaterial
        {
            Shader = _shader ??= GD.Load<Shader>("res://shaders/ship_lap.gdshader"), RenderPriority = DrawOrder.Falls,
        };
        material.SetShaderParameter("period", NoisePeriod);
        material.SetShaderParameter("field", sheet.Field);
        material.SetShaderParameter("size", sheet.Mesh.Size);
        _sheet = new MeshInstance3D
        {
            Mesh = sheet.Mesh, MaterialOverride = material, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            Position = sheet.Centre + Vector3.Up * (height + 0.002f), Visible = false,
        };
        actor.AddChild(_sheet);
    }

    /// <summary>The foam comes and goes gently, handing over to the wake as the ship gets under way and taking it up
    /// again as it stops.</summary>
    public void Update(float delta, bool wanted)
    {
        float foam = Mathf.MoveToward(_foam, wanted ? 1 : 0, delta / FadeSeconds);
        if (foam == _foam) return;
        _foam = foam;
        _sheet.Visible = foam > 0;
        _sheet.SetInstanceShaderParameter(Strength, foam);
    }

    private static Sheet Bake(List<(Vector3, Vector3)> outline)
    {
        Vector2 low = Vector2.Inf, high = -Vector2.Inf;
        foreach (var (a, b) in outline)
        {
            low = low.Min(new Vector2(a.X, a.Z)).Min(new Vector2(b.X, b.Z));
            high = high.Max(new Vector2(a.X, a.Z)).Max(new Vector2(b.X, b.Z));
        }
        if (outline.Count == 0) low = high = Vector2.Zero;
        low -= Vector2.One * Reach;
        high += Vector2.One * Reach;
        var size = high - low;
        int width = Mathf.CeilToInt(size.X / Texel), depth = Mathf.CeilToInt(size.Y / Texel);
        var far = new float[width * depth];
        Array.Fill(far, 1f);
        foreach (var (start, end) in outline)
        {
            Vector2 a = new(start.X, start.Z), b = new(end.X, end.Z);
            // Only the texels within reach of this line.
            var from = ((a.Min(b) - Vector2.One * Reach - low) / size * new Vector2(width, depth)).Floor();
            var to = ((a.Max(b) + Vector2.One * Reach - low) / size * new Vector2(width, depth)).Ceil();
            for (int y = Math.Max(0, (int)from.Y); y < Math.Min(depth, (int)to.Y); y++)
                for (int x = Math.Max(0, (int)from.X); x < Math.Min(width, (int)to.X); x++)
                {
                    var at = low + new Vector2((x + 0.5f) / width, (y + 0.5f) / depth) * size;
                    float distance = at.DistanceTo(Geometry2D.GetClosestPointToSegment(at, a, b)) / Reach;
                    far[y * width + x] = Mathf.Min(far[y * width + x], distance);
                }
        }
        var bytes = new byte[far.Length * sizeof(float)];
        Buffer.BlockCopy(far, 0, bytes, 0, bytes.Length);
        var field = ImageTexture.CreateFromImage(Image.CreateFromData(width, depth, false, Image.Format.Rf, bytes));
        var centre = (low + high) / 2;
        var mesh = new QuadMesh { Size = size, Orientation = PlaneMesh.OrientationEnum.Y };
        return new Sheet(mesh, field, new Vector3(centre.X, 0, centre.Y));
    }
}
