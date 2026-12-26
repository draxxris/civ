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
    private static readonly Dictionary<ShipWaterline, LappingSheet> Sheets = new();
    private static Shader? _shader;

    private readonly MeshInstance3D _sheet;
    private float _foam;

    public ShipLapping(Node3D actor, Node3D model, ShipWaterline hull)
    {
        float height = SeaEffects.FoamLift - SeaEffects.WaterBelowAnchor;
        if (!Sheets.TryGetValue(hull, out var sheet))
            Sheets[hull] = sheet = LappingSheet.Bake(ShipWaterline.Outline(model, height), Reach, Texel);
        var material = sheet.Material(_shader ??= GD.Load<Shader>("res://shaders/ship_lap.gdshader"));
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
}
