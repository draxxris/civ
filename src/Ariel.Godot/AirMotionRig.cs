using Ariel.Content.Schema;
using Godot;

namespace Ariel.Client;

/// <summary>
/// Moves a flying or hovering unit's model as its data says (<see cref="AirMotion"/>): it bobs, rolls into its turns and
/// levels out after, and dips its nose while it travels. All of it settles while the unit fights or dies. It holds the
/// model about its middle, inside whatever else places the actor (the lean with a slope, a lunge, a fall), and the model's
/// rotors and exhaust ride along. A node of its own, so a unit keeps bobbing without its actor processing; it updates
/// without allocating.
/// </summary>
internal sealed partial class AirMotionRig : Node3D
{
    /// <summary>A turn of this much, a hex side, rolls the unit the whole way.</summary>
    private const float FullTurn = Mathf.Pi / 3;
    /// <summary>Seconds a turn keeps the unit rolled before it levels out.</summary>
    private const float BankHold = 0.35f;
    private const float RollIn = 10f, RollOut = 5f, PitchRate = 6f, SettleRate = 8f;
    /// <summary>Below this an angle or a share counts as at rest.</summary>
    private const float Still = 1e-3f;

    /// <summary>One clock for all of them, so a unit's bob carries on when its actor is replaced.</summary>
    private static double _clock;
    private static ulong _clockFrame;

    private readonly float _bank, _pitch, _bob, _bobRate, _middle, _altitude;
    private float _phase, _reach;
    private float _bankTarget, _bankLeft, _roll, _nose;
    private float _life = 1;
    private bool _travelling, _settled;

    public AirMotionRig(Node3D model, AirMotion motion, Footing footing)
    {
        Name = "AirMotion";
        AddChild(model);
        _bank = Mathf.DegToRad(motion.Bank);
        _pitch = Mathf.DegToRad(motion.Pitch);
        _bob = motion.Bob / 100f * Mathf.Sqrt(3); // A tile's width is that of a hex of circumradius 1.
        _bobRate = Mathf.Tau / (Mathf.Max(motion.BobTime, 5) / 10f);
        _middle = footing.Pivot;
        _altitude = footing.Altitude;
    }

    /// <summary>Set the unit's own timing, from <paramref name="seed"/>, so that a group does not move in step, and its
    /// length, so that a low one's nose does not dip into the ground.</summary>
    public void Start(int seed, Aabb bounds)
    {
        _phase = Mathf.PosMod(seed * 0.618034f, 1f) * Mathf.Tau;
        _reach = bounds.Size.Z / 2;
    }

    /// <summary>The unit starts to turn from one heading to another.</summary>
    public void Turn(float from, float to)
    {
        float turn = Mathf.AngleDifference(from, to);
        float share = Mathf.Min(Mathf.Abs(turn) / FullTurn, 1f);
        // A turn still being made is asked for again every frame with less left of it.
        if (_bank == 0 || share < 0.25f || (_bankLeft > 0 && share * _bank <= Mathf.Abs(_bankTarget) && turn * _bankTarget < 0)) return;
        // A heading that grows turns the unit to its own left (+X), and a roll below zero drops that side.
        _bankTarget = -Mathf.Sign(turn) * _bank * share;
        _bankLeft = BankHold;
        SetProcess(true);
    }

    /// <summary>The actor's state: travelling while it runs, at rest when it fights or dies.</summary>
    public void Follow(string state)
    {
        _travelling = state == "run";
        _settled = state is "attack" or "hurt" or "die";
        if (_settled) _bankLeft = 0;
        SetProcess(true);
    }

    public override void _Ready() => Pose(0);

    public override void _Process(double delta) => Pose((float)delta);

    private void Pose(float delta)
    {
        ulong frame = Engine.GetProcessFrames();
        if (frame != _clockFrame)
        {
            _clockFrame = frame;
            _clock += delta;
        }
        _bankLeft = Mathf.Max(_bankLeft - delta, 0);
        float rollTo = _bankLeft > 0 ? _bankTarget : 0;
        float noseTo = _travelling ? _pitch : 0;
        _roll = Ease(_roll, rollTo, Mathf.Abs(rollTo) > Mathf.Abs(_roll) ? RollIn : RollOut, delta);
        _nose = Ease(_nose, noseTo, PitchRate, delta);
        _life = Ease(_life, _settled ? 0 : 1, SettleRate, delta);

        // Up from the resting height only, so a unit that hovers low never bobs into the ground.
        float rise = _bob * _life * (0.5f + 0.5f * Mathf.Sin((float)(_clock % (Mathf.Tau / _bobRate)) * _bobRate + _phase));
        rise += Mathf.Max(_reach * Mathf.Sin(_nose) - _altitude, 0);
        var turn = Basis.FromEuler(new Vector3(_nose, 0, _roll));
        var centre = new Vector3(0, _middle, 0);
        Transform = new Transform3D(turn, centre - turn * centre + new Vector3(0, rise, 0));

        // A unit that only banks has nothing to do once it is level again.
        SetProcess(_bob > 0 || _roll != rollTo || _nose != noseTo || _bankLeft > 0);
    }

    private static float Ease(float from, float to, float rate, float delta)
    {
        float next = Mathf.Lerp(from, to, 1 - Mathf.Exp(-rate * delta));
        return Mathf.Abs(to - next) < Still ? to : next;
    }
}
