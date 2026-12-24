using Ariel.Content.Schema;
using Godot;

namespace Ariel.Client;

/// <summary>
/// One way a ship strikes (<see cref="ShipAttack"/>): how long a blow takes on screen, how the ship lies to its target,
/// and what it throws. A new way of fighting is a new enum value and a new style here; no unit needs code of its own.
/// </summary>
internal abstract class ShipAttackStyle
{
    private static readonly ShipAttackStyle Ram = new RamStyle(), Broadside = new BroadsideStyle(), Turrets = new TurretStyle();

    public static ShipAttackStyle For(ShipAttack attack) => attack switch
    {
        ShipAttack.Broadside => Broadside,
        ShipAttack.Turrets => Turrets,
        _ => Ram,
    };

    /// <summary>Seconds one blow lasts.</summary>
    public abstract float Duration { get; }
    /// <summary>Seconds into the blow at which the target is struck.</summary>
    public abstract float HitAt { get; }
    /// <summary>The angle off the bow, in radians, the ship brings its target to before firing.</summary>
    public virtual float Beam => 0;
    /// <summary>Whether the ship lunges at its target instead of firing.</summary>
    public virtual bool Lunges => false;

    /// <summary>Strike at <paramref name="target"/>, a point on the water.</summary>
    public virtual void Fire(ShipRig ship, Vector3 target, SeaEffects effects) { }

    private sealed class RamStyle : ShipAttackStyle
    {
        public override float Duration => 0.5f;
        public override float HitAt => 0.22f;
        public override bool Lunges => true;
    }

    /// <summary>The near side's guns go off in a ragged ripple, and the ship kicks and rolls away from them.</summary>
    private sealed class BroadsideStyle : ShipAttackStyle
    {
        public override float Duration => 1.1f;
        public override float HitAt => 0.55f;
        public override float Beam => Mathf.Pi / 2;

        public override void Fire(ShipRig ship, Vector3 target, SeaEffects effects)
        {
            var toTarget = target - ship.Position;
            float side = ship.SideOf(toTarget);
            var outward = ship.Across(side);
            foreach (var muzzle in ship.Muzzles)
            {
                if (muzzle.Side * side <= 0) continue;
                var at = muzzle.Node.GlobalPosition;
                float delay = effects.Range(0, 0.22f);
                effects.Flash(at + outward * 0.03f, outward, 0.17f, delay);
                effects.GunSmoke(at + outward * 0.05f, outward, delay);
            }
            ship.Recoil(side, 1.5f, 0.09f);
            for (int i = 0; i < 5; i++)
                effects.Splash(target + effects.Disc(0.45f), 0.6f, 0.45f + effects.Range(0, 0.2f));
        }
    }

    /// <summary>Every turret that bears fires: a hard flash, a little smoke, and shells that arc onto the target.</summary>
    private sealed class TurretStyle : ShipAttackStyle
    {
        private const float Flight = 0.5f;

        public override float Duration => 1.1f;
        public override float HitAt => Flight + 0.08f;
        public override float Beam => Mathf.Pi * 0.36f;

        public override void Fire(ShipRig ship, Vector3 target, SeaEffects effects)
        {
            var toTarget = target - ship.Position;
            foreach (var muzzle in ship.Muzzles)
            {
                if (muzzle.Turret is not { Bears: true } turret) continue;
                var at = muzzle.Node.GlobalPosition;
                var along = turret.Barrel();
                float delay = turret.Index * 0.07f;
                effects.Flash(at + along * 0.04f, along, 0.2f, delay);
                effects.Puff(at + along * 0.08f, along * 0.45f, 0.05f, 0.17f, 0.8f, new Color(0.45f, 0.43f, 0.4f, 0.55f), delay);
                var mark = target + effects.Disc(0.55f);
                effects.Shell(at, mark, Flight, delay);
                effects.Splash(mark, 0.85f, delay + Flight);
            }
            ship.Recoil(ship.SideOf(toTarget), 0.75f, 0.035f);
        }
    }
}
