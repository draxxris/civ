using Godot;

namespace Ariel.Client;

/// <summary>
/// Turns a unit model's <c>wheel*</c> nodes and scrolls its <c>track*</c> treads according to the distance the unit
/// travels, driven solely by node names. Updates only when the unit moves (<see cref="MoveTo"/>), so standing units
/// never process and moving units allocate nothing per frame.
/// </summary>
internal sealed class WheelRig
{
    /// <summary>Scales world travel down to a calm visual roll (models are small relative to a hex).</summary>
    private const float RollScale = 0.16f;
    /// <summary>Floor on effective wheel radius (world metres) so tiny road wheels never strobe or alias backwards at 30 fps.</summary>
    private const float MinEffectiveRadius = 0.14f;
    /// <summary>World-space spacing between tread cleats; readable at gameplay zoom and smooth at 30/60 fps.</summary>
    private const float TargetCleatPitchWorld = 0.14f;
    /// <summary>Caps per-call travel (world metres) so fast multi-step walks stay below 30 fps Nyquist.</summary>
    private const float MaxVisualStep = 0.28f;
    /// <summary>Single-frame jumps larger than this (world units) are teleports or snaps, not rolling travel.</summary>
    private const float MaxStepDistanceSq = 1.44f;

    private static readonly StringName TravelParam = "travel";
    private static Shader? _treadShader;

    private readonly record struct Wheel(Node3D Node, Basis Rest, float InvRadius, float Ahead)
    {
        public bool Front { get; init; }
    }
    private readonly record struct Track(ShaderMaterial Material, float InvScale);

    private readonly Wheel[] _wheels;
    private readonly Track[] _tracks;
    private Vector3 _last;
    private bool _placed;
    private float _travel, _steer;

    private WheelRig(Wheel[] wheels, Track[] tracks)
    {
        _wheels = wheels;
        _tracks = tracks;
        // The front axle: the wheels furthest ahead.
        float ahead = float.MinValue;
        foreach (var w in wheels) ahead = Mathf.Max(ahead, w.Ahead);
        for (int i = 0; i < wheels.Length; i++) wheels[i] = wheels[i] with { Front = wheels[i].Ahead > ahead - 0.01f };
    }

    /// <summary>Whether a mesh of this name is a wheel or a tread.</summary>
    public static bool Rolls(string name) =>
        name.StartsWith("wheel", StringComparison.Ordinal) || name.StartsWith("track", StringComparison.Ordinal);

    /// <summary>The wheel/track rig for <paramref name="model"/>, or null when it has no <c>wheel*</c> or <c>track*</c>
    /// meshes.</summary>
    public static WheelRig? For(Node3D model)
    {
        var wheels = new List<Wheel>();
        var tracks = new List<Track>();
        Collect(model, model.Transform, wheels, tracks);
        if (wheels.Count == 0 && tracks.Count == 0) return null;
        return new WheelRig(wheels.ToArray(), tracks.ToArray());
    }

    private static void Collect(Node node, Transform3D toActor, List<Wheel> wheels, List<Track> tracks)
    {
        if (node is MeshInstance3D { Mesh: not null } mesh)
        {
            string name = mesh.Name;
            if (name.StartsWith("wheel", StringComparison.Ordinal))
                AddWheel(mesh, toActor, wheels);
            else if (name.StartsWith("track", StringComparison.Ordinal))
                AddTrack(mesh, toActor, tracks);
        }
        foreach (var child in node.GetChildren())
            Collect(child, child is Node3D spatial ? toActor * spatial.Transform : toActor, wheels, tracks);
    }

    private static void AddWheel(MeshInstance3D mesh, Transform3D toActor, List<Wheel> wheels)
    {
        var size = mesh.GetAabb().Size;
        float scale = toActor.Basis.Column1.Length();
        float worldRadius = (size.Y + size.Z) * 0.25f * scale;
        if (worldRadius < 1e-4f) return;
        float effectiveRadius = Mathf.Max(worldRadius, MinEffectiveRadius);
        wheels.Add(new Wheel(mesh, mesh.Basis, 1f / effectiveRadius, toActor.Origin.Z));
    }

    private static void AddTrack(MeshInstance3D mesh, Transform3D toActor, List<Track> tracks)
    {
        var aabb = mesh.GetAabb();
        var size = aabb.Size;
        float scale = toActor.Basis.Column1.Length();
        if (scale < 1e-4f || size.Y < 1e-4f || size.Z < 1e-4f) return;

        var center = aabb.GetCenter();
        float radius = size.Y * 0.5f;
        float flat = Mathf.Max(size.Z * 0.5f - radius, 0f);
        float perimeter = 4f * flat + Mathf.Tau * radius;
        float desiredPitch = TargetCleatPitchWorld / scale;
        int cleats = Mathf.Max(Mathf.RoundToInt(perimeter / desiredPitch), 6);
        float pitch = perimeter / cleats;

        _treadShader ??= GD.Load<Shader>("res://shaders/track_tread.gdshader");
        int surfaces = mesh.Mesh.GetSurfaceCount();
        for (int i = 0; i < surfaces; i++)
        {
            if (mesh.GetActiveMaterial(i) is not BaseMaterial3D src) continue;
            var mat = new ShaderMaterial { Shader = _treadShader, RenderPriority = 1 };
            mat.SetShaderParameter("albedo_color", src.AlbedoColor);
            mat.SetShaderParameter("has_albedo_tex", src.AlbedoTexture != null);
            if (src.AlbedoTexture != null) mat.SetShaderParameter("albedo_tex", src.AlbedoTexture);
            mat.SetShaderParameter("use_vertex_color", src.VertexColorUseAsAlbedo);
            mat.SetShaderParameter("base_roughness", src.Roughness);
            mat.SetShaderParameter("base_metallic", src.Metallic);
            mat.SetShaderParameter("track_center", new Vector2(center.Z, center.Y));
            mat.SetShaderParameter("track_flat", flat);
            mat.SetShaderParameter("track_radius", radius);
            mat.SetShaderParameter("track_pitch", pitch);
            mat.SetShaderParameter(TravelParam, 0f);
            mesh.SetSurfaceOverrideMaterial(i, mat);
            tracks.Add(new Track(mat, 1f / scale));
        }
    }

    /// <summary>Advance wheels and treads to match movement to <paramref name="anchor"/> along <paramref name="forward"/>.</summary>
    public void MoveTo(Vector3 anchor, Vector3 forward)
    {
        if (!_placed) { _last = anchor; _placed = true; return; }
        var delta = anchor - _last;
        _last = anchor;
        float distSq = delta.LengthSquared();
        if (distSq < 1e-10f || distSq > MaxStepDistanceSq) return;

        float dist = Mathf.Min(Mathf.Sqrt(distSq), MaxVisualStep);
        float sign = delta.X * forward.X + delta.Z * forward.Z < 0f ? -1f : 1f;
        _travel += dist * RollScale * sign;

        foreach (var w in _wheels) Pose(w);
        foreach (var t in _tracks)
            t.Material.SetShaderParameter(TravelParam, _travel * t.InvScale);
    }

    /// <summary>Turn the front wheels <paramref name="angle"/> radians off straight ahead, about the upright.</summary>
    public void Steer(float angle)
    {
        if (angle == _steer) return;
        _steer = angle;
        foreach (var w in _wheels)
            if (w.Front) Pose(w);
    }

    private void Pose(in Wheel w)
    {
        var basis = w.Rest * new Basis(Vector3.Right, Mathf.PosMod(_travel * w.InvRadius, Mathf.Tau));
        w.Node.Basis = w.Front && _steer != 0 ? new Basis(Vector3.Up, _steer) * basis : basis;
    }
}
