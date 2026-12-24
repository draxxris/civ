using Godot;

namespace Ariel.Client;

/// <summary>
/// What a truck does while it stands: a few soft puffs from its exhaust now and then, and the driver nudging the steering
/// to one side, holding it, then straightening. A model asks for it with an empty <c>puff_N</c> node at the mouth of its
/// exhaust pipe. Both stop as soon as the truck turns, drives or fights, and the wheels come straight. Timing is seeded
/// by the unit, so a group does not move together. Allocates nothing while it runs.
/// </summary>
internal sealed partial class TruckIdle : Node
{
    private const float SteerTime = 0.45f, StraightenSpeed = 2.5f;
    private const float MinSteer = 30f, MaxSteer = 36f;
    private const int PuffsPerBurst = 5;
    private const float PuffGap = 0.16f;
    private static readonly Color Smoke = new(0.6f, 0.59f, 0.6f, 0.95f);

    private enum Wheels { Straight, TurningOut, Held, TurningBack }

    private readonly UnitActor _actor;
    private readonly Node3D _pipe;
    private readonly WheelRig? _rig;
    private readonly SeaEffects _effects;
    private readonly Random _random;

    private Vector3 _anchor;
    private float _puffWait, _steerWait, _angle, _target, _turned;
    private int _puffsLeft;
    private Wheels _phase;

    private TruckIdle(UnitActor actor, Node3D pipe, WheelRig? rig, SeaEffects effects, int seed)
    {
        Name = "TruckIdle";
        _actor = actor;
        _pipe = pipe;
        _rig = rig;
        _effects = effects;
        _random = new Random(seed * 7919 + 17);
        _puffWait = Range(0.3f, 2.5f);
        _steerWait = Range(0.8f, 3.5f);
    }

    /// <summary>The idle motion of <paramref name="model"/>, or null when it has no <c>puff_*</c> marker.</summary>
    public static TruckIdle? For(UnitActor actor, Node3D model, WheelRig? rig, SeaEffects effects, int seed) =>
        model.FindChild("puff_*", true, false) is Node3D pipe ? new TruckIdle(actor, pipe, rig, effects, seed) : null;

    public override void _Process(double delta)
    {
        float dt = (float)delta;
        bool still = _actor.Anchor == _anchor && !_actor.Turning && _actor.Resting
            && _actor.Lunge == 0 && _actor.Shake == 0 && _actor.Fall == 0;
        _anchor = _actor.Anchor;
        if (!still)
        {
            Interrupt(dt);
            return;
        }
        Puff(dt);
        Steer(dt);
    }

    private void Interrupt(float dt)
    {
        _puffsLeft = 0;
        _phase = Wheels.Straight;
        _steerWait = Mathf.Max(_steerWait, 1f);
        _angle = Mathf.MoveToward(_angle, 0, StraightenSpeed * dt);
        _rig?.Steer(_angle);
    }

    private void Puff(float dt)
    {
        if ((_puffWait -= dt) > 0) return;
        if (_puffsLeft == 0) _puffsLeft = PuffsPerBurst;
        _puffWait = --_puffsLeft > 0 ? PuffGap : Range(2.2f, 4.5f);
        if (!_pipe.IsVisibleInTree()) return;
        var back = -_pipe.GlobalBasis.Z.Normalized();
        // Up as well as back: from most sides the pipe is behind the body, and the puff must clear it to be seen.
        _effects.Puff(_pipe.GlobalPosition + _effects.Disc(0.012f), back * 0.3f + Vector3.Up * _effects.Range(0.45f, 0.55f),
            0.05f, _effects.Range(0.13f, 0.16f), _effects.Range(1.3f, 1.6f), Smoke, 0);
    }

    private void Steer(float dt)
    {
        switch (_phase)
        {
            case Wheels.Straight:
                // Wheels left over from an interrupted gesture come straight first.
                _angle = Mathf.MoveToward(_angle, 0, StraightenSpeed * dt);
                if (_angle == 0 && (_steerWait -= dt) <= 0)
                {
                    _target = Mathf.DegToRad(Range(MinSteer, MaxSteer)) * (_random.Next(2) == 0 ? -1 : 1);
                    _turned = 0;
                    _phase = Wheels.TurningOut;
                }
                break;
            case Wheels.TurningOut:
                _turned = Mathf.Min(_turned + dt / SteerTime, 1);
                _angle = _target * Mathf.SmoothStep(0, 1, _turned);
                if (_turned < 1) break;
                _steerWait = Range(1.2f, 2.2f);
                _phase = Wheels.Held;
                break;
            case Wheels.Held:
                if ((_steerWait -= dt) <= 0) _phase = Wheels.TurningBack;
                break;
            case Wheels.TurningBack:
                _turned = Mathf.Max(_turned - dt / SteerTime, 0);
                _angle = _target * Mathf.SmoothStep(0, 1, _turned);
                if (_turned > 0) break;
                _steerWait = Range(2.5f, 5f);
                _phase = Wheels.Straight;
                break;
        }
        _rig?.Steer(_angle);
    }

    private float Range(float from, float to) => from + (float)_random.NextDouble() * (to - from);
}
