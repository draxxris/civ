using Godot;

namespace Ariel.Client;

/// <summary>
/// The gun of a turreted vehicle (<see cref="Ariel.Content.Schema.UnitDef.TurretAnimation"/>), told from its model's node
/// names. Standing, it now and then turns its top <c>turret*</c> a little and lifts every <c>barrel*</c>, holds, and
/// settles back; driving, the barrels bob. Any other state (a blow, a death) brings the gun quickly back to rest. Parts
/// are posed about their rest transforms. A node of its own, so a standing unit's actor need not process; it allocates
/// nothing as it runs, and each unit keeps its own time so that a group does not move together.
/// </summary>
internal sealed partial class TurretRig : Node
{
    /// <summary>Radians (about +X, so negative lifts the muzzle).</summary>
    private const float LeastLift = 0.13f, MostLift = 0.18f;
    private const float LeastTurn = 0.35f, MostTurn = 0.65f;
    /// <summary>The bob under way: this far either side of a slightly raised barrel, so it never dips far into the hull.</summary>
    private const float Bob = 0.07f, BobRaise = 0.02f, BobRate = Mathf.Tau * 1.8f;
    private const float TurnTime = 1.2f, ReturnTime = 1.4f;
    /// <summary>How quickly the bob comes and goes, and how quickly the gun comes back when something else starts
    /// (shares a second, and radians a second).</summary>
    private const float BobEase = 5f, SettleSpeed = 2.5f;

    private enum Gesture { Waiting, Turning, Holding, Returning }

    private readonly record struct Barrel(Node3D Node, Basis Rest);

    private readonly Node3D? _turret;
    private readonly Basis _turretRest;
    private readonly Barrel[] _barrels;
    private readonly Random _random;

    private Gesture _gesture;
    private float _time, _length;
    private float _targetTurn, _targetLift;
    private float _turn, _lift;
    private float _phase, _driving;
    private bool _standing = true, _moving;

    private TurretRig(Node3D? turret, Barrel[] barrels, int seed)
    {
        Name = "TurretRig";
        _turret = turret;
        _turretRest = turret?.Basis ?? Basis.Identity;
        _barrels = barrels;
        _random = new Random(seed * 7919 + 17);
        _phase = Range(0, Mathf.Tau);
        _length = Range(0.4f, 5f);
    }

    /// <summary>The rig for <paramref name="model"/>'s gun, or null when it has no <c>turret*</c> or <c>barrel*</c> node.
    /// <paramref name="seed"/> sets its timing.</summary>
    public static TurretRig? For(Node3D model, int seed)
    {
        Node3D? turret = null;
        var barrels = new List<Barrel>();
        float height = float.MinValue;
        Collect(model, model.Transform, ref turret, ref height, barrels);
        return turret == null && barrels.Count == 0 ? null : new TurretRig(turret, barrels.ToArray(), seed);
    }

    private static void Collect(Node node, Transform3D toActor, ref Node3D? turret, ref float height, List<Barrel> barrels)
    {
        if (node is Node3D part)
        {
            string name = part.Name;
            // Of several turrets only the highest turns: side sponsons would swing into the hull.
            if (name.StartsWith("turret", StringComparison.Ordinal) && toActor.Origin.Y > height)
            {
                turret = part;
                height = toActor.Origin.Y;
            }
            else if (name.StartsWith("barrel", StringComparison.Ordinal))
                barrels.Add(new Barrel(part, part.Basis));
        }
        foreach (var child in node.GetChildren())
            Collect(child, child is Node3D spatial ? toActor * spatial.Transform : toActor, ref turret, ref height, barrels);
    }

    /// <summary>Follow the actor's state (<see cref="UnitActor.Play"/>): gestures while idle or fortified, a bob while
    /// running, and rest for anything else.</summary>
    public void SetState(string state)
    {
        bool standing = state is "idle" or "fortify", moving = state == "run";
        if (standing == _standing && moving == _moving) return;
        if (standing && !_standing) Wait(2f, 6f);
        _standing = standing;
        _moving = moving;
        SetProcess(true);
    }

    public override void _Process(double delta)
    {
        float step = (float)delta;
        if (_standing) Idle(step);
        else
        {
            _turn = Mathf.MoveToward(_turn, 0, SettleSpeed * step);
            _lift = Mathf.MoveToward(_lift, 0, SettleSpeed * step);
        }
        _driving = Mathf.MoveToward(_driving, _moving ? 1 : 0, BobEase * step);
        if (_driving > 0) _phase = Mathf.PosMod(_phase + BobRate * step, Mathf.Tau);
        Pose(_lift + _driving * (Bob * Mathf.Sin(_phase) - BobRaise));
        if (!_standing && !_moving && _turn == 0 && _lift == 0 && _driving == 0) SetProcess(false);
    }

    private void Idle(float step)
    {
        _time += step;
        float share = Mathf.SmoothStep(0, 1, _length > 0 ? Mathf.Min(_time / _length, 1) : 1);
        switch (_gesture)
        {
            case Gesture.Waiting:
                // A gesture cut short leaves the gun to finish settling here.
                _turn = Mathf.MoveToward(_turn, 0, SettleSpeed * step);
                _lift = Mathf.MoveToward(_lift, 0, SettleSpeed * step);
                if (_time < _length) return;
                _targetTurn = Range(LeastTurn, MostTurn) * (_random.Next(2) == 0 ? 1 : -1);
                _targetLift = -Range(LeastLift, MostLift);
                Begin(Gesture.Turning, TurnTime);
                return;
            case Gesture.Turning:
                _turn = _targetTurn * share;
                _lift = _targetLift * share;
                if (_time >= _length) Begin(Gesture.Holding, Range(1.2f, 2.5f));
                return;
            case Gesture.Holding:
                if (_time >= _length) Begin(Gesture.Returning, ReturnTime);
                return;
            default:
                _turn = _targetTurn * (1 - share);
                _lift = _targetLift * (1 - share);
                if (_time >= _length) Wait(3.5f, 9f);
                return;
        }
    }

    private void Wait(float least, float most) => Begin(Gesture.Waiting, Range(least, most));

    private void Begin(Gesture gesture, float length)
    {
        _gesture = gesture;
        _time = 0;
        _length = length;
    }

    private void Pose(float lift)
    {
        if (_turret != null) _turret.Basis = new Basis(Vector3.Up, _turn) * _turretRest;
        foreach (var barrel in _barrels) barrel.Node.Basis = barrel.Rest * new Basis(Vector3.Right, lift);
    }

    private float Range(float from, float to) => from + (to - from) * _random.NextSingle();
}
