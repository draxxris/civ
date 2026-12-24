using System;
using System.Collections.Generic;
using Godot;

namespace Ariel.Client;

/// <summary>
/// What a standing walker can do while it waits (<c>modelIdle</c> in its unit's data): a lean, a lift of the guns, a foot
/// moved and put back, or any of these together, held a moment and undone. These are one gesture (<see cref="Shift"/>),
/// as they share one timing and the body shifts its weight with the foot. It only sets the offsets in
/// <see cref="_idle"/>, all zero at rest, which <see cref="Pose(float)"/> adds.
/// </summary>
internal sealed partial class WalkRig
{
    /// <summary>A walker sits this low so its legs can follow a lean; one that already stands crouched needs no more.</summary>
    private const float IdleCrouch = 0.018f;

    private struct IdlePose
    {
        /// <summary>True while any of this is off rest.</summary>
        public bool Posing;
        public float Roll, Pitch, Sway, Dip, GunLift;
        /// <summary>The foot being moved, how high it is, how far it has gone along its leg's bending plane, and its toe's
        /// dip.</summary>
        public int Leg;
        public float Lift, Step, Toe;
    }

    private IdlePose _idle;
    private bool _idles;
    private float _footLift;
    /// <summary>Something else has moved the body, so it must be posed once more before it rests.</summary>
    private bool _stale;
    private (Node3D Node, Basis Start)[] _idleGuns = [];

    /// <summary>True when this walker moves as it stands: its pose is its gesture's to keep.</summary>
    public bool Idles => _idles && _wreck == null;

    /// <summary>True while a walker that moves as it stands must be posed again after something else moved its body.</summary>
    public bool Stale => _stale && Idles;

    private bool Posing => _idle.Posing;

    /// <summary>Let the walker idle: the gesture that does it. Its guns are the <c>barrel_*</c> nodes on its
    /// <c>turret_*</c>.</summary>
    public IdleGesture EnableIdle()
    {
        _idles = true;
        float drop = 0f;
        foreach (var leg in _legs) drop += (leg.RestHipPos.Y - leg.RestAnklePos.Y) / _legs.Length;
        _footLift = Mathf.Clamp(drop * 0.16f, 0.035f, 0.055f);

        var guns = new List<(Node3D, Basis)>(2);
        foreach (var turret in _model.FindChildren("turret_*", nameof(Node3D), true, false))
            foreach (var child in turret.GetChildren())
                if (child is Node3D barrel && ((string)barrel.Name).StartsWith("barrel_", StringComparison.Ordinal))
                    guns.Add((barrel, barrel.Basis));
        _idleGuns = guns.ToArray();
        return new Shift(this);
    }

    /// <summary>For a motion that moves the body without its legs: an idling walker is posed again when it ends.</summary>
    public void HoldStill()
    {
        if (Idles) _stale = true;
    }

    private void PoseIdleGuns()
    {
        // A hauler's barrels nod as it walks (SwayGun): leave them to that unless a gesture has them.
        if (_hauler && !Posing) return;
        foreach (var (gun, start) in _idleGuns)
            gun.Basis = new Basis(Vector3.Right, -_idle.GunLift) * start;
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

    /// <summary>A walker shifting where it stands: a random mix of a lean, a lift of the guns and a foot moved.</summary>
    private sealed class Shift(WalkRig rig) : PoseGesture(1.2f, 1.4f)
    {
        private const float LeastRoll = 0.03f, MostRoll = 0.045f, LeastPitch = 0.015f, MostPitch = 0.03f, LeanSway = 0.012f;
        /// <summary>Lean onto the planted feet while one is up.</summary>
        private const float ShiftRoll = 0.02f, ShiftSway = 0.012f;
        private const float LeastCannonLift = 0.09f, MostCannonLift = 0.12f, LeastLauncherLift = 0.13f, MostLauncherLift = 0.17f;
        private const float ToeDip = 0.14f;

        /// <summary>What this play moves: each is zero for a part it leaves alone.</summary>
        private float _leanRoll, _leanPitch, _gunLift, _footStep;
        private int _foot = -1;

        public override bool MovesBody => true;

        protected override float SettleRate => 4f;

        protected override float Choose(Random random)
        {
            int parts = random.Next(1, 8);
            _leanRoll = (parts & 1) != 0 ? Either(random, Range(random, LeastRoll, MostRoll)) : 0f;
            _leanPitch = (parts & 1) != 0 ? Either(random, Range(random, LeastPitch, MostPitch)) : 0f;
            _gunLift = (parts & 2) == 0 ? 0f
                : rig._isRadialGait ? Range(random, LeastCannonLift, MostCannonLift)
                : Range(random, LeastLauncherLift, MostLauncherLift);
            _foot = (parts & 4) != 0 ? random.Next(rig._legs.Length) : -1;
            _footStep = Either(random, rig._footLift * 0.9f);
            return Range(random, 1.2f, 2.5f);
        }

        protected override void Pose(float share, float arc)
        {
            if (rig._wreck != null) return; // The collapse has the parts now, from the pose it found them in.
            rig._idle = Offsets(share, _foot >= 0 ? arc : 0f);
            rig._actor.PoseStanding();
        }

        public override void Drop()
        {
            base.Drop();
            // The legs come down even while something else has the body.
            rig.Pose(rig._weight);
        }

        /// <summary><paramref name="share"/> is how far into the gesture the walker is, <paramref name="up"/> how high
        /// its moving foot is, each 0..1.</summary>
        private IdlePose Offsets(float share, float up)
        {
            var pose = new IdlePose { Posing = share > 0f || up > 0f };
            if (!pose.Posing) return pose;
            pose.GunLift = _gunLift * share;
            pose.Roll = _leanRoll * share;
            pose.Pitch = _leanPitch * share;
            pose.Sway = _leanRoll == 0f ? 0f : -Mathf.Sign(_leanRoll) * LeanSway * share;
            if (_leanRoll != 0f || _foot >= 0) pose.Dip = -Mathf.Max(0f, IdleCrouch - rig._standCrouch) * Mathf.Max(share, up);
            if (_foot < 0) return pose;
            var leg = rig._legs[_foot];
            float side = Mathf.Sign(leg.RestHipPos.X);
            pose.Leg = _foot;
            pose.Lift = rig._footLift * up;
            pose.Step = _footStep * share;
            pose.Toe = leg.IsRadial ? 0f : ToeDip * up;
            pose.Roll += side * ShiftRoll * up;
            pose.Sway -= side * ShiftSway * up;
            return pose;
        }
    }
}
