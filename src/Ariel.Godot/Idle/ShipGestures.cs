using Godot;

namespace Ariel.Client;

/// <summary>
/// What a standing ship may do besides working its guns, each from the parts its model names: open a missile hatch
/// (<c>hatch_N</c>, its <c>swing</c> child the axis), settle and raise a periscope (<c>periscope_N</c>, its <c>travel</c>
/// child how far), ride a carrier's elevator down and up (<c>elevator_N</c>), swing a close-in gun round and spin it
/// (<c>ciws_N</c> and its <c>gatling_N</c>), blink a signal lamp (<c>lamp_N</c>) train its bolt throwers round (<c>ballista_N</c>) and dip its oars.
/// </summary>
internal static class ShipGestures
{
    public static void Add(List<IdleGesture> gestures, ShipRig ship, Node3D model, SeaEffects effects)
    {
        var hatches = Find(model, "hatch_*");
        if (hatches.Length > 0) gestures.Add(new HatchGesture(hatches));
        var periscopes = Find(model, "periscope_*");
        if (periscopes.Length > 0) gestures.Add(new DiveGesture(ship, periscopes[0], effects));
        var elevators = Find(model, "elevator_*");
        if (elevators.Length > 0) gestures.Add(new ElevatorGesture(elevators[0]));
        var guns = Find(model, "ciws_*");
        if (guns.Length > 0) gestures.Add(new CiwsGesture(guns));
        var lamps = Find(model, "lamp_*");
        if (lamps.Length > 0) gestures.Add(new LampGesture(lamps));
        var ballistas = Find(model, "ballista_*");
        if (ballistas.Length > 0) gestures.Add(new BallistaGesture(ballistas));
        if (ship.HasOars) gestures.Add(new OarGesture(ship));
    }

    private static Node3D[] Find(Node3D model, string pattern) =>
        model.FindChildren(pattern, nameof(Node3D), true, false).OfType<Node3D>().ToArray();

    /// <summary>The offset a part's marker child names.</summary>
    private static Vector3 Marker(Node3D part, string name) =>
        part.FindChild(name + "*", false, false) is Node3D marker ? marker.Position : Vector3.Zero;

    private sealed class HatchGesture : PoseGesture
    {
        private const float Open = 1.9f;
        private readonly Node3D[] _hatches;
        private readonly Vector3[] _axes;
        private int _first, _second;

        public HatchGesture(Node3D[] hatches) : base(0.8f, 0.8f)
        {
            _hatches = hatches;
            _axes = hatches.Select(h => Marker(h, "swing").Normalized()).ToArray();
        }

        public override float Weight => 0.8f;
        protected override float SettleRate => 2f;

        protected override float Choose(Random random)
        {
            Shut();
            _first = random.Next(_hatches.Length);
            _second = _hatches.Length > 1 ? (_first + 1 + random.Next(_hatches.Length - 1)) % _hatches.Length : _first;
            if (random.Next(2) == 0) _second = _first;
            return Range(random, 1.6f, 3f);
        }

        protected override void Pose(float share, float arc)
        {
            Turn(_first, share);
            // The second follows the first.
            if (_second != _first) Turn(_second, Mathf.Clamp(share * 1.5f - 0.5f, 0, 1));
        }

        private void Turn(int i, float share)
        {
            if (_axes[i] != Vector3.Zero) _hatches[i].Basis = new Basis(_axes[i], Open * share);
        }

        private void Shut()
        {
            Turn(_first, 0);
            Turn(_second, 0);
        }
    }

    /// <summary>A submarine settles lower, puts up its periscope and leaves bubbles along its sides.</summary>
    private sealed class DiveGesture(ShipRig ship, Node3D periscope, SeaEffects effects) : PoseGesture(2f, 1.8f)
    {
        private const float Depth = 0.06f;
        private readonly Vector3 _rest = periscope.Position, _travel = Marker(periscope, "travel");
        private float _share, _bubble;

        protected override float SettleRate => 1.5f;
        protected override float Choose(Random random) => Range(random, 2.5f, 4f);

        public override bool Advance(float delta)
        {
            bool done = base.Advance(delta);
            if (_share > 0.15f && (_bubble -= delta) <= 0)
            {
                _bubble = 0.035f;
                float side = effects.Range(0, 1) < 0.5f ? -1 : 1;
                effects.Bubble(ship.Beside(effects.Range(-0.85f, 0.85f), side * effects.Range(0.9f, 1.8f)));
            }
            return done;
        }

        protected override void Pose(float share, float arc)
        {
            _share = share;
            ship.Submerge = Depth * share;
            // Up once the boat has started down, and risen with the sinking made good.
            periscope.Position = _rest + (_travel + Vector3.Up * Depth * 0.5f) * Mathf.Clamp(share * 1.6f - 0.6f, 0, 1);
        }
    }

    /// <summary>Every bolt thrower trains slowly round, holds and comes back, each to its own bearing and in its own
    /// time.</summary>
    private sealed class BallistaGesture : IdleGesture
    {
        /// <summary>The least and most it turns either way: beyond this a bow thrower's arms would meet the forestays.</summary>
        private const float Least = 0.35f, Most = 0.6f;
        private const float TurnSeconds = 2.2f, LatestStart = 1.5f, SettleSpeed = 0.6f;
        private readonly Node3D[] _ballistas;
        private readonly float[] _bearing, _delay, _hold;
        private float _time;

        public BallistaGesture(Node3D[] ballistas)
        {
            _ballistas = ballistas;
            _bearing = new float[ballistas.Length];
            _delay = new float[ballistas.Length];
            _hold = new float[ballistas.Length];
        }

        public override float Weight => 0.8f;

        public override void Start(Random random)
        {
            _time = 0;
            for (int i = 0; i < _ballistas.Length; i++)
            {
                _delay[i] = Range(random, 0, LatestStart);
                float amount = Range(random, Least, Most);
                _bearing[i] = random.Next(2) == 0 ? amount : -amount;
                _hold[i] = Range(random, 0.8f, 3f);
            }
        }

        public override bool Advance(float delta)
        {
            _time += delta;
            bool over = true;
            for (int i = 0; i < _ballistas.Length; i++)
            {
                float since = _time - _delay[i], back = since - TurnSeconds - _hold[i];
                float share = Mathf.SmoothStep(0, 1, since / TurnSeconds) * (1 - Mathf.SmoothStep(0, 1, back / TurnSeconds));
                Turn(i, _bearing[i] * share);
                over &= back >= TurnSeconds;
            }
            return over;
        }

        public override bool Settle(float delta)
        {
            bool rest = true;
            for (int i = 0; i < _ballistas.Length; i++)
            {
                Turn(i, Mathf.MoveToward(_ballistas[i].Rotation.Y, 0, SettleSpeed * delta));
                rest &= _ballistas[i].Rotation.Y == 0;
            }
            return rest;
        }

        public override void Drop()
        {
            for (int i = 0; i < _ballistas.Length; i++) Turn(i, 0);
        }

        private void Turn(int i, float yaw) => _ballistas[i].Rotation = new Vector3(0, yaw, 0);

        private static float Range(Random random, float from, float to) => from + (to - from) * random.NextSingle();
    }

    private sealed class ElevatorGesture(Node3D elevator) : PoseGesture(1.8f, 1.8f)
    {
        private readonly Vector3 _rest = elevator.Position, _travel = Marker(elevator, "travel");

        protected override float SettleRate => 1f;
        protected override float Choose(Random random) => Range(random, 1.2f, 3f);
        protected override void Pose(float share, float arc) => elevator.Position = _rest + _travel * share;
    }

    /// <summary>The close-in guns snap round to a new bearing, spin a moment, and snap back; a second gun swings the
    /// opposite way.</summary>
    private sealed class CiwsGesture : IdleGesture
    {
        private const float SlewSpeed = 8f, SpinSpeed = 28f, SpinSeconds = 1.2f, Pause = 0.25f;
        private readonly Node3D[] _guns;
        private readonly Node3D?[] _barrels;
        private int _gun, _stage;
        private float _bearing, _angle, _spin, _time;

        public CiwsGesture(Node3D[] guns)
        {
            _guns = guns;
            _barrels = guns.Select(g => g.FindChild("gatling*", false, false) as Node3D).ToArray();
        }

        public override float Weight => 0.9f;

        public override void Start(Random random)
        {
            _gun = random.Next(_guns.Length);
            _bearing = (random.Next(2) == 0 ? 1 : -1) * (0.7f + random.NextSingle() * 0.9f);
            _stage = 0;
            _time = _angle = 0;
        }

        public override bool Advance(float delta)
        {
            _time += delta;
            switch (_stage)
            {
                case 0:
                    Slew(_bearing, delta);
                    if (_angle == _bearing && _time > Pause) Next();
                    return false;
                case 1:
                    // Up to speed at once, and running down at the end.
                    Spin(SpinSpeed * Mathf.Min((SpinSeconds - _time) * 2.5f, 1) * delta);
                    if (_time >= SpinSeconds) Next();
                    return false;
                default:
                    if (_time < Pause * 2) return false;
                    Slew(0, delta);
                    return _angle == 0;
            }
        }

        public override bool Settle(float delta)
        {
            Slew(0, delta);
            return _angle == 0;
        }

        public override void Drop()
        {
            _angle = 0;
            foreach (var gun in _guns) gun.Rotation = Vector3.Zero;
        }

        private void Next()
        {
            _stage++;
            _time = 0;
        }

        private void Slew(float to, float delta)
        {
            _angle = Mathf.MoveToward(_angle, to, SlewSpeed * delta);
            for (int i = 0; i < _guns.Length; i++) _guns[i].Rotation = new Vector3(0, i == _gun ? _angle : -_angle, 0);
        }

        private void Spin(float turn)
        {
            _spin = Mathf.PosMod(_spin + turn, Mathf.Tau);
            foreach (var barrels in _barrels)
                if (barrels != null) barrels.Rotation = new Vector3(0, 0, _spin);
        }
    }

    /// <summary>Flashes a few letters from a signal lamp.</summary>
    private sealed class LampGesture : IdleGesture
    {
        private const float Unit = 0.13f, Size = 0.065f;
        private static readonly string[] Messages =
            ["111010111010001110111011100", "1010100011101110111000101010", "1110001011101000111010111"];
        private readonly Node3D[] _lights;
        private string _message = Messages[0];
        private float _time;

        public LampGesture(Node3D[] lamps)
        {
            _lights = lamps.Select(lamp =>
            {
                var light = ShipGlow.Lamp(Size);
                light.Visible = false;
                lamp.AddChild(light);
                return (Node3D)light;
            }).ToArray();
        }

        public override float Weight => 0.8f;

        public override void Start(Random random)
        {
            _message = Messages[random.Next(Messages.Length)];
            _time = 0;
        }

        public override bool Advance(float delta)
        {
            _time += delta;
            int at = (int)(_time / Unit);
            bool over = at >= _message.Length;
            Light(!over && _message[at] == '1');
            return over;
        }

        public override bool Settle(float delta)
        {
            Light(false);
            return true;
        }

        public override void Drop() => Light(false);

        private void Light(bool on)
        {
            foreach (var light in _lights) light.Visible = on;
        }
    }

    /// <summary>A lazy stroke or two of the oars as the ship lies there, on one side or both.</summary>
    private sealed class OarGesture(ShipRig ship) : IdleGesture
    {
        private const float StrokeSeconds = 1.6f, Ease = 0.5f;
        private float _time, _length, _reach, _side, _stroke;

        public override void Start(Random random)
        {
            _length = StrokeSeconds * random.Next(2, 4);
            _side = random.Next(3) - 1;
            _time = _reach = _stroke = 0;
        }

        public override bool Advance(float delta)
        {
            _time += delta;
            // A ship still coming to rest from rowing has its own say.
            if (ship.Rowing) return _time >= _length;
            float before = Mathf.Sin(_stroke);
            _stroke = _time / StrokeSeconds * Mathf.Tau;
            _reach = Mathf.Clamp(Mathf.Min(_time, _length - _time) / Ease, 0, 1);
            ship.PoseOars(_stroke, _reach, _side);
            if (before < 0 && Mathf.Sin(_stroke) >= 0) ship.SplashBlades(_side);
            return _time >= _length;
        }

        public override bool Settle(float delta)
        {
            _reach = Mathf.MoveToward(_reach, 0, delta / Ease);
            if (ship.Rowing) return true;
            ship.PoseOars(_stroke, _reach, _side);
            return _reach == 0;
        }

        public override void Drop()
        {
            _reach = 0;
            if (!ship.Rowing) ship.PoseOars(0, 0, _side);
        }
    }
}
