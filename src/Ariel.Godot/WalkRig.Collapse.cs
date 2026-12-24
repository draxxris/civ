using Godot;

namespace Ariel.Client;

/// <summary>
/// The death of a legged unit that has no <c>die</c> clip: a machine failing where it stands. Which way it goes follows
/// from its parts. More than two legs: they splay and give one after another, and the hull drops onto its belly. Two
/// legs and <c>arm_*</c> parts: the figure drops to its knees and pitches forward onto its face. Two legs and no arms: one
/// leg buckles, the hull lists onto it and crashes down on that side. Parts only turn about their own pivots, so nothing
/// comes away, and every frame the whole figure is lowered until its lowest point rests on the ground, along the slope.
/// The wreck lies there smoking and then fades. Everything is measured when the death starts; posing it allocates nothing.
/// </summary>
internal sealed partial class WalkRig
{
    private enum DeathStyle { Figure, Heavy, Splayed, Kneel }

    private sealed class Wreck
    {
        public DeathStyle Style;
        public SeaEffects Effects = null!;
        public float Time, NextSmoke, NextSpark;
        public int Beat;
        /// <summary>The leg that gives first (index into the rig's legs), and the side it is on (+1 = +X).</summary>
        public int First;
        public float Side;
        public Part[] Parts = [];
        /// <summary>Each leg's joints as it stood when struck, which the fall starts from.</summary>
        public (Basis Hip, Basis Shin, Basis Foot)[] Stance = [];
        public Hull[] Hulls = [];
        public GeometryInstance3D[] Meshes = [];
        public StandardMaterial3D Char = null!;
        public Vector3 Normal = Vector3.Up, Core, Centre, Low, High;
    }

    /// <summary>A part that goes slack: turned from its rest pose by <see cref="Turn"/> (radians about its parent's axes).</summary>
    private struct Part
    {
        public Node3D Node;
        public Basis Rest;
        public Vector3 Turn;
        public float From, To;
    }

    /// <summary>The outermost vertices of one mesh, and the nodes from it up to the model, to find what touches the ground.</summary>
    private struct Hull
    {
        public Node3D[] Chain;
        public Vector3[] Points;
    }

    private static readonly Dictionary<ulong, Vector3[]> OutermostOf = [];
    private Wreck? _wreck;
    private Node3D _model = null!;

    public bool Dying => _wreck != null;
    private static float SecondsFor(DeathStyle style) => style == DeathStyle.Figure ? 2.9f : 3.4f;
    private const float FadeSeconds = 0.45f, StanceSeconds = 0.3f;

    /// <summary>How long the whole death takes, wreck and fade included.</summary>
    public float DeathDuration => SecondsFor(_wreck?.Style ?? Style);
    public bool Dead => _wreck is { } w && w.Time >= DeathDuration;
    /// <summary>0..1 transparency of the wreck as it goes.</summary>
    public float Fade => _wreck is { } w ? Mathf.Clamp((w.Time - (DeathDuration - FadeSeconds)) / FadeSeconds, 0, 1) : 0;

    private DeathStyle Style => _squat ? DeathStyle.Kneel
        : _isRadialGait ? DeathStyle.Splayed
        : _model.FindChild("arm_*", true, false) != null ? DeathStyle.Figure : DeathStyle.Heavy;

    /// <summary>Start the death from the standing pose.</summary>
    public void Die(SeaEffects effects)
    {
        if (_wreck != null) return;
        _walking = false;
        _weight = 0;
        _idle = default;
        var stance = new (Basis, Basis, Basis)[_legs.Length];
        for (int i = 0; i < _legs.Length; i++)
            stance[i] = (_legs[i].Hip.Basis, _legs[i].Shin.Basis, _legs[i].Foot?.Basis ?? Basis.Identity);
        ResetToRest();

        var style = Style;
        var w = _wreck = new Wreck { Style = style, Effects = effects, Stance = stance };
        for (int i = 0; i < _legs.Length; i++)
            if (_legs[i].RestHipPos.X < _legs[w.First].RestHipPos.X) w.First = i;
        // Buckling starts at a front leg.
        if (style == DeathStyle.Kneel)
            for (int i = 0; i < _legs.Length; i++)
                if (_legs[i].Radial.Z > 0 && _legs[i].Radial.X < 0) w.First = i;
        w.Side = Mathf.Sign(_legs[w.First].RestHipPos.X);
        if (w.Side == 0) w.Side = -1;

        var parts = new List<Part>();
        var hulls = new List<Hull>();
        var meshes = new List<GeometryInstance3D>();
        Gather(_model, [], parts, hulls, meshes, style, _hauler);
        w.Parts = parts.ToArray();
        w.Hulls = hulls.ToArray();
        w.Meshes = meshes.ToArray();
        if (style == DeathStyle.Kneel) TakeLamps(meshes);
        // Scorched: a thin soot laid over the wreck as it dies.
        w.Char = new StandardMaterial3D
        {
            AlbedoColor = new Color(0.04f, 0.03f, 0.025f, 0), Transparency = BaseMaterial3D.TransparencyEnum.Alpha,
            ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded,
        };
        foreach (var mesh in w.Meshes) mesh.MaterialOverlay = w.Char;

        var torso = _model.FindChild("torso", true, false) as Node3D;
        float hip = 0;
        foreach (var leg in _legs) hip += leg.RestHipPos.Y / _legs.Length;
        w.Core = new Vector3(0, torso != null ? Mathf.Max(hip, (_model.Transform * torso.Position).Y) + 0.08f : hip + 0.08f, 0);

        if (_actor.Ground is { } ground)
        {
            const float Span = 0.3f;
            var at = _actor.Anchor;
            float dx = (ground(at.X + Span, at.Z) - ground(at.X - Span, at.Z)) / (2 * Span);
            float dz = (ground(at.X, at.Z + Span) - ground(at.X, at.Z - Span)) / (2 * Span);
            w.Normal = (_actor.Basis.Inverse() * new Vector3(-dx, 1, -dz)).Normalized();
        }
    }

    private static void Gather(Node node, List<Node3D> chain, List<Part> parts, List<Hull> hulls,
        List<GeometryInstance3D> meshes, DeathStyle style, bool hauler)
    {
        if (node is Node3D spatial)
        {
            chain.Add(spatial);
            string name = spatial.Name;
            if (Slack(name, style, hauler) is { } slack)
                parts.Add(new Part { Node = spatial, Rest = spatial.Basis, Turn = slack.Turn, From = slack.From, To = slack.To });
            if (spatial is MeshInstance3D { Mesh: { } mesh } instance)
            {
                meshes.Add(instance);
                var up = chain.ToArray();
                Array.Reverse(up);
                hulls.Add(new Hull { Chain = up, Points = Outermost(mesh) });
            }
        }
        foreach (var child in node.GetChildren()) Gather(child, chain, parts, hulls, meshes, style, hauler);
        if (node is Node3D) chain.RemoveAt(chain.Count - 1);
    }

    /// <summary>How far a named part sags or flops, and over which seconds.</summary>
    private static (Vector3 Turn, float From, float To)? Slack(string name, DeathStyle style, bool hauler)
    {
        float side = name.EndsWith("_l", StringComparison.Ordinal) ? 1 : -1;
        if (style == DeathStyle.Figure)
        {
            // The arms swing out wide of the body and straighten, so they lie flat beside it instead of propping it up.
            if (name.StartsWith("forearm_", StringComparison.Ordinal)) return (new Vector3(1.35f, 0, 0), 0.6f, 1.45f);
            if (name.StartsWith("arm_", StringComparison.Ordinal)) return (new Vector3(0.12f, 0, side * 0.7f), 0.5f, 1.4f);
            if (name == "head") return (new Vector3(-0.2f, 1.1f, 0), 0.25f, 0.9f);
            return null;
        }
        if (style == DeathStyle.Kneel)
        {
            // The gun stays pointing ahead and droops onto its mouth.
            if (name.StartsWith("barrel_", StringComparison.Ordinal)) return (new Vector3(0.41f, 0, 0), 1.0f, 1.8f);
            return null;
        }
        if (hauler)
            // The gun mount holds; only the barrels sag.
            return name.StartsWith("barrel_", StringComparison.Ordinal) ? (new Vector3(0.25f, 0, 0), 0.8f, 1.7f) : null;
        if (name.StartsWith("turret_", StringComparison.Ordinal)) return (new Vector3(0.08f, 0.45f, 0.05f), 0.5f, 1.8f);
        if (name.StartsWith("barrel_", StringComparison.Ordinal))
            return (new Vector3(0.35f, 0, 0), name.EndsWith('1') ? 0.45f : 1.55f, name.EndsWith('1') ? 1.0f : 2.2f);
        return null;
    }

    /// <summary>The mesh's furthest vertex in each of the 26 directions of a cube: enough to say what touches the ground.</summary>
    private static Vector3[] Outermost(Mesh mesh)
    {
        // Models are shared between units, so each mesh's vertices are read once.
        if (OutermostOf.TryGetValue(mesh.GetInstanceId(), out var known)) return known;
        var best = new Vector3[26];
        var reach = new float[26];
        Array.Fill(reach, float.MinValue);
        for (int surface = 0; surface < mesh.GetSurfaceCount(); surface++)
        {
            var vertices = mesh.SurfaceGetArrays(surface)[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            foreach (var v in vertices)
            {
                int n = 0;
                for (int x = -1; x <= 1; x++)
                for (int y = -1; y <= 1; y++)
                for (int z = -1; z <= 1; z++)
                {
                    if (x == 0 && y == 0 && z == 0) continue;
                    float d = new Vector3(x, y, z).Normalized().Dot(v);
                    if (d > reach[n]) { reach[n] = d; best[n] = v; }
                    n++;
                }
            }
        }
        return OutermostOf[mesh.GetInstanceId()] = best.Distinct().ToArray();
    }

    private static float Ease(float t, float from, float to)
    {
        float f = Mathf.Clamp((t - from) / (to - from), 0, 1);
        return f * f * (3 - 2 * f);
    }

    /// <summary>Gathering speed like a falling weight, then stopping dead.</summary>
    private static float Drop(float t, float from, float to)
    {
        float f = Mathf.Clamp((t - from) / (to - from), 0, 1);
        return f * f * (1.6f - 0.6f * f);
    }

    /// <summary>One small rebound after landing at <paramref name="at"/>.</summary>
    private static float Bounce(float t, float at) =>
        t > at && t < at + 0.3f ? Mathf.Sin((t - at) / 0.3f * Mathf.Pi) * (1 - (t - at) / 0.3f) : 0;

    private Transform3D Collapse(Wreck w, float delta)
    {
        w.Time = Mathf.Min(w.Time + delta, DeathDuration);
        float t = w.Time;

        float pitch = 0, roll = 0, landed, impact;
        switch (w.Style)
        {
            case DeathStyle.Figure:
                impact = 1.55f;
                landed = Drop(t, 0.95f, impact);
                pitch = 0.16f * Ease(t, 0.3f, 0.75f) + (1.5f - 0.16f) * landed - 0.07f * Bounce(t, impact);
                break;
            case DeathStyle.Heavy:
                impact = 1.85f;
                landed = Drop(t, 1.2f, impact);
                float list = Ease(t, 0.3f, 0.9f);
                // Rolling about +Z lifts +X, so the hull goes down on the side whose leg gave first.
                roll = -w.Side * (0.22f * list + 1.18f * landed - 0.08f * Bounce(t, impact));
                pitch = 0.1f * list + 0.02f * landed;
                break;
            case DeathStyle.Kneel:
                // The front sags as its legs give, then the hull goes over onto its nose and stays hunched.
                impact = 1.75f;
                landed = Drop(t, 1.15f, impact);
                pitch = 0.2f * Drop(t, 0.3f, 0.85f) + 0.15f * landed - 0.04f * Bounce(t, impact);
                break;
            default:
                impact = 1.7f;
                landed = Ease(t, 0.3f, impact);
                roll = -w.Side * (0.16f * Ease(t, 0.25f, 0.8f) - 0.06f * Ease(t, 1.0f, impact) - 0.04f * Bounce(t, impact));
                pitch = 0.09f * Ease(t, 1.0f, impact);
                break;
        }
        // The first blow shudders it.
        float jolt = t < 0.35f ? Mathf.Sin(t * 45f) * (0.35f - t) : 0;
        roll += 0.12f * jolt;

        PoseLegs(w, t);
        for (int i = 0; i < w.Parts.Length; i++)
        {
            ref var part = ref w.Parts[i];
            part.Node.Basis = Basis.FromEuler(part.Turn * Ease(t, part.From, part.To)) * part.Rest;
        }

        var lean = Vector3.Up.Slerp(w.Normal, landed);
        var basis = new Basis(new Quaternion(Vector3.Up, lean.Normalized())) * Basis.FromEuler(new Vector3(pitch, 0, roll));
        var pose = new Transform3D(basis, Vector3.Zero);
        Settle(w, ref pose, landed);
        Effect(w, pose, impact);
        w.Char.AlbedoColor = new Color(0.04f, 0.03f, 0.025f, 0.38f * Ease(t, 0.3f, impact + 0.3f));
        return pose;
    }

    private void PoseLegs(Wreck w, float t)
    {
        for (int i = 0; i < _legs.Length; i++)
        {
            ref var leg = ref _legs[i];
            float hip, shin, sole, splay = 0;
            switch (w.Style)
            {
                case DeathStyle.Figure:
                {
                    // Knees forward and down, then the legs stretch out behind as the body goes over.
                    float kneel = Ease(t, 0.25f + (i == w.First ? 0 : 0.18f), i == w.First ? 0.75f : 0.95f);
                    float flat = Ease(t, 1.0f, 1.55f);
                    float thigh = -0.55f * kneel * (1 - flat) + (i == w.First ? 0.1f : -0.06f) * flat;
                    float calf = 1.55f * kneel * (1 - flat) + (i == w.First ? 0.12f : 0.45f) * flat;
                    hip = thigh;
                    shin = calf;
                    sole = -(hip + shin) * (1 - flat) + 0.9f * flat;
                    break;
                }
                case DeathStyle.Heavy:
                {
                    // The first knee folds under the hull; the other holds, then is wrenched out straight.
                    bool first = i == w.First;
                    float fold = first ? Ease(t, 0.25f, 0.85f) : Ease(t, 1.15f, 1.85f);
                    float amount = first ? 0.75f : 0.3f;
                    hip = leg.BendSign * amount * fold;
                    shin = -leg.BendSign * amount * 1.6f * fold;
                    sole = -(hip + shin) * (first ? 0.6f : 0.2f);
                    // As it goes over, the legs are thrown toward the side left uppermost: the lower one is crushed in under
                    // the belly, so the flank comes to the ground, and the upper one kicks out clear of it.
                    splay = -w.Side * (first ? 0.75f * Ease(t, 0.9f, 1.85f) : 0.3f * Ease(t, 1.35f, 1.95f));
                    break;
                }
                case DeathStyle.Kneel:
                {
                    // The angles leave the feet and gun mouth resting on flat ground: front legs folded, rear still standing.
                    if (leg.Radial.Z > 0)
                    {
                        float late = i == w.First ? 0 : 0.1f;
                        float buckle = Drop(t, 0.25f + late, 0.85f + late);
                        hip = -1.3f * buckle;
                        shin = 0.8f * buckle;
                    }
                    else
                    {
                        float brace = Ease(t, 0.9f, 1.75f);
                        hip = 0.2f * brace;
                        shin = 0.1f * brace;
                    }
                    // Soles stay level under the tipped hull.
                    sole = -(hip + shin) - leg.Radial.Z * (0.2f * Drop(t, 0.3f, 0.85f) + 0.15f * Drop(t, 1.15f, 1.75f));
                    break;
                }
                default:
                {
                    // Thighs rise and shins swing outward, one after another, so the hull sinks between its knees.
                    // A hauler's many legs all give within the same time that four would.
                    float spacing = _hauler ? 1.1f / _legs.Length : 0.28f;
                    float from = 0.3f + spacing * ((i - w.First + _legs.Length) % _legs.Length);
                    float give = Drop(t, from, from + 0.55f);
                    hip = -0.55f * give;
                    shin = -0.55f * give;
                    // Broad soles stay flat on the ground; a pointed claw goes with its shin.
                    sole = _hauler ? -(hip + shin) : 0;
                    break;
                }
            }
            leg.Hip.Basis = new Basis(Vector3.Back, splay) * new Basis(leg.HingeAxis, hip) * leg.RestHipBasis;
            leg.Shin.Basis = new Basis(leg.HingeAxis, shin) * leg.RestShinBasis;
            if (leg.Foot != null) leg.Foot.Basis = new Basis(leg.HingeAxis, sole) * leg.RestFootBasis;
            if (t >= StanceSeconds) continue;
            var (stoodHip, stoodShin, stoodFoot) = w.Stance[i];
            float gone = Ease(t, 0, StanceSeconds);
            leg.Hip.Basis = stoodHip.Slerp(leg.Hip.Basis, gone);
            leg.Shin.Basis = stoodShin.Slerp(leg.Shin.Basis, gone);
            if (leg.Foot != null) leg.Foot.Basis = stoodFoot.Slerp(leg.Foot.Basis, gone);
        }
        AimStruts();
    }

    /// <summary>Lower (or raise) the pose until the lowest point of the figure rests on the ground, and ease a fallen
    /// figure back over its tile. Notes the wreck's middle and extent for its shadow and smoke.</summary>
    private void Settle(Wreck w, ref Transform3D pose, float landed)
    {
        var ground = _actor.Ground;
        var anchor = _actor.Anchor;
        var actorBasis = _actor.Basis;
        var middle = pose * w.Core;
        pose.Origin = new Vector3(-middle.X, 0, -middle.Z) * (0.6f * landed);

        float rise = float.MinValue;
        var low = new Vector3(float.MaxValue, float.MaxValue, float.MaxValue);
        var high = -low;
        for (int i = 0; i < w.Hulls.Length; i++)
        {
            var chain = w.Hulls[i].Chain;
            var place = Transform3D.Identity;
            for (int n = 0; n < chain.Length; n++) place = chain[n].Transform * place;
            place = pose * place;
            foreach (var point in w.Hulls[i].Points)
            {
                var p = place * point;
                low = low.Min(p);
                high = high.Max(p);
                var world = anchor + actorBasis * p;
                float under = ground != null ? ground(world.X, world.Z) - anchor.Y : 0;
                rise = Mathf.Max(rise, under - p.Y);
            }
        }
        if (rise == float.MinValue) rise = 0;
        pose.Origin.Y = rise - Footing.FootBite;
        w.Low = low;
        w.High = high;
        w.Centre = (low + high) / 2;
    }

    /// <summary>Flash and sparks as it is struck and as each leg gives, dust where it lands, then smoke off the wreck.</summary>
    private void Effect(Wreck w, in Transform3D pose, float impact)
    {
        var fx = w.Effects;
        var at = _actor.GlobalPosition;
        var basis = _actor.Basis;
        var core = at + basis * (pose * w.Core);
        float t = w.Time;

        if (w.Beat == 0)
        {
            w.Beat = 1;
            fx.Flash(core, Vector3.Up, 0.36f, 0);
            fx.Flash(core, Vector3.Up, 0.26f, 0.09f);
            Sparks(fx, core, 12);
        }
        if (w.Beat == 1 && t >= 0.75f)
        {
            w.Beat = 2;
            var knee = at + basis * (pose * _legs[w.First].RestHipPos);
            fx.Flash(knee, Vector3.Up, 0.2f, 0);
            Sparks(fx, knee, 8);
        }
        if (w.Beat == 2 && t >= impact)
        {
            w.Beat = 3;
            var foot = at + basis * new Vector3(w.Centre.X, w.Low.Y + 0.04f, w.Centre.Z);
            for (int i = 0; i < 12; i++)
            {
                var out_ = fx.Disc(1).Normalized();
                fx.Puff(foot + out_ * 0.16f, out_ * fx.Range(0.15f, 0.45f) + Vector3.Up * fx.Range(0.02f, 0.1f), 0.07f,
                    fx.Range(0.14f, 0.22f), fx.Range(0.8f, 1.3f), new Color(0.6f, 0.5f, 0.36f, 0.6f), 0);
            }
            if (w.Style != DeathStyle.Figure) fx.Flash(core, Vector3.Up, 0.3f, 0.05f);
        }
        if (t >= w.NextSmoke && t > 0.4f && t < DeathDuration - 0.3f)
        {
            w.NextSmoke = t + 0.11f;
            float shade = fx.Range(0.12f, 0.24f);
            fx.Puff(core + fx.Disc(0.07f), Vector3.Up * fx.Range(0.28f, 0.48f) + fx.Disc(0.07f), 0.07f,
                fx.Range(0.17f, 0.25f), fx.Range(1.1f, 1.7f), new Color(shade, shade, shade, 0.95f), 0);
        }
        // A dying circuit spits now and then.
        if (t >= w.NextSpark && t > impact + 0.2f && t < DeathDuration - 0.7f)
        {
            w.NextSpark = t + fx.Range(0.3f, 0.55f);
            var spot = core + fx.Disc(0.1f);
            fx.Spark(spot, 0.11f, 0);
            Sparks(fx, spot, 2);
        }
    }

    private static void Sparks(SeaEffects fx, Vector3 from, int count)
    {
        for (int i = 0; i < count; i++)
        {
            var to = from + fx.Disc(0.32f) + Vector3.Down * fx.Range(0.1f, 0.35f);
            fx.Shell(from, to, fx.Range(0.22f, 0.42f), fx.Range(0, 0.08f));
        }
    }

    /// <summary>The soft shadow under the wreck: its middle and size, in actor space.</summary>
    public bool WreckBounds(out Aabb bounds)
    {
        bounds = _wreck is { } w ? new Aabb(w.Low, w.High - w.Low) : default;
        return _wreck != null;
    }

    /// <summary>Pose the death <paramref name="delta"/> seconds on, fading it out at the end.</summary>
    private Transform3D UpdateDeath(Wreck w, float delta)
    {
        float before = Fade;
        var pose = Collapse(w, delta);
        DimLamps(w.Time);
        float fade = Fade;
        if (fade != before)
            foreach (var mesh in w.Meshes)
            {
                mesh.Transparency = fade;
                // A thinning wreck still casts a whole shadow, so it goes early.
                if (fade > 0.5f) mesh.CastShadow = GeometryInstance3D.ShadowCastingSetting.Off;
            }
        return pose;
    }
}
