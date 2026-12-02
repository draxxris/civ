using Ariel.Game;

namespace Ariel.Mods.AirCombat;

/// <summary>Interception of air strikes and bombing: an enemy fighter on intercept or a ground interceptor in range
/// may stop the mission and fight it for up to five rounds.</summary>
internal sealed partial class AirMissionService
{
    private AirMissionReport? TryIntercept(Simulation sim, Unit unit, Hex target, AirMissionReport report)
    {
        int evasion = Math.Clamp(AirRules(sim.Content, unit.Type).EvasionPercent + sim.Rules().Units.Effect(sim, unit.Id, "evasion"), 0, 100);
        if (sim.Rng.Next(100) < evasion) return null;
        var interceptor = BestInterceptor(sim, unit, target);
        if (interceptor is null || sim.Rng.Next(100) >= InterceptionProbability(sim, interceptor.Id)) return null;
        return ResolveInterception(sim, unit, interceptor, target, report);
    }

    private Unit? BestInterceptor(Simulation sim, Unit unit, Hex target) => sim.State.Units
        .Where(u => CanIntercept(sim, unit, u, target))
        .OrderByDescending(u => InterceptionProbability(sim, u.Id)).ThenBy(u => u.Id).FirstOrDefault();

    private bool CanIntercept(Simulation sim, Unit attacker, Unit candidate, Hex target)
    {
        if (candidate.Health <= 0 || !Enemy(sim, attacker.Owner, candidate.Owner)) return false;
        if (InterceptionProbability(sim, candidate.Id) <= 0) return false;
        var state = Read(sim, candidate);
        if (state.InterceptedThisTurn) return false;
        if (Definition(sim, candidate).Domain == AirDomain)
        {
            if (state.Moved || state.Activity != UnitActivity.Intercept) return false;
        }
        // Ground interceptors fire only from where they stand at home: not as cargo, and not afloat on their own.
        else if (state.TransportId is not null
            || sim.Rules().EmbarkRules.Count > 0 && sim.Rules().Units.Carriage(sim, candidate.Id) == UnitCarriage.Embarked) return false;
        return sim.State.Grid.Distance(candidate.Position, target) <= AirRange(sim, candidate.Id);
    }

    // Five-round interception uses probability-based damage. Ground interceptors take no return fire.
    private AirMissionReport ResolveInterception(Simulation sim, Unit unit, Unit interceptor, Hex target, AirMissionReport report)
    {
        int attackerHealth = unit.Health, interceptorHealth = interceptor.Health;
        int ourStrength = InterceptionStrength(sim, unit), theirStrength = InterceptionStrength(sim, interceptor);
        int odds = 100 * ourStrength / Math.Max(1, ourStrength + theirStrength);
        int maximumDamage = Raw(sim, "MAX_INTERCEPTION_DAMAGE", 50);
        int damageToAttacker = InterceptionProbability(sim, interceptor.Id) * maximumDamage / 100;
        int damageToInterceptor = Math.Max(Raw(sim, "MIN_INTERCEPTION_DAMAGE", 10), InterceptionProbability(sim, unit.Id) * maximumDamage / 100);
        bool airInterceptor = Definition(sim, interceptor).Domain == AirDomain;
        int rounds = Raw(sim, "INTERCEPTION_MAX_ROUNDS", 5);
        for (int round = 0; round < rounds; round++)
        {
            if (sim.Rng.Next(100) < odds)
            {
                if (airInterceptor) interceptor.Health = Math.Max(0, interceptor.Health - damageToInterceptor);
            }
            else unit.Health = Math.Max(0, unit.Health - damageToAttacker);
            if (unit.Health <= 0 || interceptor.Health <= 0) break;
        }
        if (!airInterceptor) Edit(sim, interceptor).InterceptedThisTurn = true;
        AwardInterceptionExperience(sim, unit, interceptor, target, ourStrength, theirStrength, attackerHealth, interceptorHealth);
        if (unit.Health <= 0) sim.Rules().Units.Destroy(sim, unit.Id);
        if (interceptor.Health <= 0) sim.Rules().Units.Destroy(sim, interceptor.Id);
        return report with { Interceptor = interceptor.Id, AttackerDamage = attackerHealth - unit.Health, InterceptorDamage = interceptorHealth - interceptor.Health };
    }

    private static int InterceptionStrength(Simulation sim, Unit unit)
    {
        var def = Definition(sim, unit);
        int strength = def.Domain == AirDomain ? def.AirCombat : def.Strength;
        int modifier = sim.Rules().Units.Effect(sim, unit.Id, "combat_percent");
        int maximum = modifier >= 0 ? strength * (100 + modifier) : strength * 10000 / (100 - modifier);
        return Math.Max(1, maximum * unit.Health / Constants(sim).MaxHitPoints);
    }

    private static void AwardInterceptionExperience(Simulation sim, Unit unit, Unit interceptor, Hex target,
        int ourStrength, int theirStrength, int attackerHealth, int interceptorHealth)
    {
        var combat = sim.Rules().Combat;
        if (unit.Health <= 0)
        {
            int amount = Definition(sim, unit).AttackExperience * ourStrength / Math.Max(1, theirStrength);
            combat.AwardExperience(sim, interceptor.Id, unit.Id, target, ClampExperience(sim, amount));
        }
        else if (interceptor.Health <= 0)
        {
            int amount = Definition(sim, interceptor).DefenseExperience * theirStrength / Math.Max(1, ourStrength);
            combat.AwardExperience(sim, unit.Id, interceptor.Id, target, ClampExperience(sim, amount));
        }
        else if (unit.Health < attackerHealth)
            combat.AwardExperience(sim, interceptor.Id, unit.Id, target, Raw(sim, "EXPERIENCE_FROM_WITHDRAWL", 1));
        else if (interceptor.Health < interceptorHealth)
            combat.AwardExperience(sim, unit.Id, interceptor.Id, target, Raw(sim, "EXPERIENCE_FROM_WITHDRAWL", 1));
    }

    private static int ClampExperience(Simulation sim, int amount) => Math.Clamp(amount,
        Constants(sim).MinExperiencePerCombat, Constants(sim).MaxExperiencePerCombat);
}
