using Godot;

namespace Ariel.Client;

/// <summary>
/// Engine exhaust for a unit model, driven by its empty <c>exhaust_&lt;style&gt;_N</c> nodes: each marker's origin is the
/// nozzle, its +Z the way the gas goes, its X and Y scale the nozzle's radius and its Z scale the plume's length
/// (<c>Ship.exhaust</c> in tools/art/units/shipkit.py). The exhaust shows only while the unit travels: whoever moves the
/// unit calls <see cref="Drive"/> every frame it does, and the rig eases in, eases out and then stops processing, so a
/// standing unit costs nothing and builds no meshes. Smoke and bubbles go into <see cref="SeaEffects"/>' pools, which
/// outlive the unit. Allocates nothing while it runs.
/// </summary>
internal sealed partial class ExhaustRig : Node
{
    private enum Look { Flame, Haze, Glow }

    /// <param name="Wide">How much wider than its nozzle the plume is drawn, and <paramref name="Long"/> how much longer
    /// than the marker says, so that it reads at gameplay zoom.</param>
    /// <param name="Smoke">World distance between trail puffs, or 0 for none.</param>
    private sealed record Style(Look Look, Color Core, Color Tip, float Wide, float Long, float Smoke = 0, float From = 0, float To = 0,
        float Life = 0, Color SmokeColour = default, bool Bubbles = false);

    private static readonly Dictionary<string, Style> Styles = new(StringComparer.Ordinal)
    {
        // Early jets and pulsejets: a short faint orange flame over a thin grey trail.
        ["early"] = new(Look.Flame, new(1f, 0.74f, 0.36f, 0.7f), new(1f, 0.36f, 0.08f, 0.45f),
            1.4f, 1.3f, 0.035f, 0.02f, 0.055f, 0.9f, new(0.55f, 0.55f, 0.56f, 0.45f)),
        ["jet"] = new(Look.Flame, new(0.82f, 0.91f, 1f, 0.95f), new(1f, 0.46f, 0.1f, 0.8f), 1.5f, 1.8f),
        // Orbital craft and scramjets.
        ["plume"] = new(Look.Flame, new(0.9f, 1f, 1f, 0.95f), new(0.05f, 0.72f, 1f, 0.75f), 1.4f, 1.6f),
        ["fusion"] = new(Look.Flame, new(0.74f, 0.92f, 1f, 0.95f), new(0.05f, 0.36f, 1f, 0.85f), 1.5f, 1.5f),
        // A submerged drive: a blue glow and a wake of bubbles, no flame.
        ["wake"] = new(Look.Glow, new(0.75f, 0.95f, 1f, 0.85f), new(0.1f, 0.5f, 1f, 0.5f), 1.5f, 1.2f, 0.05f, Bubbles: true),
        ["rocket"] = new(Look.Flame, new(1f, 0.92f, 0.62f, 1f), new(1f, 0.4f, 0.02f, 0.9f),
            1.4f, 1.5f, 0.045f, 0.03f, 0.11f, 1.5f, new(0.8f, 0.78f, 0.76f, 0.8f)),
        ["shimmer"] = new(Look.Haze, Colors.White, Colors.White, 1.8f, 2.3f),
    };

    private const float EaseIn = 0.2f, EaseOut = 0.45f;
    private static readonly StringName Level = "level", Wet = "over_water";

    private sealed class Nozzle(Node3D marker, Style style)
    {
        public readonly Node3D Marker = marker;
        public readonly Style Style = style;
        public MeshInstance3D? Plume;
        public Vector3 Last;
        public float Travelled;
    }

    private static readonly ShaderMaterial?[] Materials = new ShaderMaterial?[8];
    private static ArrayMesh? _flame, _haze;

    private readonly Nozzle[] _nozzles;
    private readonly SeaEffects _effects;
    private float _level;
    private bool _driven, _overWater;

    private ExhaustRig(Nozzle[] nozzles, SeaEffects effects)
    {
        _nozzles = nozzles;
        _effects = effects;
        Name = "ExhaustRig";
    }

    /// <summary>Whether the exhaust is still showing, so the walking actor is not yet replaced by a standing one.</summary>
    public bool Active => _driven || _level > 0;

    /// <summary>The rig for <paramref name="model"/>'s nozzles, or null when it has none.</summary>
    public static ExhaustRig? For(Node3D model, SeaEffects effects)
    {
        List<Nozzle>? nozzles = null;
        Collect(model);
        return nozzles == null ? null : new ExhaustRig(nozzles.ToArray(), effects);

        void Collect(Node node)
        {
            string name = node.Name;
            if (node is Node3D marker && name.StartsWith("exhaust_", StringComparison.Ordinal))
            {
                var parts = name.Split('_');
                if (parts.Length > 1 && Styles.TryGetValue(parts[1], out var style))
                    (nozzles ??= new()).Add(new Nozzle(marker, style));
                else GD.PushWarning($"{name}: no exhaust style of that name");
                return;
            }
            foreach (var child in node.GetChildren()) Collect(child);
        }
    }

    public override void _Ready() => SetProcess(_driven);

    /// <summary>The unit is travelling this frame.</summary>
    public void Drive(bool overWater)
    {
        if (_level == 0 && !_driven)
            foreach (var n in _nozzles)
            {
                n.Plume ??= Build(n);
                n.Last = n.Marker.GlobalPosition;
                n.Travelled = 0;
            }
        _driven = true;
        _overWater = overWater;
        SetProcess(true);
    }

    public override void _Process(double delta)
    {
        bool driven = _driven;
        _driven = false;
        _level = Mathf.MoveToward(_level, driven ? 1 : 0, (float)delta / (driven ? EaseIn : EaseOut));
        float level = _level * _level * (3 - 2 * _level);
        foreach (var n in _nozzles)
        {
            var plume = n.Plume!;
            plume.Visible = _level > 0;
            // The flame grows out of the nozzle and draws back into it.
            float wide = (0.7f + 0.3f * level) * n.Style.Wide;
            plume.Scale = new Vector3(wide, wide, (0.3f + 0.7f * level) * n.Style.Long);
            plume.SetInstanceShaderParameter(Level, level);
            if (n.Style.Look == Look.Haze) plume.SetInstanceShaderParameter(Wet, _overWater ? 1f : 0f);
            if (n.Style.Smoke > 0) Trail(n, driven);
        }
        if (_level == 0 && !driven) SetProcess(false);
    }

    /// <summary>Leave a puff every so far along the way, so the trail is as even at any speed.</summary>
    private void Trail(Nozzle n, bool driven)
    {
        var at = n.Marker.GlobalPosition;
        var way = at - n.Last;
        float distance = way.Length();
        n.Last = at;
        if (!driven || distance > 1f) return; // Standing, or a jump across the map's seam.
        var s = n.Style;
        var back = n.Marker.GlobalBasis.Z;
        float length = back.Length();
        back /= length;
        for (n.Travelled += distance; n.Travelled >= s.Smoke; n.Travelled -= s.Smoke)
        {
            // Trails start where the flame ends.
            var from = at - way * ((n.Travelled - s.Smoke) / Mathf.Max(distance, 1e-4f)) + back * (length * n.Style.Long * 0.6f);
            var drift = back * 0.08f;
            // A rocket standing on end blows into the ground: its smoke billows out round the foot instead.
            from.Y = Mathf.Max(from.Y, at.Y - 0.03f);
            drift.Y = Mathf.Max(drift.Y, 0);
            if (s.Bubbles) _effects.Bubble(from + _effects.Disc(0.03f));
            else _effects.Puff(from + _effects.Disc(0.008f), drift, s.From, s.To,
                s.Life * _effects.Range(0.8f, 1.2f), s.SmokeColour, 0);
        }
    }

    private static MeshInstance3D Build(Nozzle n)
    {
        var look = n.Style.Look;
        var plume = new MeshInstance3D
        {
            Mesh = look == Look.Haze ? _haze ??= Plume(1.7f, 2.6f) : _flame ??= Plume(1.15f, 0.05f),
            MaterialOverride = Material(n.Style),
            CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            Visible = false,
        };
        n.Marker.AddChild(plume);
        return plume;
    }

    private static ShaderMaterial Material(Style style)
    {
        int slot = 0;
        foreach (var other in Styles.Values)
        {
            if (other == style) break;
            slot++;
        }
        if (Materials[slot] is { } made) return made;
        string shader = style.Look == Look.Haze ? "exhaust_haze" : "exhaust_flame";
        var material = new ShaderMaterial
        {
            Shader = GD.Load<Shader>($"res://shaders/{shader}.gdshader"), RenderPriority = DrawOrder.Mist,
        };
        if (style.Look != Look.Haze)
        {
            material.SetShaderParameter("core_colour", style.Core);
            material.SetShaderParameter("tip_colour", style.Tip);
        }
        return Materials[slot] = material;
    }

    /// <summary>A closed tube along +Z, one long and one wide at most: it leaves the nozzle <paramref name="root"/> wide,
    /// swells a little and ends <paramref name="tail"/> wide. UV.y runs from the nozzle to the tail.</summary>
    private static ArrayMesh Plume(float root, float tail)
    {
        const int Rings = 10, Sides = 14;
        var surface = new SurfaceTool();
        surface.Begin(Mesh.PrimitiveType.Triangles);
        for (int r = 0; r <= Rings; r++)
        {
            float t = (float)r / Rings;
            float radius = Mathf.Lerp(root, tail, Mathf.Pow(t, 1.3f)) + 0.25f * Mathf.Sin(Mathf.Pi * Mathf.Min(t * 2, 1));
            for (int s = 0; s <= Sides; s++)
            {
                float a = Mathf.Tau * s / Sides;
                var out_ = new Vector3(Mathf.Cos(a), Mathf.Sin(a), 0);
                surface.SetNormal(out_);
                surface.SetUV(new Vector2((float)s / Sides, t));
                surface.AddVertex(out_ * radius + new Vector3(0, 0, t));
            }
        }
        for (int r = 0; r < Rings; r++)
            for (int s = 0; s < Sides; s++)
            {
                int a = r * (Sides + 1) + s, b = a + Sides + 1;
                foreach (int i in (ReadOnlySpan<int>)[a, a + 1, b, a + 1, b + 1, b]) surface.AddIndex(i);
            }
        return surface.Commit();
    }
}
