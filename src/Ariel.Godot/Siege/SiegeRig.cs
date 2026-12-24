using Godot;

namespace Ariel.Client;

/// <summary>
/// The attack of a siege engine, told from its model's node names: a <c>throwing_arm</c> draws back and hurls its
/// <c>projectile</c>, a <c>ram</c> swings on its ropes, and a rack of <c>arrows</c> looses them as a volley. Parts are posed
/// about their rest transforms. It processes only while a blow is running and allocates nothing as it does.
/// </summary>
internal abstract partial class SiegeRig : Node
{
    private readonly SeaEffects _effects;
    private float _time = -1;

    private SiegeRig(SeaEffects effects)
    {
        _effects = effects;
        Name = "SiegeRig";
    }

    /// <summary>Seconds one blow lasts.</summary>
    public abstract float Duration { get; }
    /// <summary>Seconds into the blow at which the target is struck.</summary>
    public abstract float HitAt { get; }
    /// <summary>How far the engine rolls toward its target during the blow in hand: none unless it strikes by touch.</summary>
    public virtual float Advance => 0;

    /// <summary>The rig for <paramref name="model"/>'s moving parts, or null when it has none.</summary>
    public static SiegeRig? For(Node3D model, SeaEffects effects)
    {
        if (Find(model, "throwing_arm") is { } arm) return new Thrower(arm, effects);
        if (Find(model, "ram") is { } ram) return new Ram(model, ram, effects);
        if (Find(model, "arrows") is { } arrows) return new Volley(arrows, effects);
        return null;
    }

    private static Node3D? Find(Node node, string name) => node.FindChild(name, true, false) as Node3D;

    /// <summary>Begin a blow at <paramref name="target"/>, a point in the world.</summary>
    public void Strike(Vector3 target)
    {
        _time = 0;
        Begin(target);
        Pose(0);
        SetProcess(true);
    }

    public override void _Ready() => SetProcess(_time >= 0);

    public override void _Process(double delta)
    {
        _time = Mathf.Min(_time + (float)delta, Duration);
        Pose(_time);
        if (_time < Duration) return;
        _time = -1;
        SetProcess(false);
    }

    protected virtual void Begin(Vector3 target) { }

    /// <summary>Pose the parts <paramref name="time"/> seconds into a blow; at <see cref="Duration"/> they are back at rest.</summary>
    protected abstract void Pose(float time);

    private void Dust(Vector3 at, int puffs, float size, float delay)
    {
        for (int i = 0; i < puffs; i++)
            _effects.Puff(at + _effects.Disc(size), _effects.Disc(size * 2.5f) + Vector3.Up * _effects.Range(0.05f, 0.35f),
                size * 0.4f, size * _effects.Range(0.8f, 1.4f), _effects.Range(0.6f, 1.1f),
                new Color(0.42f, 0.32f, 0.2f, 0.9f), delay);
    }

    /// <summary>0 before <paramref name="from"/>, 1 after <paramref name="to"/>, straight between.</summary>
    private static float Span(float time, float from, float to) => Mathf.Clamp((time - from) / (to - from), 0, 1);

    private static float Smooth(float x) => x * x * (3 - 2 * x);

    private static void Turn(Node3D node, Transform3D rest, float angle) =>
        node.Transform = new Transform3D(rest.Basis * new Basis(Vector3.Right, angle), rest.Origin);

    /// <summary>
    /// A throwing arm on its axle: it is drawn back, whipped forward, lets go of its stone and settles. A catapult's model
    /// rests loaded: it is drawn a little lower, swings up past upright to its stop, and is wound back down for the next
    /// stone. With a <c>sling</c> and <c>counterweight</c> (a trebuchet) it is drawn back over the top and swings further
    /// and slower, ending at rest, the weight hanging plumb from the short end and the sling trailing the long one.
    /// </summary>
    private sealed partial class Thrower : SiegeRig
    {
        private readonly Node3D _arm;
        private readonly Node3D? _sling, _weight, _stone;
        private readonly Transform3D _armRest, _slingRest, _weightRest;
        private readonly Node3D? _flying;
        private readonly float _back, _stop, _draw, _swingFrom, _swing, _power, _release, _flight, _arc, _duration;
        private Vector3 _target, _from;
        private Basis _spin;
        private bool _loosed;

        public Thrower(Node3D arm, SeaEffects effects) : base(effects)
        {
            _arm = arm;
            _armRest = arm.Transform;
            _sling = Find(arm, "sling");
            _weight = Find(arm, "counterweight");
            _stone = Find(arm, "projectile");
            if (_sling != null) _slingRest = _sling.Transform;
            if (_weight != null) _weightRest = _weight.Transform;
            bool heavy = _weight != null;
            // Angles from the model's rest pose, negative drawn back.
            _back = Mathf.DegToRad(heavy ? -182 : -25);
            _stop = Mathf.DegToRad(heavy ? 0 : 75);
            _draw = heavy ? 0.65f : 0.55f;
            _swingFrom = _draw + 0.12f;
            _swing = heavy ? 0.42f : 0.17f;
            _power = heavy ? 1.7f : 2;
            // The catapult lets go short of upright, its cup still climbing.
            _release = _swingFrom + _swing * (heavy ? 0.79f : 0.72f);
            _flight = 0.6f;
            _arc = heavy ? 0.3f : 0.55f;
            _duration = _release + _flight + (heavy ? 0.4f : 0.6f);
            if (_stone == null) return;
            _flying = (Node3D)_stone.Duplicate();
            _flying.Visible = false;
            AddChild(_flying);
        }

        public override float Duration => _duration;
        public override float HitAt => _release + _flight;

        protected override void Begin(Vector3 target)
        {
            _target = target;
            _loosed = false;
            if (_flying != null) _flying.Visible = false;
            Dust(target, 14, 0.17f, HitAt);
        }

        protected override void Pose(float time)
        {
            float swung = Span(time, _swingFrom, _swingFrom + _swing), after = Mathf.Max(0, time - _swingFrom - _swing);
            float angle = time < _swingFrom
                ? _back * Smooth(Span(time, 0, _draw))
                : Mathf.Lerp(_back, _stop, Mathf.Pow(swung, _power));
            // Wound back down from the stop, home before the next stone is laid in the cup.
            angle -= _stop * Smooth(Span(time, _swingFrom + _swing + 0.35f, _duration - 0.2f));
            // It hits its stop, carries past it and shudders.
            float ring = time < _duration ? Mathf.Sin(after * (_weight != null ? 8 : 20)) * Mathf.Exp(-after * (_weight != null ? 4 : 9)) : 0;
            angle += ring * Mathf.DegToRad(_weight != null ? 16 : 11) * (1 - Span(time, _duration - 0.2f, _duration));
            Turn(_arm, _armRest, angle);
            if (_weight != null) Turn(_weight, _weightRest, -angle);
            if (_sling != null) Turn(_sling, _slingRest, Mathf.DegToRad(270 - SlingElevation(swung, after)) - angle);

            if (_stone == null || _flying == null) return;
            if (!_loosed && time >= _release)
            {
                _loosed = true;
                // Where the stone is at the moment of release, not wherever this frame has carried the arm.
                _from = _stone.GlobalPosition;
                // A little over its size, to be followed across the gap at gameplay zoom.
                _spin = _stone.GlobalBasis.Scaled(Vector3.One * 1.4f);
                _flying.Visible = true;
            }
            float flown = Span(time, _release, _release + _flight);
            _stone.Visible = !_loosed || time >= _duration - 0.15f;
            if (!_loosed) return;
            var at = _from.Lerp(_target, flown) + Vector3.Up * (4 * _arc * flown * (1 - flown));
            _flying.Transform = new Transform3D(new Basis(_spin.X.Normalized(), flown * 7) * _spin, at);
            _flying.Visible = flown < 1;
        }

        /// <summary>The way the sling points, degrees up from level ahead: 270 hangs straight down.</summary>
        private float SlingElevation(float swung, float after)
        {
            if (swung <= 0) return 270;
            if (swung < 0.45f) return Mathf.Lerp(270, 205, swung / 0.45f);
            if (swung < 0.79f) return Mathf.Lerp(205, 100, (swung - 0.45f) / 0.34f);
            if (after <= 0) return Mathf.Lerp(100, -20, (swung - 0.79f) / 0.21f);
            float settle = 1 - Span(after, 0.45f, 0.75f);
            return -90 + 70 * Mathf.Cos(after * 9) * Mathf.Exp(-after * 3.5f) * settle;
        }
    }

    /// <summary>A log slung level from a ridge beam on <c>hanger_N</c> ropes: hauled back, then swung into the target.</summary>
    private sealed partial class Ram : SiegeRig
    {
        private const float Back = 0.78f, Forward = 0.72f, Draw = 0.45f, Loose = 0.55f, Contact = 0.73f, Total = 1.3f;

        /// <summary>Metres from the middle of the unit struck to where the log's head meets it.</summary>
        private const float Body = 0.2f, MostAdvance = 1.2f;

        private readonly Node3D _model, _log;
        private readonly Node3D? _head;
        private float _advance;
        private readonly Transform3D _logRest;
        private readonly List<(Node3D Node, Transform3D Pose)> _ropes = new();
        private readonly float _length = 0.3f;

        public Ram(Node3D model, Node3D log, SeaEffects effects) : base(effects)
        {
            _model = model;
            _log = log;
            _head = log.FindChild("muzzle*", false, false) as Node3D;
            _logRest = log.Transform;
            foreach (var child in model.FindChildren("hanger_*", nameof(MeshInstance3D), true, false))
            {
                var rope = (MeshInstance3D)child;
                _ropes.Add((rope, rope.Transform));
                _length = -rope.GetAabb().Position.Y;
            }
        }

        public override float Duration => Total;
        public override float HitAt => Contact;
        public override float Advance => _advance;

        protected override void Begin(Vector3 target)
        {
            Dust(target, 11, 0.13f, Contact);
            var at = _model.GlobalPosition;
            var head = (_head ?? _log).GlobalPosition;
            float swing = _length * Mathf.Sin(Forward) * _model.GlobalBasis.Z.Length();
            float reach = new Vector2(head.X - at.X, head.Z - at.Z).Length() + swing;
            _advance = Mathf.Clamp(new Vector2(target.X - at.X, target.Z - at.Z).Length() - reach - Body, 0, MostAdvance);
        }

        protected override void Pose(float time)
        {
            float swing;
            if (time < Loose) swing = -Back * Smooth(Span(time, 0, Draw));
            else if (time < Contact) swing = Mathf.Lerp(-Back, Forward, Mathf.Pow(Span(time, Loose, Contact), 1.6f));
            else
            {
                float after = time - Contact;
                swing = Forward * Mathf.Cos(after * 11) * Mathf.Exp(-after * 4.5f) * (1 - Span(time, Total - 0.25f, Total));
            }
            // The log stays level, moving as the foot of its ropes does.
            var offset = new Vector3(0, _length * (1 - Mathf.Cos(swing)), _length * Mathf.Sin(swing));
            _log.Transform = new Transform3D(_logRest.Basis, _logRest.Origin + offset);
            foreach (var (node, pose) in _ropes) Turn(node, pose, -swing);
        }
    }

    /// <summary>The loaded arrows leave the rack from its <c>muzzle*</c> mouths together, and a fresh set slides in.</summary>
    private sealed partial class Volley : SiegeRig
    {
        private const float Loose = 0.3f, Flight = 0.75f, Reload = 1.35f, Total = 1.75f, Slide = 0.35f;

        private readonly Node3D _arrows;
        private readonly Transform3D _rest;
        private readonly List<Node3D> _muzzles = new();
        private readonly Vector3 _along = Vector3.Back;

        public Volley(Node3D arrows, SeaEffects effects) : base(effects)
        {
            _arrows = arrows;
            _rest = arrows.Transform;
            var mouth = Vector3.Zero;
            // The mouths are the rack's, beside the arrows in it.
            foreach (var child in arrows.GetParent().GetChildren())
                if (child is Node3D node && ((string)node.Name).StartsWith("muzzle", StringComparison.Ordinal))
                {
                    _muzzles.Add(node);
                    mouth += node.Position;
                }
            if (_muzzles.Count > 0) _along = (mouth / _muzzles.Count - _rest.Origin).Normalized();
        }

        public override float Duration => Total;
        public override float HitAt => Loose + Flight + 0.1f;

        protected override void Begin(Vector3 target)
        {
            foreach (var muzzle in _muzzles)
            {
                var at = muzzle.GlobalPosition;
                float delay = Loose + _effects.Range(0, 0.18f), flight = Flight * _effects.Range(0.93f, 1.07f);
                var mark = target + _effects.Disc(0.34f);
                _effects.Arrow(at, mark, flight, delay, 0.15f);
                _effects.Flash(at, _rest.Basis.Z, 0.05f, delay);
                _effects.Puff(at, _effects.Disc(0.25f) + Vector3.Up * 0.1f, 0.03f, _effects.Range(0.08f, 0.15f),
                    _effects.Range(0.6f, 1f), new Color(0.8f, 0.77f, 0.72f, 0.7f), delay);
                Dust(mark, 1, 0.05f, delay + flight);
            }
        }

        protected override void Pose(float time)
        {
            _arrows.Visible = time < Loose || time >= Reload;
            float back = time < Reload ? 0 : Slide * (1 - Smooth(Span(time, Reload, Total)));
            _arrows.Transform = new Transform3D(_rest.Basis, _rest.Origin - _along * back);
        }
    }
}
