using System;
using System.Collections.Generic;
using Godot;

namespace Ariel.Client;

/// <summary>
/// What a standing walker does while it waits (<c>modelIdle</c> in its unit's data): mostly nothing, and now and then one
/// gesture, held a moment and undone. A gesture is a lean, a lift of the guns, a foot moved and put back, or any of these
/// together. Timing and choice are seeded by the unit's id, so that a group does not move together. <see cref="Pose"/>
/// adds the offsets in <see cref="_idle"/>, which are all zero at rest, and nothing is posed while the walker waits
/// (<see cref="Resting"/>).
/// </summary>
internal sealed partial class WalkRig
{
    private const float LeastRoll = 0.03f, MostRoll = 0.045f, LeastPitch = 0.015f, MostPitch = 0.03f, LeanSway = 0.012f;
    /// <summary>Lean onto the planted feet while one is up.</summary>
    private const float ShiftRoll = 0.02f, ShiftSway = 0.012f;
    /// <summary>A walker sits this low so its legs can follow a lean; one that already stands crouched needs no more.</summary>
    private const float IdleCrouch = 0.018f;
    private const float LeastCannonLift = 0.09f, MostCannonLift = 0.12f, LeastLauncherLift = 0.13f, MostLauncherLift = 0.17f;
    private const float ToeDip = 0.14f;
    private const float TurnTime = 1.2f, ReturnTime = 1.4f;
    /// <summary>How quickly a gesture is dropped when the walker sets off (shares a second).</summary>
    private const float SettleSpeed = 4f;

    private enum Gesture { Waiting, Turning, Holding, Returning }

    private struct IdlePose
    {
        public float Roll, Pitch, Sway, Dip;
        /// <summary>The foot being moved, how high it is, how far it has gone along its leg's bending plane, and its toe's
        /// dip.</summary>
        public int Leg;
        public float Lift, Step, Toe;
    }

    private IdlePose _idle;
    private Random? _random;
    private Gesture _gesture;
    private float _time, _length, _footLift;
    /// <summary>How far into the gesture the walker is, and how high its moving foot is, each 0..1.</summary>
    private float _share, _up;
    /// <summary>What the current gesture moves: each is zero for a part it leaves alone.</summary>
    private float _leanRoll, _leanPitch, _gunLift, _footStep;
    private int _foot = -1;
    /// <summary>Something else has moved the body, so it must be posed once more before it rests.</summary>
    private bool _stale;
    private (Node3D Node, Basis Start)[] _idleGuns = [];

    /// <summary>True when this walker moves while it stands, so it must go on keeping time.</summary>
    public bool Idles => _random != null && _wreck == null;

    private bool Posing => _share > 0f || _up > 0f;

    /// <summary>Let the walker idle. Its guns are the <c>barrel_*</c> nodes on its <c>turret_*</c>.</summary>
    public void EnableIdle(int seed)
    {
        if (_random != null) return;
        _random = new Random(seed * 7919 + 17);
        Wait(0.4f, 5f);

        float drop = 0f;
        foreach (var leg in _legs) drop += (leg.RestHipPos.Y - leg.RestAnklePos.Y) / _legs.Length;
        _footLift = Mathf.Clamp(drop * 0.16f, 0.035f, 0.055f);

        var guns = new List<(Node3D, Basis)>(2);
        foreach (var turret in _model.FindChildren("turret_*", nameof(Node3D), true, false))
            foreach (var child in turret.GetChildren())
                if (child is Node3D barrel && ((string)barrel.Name).StartsWith("barrel_", StringComparison.Ordinal))
                    guns.Add((barrel, barrel.Basis));
        _idleGuns = guns.ToArray();
    }

    /// <summary>Call for a standing walker before <see cref="Update"/>: true while it is between gestures and has nothing to
    /// pose, having only counted the time.</summary>
    public bool Resting(float delta)
    {
        if (_walking || _weight > 0f || _stale || _gesture != Gesture.Waiting || Posing) return false;
        _time += delta;
        if (_time < _length) return true;
        Choose();
        return false;
    }

    /// <summary>Put the feet down and level the walker at once, for a motion that moves it without its legs.</summary>
    public void HoldStill()
    {
        if (!Idles) return;
        _stale = true;
        if (!Posing) return;
        ClearIdle();
        Pose(_weight);
    }

    private void ClearIdle()
    {
        _share = _up = 0f;
        _idle = default;
        if (_random != null) Wait(3.5f, 9f);
    }

    private void Choose()
    {
        int parts = _random!.Next(1, 8);
        _leanRoll = (parts & 1) != 0 ? Either(Range(LeastRoll, MostRoll)) : 0f;
        _leanPitch = (parts & 1) != 0 ? Either(Range(LeastPitch, MostPitch)) : 0f;
        _gunLift = (parts & 2) == 0 ? 0f
            : _isRadialGait ? Range(LeastCannonLift, MostCannonLift) : Range(LeastLauncherLift, MostLauncherLift);
        _foot = (parts & 4) != 0 ? _random.Next(_legs.Length) : -1;
        _footStep = Either(_footLift * 0.9f);
        Begin(Gesture.Turning, TurnTime);
    }

    private void AdvanceIdle(float delta)
    {
        if (_random == null) return;
        _stale = false;
        if (_walking || _weight > 0f)
        {
            // Setting off: drop whatever was under way.
            if (_gesture != Gesture.Waiting) Wait(2f, 6f);
            Settle(delta);
        }
        else
        {
            _time += delta;
            float done = _length > 0f ? Mathf.Min(_time / _length, 1f) : 1f;
            float eased = Mathf.SmoothStep(0f, 1f, done);
            switch (_gesture)
            {
                case Gesture.Waiting:
                    Settle(delta);
                    break;
                case Gesture.Turning:
                    _share = eased;
                    _up = _foot >= 0 ? Mathf.Sin(done * Mathf.Pi) : 0f;
                    if (done >= 1f) Begin(Gesture.Holding, Range(1.2f, 2.5f));
                    break;
                case Gesture.Holding:
                    _share = 1f;
                    _up = 0f;
                    if (done >= 1f) Begin(Gesture.Returning, ReturnTime);
                    break;
                default:
                    _share = 1f - eased;
                    _up = _foot >= 0 ? Mathf.Sin(done * Mathf.Pi) : 0f;
                    if (done >= 1f) Wait(3.5f, 9f);
                    break;
            }
        }
        Offsets();
    }

    private void Settle(float delta)
    {
        _share = Mathf.MoveToward(_share, 0f, SettleSpeed * delta);
        _up = Mathf.MoveToward(_up, 0f, SettleSpeed * delta);
    }

    private void Offsets()
    {
        _idle = default;
        if (!Posing) return;
        _idle.Roll = _leanRoll * _share;
        _idle.Pitch = _leanPitch * _share;
        _idle.Sway = _leanRoll == 0f ? 0f : -Mathf.Sign(_leanRoll) * LeanSway * _share;
        if (_leanRoll != 0f || _foot >= 0) _idle.Dip = -Mathf.Max(0f, IdleCrouch - _standCrouch) * Mathf.Max(_share, _up);
        if (_foot < 0) return;
        var leg = _legs[_foot];
        float side = Mathf.Sign(leg.RestHipPos.X);
        _idle.Leg = _foot;
        _idle.Lift = _footLift * _up;
        _idle.Step = _footStep * _share;
        _idle.Toe = leg.IsRadial ? 0f : ToeDip * _up;
        _idle.Roll += side * ShiftRoll * _up;
        _idle.Sway -= side * ShiftSway * _up;
    }

    private void PoseIdleGuns()
    {
        // A hauler's barrels nod as it walks (SwayGun): leave them to that unless a gesture has them.
        if (_hauler && !Posing) return;
        foreach (var (gun, start) in _idleGuns)
            gun.Basis = new Basis(Vector3.Right, -_gunLift * _share) * start;
    }

    /// <summary>A biped's leg swings only fore and aft, so a lean would drag its feet sideways: this is the roll at the hip
    /// that keeps the ankle where it stands. Turns <paramref name="toTarget"/> into the leg's own bending plane.</summary>
    private static float SplayHip(in Leg leg, ref Vector3 toTarget)
    {
        float x = leg.RestAnklePos.X - leg.RestHipPos.X;
        float below = toTarget.X * toTarget.X + toTarget.Y * toTarget.Y - x * x;
        if (below <= 0f) return 0f;
        float y = -Mathf.Sqrt(below);
        float roll = Mathf.AngleDifference(Mathf.Atan2(y, x), Mathf.Atan2(toTarget.Y, toTarget.X));
        toTarget = new Vector3(x, y, toTarget.Z);
        return roll;
    }

    private void Wait(float least, float most) => Begin(Gesture.Waiting, Range(least, most));

    private void Begin(Gesture gesture, float length)
    {
        _gesture = gesture;
        _time = 0f;
        _length = length;
    }

    private float Range(float from, float to) => from + (to - from) * _random!.NextSingle();

    private float Either(float amount) => _random!.Next(2) == 0 ? amount : -amount;
}
