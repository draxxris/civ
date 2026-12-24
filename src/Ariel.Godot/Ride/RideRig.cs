using Godot;

namespace Ariel.Client;

/// <summary>
/// What a ground vehicle does while it travels (<see cref="Ariel.Content.Schema.UnitDef.RideSway"/>): its body rolls
/// unevenly from side to side, dust rises behind it (<see cref="RideDust"/>) and its <c>whip_*</c> aerials lash back and
/// ring on after it stops. Lives in the model and follows its actor's anchor, so it needs no calls and composes with the
/// ground seating, turning, turrets and barrels. Allocates nothing as it runs.
/// </summary>
/// <remarks>
/// What rolls depends on the model. With side-by-side <c>wheel*</c> or <c>track*</c> meshes, everything beside them is
/// gathered under one node that rolls about the axle, so the wheels stay on the ground. A two-wheeler, or a model with no
/// wheels of its own, leans as one about the ground under it. A skinned cart rolls the bone
/// <see cref="Ariel.Content.Schema.UnitDef.RideSwayBone"/> names (<see cref="BoneSway"/>), leaving its animals alone.
/// </remarks>
internal sealed partial class RideRig : Node
{
    /// <summary>The most the body ever leans, in degrees; less for a model that leans as a whole, whose edges lift.</summary>
    private const float Lean = 4.5f, WholeLean = 3.5f;
    /// <summary>Two beats a second far enough apart never to fall into a regular rocking.</summary>
    private const float Slow = Mathf.Tau * 1.9f, Quick = Mathf.Tau * 3.3f;
    private const float EaseIn = 0.15f, EaseOut = 0.3f;
    /// <summary>A longer jump than this in one frame is a snap to another place, not driving.</summary>
    private const float MaxStepSq = 1.44f;
    /// <summary>Wheels all this close to the middle line are a two-wheeler's.</summary>
    private const float MiddleLine = 0.05f;
    /// <summary>The aerials' spring: how far (radians) they trail at speed and how much the bumps add.</summary>
    private const float Trail = 0.22f, Jolt = 0.2f, Spring = Mathf.Tau * 2.6f, Damping = 0.12f;

    private readonly record struct Whip(Node3D Node, Basis Rest);

    private Node3D? _body;
    private Vector3 _pivot;
    private float _lean = Lean;
    private BoneSway? _bone;
    private Whip[] _whips = [];

    private UnitActor? _actor;
    private RideDust? _dust;
    private Vector3 _last;
    private float _level, _slow, _quick, _bend, _bendSpeed;

    /// <summary>Set <paramref name="model"/> up to ride, rolling <paramref name="bone"/> where it names one.</summary>
    public static void Attach(Node3D model, string? bone)
    {
        var rig = new RideRig { Name = "RideRig" };
        rig._whips = model.FindChildren("whip_*", nameof(Node3D), true, false).OfType<Node3D>()
            .Select(node => new Whip(node, node.Basis)).ToArray();
        if (bone != null) rig._bone = BoneSway.Attach(model, bone);
        else rig.GatherBody(model);
        model.AddChild(rig);
    }

    private void GatherBody(Node3D model)
    {
        var wheels = new List<Node3D>();
        CollectWheels(model, wheels);
        bool sideBySide = wheels.Any(wheel => Mathf.Abs(wheel.Position.X) > MiddleLine * Mathf.Max(1, wheel.Position.Length()));
        if (sideBySide && wheels[0].GetParent() is Node3D chassis)
        {
            _body = Gather(chassis, part => !WheelRig.Rolls(part.Name));
            _pivot = new Vector3(0, wheels[0].Position.Y, 0);
            return;
        }
        _body = Gather(model, _ => true);
        // The ground under the actor, in the model's own units.
        _pivot = model.Transform.AffineInverse() * Vector3.Zero;
        _lean = WholeLean;
    }

    private static Node3D Gather(Node3D parent, Func<Node3D, bool> wanted)
    {
        var body = new Node3D { Name = "Body" };
        var parts = parent.GetChildren().OfType<Node3D>().Where(wanted).ToList();
        parent.AddChild(body);
        foreach (var part in parts)
        {
            part.Owner = null; // It was the packed scene's; a moved node may not keep an owner that is not above it.
            part.Reparent(body, false);
        }
        return body;
    }

    private static void CollectWheels(Node node, List<Node3D> wheels)
    {
        if (node is MeshInstance3D mesh && WheelRig.Rolls(mesh.Name)) wheels.Add(mesh);
        foreach (var child in node.GetChildren()) CollectWheels(child, wheels);
    }

    public override void _Ready()
    {
        for (var node = GetParent(); node != null && _actor == null; node = node.GetParent()) _actor = node as UnitActor;
        if (_actor == null)
        {
            SetProcess(false);
            return;
        }
        _last = _actor.Anchor;
        if (_actor.Effects is { } effects && _actor.Footing.Grounded) _dust = new RideDust(_actor, effects);
        // Each actor starts its beats elsewhere, so a column does not sway in step.
        float share = (float)(_actor.GetInstanceId() * 0.6180339887 % 1.0);
        _slow = share * Mathf.Tau;
        _quick = share * 17f % Mathf.Tau;
    }

    public override void _Process(double delta)
    {
        var anchor = _actor!.Anchor;
        float moved = anchor.DistanceSquaredTo(_last);
        _last = anchor;
        bool driving = moved > 1e-10f && moved < MaxStepSq;
        if (!driving && _level == 0 && _bend == 0 && _bendSpeed == 0) return;

        float step = (float)delta;
        _level = Mathf.MoveToward(_level, driving ? 1 : 0, step / (driving ? EaseIn : EaseOut));
        _slow = Mathf.PosMod(_slow + Slow * step, Mathf.Tau);
        _quick = Mathf.PosMod(_quick + Quick * step, Mathf.Tau);
        Roll(Mathf.DegToRad(_lean) * _level * (0.65f * Mathf.Sin(_slow) + 0.35f * Mathf.Sin(_quick)));
        if (_whips.Length > 0) Lash(Mathf.Min(step, 1f / 30));
        if (driving && !_actor.Wet) _dust?.Travel(Mathf.Sqrt(moved));
    }

    private void Roll(float roll)
    {
        if (_bone != null) _bone.Roll = roll;
        if (_body == null) return;
        var basis = new Basis(Vector3.Back, roll);
        _body.Transform = new Transform3D(basis, _pivot - basis * _pivot);
    }

    /// <summary>Tips trail behind (a negative turn about +X) and swing on a spring.</summary>
    private void Lash(float step)
    {
        float target = -_level * (Trail + Jolt * Mathf.Sin(_quick));
        _bendSpeed += (Spring * Spring * (target - _bend) - 2 * Damping * Spring * _bendSpeed) * step;
        _bend += _bendSpeed * step;
        if (_level == 0 && Mathf.Abs(_bend) < 0.005f && Mathf.Abs(_bendSpeed) < 0.05f) _bend = _bendSpeed = 0;
        foreach (var whip in _whips) whip.Node.Basis = new Basis(Vector3.Right, _bend) * whip.Rest;
    }
}
