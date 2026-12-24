using Godot;

namespace Ariel.Client;

/// <summary>
/// Procedural walk cycle for any unit model whose legs use the <c>leg_*</c> → <c>shin_*</c> (→ <c>foot_*</c>) node
/// hierarchy (bipeds, digitigrade walkers, and multi-legged radial walkers). Driven purely by node names and measured
/// rest geometry: ties stride phase to distance travelled at a calm, fixed cadence, adapts feet to terrain slopes,
/// bobs and sways the body via the actor's pivot, and settles smoothly back to rest when stopped. Updates without
/// allocating, and goes idle (<see cref="Active"/> = false) once settled so standing units do not process.
/// </summary>
internal sealed partial class WalkRig
{
    private const float BlendInRate = 8f, BlendOutRate = 4.2f;
    private const float SlopeSampleStep = 0.05f, MaxFootPitch = 0.42f;
    private const float SwingToePitch = 0.16f;

    /// <summary>Most leg cycles a second. A unit travels at the pace every other does, however fast; only its legs hold
    /// this calm rate, gliding a little to make up the ground.</summary>
    private const float MaxCadence = 1.25f;

    /// <summary>Least ground covered by one full leg cycle. The figures are tiny beside a hex, so a stride that kept their
    /// planted feet still would flicker; they glide a little instead.</summary>
    private const float MinCycleDistance = 1.4f;

    /// <summary>How far below the ground at the unit's centre a foot follows the terrain: about the height of a hill, so a
    /// walker on a summit stretches its outer legs down the flanks.</summary>
    private const float FootReachDown = 0.24f;

    private struct Leg
    {
        public Node3D Hip;
        public Node3D Shin;
        public Node3D? Foot;
        public Strut? Strut;
        public Basis RestHipBasis;
        public Basis RestShinBasis;
        public Basis RestFootBasis;

        /// <summary>Rest positions in actor space (scaled by model scale, relative to UnitActor origin).</summary>
        public Vector3 RestHipPos;
        public Vector3 RestAnklePos;
        /// <summary>Horizontal ground contact offset from actor origin in rest pose (XZ).</summary>
        public Vector3 RestFootContact;

        /// <summary>Unit horizontal vector along the leg's bending plane (+Z for bipeds, outward for radial legs).</summary>
        public Vector3 Radial;
        /// <summary>Unit horizontal hinge axis (Up × Radial).</summary>
        public Vector3 HingeAxis;
        public float RestYaw;
        public bool IsRadial;

        /// <summary>Planar bone lengths and rest angles in the (Radial, Up) plane.</summary>
        public float L1, L2;
        public float RestPhi1, RestPhi2;
        public float BendSign;
        public float PhaseOffset;

        // Per-frame scratch (no allocations).
        public Vector3 TargetAnkleActor;
        public float FootPitch;
        public bool Grounded;
    }

    private readonly UnitActor _actor;
    private readonly Leg[] _legs;
    private readonly bool _isRadialGait;
    private readonly bool _squat;
    /// <summary>A walker that carries its guns on a <c>hull</c> rather than a <c>torso</c>: many splayed legs under a heavy
    /// body, stepping in two alternating groups as an insect does.</summary>
    private readonly bool _hauler;
    private readonly float _duty;
    private readonly float _hipHeight;
    private readonly float _halfStride;
    private readonly float _cycleDistance;
    private readonly float _stepHeight;
    private readonly float _crouchBase;
    /// <summary>How far the body sits below its rest height while standing, so that legs modelled nearly straight stand
    /// with bent knees and have reach to spare.</summary>
    private readonly float _standCrouch;
    /// <summary>The most the body sinks further, to keep a planted foot on ground that falls away.</summary>
    private readonly float _maxSink;
    private readonly float _bobAmp;
    private readonly float _swayAmp;
    private readonly float _rollAmp;
    private readonly float _pitchLean;
    private readonly float _maxDrop;

    private bool _walking;
    private float _weight;
    private float _phase;
    private Vector3 _lastAnchor;
    private bool _hasLast;

    private WalkRig(UnitActor actor, Leg[] legs, bool hull)
    {
        _actor = actor;
        _legs = legs;
        _isRadialGait = legs.Length > 2;
        _duty = _isRadialGait ? 0.65f : 0.56f;

        // Derive stride, lift and body motion purely from measured leg geometry.
        float avgReach = 0, avgDrop = 0, avgRestR = 0;
        for (int i = 0; i < legs.Length; i++)
        {
            avgReach += legs[i].L1 + legs[i].L2;
            avgDrop += Mathf.Max(0.05f, legs[i].RestHipPos.Y - legs[i].RestAnklePos.Y);
            var h = legs[i].RestAnklePos - legs[i].RestHipPos;
            avgRestR += Mathf.Sqrt(h.X * h.X + h.Z * h.Z);
        }
        avgReach /= legs.Length;
        avgDrop /= legs.Length;
        avgRestR /= legs.Length;
        foreach (var leg in legs) _hipHeight += leg.RestHipPos.Y / legs.Length;

        _hauler = _isRadialGait && hull;
        _squat = !_hauler && _isRadialGait && avgDrop < SquatDrop;
        if (_isRadialGait)
        {
            // Keep stride clear of the central hull and within comfortable yaw/reach for radial legs.
            float maxInward = Mathf.Max(0.04f, avgRestR * 0.45f);
            float maxOutward = Mathf.Sqrt(Mathf.Max(0.001f, (avgReach * 0.94f) * (avgReach * 0.94f) - avgDrop * avgDrop)) - avgRestR * 0.65f;
            // A squat walker's longest step here is under the shortest one, so the lower bound gives way to it.
            float longest = avgDrop * 0.34f;
            _halfStride = Mathf.Clamp(Mathf.Min(maxInward, Mathf.Max(0.05f, maxOutward)), Mathf.Min(0.05f, longest), longest);
            _crouchBase = 0.006f;
            _bobAmp = avgDrop * 0.025f;
            _swayAmp = 0f;
            _rollAmp = 0.018f;
            _pitchLean = 0.025f;
        }
        else
        {
            // Nearly straight-legged bipeds crouch slightly at stride extremes so the planted foot never lifts.
            float slack = avgReach - avgDrop;
            bool straight = slack < avgReach * 0.14f;
            _crouchBase = straight ? avgReach * 0.085f : avgDrop * 0.03f;
            if (straight) _standCrouch = _crouchBase;
            float contactDrop = Mathf.Max(0.04f, avgDrop - _crouchBase);
            float maxReach = avgReach * 0.965f;
            float geomStride = maxReach > contactDrop
                ? Mathf.Sqrt(maxReach * maxReach - contactDrop * contactDrop)
                : avgDrop * 0.25f;
            _halfStride = Mathf.Min(avgDrop * 0.54f, geomStride);
            // A machine's weight goes over the planted foot once a step, with hardly any bounce.
            _bobAmp = avgDrop * 0.012f;
            _swayAmp = avgDrop * 0.1f;
            _rollAmp = 0.045f;
            _pitchLean = 0.04f;
        }

        _cycleDistance = Mathf.Max(MinCycleDistance, 2f * _halfStride / _duty);
        _stepHeight = Mathf.Min(avgDrop * 0.24f, _halfStride * 0.62f);
        _maxDrop = Mathf.Max(0.04f, avgDrop * 0.45f);

        if (_isRadialGait && !_squat && !_hauler)
        {
            // A tall walker on splayed legs strides like the squat one (below): long steps, pairs taking turns.
            _duty = CrabDuty;
            _halfStride = avgDrop * 0.45f;
            _cycleDistance = CrabCycleDistance;
            _stepHeight = avgDrop * 0.3f;
            _bobAmp = 0f;
            _swayAmp = avgDrop * 0.09f;
            _rollAmp = 0.04f;
            _pitchLean = 0f;
            PairAlternateLegs();
        }
        if (_hauler)
        {
            _duty = CrabDuty;
            _halfStride = avgDrop * 0.75f;
            _cycleDistance = CrabCycleDistance;
            _stepHeight = avgDrop * 0.4f;
            // Heavy: no bounce, and the siege droid's slow roll and side shift, which the guns ride.
            _bobAmp = 0f;
            _swayAmp = 0.021f;
            _rollAmp = 0.025f;
            _pitchLean = 0f;
            _maxDrop = Mathf.Max(0.1f, _maxDrop);
            PairAlternateLegs();
        }
        // Sink far enough, and stay there, that both ends of a stride are in reach: no dipping at each step to get there.
        if (!_squat) _crouchBase = Mathf.Max(_crouchBase, CrouchToReach());

        if (_squat)
        {
            _duty = CrabDuty;
            _halfStride = avgDrop * 1.2f;
            _cycleDistance = CrabCycleDistance;
            _stepHeight = avgDrop * 0.55f;
            _crouchBase = 0.006f;
            // A heavy hull: no bounce, and one slow roll from side to side for each full cycle of the legs.
            _bobAmp = 0f;
            _swayAmp = avgDrop * 0.18f;
            _rollAmp = 0.025f;
            _pitchLean = 0f;
            // Its feet stand far apart on short legs, so on a crest they must reach down further than its height suggests.
            _maxDrop = Mathf.Max(0.1f, _maxDrop);
            PairAlternateLegs();
        }
        // A walker that walks no lower than it stands must not bob up as it sets off.
        _standCrouch = Mathf.Min(_standCrouch, _crouchBase);
        // A squat or hauling walker carries its belly low, where sinking would put it into the hill.
        _maxSink = _maxDrop * (_squat || _hauler ? 0.75f : 1.25f);
    }

    /// <summary>Radial legs run round the hull in order, so taking every other one pairs those that step together.</summary>
    private void PairAlternateLegs()
    {
        for (int i = 0; i < _legs.Length; i++) _legs[i].PhaseOffset = (i & 1) * 0.5f;
    }

    /// <summary>How far the hull must sit below its rest height for every foot to reach both ends of its stride.</summary>
    private float CrouchToReach()
    {
        float crouch = 0f;
        foreach (var leg in _legs)
        {
            float reach = (leg.L1 + leg.L2) * 0.97f;
            var rest = leg.RestAnklePos - leg.RestHipPos;
            for (int end = -1; end <= 1; end += 2)
            {
                float z = rest.Z + end * _halfStride;
                float flatSq = z * z + (leg.IsRadial ? rest.X * rest.X : 0f);
                if (flatSq < reach * reach) crouch = Mathf.Max(crouch, -rest.Y - Mathf.Sqrt(reach * reach - flatSq));
            }
        }
        return crouch;
    }

    /// <summary>True while walking or settling back to rest, or while a collapse is playing.</summary>
    public bool Active => _wreck != null ? !Dead : _walking || _weight > 0f;

    /// <summary>Builds a <see cref="WalkRig"/> when <paramref name="model"/> contains at least two <c>leg_*</c> → <c>shin_*</c> chains.</summary>
    public static WalkRig? For(UnitActor actor, Node3D model)
    {
        var found = new List<Leg>(4);
        Collect(model, model.Transform, found);
        if (found.Count < 2) return null;

        bool radialGait = found.Count > 2;
        for (int i = 0; i < found.Count; i++)
        {
            var leg = found[i];
            var h2a = leg.RestAnklePos - leg.RestHipPos;
            float drop = Mathf.Max(0.02f, -h2a.Y);
            var horiz = new Vector3(h2a.X, 0, h2a.Z);
            float horizLen = horiz.Length();
            leg.IsRadial = radialGait || horizLen > 0.35f * drop;
            if (leg.IsRadial && horizLen > 1e-4f)
            {
                leg.Radial = horiz / horizLen;
                leg.RestYaw = Mathf.Atan2(leg.Radial.X, leg.Radial.Z);
            }
            else
            {
                leg.IsRadial = false;
                leg.Radial = new Vector3(0, 0, 1);
                leg.RestYaw = 0f;
            }
            leg.HingeAxis = Vector3.Up.Cross(leg.Radial).Normalized();

            // Recompute planar lengths & rest angles in (Radial, Up).
            var h2k = leg.TargetAnkleActor - leg.RestHipPos; // Temporarily holds RestKneePos from Collect.
            var k2a = leg.RestAnklePos - leg.TargetAnkleActor;
            float u1 = h2k.Dot(leg.Radial), v1 = h2k.Y;
            float u2 = k2a.Dot(leg.Radial), v2 = k2a.Y;
            leg.L1 = Mathf.Sqrt(u1 * u1 + v1 * v1);
            leg.L2 = Mathf.Sqrt(u2 * u2 + v2 * v2);
            if (leg.L1 < 1e-4f || leg.L2 < 1e-4f) return null;
            leg.RestPhi1 = Mathf.Atan2(u1, v1);
            leg.RestPhi2 = Mathf.Atan2(u2, v2);
            float cross = u1 * v2 - v1 * u2;
            leg.BendSign = cross >= 0f ? 1f : -1f;
            leg.TargetAnkleActor = leg.RestAnklePos;
            found[i] = leg;
        }

        AssignPhases(found, radialGait);
        bool hull = model.FindChild("hull", true, false) != null;
        var rig = new WalkRig(actor, found.ToArray(), hull) { _model = model };
        rig.FindGun(model);
        return rig;
    }

    private static void Collect(Node node, Transform3D toActor, List<Leg> legs)
    {
        foreach (var child in node.GetChildren())
        {
            if (child is not Node3D spatial) continue;
            var placed = toActor * spatial.Transform;
            string name = spatial.Name;
            if (name.StartsWith("leg_", StringComparison.Ordinal))
            {
                string suffix = name[4..];
                if (FindChild(spatial, "shin_" + suffix) is { } shin)
                {
                    var shinPlaced = placed * shin.Transform;
                    var foot = FindChild(shin, "foot_" + suffix);
                    var footPlaced = foot != null ? shinPlaced * foot.Transform : shinPlaced;
                    var anklePos = foot != null ? footPlaced.Origin : shinPlaced.Origin;
                    legs.Add(new Leg
                    {
                        Hip = spatial,
                        Shin = shin,
                        Foot = foot,
                        Strut = FindStrut(spatial, shin, suffix),
                        RestHipBasis = spatial.Basis,
                        RestShinBasis = shin.Basis,
                        RestFootBasis = foot?.Basis ?? Basis.Identity,
                        RestHipPos = placed.Origin,
                        TargetAnkleActor = shinPlaced.Origin, // Temporarily carries RestKneePos into For().
                        RestAnklePos = anklePos,
                        RestFootContact = new Vector3(anklePos.X, 0, anklePos.Z),
                    });
                    continue;
                }
            }
            Collect(spatial, placed, legs);
        }
    }

    private static Node3D? FindChild(Node parent, string name)
    {
        foreach (var child in parent.GetChildren())
            if (child is Node3D spatial && spatial.Name == name) return spatial;
        return null;
    }

    private static void AssignPhases(List<Leg> legs, bool radialGait)
    {
        if (!radialGait && legs.Count == 2)
        {
            var a = legs[0];
            var b = legs[1];
            bool aRight = a.RestHipPos.X < b.RestHipPos.X;
            a.PhaseOffset = aRight ? 0f : 0.5f;
            b.PhaseOffset = aRight ? 0.5f : 0f;
            legs[0] = a;
            legs[1] = b;
            return;
        }

        // Order radial legs around Y so opposite/staggered legs alternate cleanly in a crawl gait.
        legs.Sort((x, y) => Mathf.Atan2(x.Radial.X, x.Radial.Z).CompareTo(Mathf.Atan2(y.Radial.X, y.Radial.Z)));
        int n = legs.Count;
        for (int i = 0; i < n; i++)
        {
            var leg = legs[i];
            leg.PhaseOffset = ((i & 1) * 0.5f + (i / 2) * (1f / n)) % 1f;
            legs[i] = leg;
        }
    }

    /// <summary>Start or stop the walk cycle. Stopping smoothly settles back to the rest pose.</summary>
    public void SetWalking(bool walking)
    {
        if (_walking == walking) return;
        _walking = walking;
        if (walking)
        {
            _lastAnchor = _actor.Anchor;
            _hasLast = true;
        }
    }

    /// <summary>How far the last pose lowered the body, which a lunge or a shake keeps so that the feet stay down.</summary>
    public float Sink { get; private set; }

    /// <summary>Immediately adapt a standing unit's legs to the ground slope without enabling per-frame processing.</summary>
    public Transform3D SeatOnGround()
    {
        if (_actor.Ground == null)
        {
            return ResetAndIdentity();
        }
        return Pose(weight: 0f);
    }

    /// <summary>Advance by <paramref name="delta"/> seconds and return the pose for the actor's pivot.</summary>
    public Transform3D Update(float delta)
    {
        if (_wreck != null) return UpdateDeath(_wreck, delta);

        AdvanceIdle(delta);
        if (_walking)
        {
            var at = _actor.Anchor;
            float moved = 0f;
            if (_hasLast)
            {
                float dx = at.X - _lastAnchor.X;
                float dz = at.Z - _lastAnchor.Z;
                moved = Mathf.Sqrt(dx * dx + dz * dz);
                // Ignore wrap-around teleports.
                if (moved > 1f) moved = 0f;
            }
            _lastAnchor = at;
            _hasLast = true;

            _phase = Mathf.PosMod(_phase + Mathf.Min(moved / _cycleDistance, MaxCadence * delta), 1f);
            _weight = Mathf.MoveToward(_weight, 1f, BlendInRate * delta);
        }
        else
        {
            _hasLast = false;
            _weight = Mathf.MoveToward(_weight, 0f, BlendOutRate * delta);
            if (_weight <= 0f)
            {
                _phase = 0f;
                return _actor.Ground != null ? Pose(weight: 0f) : ResetAndIdentity();
            }
        }

        return Pose(_weight);
    }

    private Transform3D ResetAndIdentity()
    {
        ResetToRest();
        Sink = 0f;
        return Transform3D.Identity;
    }

    private void ResetToRest()
    {
        for (int i = 0; i < _legs.Length; i++)
        {
            ref var leg = ref _legs[i];
            leg.Hip.Basis = leg.RestHipBasis;
            leg.Shin.Basis = leg.RestShinBasis;
            if (leg.Foot != null) leg.Foot.Basis = leg.RestFootBasis;
        }
        AimStruts();
        SwayGun(0f);
        PoseIdleGuns();
    }

    private Transform3D Pose(float weight)
    {
        var ground = _actor.Ground;
        var anchor = _actor.Anchor;
        var actorBasis = _actor.Basis;
        float anchorGround = ground != null ? ground(anchor.X, anchor.Z) : 0f;

        // Body bob, sway and lean (all zero when weight == 0).
        const float bobFreq = 2f;
        float bobY = -Mathf.Lerp(_standCrouch, _crouchBase, weight) - _bobAmp * Mathf.Cos(_phase * Mathf.Tau * bobFreq) * weight;
        float swayX = -_swayAmp * Mathf.Sin(_phase * Mathf.Tau) * weight;
        float rollZ = _rollAmp * Mathf.Sin(_phase * Mathf.Tau) * weight;
        float pitchX = _pitchLean * weight;
        bobY += _idle.Dip;
        swayX += _idle.Sway;
        rollZ += _idle.Roll;
        pitchX += _idle.Pitch;
        // The body tips a share of the way with the slope, about the height of its hips; the legs still reach the ground.
        float lean = _actor.Footing.Lean;
        var (slopeX, slopeZ) = ground != null && lean > 0 ? _actor.Footing.LeanOver(ground, anchor, actorBasis) : default;
        pitchX += slopeX;
        rollZ += slopeZ;
        var pivotBasis = Basis.FromEuler(new Vector3(pitchX, 0f, rollZ));
        var hips = new Vector3(0, _hipHeight, 0);
        var turned = hips - Basis.FromEuler(new Vector3(slopeX, 0f, slopeZ)) * hips;

        // 1. Compute each foot's target in actor space (stride + lift + terrain slope).
        for (int i = 0; i < _legs.Length; i++)
        {
            ref var leg = ref _legs[i];
            float p = Mathf.PosMod(_phase + leg.PhaseOffset, 1f);
            float strideZ = 0f;
            float liftY = 0f;
            float swingPitch = 0f;
            bool grounded = true;

            if (weight > 0f)
            {
                if (p < _duty)
                {
                    // Stance phase: linear rearward sweep while the body carries forward.
                    float t = p / _duty;
                    strideZ = _halfStride * (1f - 2f * t) * weight;
                }
                else
                {
                    // Swing phase: smooth forward return with vertical clearance arc.
                    float t = (p - _duty) / (1f - _duty);
                    float smooth = t * t * (3f - 2f * t);
                    strideZ = (-_halfStride + 2f * _halfStride * smooth) * weight;
                    liftY = _stepHeight * Mathf.Sin(t * Mathf.Pi) * weight;
                    if (!leg.IsRadial) swingPitch = SwingToePitch * Mathf.Sin(t * Mathf.Tau) * weight;
                    grounded = false;
                }
            }

            var idleStep = Vector3.Zero;
            float idleToe = 0f;
            if (i == _idle.Leg)
            {
                // Lifted, moved and put down; it stays where it was put until the gesture is undone.
                idleStep = leg.Radial * _idle.Step;
                liftY += _idle.Lift;
                idleToe = _idle.Toe;
                if (_idle.Lift > 0f) grounded = false;
            }

            float footGroundDelta = 0f;
            float slopePitch = 0f;
            if (ground != null)
            {
                var footLocal = new Vector3(leg.RestFootContact.X, 0f, leg.RestFootContact.Z + strideZ) + idleStep;
                var footWorld = anchor + actorBasis * footLocal;
                footGroundDelta = Mathf.Clamp(ground(footWorld.X, footWorld.Z) - anchorGround,
                    -Mathf.Max(FootReachDown, _maxDrop), _maxDrop);

                // Sample local terrain pitch along the leg's bending plane so flat soles meet slopes cleanly.
                // Pointed radial claws stay upright so their tips do not swing sideways on slopes.
                if (!leg.IsRadial)
                {
                    var worldRadial = actorBasis * leg.Radial;
                    float gAhead = ground(footWorld.X + worldRadial.X * SlopeSampleStep, footWorld.Z + worldRadial.Z * SlopeSampleStep);
                    float gBehind = ground(footWorld.X - worldRadial.X * SlopeSampleStep, footWorld.Z - worldRadial.Z * SlopeSampleStep);
                    slopePitch = Mathf.Clamp(-Mathf.Atan2(gAhead - gBehind, 2f * SlopeSampleStep), -MaxFootPitch, MaxFootPitch);
                }
            }

            leg.TargetAnkleActor = new Vector3(
                leg.RestAnklePos.X,
                leg.RestAnklePos.Y + footGroundDelta + liftY,
                leg.RestAnklePos.Z + strideZ) + idleStep;
            leg.FootPitch = (grounded ? slopePitch : Mathf.Lerp(slopePitch, swingPitch, 0.7f * weight)) + idleToe;
            leg.Grounded = grounded;
        }

        // 2. If a steep slope pulls any grounded foot beyond reach, crouch the body slightly so it stays planted.
        // Blend swinging legs in as weight -> 0 so settling onto a slope never pops on the last frame.
        float extraDrop = 0f;
        for (int i = 0; i < _legs.Length; i++)
        {
            ref var leg = ref _legs[i];
            float groundWeight = leg.Grounded ? 1f : 1f - weight;
            if (groundWeight <= 0f) continue;
            float maxR = (leg.L1 + leg.L2) * 0.975f;
            float hipRise = lean > 0 ? (pivotBasis * leg.RestHipPos + turned).Y - leg.RestHipPos.Y : 0f;
            float dy = leg.TargetAnkleActor.Y - (leg.RestHipPos.Y + hipRise + bobY);
            float du;
            if (leg.IsRadial)
            {
                float dx = leg.TargetAnkleActor.X - (leg.RestHipPos.X + swayX);
                float dz = leg.TargetAnkleActor.Z - leg.RestHipPos.Z;
                du = Mathf.Sqrt(dx * dx + dz * dz);
            }
            else
            {
                du = leg.TargetAnkleActor.Z - leg.RestHipPos.Z;
            }
            float distSq = du * du + dy * dy;
            if (distSq > maxR * maxR && maxR > Mathf.Abs(du))
            {
                float maxNegDy = -Mathf.Sqrt(maxR * maxR - du * du);
                float needDrop = (maxNegDy - dy) * groundWeight; // Positive drop to apply downward.
                if (needDrop > extraDrop) extraDrop = needDrop;
            }
        }
        bobY -= Mathf.Min(extraDrop, _maxSink);
        Sink = bobY;

        var pivotXform = new Transform3D(pivotBasis, turned + new Vector3(swayX, bobY, 0f));
        SwayGun(weight);
        PoseIdleGuns();
        var invPivot = pivotXform.AffineInverse();

        // 3. Solve exact 2-bone IK (+ hip yaw for radial legs) in pivot-local space so planted feet stay locked.
        for (int i = 0; i < _legs.Length; i++)
        {
            ref var leg = ref _legs[i];
            var targetInPivot = invPivot * leg.TargetAnkleActor;
            var toTarget = targetInPivot - leg.RestHipPos;

            float deltaYaw = 0f;
            float splay = !leg.IsRadial && Posing ? SplayHip(leg, ref toTarget) * (1f - weight) : 0f;
            float tu, tv;
            if (leg.IsRadial)
            {
                float hx = toTarget.X, hz = toTarget.Z;
                tu = Mathf.Sqrt(hx * hx + hz * hz);
                tv = toTarget.Y;
                if (tu > 1e-4f)
                    deltaYaw = Mathf.AngleDifference(leg.RestYaw, Mathf.Atan2(hx, hz));
            }
            else
            {
                tu = toTarget.Dot(leg.Radial);
                tv = toTarget.Y;
            }

            float minD = Mathf.Abs(leg.L1 - leg.L2) + 1e-3f;
            float maxD = (leg.L1 + leg.L2) - 1e-3f;
            float rawD = Mathf.Sqrt(tu * tu + tv * tv);
            float d = Mathf.Clamp(rawD, minD, maxD);
            if (rawD > 1e-5f && rawD != d)
            {
                float s = d / rawD;
                tu *= s;
                tv *= s;
            }

            float phiTarget = Mathf.Atan2(tu, tv);
            float cosAlpha = Mathf.Clamp((leg.L1 * leg.L1 + d * d - leg.L2 * leg.L2) / (2f * leg.L1 * d), -1f, 1f);
            float alpha = Mathf.Acos(cosAlpha);
            float phi1 = phiTarget + leg.BendSign * alpha;
            float kneeU = leg.L1 * Mathf.Sin(phi1);
            float kneeV = leg.L1 * Mathf.Cos(phi1);
            float phi2 = Mathf.Atan2(tu - kneeU, tv - kneeV);

            float deltaHip = Mathf.AngleDifference(leg.RestPhi1, phi1);
            float totalShin = Mathf.AngleDifference(leg.RestPhi2, phi2);
            float deltaKnee = Mathf.AngleDifference(deltaHip, totalShin);

            var hipRot = new Basis(leg.HingeAxis, deltaHip);
            if (leg.IsRadial) hipRot = new Basis(Vector3.Up, deltaYaw) * hipRot;
            if (splay != 0f) hipRot = new Basis(Vector3.Back, splay) * hipRot;
            var kneeRot = new Basis(leg.HingeAxis, deltaKnee);
            leg.Hip.Basis = hipRot * leg.RestHipBasis;
            leg.Shin.Basis = kneeRot * leg.RestShinBasis;

            if (leg.Foot != null)
            {
                // Compensate for pivot pitch/roll along this leg's bending plane so the sole stays on the slope.
                float pivotPlanePitch = pitchX * leg.Radial.Z - rollZ * leg.Radial.X;
                float desiredFoot = leg.FootPitch - pivotPlanePitch;
                float deltaAnkle = Mathf.AngleDifference(totalShin, desiredFoot);
                leg.Foot.Basis = new Basis(leg.HingeAxis, deltaAnkle) * leg.RestFootBasis;
                if (Posing)
                {
                    // Standing, undo the whole chain's lean and twist, so a planted sole does not move at all.
                    var level = (pivotBasis * hipRot * kneeRot).Inverse() * new Basis(leg.HingeAxis, leg.FootPitch) * leg.RestFootBasis;
                    leg.Foot.Basis = leg.Foot.Basis.Slerp(level, 1f - weight);
                }
            }
        }

        AimStruts();
        return pivotXform;
    }
}
