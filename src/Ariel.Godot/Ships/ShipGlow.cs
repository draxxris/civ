using Godot;

namespace Ariel.Client;

/// <summary>A small light on a ship, drawn as a soft spot facing the camera (shaders/ship_glow.gdshader).</summary>
internal static class ShipGlow
{
    private static QuadMesh? _quad;
    private static Shader? _shader;
    private static ShaderMaterial? _lamp;

    /// <summary>A lantern's flame, wavering on its own.</summary>
    public static MeshInstance3D Lantern(float size, float phase)
    {
        var material = Material(new Color(1f, 0.5f, 0.05f), 1f);
        material.SetShaderParameter("phase", phase);
        return Spot(size, material);
    }

    /// <summary>A signal lamp's light, steady: it is blinked by hiding and showing it.</summary>
    public static MeshInstance3D Lamp(float size) => Spot(size, _lamp ??= Material(new Color(1f, 0.97f, 0.75f), 0f));

    private static ShaderMaterial Material(Color colour, float flicker)
    {
        var material = new ShaderMaterial
        {
            Shader = _shader ??= GD.Load<Shader>("res://shaders/ship_glow.gdshader"), RenderPriority = DrawOrder.Mist,
        };
        material.SetShaderParameter("colour", colour);
        material.SetShaderParameter("flicker", flicker);
        return material;
    }

    private static MeshInstance3D Spot(float size, ShaderMaterial material) => new()
    {
        Name = "glow", Mesh = _quad ??= new QuadMesh { Size = Vector2.One * 2 }, MaterialOverride = material,
        Scale = Vector3.One * size, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
    };
}
