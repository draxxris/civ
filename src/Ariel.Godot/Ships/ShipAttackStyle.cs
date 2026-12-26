using Ariel.Content.Schema;
using Godot;

namespace Ariel.Client;

/// <summary>
/// One way a ship strikes (<see cref="ShipAttack"/>): how long a blow takes on screen, how hard it lands, and what it
/// throws. A new way of fighting is a new enum value and a new style here; no unit needs code of its own. How the ship
/// lies to its target follows from where its muzzles are (<see cref="ShipRig.Beam"/>).
/// </summary>
internal abstract class ShipAttackStyle
{
    private static readonly ShipAttackStyle None = new UnarmedStyle(), Arrows = new ArrowStyle(),
        Broadside = new BroadsideStyle(), Guns = new GunStyle(), Railgun = new RailgunStyle(), Torpedo = new TorpedoStyle();

    /// <summary>The style of <paramref name="attack"/>, or null when the model strikes by itself
    /// (<see cref="ShipAttack.Model"/>).</summary>
    public static ShipAttackStyle? For(ShipAttack attack) => attack switch
    {
        ShipAttack.Model => null,
        ShipAttack.Arrows => Arrows,
        ShipAttack.Broadside => Broadside,
        ShipAttack.Guns => Guns,
        ShipAttack.Railgun => Railgun,
        ShipAttack.Torpedo => Torpedo,
        _ => None,
    };

    /// <summary>Whether the ship has anything to strike with.</summary>
    public virtual bool Armed => true;
    /// <summary>Seconds one blow lasts.</summary>
    public abstract float Duration { get; }
    /// <summary>Seconds into the blow at which the target is struck.</summary>
    public abstract float HitAt { get; }
    /// <summary>How hard the blow rocks a ship, 1 for a gun's.</summary>
    public virtual float Impact => 1;

    /// <summary>Strike at <paramref name="target"/>, a point on the water, or in the air when <paramref name="airborne"/>.</summary>
    public virtual void Fire(ShipRig ship, Vector3 target, bool airborne, SeaEffects effects) { }

    /// <summary>A shot arriving: a column of water, or a burst where a flying unit is.</summary>
    private static void Arrive(SeaEffects effects, Vector3 at, float scale, float delay, bool airborne)
    {
        if (airborne) effects.Burst(at, scale, delay);
        else effects.Splash(at, scale, delay);
    }

    private sealed class UnarmedStyle : ShipAttackStyle
    {
        public override bool Armed => false;
        public override float Duration => 0;
        public override float HitAt => 0;
    }

    /// <summary>The archers of the near side loose a ragged volley that climbs and rains down on the target.</summary>
    private sealed class ArrowStyle : ShipAttackStyle
    {
        private const float Flight = 0.7f;

        public override float Duration => 1.2f;
        public override float HitAt => Flight + 0.08f;
        public override float Impact => 0.3f;

        public override void Fire(ShipRig ship, Vector3 target, bool airborne, SeaEffects effects)
        {
            var toTarget = target - ship.Position;
            float side = ship.SideOf(toTarget);
            var back = -new Vector3(toTarget.X, 0, toTarget.Z).Normalized();
            foreach (var muzzle in ship.Muzzles)
            {
                if (muzzle.Side * side < 0) continue;
                var at = muzzle.Node.GlobalPosition;
                for (int i = 0; i < 3; i++)
                {
                    float delay = effects.Range(0, 0.22f), flight = Flight * effects.Range(0.93f, 1.07f);
                    // One in three falls short, into open water: a splash inside the target's open deck reads as litter.
                    bool wide = i == 0 && !airborne;
                    var mark = target + (wide ? back * effects.Range(0.38f, 0.55f) + effects.Disc(0.1f) : effects.Disc(airborne ? 0.18f : 0.3f))
                        + Vector3.Up * 0.06f;
                    effects.Arrow(at + effects.Disc(0.03f), mark, flight, delay);
                    if (wide) effects.Splash(mark, 0.22f, delay + flight);
                }
            }
        }
    }

    /// <summary>The near side's guns go off in a ragged ripple, and the ship kicks and rolls away from them.</summary>
    private sealed class BroadsideStyle : ShipAttackStyle
    {
        public override float Duration => 1.1f;
        public override float HitAt => 0.55f;

        public override void Fire(ShipRig ship, Vector3 target, bool airborne, SeaEffects effects)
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
                Arrive(effects, target + effects.Disc(airborne ? 0.2f : 0.45f), 0.6f, 0.45f + effects.Range(0, 0.2f), airborne);
        }
    }

    /// <summary>Every gun that bears fires: the turrets trained on the target, and the fixed guns of the near side.</summary>
    private abstract class MountedStyle : ShipAttackStyle
    {
        public override void Fire(ShipRig ship, Vector3 target, bool airborne, SeaEffects effects)
        {
            var toTarget = target - ship.Position;
            float side = ship.SideOf(toTarget);
            var level = new Vector3(toTarget.X, 0, toTarget.Z).Normalized();
            int fired = 0;
            foreach (var muzzle in ship.Muzzles)
            {
                if (muzzle.Turret is { } turret)
                {
                    if (turret.Bears) Shoot(muzzle.Node.GlobalPosition, turret.Barrel(), target, airborne, turret.Index * 0.07f, effects);
                    else continue;
                }
                // Guns in the bows are aimed by the ship, so all of them bear.
                else if (ship.Beam > 0 && muzzle.Side * side < 0) continue;
                else Shoot(muzzle.Node.GlobalPosition, level, target, airborne, fired % 4 * 0.06f, effects);
                fired++;
            }
            ship.Recoil(side, 0.75f, 0.035f);
        }

        protected abstract void Shoot(Vector3 at, Vector3 along, Vector3 target, bool airborne, float delay, SeaEffects effects);
    }

    /// <summary>A hard flash, a little smoke, and a shell that arcs onto the target.</summary>
    private sealed class GunStyle : MountedStyle
    {
        private const float Flight = 0.5f;

        public override float Duration => 1.1f;
        public override float HitAt => Flight + 0.08f;

        protected override void Shoot(Vector3 at, Vector3 along, Vector3 target, bool airborne, float delay, SeaEffects effects)
        {
            effects.Flash(at + along * 0.04f, along, 0.2f, delay);
            effects.Puff(at + along * 0.08f, along * 0.45f, 0.05f, 0.17f, 0.8f, new Color(0.45f, 0.43f, 0.4f, 0.55f), delay);
            var mark = target + effects.Disc(airborne ? 0.2f : 0.55f);
            effects.Shell(at, mark, Flight, delay);
            Arrive(effects, mark, 0.85f, delay + Flight, airborne);
        }
    }

    /// <summary>A glow gathers at each mouth, then a rod crosses to the target in an instant: no powder, no smoke.</summary>
    private sealed class RailgunStyle : MountedStyle
    {
        private const float Charge = 0.5f, Flight = 0.1f;

        public override float Duration => 1.25f;
        public override float HitAt => Charge + Flight;

        protected override void Shoot(Vector3 at, Vector3 along, Vector3 target, bool airborne, float delay, SeaEffects effects)
        {
            var mouth = at + along * 0.02f;
            var mark = target + (airborne ? effects.Disc(0.1f) : effects.Disc(0.3f) + Vector3.Up * 0.12f);
            float shot = Charge + delay;
            effects.Charge(mouth, shot, 0);
            effects.Spark(mouth, 0.16f, shot);
            effects.Rod(mouth, mark, Flight, shot);
            effects.Spark(mark, 0.22f, shot + Flight);
            if (!airborne) effects.Splash(mark, 0.7f, shot + Flight);
        }
    }

    /// <summary>A pair of torpedoes runs from the bows, marked by the white water and bubbles above them, and bursts in a tall
    /// column.</summary>
    private sealed class TorpedoStyle : ShipAttackStyle
    {
        private const float Run = 0.9f;
        private const int Marks = 18;

        public override float Duration => 1.6f;
        public override float HitAt => Run + 0.08f;
        public override float Impact => 1.4f;

        public override void Fire(ShipRig ship, Vector3 target, bool airborne, SeaEffects effects)
        {
            var from = ship.Bow;
            // A torpedo cannot reach a flying unit: a missile leaves the bow instead, in the same time.
            if (airborne)
            {
                var launch = from + Vector3.Up * 0.12f;
                effects.Flash(launch, Vector3.Up, 0.16f, 0);
                effects.Shell(launch, target, Run, 0);
                effects.Trail(launch, target, Run, 0);
                effects.Burst(target, 1.4f, Run);
                return;
            }
            var across = ship.Across(1) * 0.05f;
            for (int i = 1; i < Marks; i++)
            {
                float f = (float)i / Marks, delay = f * Run;
                for (int side = -1; side <= 1; side += 2)
                {
                    var at = from.Lerp(target, f) + across * (side * (1 - f * 0.6f));
                    effects.Foam(at, 0.025f, 0.085f, 0.8f, 0.85f, delay);
                    effects.Bubble(at + effects.Disc(0.02f), delay);
                }
            }
            effects.Splash(target, 1.7f, Run);
            effects.Splash(target + effects.Disc(0.25f), 1.1f, Run + 0.08f);
            effects.Flash(target + Vector3.Up * 0.08f, Vector3.Up, 0.22f, Run);
        }
    }
}
