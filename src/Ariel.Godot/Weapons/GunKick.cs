using Ariel.Content.Schema;
using Godot;

namespace Ariel.Client;

/// <summary>
/// The recoil of a gun: the barrel that fired slides back and the body rocks away from the shot, then both settle. Each
/// moved part is wrapped in a node of its own, so whatever else poses the part (a turning turret, a walking gait) is left
/// as it is, and the slope the unit is seated on still applies. Wheels, tracks and legs are never moved, so the unit stays
/// where it stands. It allocates nothing once built.
/// </summary>
internal sealed class GunKick
{
    /// <summary>Seconds a kick takes to settle.</summary>
    private const float Settle = 0.55f, Rise = 0.06f;

    private readonly Node3D[] _barrels, _body;
    private readonly Vector3[] _pivots;
    private readonly float _slide, _rock;
    private Node3D? _barrel;
    private Vector3 _along;

    private GunKick(Node3D[] barrels, Node3D[] body, Vector3[] pivots, float slide, float rock)
    {
        _barrels = barrels;
        _body = body;
        _pivots = pivots;
        _slide = slide;
        _rock = rock;
    }

    /// <summary>Barrel slide in world units and body rock in radians.</summary>
    private static (float Slide, float Rock) Strength(UnitWeapon weapon) => weapon switch
    {
        UnitWeapon.Cannon => (0.08f, 0.085f),
        UnitWeapon.Artillery => (0.11f, 0.1f),
        UnitWeapon.MachineGun => (0.02f, 0.012f),
        UnitWeapon.Missile => (0, 0.035f),
        UnitWeapon.Plasma => (0.05f, 0.045f),
        _ => (0, 0),
    };

    /// <summary>The kick for <paramref name="model"/>, or null when it has nothing to move. A legged unit rocks only its
    /// turret, so that its body stays on its legs.</summary>
    public static GunKick? For(Node3D model, UnitWeapon weapon, Node3D[] muzzles, bool legged)
    {
        var (slide, rock) = Strength(weapon);
        if (rock == 0) return null;
        var barrels = new Node3D[muzzles.Length];
        var wrapped = new Dictionary<Node3D, Node3D>();
        for (int i = 0; i < muzzles.Length && slide > 0; i++)
            for (var node = muzzles[i].GetParent(); node is Node3D part && node != model; node = node.GetParent())
                if (((string)part.Name).StartsWith("barrel", StringComparison.Ordinal))
                {
                    if (!wrapped.TryGetValue(part, out var wrapper)) wrapped[part] = wrapper = Wrap(part);
                    barrels[i] = wrapper;
                    break;
                }

        var body = new List<Node3D>();
        var pivots = new List<Vector3>();
        if (legged)
        {
            if (model.FindChild("turret_*", true, false) is Node3D turret)
            {
                var pivot = turret.Position;
                body.Add(Wrap(turret));
                pivots.Add(pivot);
            }
        }
        else if (model.FindChild("hull", true, false) is Node3D hull)
        {
            // About the foot of the hull, so the nose lifts off the running gear without the whole of it rising.
            var box = hull is MeshInstance3D mesh ? hull.Transform * mesh.GetAabb() : new Aabb(hull.Position, Vector3.Zero);
            var pivot = new Vector3(box.GetCenter().X, box.Position.Y, box.GetCenter().Z);
            foreach (var child in hull.GetParent().GetChildren())
                if (child is Node3D part && Sprung(part.Name))
                {
                    body.Add(Wrap(part));
                    pivots.Add(pivot);
                }
        }
        return body.Count == 0 && wrapped.Count == 0 ? null
            : new GunKick(barrels, body.ToArray(), pivots.ToArray(), slide, rock);
    }

    /// <summary>Whether a part rides on the springs: not the running gear, nor what spins by itself.</summary>
    private static bool Sprung(string name) => !(name.StartsWith("wheel", StringComparison.Ordinal)
        || name.StartsWith("track", StringComparison.Ordinal) || name.StartsWith("leg", StringComparison.Ordinal)
        || name.StartsWith("rotor", StringComparison.Ordinal) || name.StartsWith("propeller", StringComparison.Ordinal));

    private static Node3D Wrap(Node3D part)
    {
        var parent = part.GetParent();
        // An imported part is owned by the model's root, which it leaves for a moment: set aside and given back.
        var owner = part.Owner;
        part.Owner = null;
        var wrapper = new Node3D { Name = "Kick" + (string)part.Name };
        parent.RemoveChild(part);
        wrapper.AddChild(part);
        parent.AddChild(wrapper);
        if (owner != null) wrapper.Owner = part.Owner = owner;
        return wrapper;
    }

    /// <summary>A shot from muzzle <paramref name="muzzle"/> toward <paramref name="along"/>, in the world.</summary>
    public void Fire(int muzzle, Vector3 along)
    {
        Rest();
        _barrel = muzzle < _barrels.Length ? _barrels[muzzle] : null;
        _along = along;
    }

    /// <summary>Pose the parts <paramref name="since"/> seconds after the last shot.</summary>
    public void Pose(float since)
    {
        if (since >= Settle)
        {
            Rest();
            return;
        }
        float fade = 1 - since / Settle;
        float back = since < Rise ? since / Rise : Mathf.Exp(-(since - Rise) * 9) * fade;
        float tip = since < Rise ? since / Rise : Mathf.Exp(-(since - Rise) * 6) * Mathf.Cos((since - Rise) * 15) * fade;
        if (_barrel != null)
            _barrel.Position = ((Node3D)_barrel.GetParent()).GlobalBasis.Inverse() * (_along * (-_slide * back));
        var axis = _along.Cross(Vector3.Up);
        if (axis.LengthSquared() < 1e-6f) return;
        for (int i = 0; i < _body.Length; i++)
        {
            var parent = ((Node3D)_body[i].GetParent()).GlobalBasis.Orthonormalized();
            var turn = new Basis((parent.Inverse() * axis).Normalized(), _rock * tip);
            _body[i].Transform = new Transform3D(turn, _pivots[i] - turn * _pivots[i]);
        }
    }

    /// <summary>Put every part back.</summary>
    public void Rest()
    {
        if (_barrel != null) _barrel.Transform = Transform3D.Identity;
        foreach (var part in _body) part.Transform = Transform3D.Identity;
    }
}
