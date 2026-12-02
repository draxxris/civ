using Godot;

namespace Ariel.Client;

/// <summary>Soft contact shadows under props set in the ground (<see cref="Terrain.ScatterInstance.Shadow"/>): a box around
/// the prop's foot, drawn by contact_shadow.gdshader, that darkens whatever lies inside it (the ground and the prop's own
/// base) toward its middle, so the prop reads as resting in the ground rather than standing on it. Without real-time
/// shadows on the map, nothing else grounds it.</summary>
internal static class ContactShadows
{
    /// <summary>How far the shadow spreads past the prop's own footprint, as a share of it.</summary>
    private const float Spread = 1.9f;
    /// <summary>Half the height of the box, as a share of the prop's height: how far up the prop and down the ground
    /// the shadow reaches.</summary>
    private const float Reach = 0.6f;
    /// <summary>How far the shadow lies off the prop away from the sun, as a share of its radius.</summary>
    private const float Cast = 0.15f;

    /// <summary>A box from -1 to 1 on each axis.</summary>
    public static readonly Mesh Mesh = new BoxMesh { Size = new Vector3(2, 2, 2) };

    private static ShaderMaterial? _material;

    public static ShaderMaterial Material =>
        _material ??= new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/contact_shadow.gdshader") };

    /// <summary>The shadow's box for a prop standing at <paramref name="ground"/> whose model has the given bounds at the
    /// given scale.</summary>
    public static Transform3D Box(Vector3 ground, Aabb bounds, float scale)
    {
        float radius = Math.Max(bounds.Size.X, bounds.Size.Z) * 0.5f * scale * Spread;
        var sun = MapRenderer.SunDirection;
        var away = new Vector3(sun.X, 0, sun.Z).Normalized() * (Cast * radius);
        return new Transform3D(Basis.Identity.Scaled(new Vector3(radius, bounds.Size.Y * scale * Reach, radius)), ground + away);
    }
}
