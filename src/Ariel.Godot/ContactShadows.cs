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
    /// <summary>The same for a figure's feet: a stance is narrower than its bounds, which take in swinging arms, so a
    /// figure's shadow keeps close to its feet.</summary>
    private const float FootSpread = 1.1f;
    /// <summary>Half the height of the box, as a share of the prop's height: how far up the prop and down the ground
    /// the shadow reaches.</summary>
    private const float Reach = 0.6f;
    /// <summary>How far the shadow lies off the prop away from the sun, as a share of its radius.</summary>
    private const float Cast = 0.15f;

    /// <summary>The ground a building's footprint shadow reaches past its walls, in world units.</summary>
    public const float FootprintMargin = 0.022f;

    /// <summary>The shadow's box at the foot of a building: its footprint (<paramref name="width"/> along its own x,
    /// <paramref name="depth"/> along its z, turned by <paramref name="yaw"/> as the lot is) grown by
    /// <see cref="FootprintMargin"/>, reaching <paramref name="up"/> up its walls and as far down. Draw it with
    /// <see cref="FootprintColour"/>.</summary>
    public static Transform3D Footprint(Vector3 foot, float yaw, float width, float depth, float up)
    {
        var size = new Vector3(width / 2 + FootprintMargin, up, depth / 2 + FootprintMargin);
        return new Transform3D(new Basis(Vector3.Up, yaw).Scaled(size), foot);
    }

    /// <summary>The instance colour of a footprint shadow (see contact_shadow.gdshader): its strength, the footprint
    /// shape and the margin.</summary>
    public static Color FootprintColour(float strength) => new(strength, 1, FootprintMargin * 10);

    /// <summary>A box from -1 to 1 on each axis.</summary>
    public static readonly Mesh Mesh = new BoxMesh { Size = new Vector3(2, 2, 2) };

    private static ShaderMaterial? _material;

    public static ShaderMaterial Material =>
        _material ??= new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/contact_shadow.gdshader") };

    private static ShaderMaterial? _overGround;

    /// <summary>The material for shadows that fall on a city's ground or streets, which are blended and would otherwise
    /// paint over a shadow drawn before them (<see cref="DrawOrder.ContactShadows"/>).</summary>
    public static ShaderMaterial OverGround
    {
        get
        {
            if (_overGround != null) return _overGround;
            _overGround = (ShaderMaterial)Material.Duplicate();
            _overGround.RenderPriority = DrawOrder.ContactShadows;
            return _overGround;
        }
    }

    private static ShaderMaterial? _underFigures;

    /// <summary>A lighter shadow for figures, which also cast the sun's shadow: only the darkening right under the feet.</summary>
    public static ShaderMaterial UnderFigures
    {
        get
        {
            if (_underFigures != null) return _underFigures;
            _underFigures = (ShaderMaterial)OverGround.Duplicate();
            _underFigures.SetShaderParameter("darkness", 0.4f);
            return _underFigures;
        }
    }

    /// <summary>The shadow's box under a figure that turns about its upright axis, such as a unit: centred on its feet (a
    /// box cast off toward the sun's shadow would swing round as it turned), as the figure's child. The narrower side of
    /// its bounds sets the size, since a held spear or bow widens the bounds but not the stance.</summary>
    public static Transform3D Foot(Aabb bounds, float scale)
    {
        float radius = 0.5f * Math.Min(bounds.Size.X, bounds.Size.Z) * scale * FootSpread;
        // Only the feet: a figure is tall for its footprint, and a box reaching up its legs would darken them.
        float half = Math.Min(bounds.Size.Y * scale * Reach, radius * 0.5f);
        return new Transform3D(Basis.Identity.Scaled(new Vector3(radius, half, radius)), Vector3.Zero);
    }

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
