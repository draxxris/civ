using Ariel.Content.Schema;
using Godot;

namespace Ariel.Client;

/// <summary>A gun's mouth on a ship's model (an empty node named <c>muzzle*</c>): the side of the hull it is on (+1 port,
/// -1 starboard, 0 amidships, in the model's frame) and the turret it rides, if any.</summary>
internal readonly record struct ShipMuzzle(Node3D Node, float Side, ShipTurret? Turret);

/// <summary>A <c>turret_N</c> node that trains on the ship's target. It rests facing the way its muzzles point. Its
/// <c>barrel_N</c> child, where it has one, is raised while the ship stands idle.</summary>
internal sealed class ShipTurret(Node3D node, Node3D ship, int index, float rest)
{
    private const float Arc = 2.5f, Speed = 5f, LowerSpeed = 3f;
    private float _angle, _wanted, _raised;
    private bool _aiming;

    public int Index { get; } = index;
    public Node3D Node => node;
    /// <summary>The way it rests in the ship's frame, 0 toward the bow or π aft.</summary>
    public float RestYaw => rest;
    /// <summary>The barrels, pivoting at their roots, or null for guns fused into the gun house.</summary>
    public Node3D? Elevation { get; set; }
    /// <summary>Whether it can point at what it was last aimed at.</summary>
    public bool Bears { get; private set; } = true;
    /// <summary>Whether it is still training to where it was last told to.</summary>
    public bool Slewing => _angle != _wanted;

    public void Aim(Vector3 toTarget)
    {
        float wanted = Mathf.AngleDifference(rest + ship.Rotation.Y, Mathf.Atan2(toTarget.X, toTarget.Z));
        Bears = Mathf.Abs(wanted) <= Arc;
        _wanted = Bears ? wanted : 0;
        _aiming = true;
    }

    public void Relax()
    {
        _wanted = 0;
        _aiming = true;
    }

    /// <summary>Put it <paramref name="angle"/> from rest with its barrels <paramref name="raised"/> above it, in radians:
    /// an idle gesture's pose.</summary>
    public void Pose(float angle, float raised)
    {
        _aiming = false;
        _angle = _wanted = angle;
        node.Rotation = new Vector3(0, angle, 0);
        Raise(raised);
    }

    private void Raise(float raised)
    {
        if (Elevation == null || raised == _raised) return;
        _raised = raised;
        // About +X a turn below zero lifts a muzzle that points to +Z.
        Elevation.Rotation = new Vector3(rest == 0 ? -raised : raised, 0, 0);
    }

    /// <summary>The way the barrels point, level, in the world.</summary>
    public Vector3 Barrel()
    {
        float yaw = ship.Rotation.Y + rest + _angle;
        return new Vector3(Mathf.Sin(yaw), 0.05f, Mathf.Cos(yaw));
    }

    public void Update(float delta)
    {
        if (_aiming && _raised > 0) Raise(Mathf.MoveToward(_raised, 0, LowerSpeed * delta));
        if (_angle == _wanted) return;
        _angle = Mathf.MoveToward(_angle, _wanted, Speed * delta);
        node.Rotation = new Vector3(0, _angle, 0);
    }
}

/// <summary>An <c>oar_left_N</c> or <c>oar_right_N</c> node, pivoting at its oarlock: the frame it turns in (its parent's,
/// in the ship's) and the end of its blade (in its own).</summary>
internal readonly record struct ShipOar(Node3D Node, float Side, Transform3D Frame, Vector3 Tip);

/// <summary>
/// The motion of one ship's model (<see cref="UnitDef.ShipAnimation"/>): the idle bob, turning to a heading and heeling into
/// the turn, rowing while under way and the wake behind it, the filling of its sails, the roll of its own guns and of hits, and sinking. It reads the parts it moves from
/// the model's node names, and updates without allocating.
/// </summary>
internal sealed class ShipRig
{
    /// <summary>A muzzle this close to the centreline, in the model's units, is on neither side.</summary>
    private const float Amidships = 0.02f;
    private const float TurnSpeed = 5f, RollStiffness = 70f, RollDamping = 3.2f, SinkSeconds = 2.8f;
    /// <summary>The idle sway of a small craft (<see cref="ShipAnimation.Sway"/> 100): pitch and roll in radians, heave in
    /// world units.</summary>
    private const float SwayPitch = 0.028f, SwayRoll = 0.052f, SwayHeave = 0.018f;
    /// <summary>A turn of this much, two hex sides, heels the ship the whole way (<see cref="ShipAnimation.Heel"/>); one
    /// under <see cref="SlightTurn"/> does not heel it.</summary>
    private const float FullTurn = Mathf.Pi * 2 / 3, SlightTurn = Mathf.Pi / 12;
    /// <summary>Seconds the heel holds after the turn is made, and how briskly it comes on and goes off.</summary>
    private const float HeelHold = 0.35f, HeelIn = 9f, HeelOut = 4.5f;
    /// <summary>A ship moving slower than this (world units a second) is not under way.</summary>
    private const float Underway = 0.15f;
    /// <summary>Seconds for sails to fill as the ship gets under way, and to ease back as it stops.</summary>
    private const float FillSeconds = 0.8f, SlackSeconds = 1.5f;
    private const float StrokeSeconds = 0.8f, Sweep = 0.42f, Lift = 0.36f, Dip = 0.07f;

    private readonly Node3D _actor, _model;
    private readonly SeaEffects _effects;
    private readonly ShipSinking _sinking;
    private readonly List<ShipMuzzle> _muzzles = new();
    private readonly List<ShipTurret> _turrets = new();
    private readonly List<ShipOar> _oars = new();
    private readonly List<GeometryInstance3D> _sails = new();
    private float _fill;
    private bool _under;
    private readonly float _halfLength, _halfBeam, _phase;
    private readonly ShipWaterline _waterline;
    /// <summary>How far the oars are raised for their blades to be at the water, at the two ends of a stroke.</summary>
    private readonly float _catchRaise;

    private float? _heading;
    private Vector3? _aim;
    private float _roll, _rollSpeed, _push, _pushSpeed, _stroke, _rowing, _speed;
    private readonly float _fullHeel, _sway;
    private float _heel, _heelSpeed, _heelTarget, _heelLeft;
    private float _sinkTime = -1, _foam, _bubbles, _smoke, _spray;
    private Vector3 _last;
    private readonly float _depth;
    private bool _bowGuns = true;
    private bool _placed;
    private ShipWake? _wake;
    private readonly ShipLapping _lapping;
    private readonly ShipLanterns _lanterns;

    public ShipRig(Node3D actor, Node3D model, ShipAnimation animation, SeaEffects effects, Aabb bounds, int seed)
    {
        _actor = actor;
        _model = model;
        _effects = effects;
        _sinking = animation.Sinking;
        _fullHeel = Mathf.DegToRad(animation.Heel);
        _sway = animation.Sway / 100f;
        Attack = ShipAttackStyle.For(animation.Attack);
        _halfLength = Mathf.Max(bounds.Size.Z / 2, 0.2f);
        _halfBeam = Mathf.Min(bounds.Size.X / 2, _halfLength * 0.3f);
        _phase = seed % 97 / 97f * Mathf.Tau;
        _depth = bounds.Size.Y;
        Collect(model, null, Transform3D.Identity);
        _waterline = ShipWaterline.Of(model, SeaEffects.FoamLift - SeaEffects.WaterBelowAnchor);
        _catchRaise = CatchRaise(model.Transform);
        Beam = BeamFor(animation.Attack);
        foreach (var sail in _sails) sail.SetInstanceShaderParameter(SailCloth.Phase, _phase);
        _lapping = new ShipLapping(actor, model, _waterline);
        _lanterns = new ShipLanterns(model, seed);
    }

    /// <summary>The angle off the bow, in radians, the ship brings its target to before firing.</summary>
    public float Beam { get; }

    private float BeamFor(ShipAttack attack) => attack switch
    {
        ShipAttack.Arrows or ShipAttack.Broadside => Mathf.Pi / 2,
        ShipAttack.Torpedo or ShipAttack.None or ShipAttack.Model => 0,
        _ when _turrets.Count > 0 => Mathf.Pi * 0.36f,
        // Fixed guns: those set in the bows are pointed by the whole ship, those along the sides by lying beam-on.
        _ => _bowGuns ? 0 : Mathf.Pi / 2,
    };

    /// <summary>How the rig strikes; null when the model does (<see cref="ShipAttack.Model"/>).</summary>
    public ShipAttackStyle? Attack { get; }
    public IReadOnlyList<ShipMuzzle> Muzzles => _muzzles;
    public Vector3 Position => _actor.GlobalPosition;
    public bool Sinking => _sinkTime >= 0;
    /// <summary>Whether the ship made way when last posed.</summary>
    public bool UnderWay => _under;
    /// <summary>How far an idle gesture has it settled below its waterline.</summary>
    public float Submerge { get; set; }
    /// <summary>Whether it is aiming at a target.</summary>
    public bool Engaged => _aim != null;
    /// <summary>Whether it is coming round, fighting, sinking or still training its guns: not the time to idle.</summary>
    public bool Busy
    {
        get
        {
            if (Engaged || Sinking) return true;
            if (_heading is { } heading && Mathf.Abs(Mathf.AngleDifference(_actor.Rotation.Y, heading)) > 1e-3f) return true;
            foreach (var turret in _turrets)
                if (turret.Slewing) return true;
            return false;
        }
    }

    /// <summary>What the ship may do while it stands: each gesture only where the model has its parts.</summary>
    public void AddIdleGestures(List<IdleGesture> gestures)
    {
        if (_turrets.Count > 0) ShipGunGesture.Add(gestures, this, _turrets.ToArray(), ShipTurretArcs.Of(_model, _turrets));
        ShipGestures.Add(gestures, this, _model, _effects);
    }
    public float SinkDuration => SinkSeconds;
    /// <summary>The stem, on the water.</summary>
    public Vector3 Bow => Position + _actor.Basis.Z * _halfLength * 0.9f;

    private void Collect(Node node, ShipTurret? turret, Transform3D toShip)
    {
        foreach (var child in node.GetChildren())
        {
            if (child is not Node3D spatial) continue;
            var placed = toShip * spatial.Transform;
            string name = spatial.Name;
            var mine = turret;
            if (name.StartsWith("turret_", StringComparison.Ordinal))
            {
                // Its muzzles say which way it faces.
                float rest = 0;
                foreach (var part in spatial.GetChildren())
                    if (part is Node3D muzzle && muzzle.Position.Z < 0) rest = Mathf.Pi;
                _turrets.Add(mine = new ShipTurret(spatial, _actor, _turrets.Count, rest));
            }
            else if (turret != null && name.StartsWith("barrel_", StringComparison.Ordinal))
                turret.Elevation = spatial;
            else if (name.StartsWith("muzzle", StringComparison.Ordinal))
            {
                var at = placed.Origin;
                _muzzles.Add(new ShipMuzzle(spatial, Mathf.Abs(at.X) < Amidships ? 0 : Mathf.Sign(at.X), turret));
                _bowGuns &= at.Z > 1.5f * Mathf.Abs(at.X);
            }
            else if (name.StartsWith("oar_", StringComparison.Ordinal))
                _oars.Add(new ShipOar(spatial, Mathf.Sign(placed.Origin.X), toShip, BladeEnd(spatial)));
            else if (name.StartsWith(SailCloth.NodePrefix, StringComparison.Ordinal) && spatial is GeometryInstance3D sail)
                _sails.Add(sail);
            Collect(spatial, mine, placed);
        }
    }

    /// <summary>The end of an oar's blade: the middle of what lies furthest outboard of its pivot.</summary>
    private static Vector3 BladeEnd(Node3D oar)
    {
        if (oar is not MeshInstance3D { Mesh: { } mesh }) return Vector3.Zero;
        var sum = Vector3.Zero;
        float reach = 0;
        int count = 0;
        for (int surface = 0; surface < mesh.GetSurfaceCount(); surface++)
            foreach (var vertex in mesh.SurfaceGetArrays(surface)[(int)Mesh.ArrayType.Vertex].AsVector3Array())
            {
                float outboard = Mathf.Abs(vertex.X);
                if (outboard > reach + 0.01f) { reach = outboard; sum = Vector3.Zero; count = 0; }
                if (outboard >= reach - 0.01f) { sum += vertex; count++; }
            }
        return count > 0 ? sum / count : Vector3.Zero;
    }

    /// <summary>The raise that puts the blades' ends at the water, so that they enter it as each stroke begins.</summary>
    private float CatchRaise(Transform3D model)
    {
        if (_oars.Count == 0) return 0;
        float total = 0;
        foreach (var oar in _oars)
        {
            // Blades that rest clear of the water are lowered to it instead.
            bool clear = Height(0) > -SeaEffects.WaterBelowAnchor;
            float low = clear ? -Lift : 0, high = clear ? 0 : Lift - 0.1f;
            float Height(float raise) =>
                (model * (oar.Frame * (new Transform3D(new Basis(Vector3.Back, oar.Side * raise), oar.Node.Position) * oar.Tip))).Y;
            for (int i = 0; i < 12; i++)
            {
                float raise = (low + high) / 2;
                if (Height(raise) < -SeaEffects.WaterBelowAnchor) low = raise;
                else high = raise;
            }
            total += low;
        }
        return total / _oars.Count;
    }

    /// <summary>The side (+1 port, -1 starboard) a direction lies on.</summary>
    public float SideOf(Vector3 direction) => direction.Dot(_actor.Basis.X) >= 0 ? 1 : -1;

    /// <summary>The level unit vector out of one side of the hull.</summary>
    public Vector3 Across(float side) => _actor.Basis.X * side;

    /// <summary>Turn, at the ship's own pace, to bring <paramref name="direction"/> <paramref name="beam"/> radians off the
    /// bow, on whichever side is the shorter turn.</summary>
    public void Steer(Vector3 direction, float beam = 0)
    {
        if (direction.X * direction.X + direction.Z * direction.Z < 1e-6f) return;
        float toward = Mathf.Atan2(direction.X, direction.Z), now = _actor.Rotation.Y;
        float left = toward - beam, right = toward + beam;
        SteerTo(Mathf.Abs(Mathf.AngleDifference(now, left)) <= Mathf.Abs(Mathf.AngleDifference(now, right)) ? left : right);
    }

    public void SteerTo(float yaw)
    {
        _heading = yaw;
        Heel(Mathf.AngleDifference(_actor.Rotation.Y, yaw));
    }

    /// <summary>Lean into a turn of <paramref name="turn"/> radians now starting, the further the sharper it is.</summary>
    private void Heel(float turn)
    {
        float size = Mathf.Abs(turn);
        if (size < SlightTurn || Sinking) return;
        // A square root, so that the usual one-side bend still shows well.
        float heel = _fullHeel * Mathf.Sqrt(Mathf.Min(size / FullTurn, 1));
        // A turn still being made is asked for again every frame with less left of it.
        if (_heelLeft > 0 && heel <= Mathf.Abs(_heelTarget) && turn * _heelTarget < 0) return;
        // A heading that grows turns the ship to its own left (+X), and a roll below zero drops that side.
        _heelTarget = -Mathf.Sign(turn) * heel;
        _heelLeft = size / TurnSpeed + HeelHold;
    }

    public void Aim(Vector3 target) => _aim = target;

    public void Relax()
    {
        _aim = null;
        foreach (var turret in _turrets) turret.Relax();
    }

    /// <summary>Roll away from the side that fired or was struck, and slide the other way.</summary>
    public void Recoil(float side, float roll, float push)
    {
        _rollSpeed += side * roll;
        _pushSpeed -= side * push * 8;
    }

    /// <summary>A blow from <paramref name="from"/> lands: the ship rocks and, for a heavy one, water flies along its side.
    /// <paramref name="weight"/> is 1 for a gun's.</summary>
    public void Hit(Vector3 from, float weight)
    {
        float side = SideOf(from - Position);
        Recoil(side, 1.3f * weight, 0.04f * weight);
        if (weight < 0.5f) return;
        for (int i = 0; i < 3; i++)
            _effects.Splash(Position + Across(side) * _halfBeam + _actor.Basis.Z * _effects.Range(-0.6f, 0.6f) * _halfLength,
                0.55f, i * 0.04f);
    }

    public void Sink()
    {
        if (Sinking) return;
        _sinkTime = 0;
        _rowing = 0;
        _heelLeft = 0;
        Relax();
        if (_sinking == ShipSinking.Dive) Blow();
    }

    /// <summary>The air bursting out of a submarine's tanks as it goes under.</summary>
    private void Blow()
    {
        var along = _actor.Basis.Z * _halfLength;
        var across = _actor.Basis.X * _halfBeam;
        for (int i = 0; i < 90; i++)
            _effects.Bubble(Position + along * _effects.Range(-0.95f, 0.95f) + across * _effects.Range(-2.2f, 2.2f),
                _effects.Range(0, 1.1f));
        for (int i = -2; i <= 2; i++) _effects.Splash(Position + along * (i * 0.38f), 0.55f, 0.08f * (i + 2));
    }

    /// <summary>A point on the water beside the hull: <paramref name="along"/> and <paramref name="across"/> in shares of its
    /// half-length and half-breadth.</summary>
    public Vector3 Beside(float along, float across) =>
        Position + _actor.Basis.Z * (_halfLength * along) + _actor.Basis.X * (_halfBeam * across);

    /// <summary>Advance by <paramref name="delta"/> seconds; the pose of the pivot the model hangs from.</summary>
    public Transform3D Update(float delta)
    {
        if (_heading is { } heading)
        {
            float yaw = _actor.Rotation.Y, turn = Mathf.AngleDifference(yaw, heading);
            float step = Mathf.Min(Mathf.Abs(turn), TurnSpeed * delta);
            _actor.Rotation = new Vector3(0, yaw + Mathf.Sign(turn) * step, 0);
            if (Mathf.Abs(turn) <= step) _heading = null;
        }
        if (_aim is { } target)
            foreach (var turret in _turrets) turret.Aim(target - Position);
        foreach (var turret in _turrets) turret.Update(delta);

        // Damped springs, stepped finely enough to stay stable on a slow frame.
        for (float left = Mathf.Min(delta, 0.1f); left > 0; left -= 1f / 60)
        {
            float dt = Mathf.Min(left, 1f / 60);
            _rollSpeed += (-RollStiffness * _roll - RollDamping * _rollSpeed) * dt;
            _roll += _rollSpeed * dt;
            _pushSpeed += (-RollStiffness * _push - 2 * RollDamping * _pushSpeed) * dt;
            _push += _pushSpeed * dt;
            // Critically damped: the heel gathers and settles without a jerk or a swing past.
            _heelLeft = Mathf.Max(_heelLeft - dt, 0);
            float to = _heelLeft > 0 ? _heelTarget : 0, rate = _heelLeft > 0 ? HeelIn : HeelOut;
            _heelSpeed += (rate * rate * (to - _heel) - 2 * rate * _heelSpeed) * dt;
            _heel += _heelSpeed * dt;
        }

        if (!Sinking) Travel(delta);
        FillSails(delta);
        _lapping.Update(delta, !_under && !Sinking);
        _lanterns.Update(Sinking);
        if (Sinking) return SinkPose(delta);
        float clock = _effects.Clock;
        // The idle sway, always on while afloat; the roll of guns and hits and the heel into a turn are not scaled by it.
        var basis = Basis.FromEuler(new Vector3(
            Mathf.Sin(clock * 1.3f + _phase) * SwayPitch * _sway, 0,
            _roll + _heel + Mathf.Sin(clock * 1.7f + _phase * 2) * SwayRoll * _sway));
        return new Transform3D(basis, new Vector3(_push, Mathf.Sin(clock * 2.1f + _phase) * SwayHeave * _sway - Submerge, 0));
    }

    /// <summary>Read how fast the ship is going from where it now stands, then row and trail a wake to match.</summary>
    private void Travel(float delta)
    {
        var at = Position;
        var way = _placed ? new Vector3(at.X - _last.X, 0, at.Z - _last.Z) : Vector3.Zero;
        float moved = way.Length();
        _last = at;
        _placed = true;
        // A jump of a whole world width is the camera wrapping, not travel.
        if (delta <= 0 || moved > 1) moved = 0;
        _speed = Mathf.Lerp(_speed, moved / Mathf.Max(delta, 1e-4f), Mathf.Min(1, delta * 12));
        bool under = _under = _speed > Underway;
        if (under)
        {
            _wake ??= _effects.StartWake(_waterline);
            var ahead = _actor.Basis.Z;
            _wake.Follow(new Transform3D(_actor.Basis, at), Mathf.Clamp((_speed - Underway) * 2, 0, 1), _effects.Clock);
            // The trail leaves from the stern and is laid once the ship has come round to the way it is going, so a turn
            // neither kinks it nor flings spray off the swinging bow.
            if (moved > 1e-4f)
            {
                bool settled = way.Dot(ahead) > 0.99f * moved;
                _wake.Add(at + ahead * _waterline.Stern, ahead, settled, _effects.Clock);
                // Spray hangs where it was thrown while the ship runs on past it, which would put it inside an open hull:
                // a ship under oars has their splashes instead.
                if (settled && _oars.Count == 0 && Every(ref _spray, delta, 0.05f))
                    _effects.Puff(at + ahead * _waterline.Bow + _effects.Disc(0.025f), ahead * 0.1f + Vector3.Up * 0.14f,
                        0.025f, 0.07f, 0.35f, new Color(0.94f, 0.98f, 1f, 0.85f), 0);
            }
        }
        else _wake = null;
        if (_oars.Count == 0) return;
        _rowing = Mathf.MoveToward(_rowing, under ? 1 : 0, delta * 4);
        if (_rowing <= 0) { if (_stroke == 0) return; _stroke = 0; }
        else _stroke += delta * Mathf.Tau / StrokeSeconds;
        PoseOars(_stroke, _rowing, 0);
        if (under && Mathf.Sin(_stroke) >= 0 && Mathf.Sin(_stroke - delta * Mathf.Tau / StrokeSeconds) < 0) SplashBlades(0);
    }

    public bool HasOars => _oars.Count > 0;
    /// <summary>Whether the oars are still rowing the ship along, or coming to rest from it.</summary>
    public bool Rowing => _rowing > 0;

    /// <summary>Put the oars at <paramref name="stroke"/> radians through a stroke, <paramref name="reach"/> (0 at rest, 1
    /// rowing) of the way out. <paramref name="side"/> is +1 for port's alone, -1 starboard's, 0 both.</summary>
    public void PoseOars(float stroke, float reach, float side)
    {
        // Drive: blade in the water, sweeping aft. Recovery: blade raised, swinging forward. It meets the water at both
        // ends of the stroke.
        float sweep = -Mathf.Cos(stroke) * Sweep * reach, beat = Mathf.Sin(stroke);
        float raise = (_catchRaise - beat * (beat < 0 ? Lift - _catchRaise : Mathf.Max(_catchRaise, 0) + Dip)) * reach;
        foreach (var oar in _oars)
        {
            if (side != 0 && oar.Side != side) continue;
            var turn = new Basis(Vector3.Up, oar.Side * sweep) * new Basis(Vector3.Back, oar.Side * raise);
            oar.Node.Transform = new Transform3D(turn, oar.Node.Position);
        }
    }

    /// <summary>White water where each blade goes in, left lying there as the ship moves on.</summary>
    public void SplashBlades(float side)
    {
        var ship = _actor.GlobalTransform;
        foreach (var oar in _oars)
        {
            if (side != 0 && oar.Side != side) continue;
            var at = ship * (_model.Transform * (oar.Frame * (oar.Node.Transform * oar.Tip)));
            _effects.Foam(at, 0.03f, 0.075f, 0.9f, 0.85f, 0);
            _effects.Puff(at, Vector3.Up * 0.07f, 0.012f, 0.035f, 0.3f, new Color(0.93f, 0.97f, 1f, 0.7f), 0);
        }
    }

    private void FillSails(float delta)
    {
        if (_sails.Count == 0) return;
        bool filling = _under && !Sinking;
        float fill = Mathf.MoveToward(_fill, filling ? 1 : 0, delta / (filling ? FillSeconds : SlackSeconds));
        if (fill == _fill) return;
        _fill = fill;
        foreach (var sail in _sails) sail.SetInstanceShaderParameter(SailCloth.Billow, Smooth(fill));
    }

    private Transform3D SinkPose(float delta)
    {
        _sinkTime += delta;
        float roll = _roll + _heel;
        float p = Mathf.Min(_sinkTime / SinkSeconds, 1);
        Basis basis;
        Vector3 offset;
        if (_sinking == ShipSinking.Dive)
        {
            float under = Smooth(p / 0.85f);
            basis = Basis.FromEuler(new Vector3(Mathf.Sin(p * Mathf.Pi) * 0.14f, 0, roll));
            offset = new Vector3(0, -under * (_depth + 0.1f), 0);
        }
        else if (_sinking == ShipSinking.Founder)
        {
            // Every other ship goes down by the bow.
            float end = _phase > Mathf.Pi ? 1 : -1;
            float tilt = Smooth(p / 0.65f) * 0.72f, under = Mathf.Max(0, (p - 0.28f) / 0.72f);
            basis = Basis.FromEuler(new Vector3(end * tilt, 0, roll + Smooth(p) * 0.22f));
            offset = new Vector3(0, -under * under * (_halfLength * 1.25f + 0.35f), end * under * _halfLength * 0.45f);
            if (p < 0.85f && Every(ref _smoke, delta, 0.07f))
                _effects.Puff(Position + _effects.Disc(_halfBeam * 2.5f) + Vector3.Up * 0.3f * (1 - under),
                    new Vector3(0.22f, 0.4f, 0) + _effects.Disc(0.2f),
                    0.06f, _effects.Range(0.16f, 0.3f), _effects.Range(1.2f, 2f), new Color(0.2f, 0.19f, 0.18f, 0.6f), 0);
        }
        else
        {
            float under = Mathf.Max(0, (p - 0.35f) / 0.65f);
            basis = Basis.FromEuler(new Vector3(under * 0.25f, 0, Smooth(p / 0.6f) * 1.5f + roll));
            offset = new Vector3(Smooth(p / 0.6f) * _halfBeam, -under * under * (_halfBeam * 2 + 0.55f), 0);
        }
        var along = _actor.Basis.Z * _halfLength;
        var across = _actor.Basis.X;
        if (p < 0.9f && Every(ref _foam, delta, 0.05f))
            _effects.Foam(Position + along * _effects.Range(-1, 1) + across * (_effects.Range(-1.6f, 1.6f) * _halfBeam),
                0.07f, 0.26f, 1.5f, 0.7f, 0);
        if (p > 0.15f && Every(ref _bubbles, delta, 0.035f))
            _effects.Bubble(Position + along * _effects.Range(-0.8f, 0.8f) + across * (_effects.Range(-1.8f, 1.8f) * _halfBeam));
        return new Transform3D(basis, offset);
    }

    /// <summary>The share of the model still to be seen through as it goes under, 0 solid to 1 gone.</summary>
    public float Fade => Sinking ? Mathf.Clamp((_sinkTime / SinkSeconds - 0.8f) / 0.2f, 0, 1) : 0;

    private static float Smooth(float x)
    {
        x = Mathf.Clamp(x, 0, 1);
        return x * x * (3 - 2 * x);
    }

    private static bool Every(ref float due, float delta, float interval)
    {
        due += delta;
        if (due < interval) return false;
        due -= interval;
        return true;
    }
}
