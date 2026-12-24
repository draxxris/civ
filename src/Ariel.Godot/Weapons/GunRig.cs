using Ariel.Content.Schema;
using Godot;

namespace Ariel.Client;

/// <summary>
/// The fire of a unit's weapon (<see cref="UnitDef.ModelWeapon"/>). Shots leave the model's <c>muzzle*</c> nodes in turn,
/// read as each is fired so that a turning turret or a lunging aircraft carries them with it; a model without any fires
/// from a point estimated from its size. A blow allocates nothing.
/// </summary>
internal sealed partial class GunRig : AttackRig
{
    /// <param name="Shots">Shots in one blow.</param>
    /// <param name="First">Seconds before the first.</param>
    /// <param name="Interval">Seconds between shots.</param>
    /// <param name="Flight">Seconds a shot is on its way.</param>
    /// <param name="Tail">Seconds after the last shot lands.</param>
    private readonly record struct Volley(int Shots, float First, float Interval, float Flight, float Tail);

    /// <summary>How far an aircraft runs in on its target as it fires.</summary>
    private const float Run = 0.2f;

    private readonly Node3D _frame;
    private readonly Node3D[] _muzzles;
    private readonly Vector3 _mouth;
    private readonly UnitWeapon _weapon;
    private readonly Volley _volley;
    private readonly bool _flies;
    private readonly GunKick? _kick;
    private float _shotAt;
    private Vector3 _target;
    private bool _airborne, _water;
    private int _fired;

    private GunRig(Node3D frame, Node3D[] muzzles, Vector3 mouth, UnitWeapon weapon, bool flies, GunKick? kick,
        SeaEffects effects) : base(effects)
    {
        Name = "GunRig";
        _frame = frame;
        _muzzles = muzzles;
        _mouth = mouth;
        _weapon = weapon;
        _flies = flies;
        _kick = kick;
        _volley = VolleyOf(weapon, muzzles.Length);
    }

    /// <summary>The rig for a model firing <paramref name="weapon"/>, or null for none. <paramref name="frame"/> is the node
    /// the model hangs from and <paramref name="bounds"/> the model's box in it. A gun on the ground recoils
    /// (<see cref="GunKick"/>).</summary>
    public static GunRig? For(Node3D frame, Node3D model, UnitWeapon weapon, Aabb bounds, bool flies, bool legged,
        SeaEffects effects)
    {
        if (weapon == UnitWeapon.None) return null;
        var found = model.FindChildren("muzzle*", "", true, false);
        var muzzles = found.OfType<Node3D>().ToArray();
        var centre = bounds.GetCenter();
        // Bombs fall from the belly; an aircraft without muzzles fires from its nose, a figure from its shoulder.
        var mouth = weapon == UnitWeapon.Bomb ? new Vector3(centre.X, bounds.Position.Y, centre.Z)
            : flies ? new Vector3(centre.X, centre.Y, bounds.End.Z * 0.9f)
            : new Vector3(centre.X, bounds.Position.Y + bounds.Size.Y * 0.68f, bounds.Size.Y * 0.25f);
        if (weapon == UnitWeapon.Bomb) muzzles = [];
        var kick = flies ? null : GunKick.For(model, weapon, muzzles, legged);
        return new GunRig(frame, muzzles, mouth, weapon, flies, kick, effects);
    }

    private static Volley VolleyOf(UnitWeapon weapon, int muzzles) => weapon switch
    {
        UnitWeapon.Arrows => new(3, 0.2f, 0.06f, 0.5f, 0.15f),
        UnitWeapon.Musket => new(1, 0.25f, 0, 0.12f, 0.45f),
        UnitWeapon.Rifle => new(3, 0.12f, 0.14f, 0.1f, 0.2f),
        UnitWeapon.MachineGun => new(10, 0.05f, 0.055f, 0.1f, 0.15f),
        UnitWeapon.Cannon => new(Math.Clamp(muzzles, 1, 2), 0.12f, 0.07f, 0.18f, 0.4f),
        UnitWeapon.Artillery => new(1, 0.15f, 0, 0.55f, 0.4f),
        UnitWeapon.Missile => new(Math.Clamp(muzzles, 2, 4), 0.08f, 0.11f, 0.5f, 0.25f),
        UnitWeapon.Bomb => new(3, 0.1f, 0.13f, 0.4f, 0.25f),
        _ => new(Math.Clamp(muzzles, 1, 2), 0.32f, 0.1f, 0.09f, 0.35f),
    };

    public override float Duration => _volley.First + (_volley.Shots - 1) * _volley.Interval + _volley.Flight + _volley.Tail;
    public override float HitAt => _volley.First + _volley.Flight;
    public override float Advance => _flies ? Run : 0;

    protected override void Begin(UnitActor victim)
    {
        _airborne = victim.Airborne;
        _water = victim.Ship != null;
        _target = _airborne ? victim.Middle : victim.Position + Vector3.Up * Mathf.Clamp(victim.Footing.Pivot, 0.06f, 0.4f);
        _fired = 0;
        _kick?.Rest();
        if (_weapon != UnitWeapon.Plasma) return;
        for (int i = 0; i < _volley.Shots; i++)
            Effects.Charge(Mouth(i, out _), _volley.First, i * _volley.Interval);
    }

    protected override void Pose(float time)
    {
        while (_fired < _volley.Shots && time >= _volley.First + _fired * _volley.Interval)
        {
            _shotAt = time;
            Shoot(_fired++);
        }
        if (_kick == null || _fired == 0) return;
        if (time < Duration) _kick.Pose(time - _shotAt);
        else _kick.Rest();
    }

    /// <summary>Where shot <paramref name="shot"/> leaves from now, and the way that mouth points.</summary>
    private Vector3 Mouth(int shot, out Vector3 along)
    {
        if (_muzzles.Length == 0)
        {
            along = _frame.GlobalBasis.Z.Normalized();
            return _frame.GlobalTransform * _mouth;
        }
        var muzzle = _muzzles[shot % _muzzles.Length];
        along = muzzle.GlobalBasis.Z.Normalized();
        return muzzle.GlobalPosition;
    }

    private void Shoot(int shot)
    {
        var at = Mouth(shot, out var along);
        _kick?.Fire(_muzzles.Length == 0 ? 0 : shot % _muzzles.Length, along);
        float flight = _volley.Flight;
        var mark = _target + Effects.Disc(_airborne ? 0.08f : 0.12f);
        switch (_weapon)
        {
            case UnitWeapon.Arrows:
                Effects.Arrow(at + Effects.Disc(0.06f), mark, flight, 0);
                break;
            case UnitWeapon.Musket:
                Effects.Flash(at, along, 0.11f, 0);
                for (int i = 0; i < 5; i++)
                    Effects.Puff(at + along * 0.04f, along * Effects.Range(0.1f, 0.6f) + Effects.Disc(0.1f), 0.025f,
                        Effects.Range(0.06f, 0.11f), Effects.Range(0.7f, 1.3f), new Color(0.9f, 0.89f, 0.86f, 0.85f), 0);
                Effects.Tracer(at, mark, flight, 0);
                Arrive(mark, 0.5f, flight);
                break;
            case UnitWeapon.Rifle:
                Effects.Flash(at, along, 0.08f, 0);
                Effects.Tracer(at, mark, flight, 0);
                Arrive(mark, 0.35f, flight);
                break;
            case UnitWeapon.MachineGun:
                Effects.Flash(at, along, 0.08f, 0);
                Effects.Tracer(at, mark, flight, 0);
                if (shot % 2 == 0) Arrive(mark, 0.35f, flight);
                break;
            case UnitWeapon.Cannon or UnitWeapon.Artillery:
                Effects.Flash(at + along * 0.04f, along, 0.22f, 0);
                Effects.Puff(at + along * 0.08f, along * 0.45f, 0.05f, 0.16f, 0.8f, new Color(0.45f, 0.43f, 0.4f, 0.6f), 0);
                Effects.Shell(at, mark, flight, 0);
                Arrive(mark, _weapon == UnitWeapon.Artillery ? 1.4f : 1f, flight);
                break;
            case UnitWeapon.Missile:
                Effects.Flash(at, along, 0.13f, 0);
                Effects.Shell(at, mark, flight, 0);
                Effects.Trail(at, mark, flight, 0);
                Arrive(mark, 1f, flight);
                break;
            case UnitWeapon.Bomb:
                // Laid in a stick across the target, on the ground beneath it.
                var fall = mark + _frame.GlobalBasis.Z.Normalized() * ((shot - 1) * 0.16f);
                Effects.Bomb(at, fall, flight, 0);
                Arrive(fall, 1.3f, flight);
                break;
            case UnitWeapon.Plasma:
                Effects.Spark(at, 0.14f, 0);
                Effects.Rod(at, mark, flight, 0);
                Effects.Spark(mark, 0.2f, flight);
                if (!_airborne) Arrive(mark, 0.6f, flight);
                break;
        }
    }

    /// <summary>What a shot throws up where it lands.</summary>
    private void Arrive(Vector3 at, float scale, float delay)
    {
        if (_airborne) Effects.Burst(at, scale, delay);
        else if (_water) Effects.Splash(at, scale * 0.7f, delay);
        else Effects.Impact(at, scale, delay);
    }
}
