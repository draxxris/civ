using Godot;

namespace Ariel.Client;

/// <summary>
/// What a standing ship's gun turrets do: train about, each to its own bearing; raise their barrels where they lie; or
/// all train to one side together. Every turret stays inside its own arc (<see cref="ShipTurretArcs"/>), raises its
/// barrels before it trains them out and lowers them after they are back, and they set off one after another. While the ship is engaged the guns are its fire control's, and this leaves them alone.
/// </summary>
internal sealed class ShipGunGesture : PoseGesture
{
    private enum Move { Train, Raise, Together }

    private const float OutTime = 2f, BackTime = 2f;
    /// <summary>Radians a second at which a cancelled gesture brings the guns back.</summary>
    private const float SettleSpeed = 5f;
    /// <summary>The share of a turret's way spent raising its barrels before it starts to train, and by which they are
    /// up.</summary>
    private const float TrainFrom = 0.25f, RaisedBy = 0.35f;
    /// <summary>Less of an arc than this is not worth training into.</summary>
    private const float LeastArc = 0.25f;

    private readonly ShipRig _ship;
    private readonly ShipTurret[] _turrets;
    private readonly ShipTurretArc[] _arcs;
    private readonly Move _move;
    private readonly float[] _angle, _raise, _delay;

    private ShipGunGesture(ShipRig ship, ShipTurret[] turrets, ShipTurretArc[] arcs, Move move) : base(OutTime, BackTime)
    {
        _ship = ship;
        _turrets = turrets;
        _arcs = arcs;
        _move = move;
        _angle = new float[turrets.Length];
        _raise = new float[turrets.Length];
        _delay = new float[turrets.Length];
    }

    /// <summary>The gestures these turrets have room for.</summary>
    public static void Add(List<IdleGesture> gestures, ShipRig ship, ShipTurret[] turrets, ShipTurretArc[] arcs)
    {
        bool trains = false, raises = false;
        for (int i = 0; i < turrets.Length; i++)
        {
            trains |= Mathf.Max(-arcs[i].Least, arcs[i].Most) >= LeastArc;
            raises |= turrets[i].Elevation != null && arcs[i].Raise > 0;
        }
        if (trains) gestures.Add(new ShipGunGesture(ship, turrets, arcs, Move.Train));
        if (raises) gestures.Add(new ShipGunGesture(ship, turrets, arcs, Move.Raise));
        if (trains && turrets.Length > 1) gestures.Add(new ShipGunGesture(ship, turrets, arcs, Move.Together));
    }

    public override (float Least, float Most) Rest => (2.5f, 6f);

    public override float Weight => _move switch { Move.Train => 1f, Move.Raise => 0.7f, _ => 0.35f };

    protected override float SettleRate
    {
        get
        {
            float most = 0.1f;
            for (int i = 0; i < _turrets.Length; i++) most = Mathf.Max(most, Mathf.Max(Mathf.Abs(_angle[i]), _raise[i]));
            return SettleSpeed / most;
        }
    }

    protected override float Choose(Random random)
    {
        // One bearing for all, off either beam, and one order in which a turret that would sit still is made to move.
        float bearing = Either(random, Range(random, 1.2f, 1.75f));
        int sure = random.Next(_turrets.Length);
        for (int i = 0; i < _turrets.Length; i++)
        {
            var arc = _arcs[i];
            _delay[i] = Range(random, 0f, _move == Move.Together ? 0.15f : 0.35f);
            _angle[i] = _raise[i] = 0f;
            if (_move != Move.Together && i != sure && random.NextSingle() < 0.25f) continue;
            // An arc holds only with the barrels raised that far.
            _raise[i] = _turrets[i].Elevation != null ? arc.Raise : 0f;
            switch (_move)
            {
                case Move.Train:
                    float side = random.Next(2) == 0 ? arc.Least : arc.Most;
                    if (Mathf.Abs(side) < LeastArc) side = arc.Most > -arc.Least ? arc.Most : arc.Least;
                    _angle[i] = side * Range(random, 0.55f, 1f);
                    break;
                case Move.Together:
                    _angle[i] = Mathf.Clamp(Mathf.AngleDifference(_turrets[i].RestYaw, bearing), arc.Least, arc.Most);
                    break;
            }
        }
        return Range(random, 1.5f, 3f);
    }

    protected override void Pose(float share, float arc)
    {
        if (_ship.Engaged) return;
        for (int i = 0; i < _turrets.Length; i++)
        {
            float own = Mathf.Clamp((share - _delay[i]) / (1f - _delay[i]), 0f, 1f);
            if (_angle[i] == 0f) _turrets[i].Pose(0f, _raise[i] * own);
            else
                _turrets[i].Pose(_angle[i] * Mathf.Clamp((own - TrainFrom) / (1f - TrainFrom), 0f, 1f),
                    _raise[i] * Mathf.Min(own / RaisedBy, 1f));
        }
    }
}
