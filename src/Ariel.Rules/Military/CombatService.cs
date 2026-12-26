using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Military;

internal sealed partial class CombatService : ICombatService
{
    public int? BestDefender(Simulation sim, int attackerId, Hex target)
    {
        var attacker = sim.State.UnitById(attackerId);
        int maxHp = MilitaryData.Constants(sim).MaxHitPoints, limit = MilitaryData.Definition(sim, attacker).CombatLimit;
        // The strongest current defence wins, the lowest id on a tie. Defence reads the attacker's ledger and never
        // writes it, so one collection serves every candidate.
        Ariel.Content.ModifierSink? attackerEffects = null;
        Unit? best = null; int bestStrength = 0;
        foreach (var u in sim.State.UnitsAt(target))
        {
            if (!EligibleDefender(sim, attacker, u) || maxHp - u.Health >= limit) continue;
            int strength = CombatCalculator.DefenseStrength(sim, attacker, u, attackerEffects ??= MilitaryData.Effects(sim, attacker)).Current;
            if (best is null || strength > bestStrength || strength == bestStrength && u.Id < best.Id) (best, bestStrength) = (u, strength);
        }
        return best?.Id;
    }
    /// <summary>Whether the unit can defend its plot against the attacker. Cargo at sea cannot (its transport defends),
    /// while cargo in a port city can; an embarked unit (<see cref="UnitCarriage.Embarked"/>) carries no transport and
    /// defends itself, unless an embark rule leaves it defenceless (<see cref="MilitaryData.HasCombatStrength"/>).</summary>
    internal static bool EligibleDefender(Simulation sim, Unit attacker, Unit unit) => MilitaryData.VisibleEnemy(sim, attacker.Owner, unit)
        && unit.Health > 0 && MilitaryData.Definition(sim, unit).Domain != "military:domain_air" && MilitaryData.HasCombatStrength(sim, unit)
        && !(MilitaryData.Read(sim, unit).TransportId is not null && sim.Content.Get<S.TerrainDef>(sim.State.PlotAt(unit.Position).Terrain).IsWater);
    public bool CanDefend(Simulation sim, int attacker, int defender) =>
        EligibleDefender(sim, sim.State.UnitById(attacker), sim.State.UnitById(defender));
    public void AwardExperience(Simulation sim, int winner, int opponent, Hex plot, int amount) =>
        Experience(sim, sim.State.UnitById(winner), sim.State.UnitById(opponent), plot, amount);
    public CombatPreview Preview(Simulation sim, int attacker, int defender) => CombatCalculator.Calculate(sim, sim.State.UnitById(attacker), sim.State.UnitById(defender));
    public IReadOnlyList<CombatReport> History(Simulation sim) => sim.State.Extensions.Get<MilitaryGameState>(sim.Content)?.Combats.AsReadOnly() ?? (IReadOnlyList<CombatReport>)[];
    public CombatReport Resolve(Simulation sim, int attackerId, int defenderId)
    {
        var a = sim.State.UnitById(attackerId); var d = sim.State.UnitById(defenderId);
        ValidateCombat(sim, a, d);
        var (attackerType, attackerOwner, attackerHex) = (a.Type, a.Owner, a.Position); // Read before any unit is removed.
        var (defenderType, defenderOwner, defenderHex) = (d.Type, d.Owner, d.Position);
        var preview = Preview(sim, attackerId, defenderId);
        var collateral = Collateral(sim, a, d);
        var (outcome, rounds) = Fight(sim, a, d, preview);
        var flanking = outcome is CombatOutcome.AttackerWon or CombatOutcome.Withdrawn
            && sim.State.CityAt(defenderHex) is null ? Flanking(sim, a, d, defenderHex, preview) : [];
        Finish(sim, a, d, defenderHex, preview, outcome);
        bool loserDied = outcome is CombatOutcome.AttackerWon or CombatOutcome.DefenderWon;
        var history = HistoryState(sim);
        var report = new CombatReport(sim.State.Turn, a.Id, d.Id, outcome, rounds, collateral,
            attackerType, attackerOwner, attackerHex, defenderType, defenderOwner, defenderHex, loserDied, flanking, history.NextCombatId++);
        history.Combats.Add(report);
        int winner = outcome == CombatOutcome.DefenderWon ? d.Id : a.Id;
        sim.Events.Publish(new CombatResolved(a.Id, d.Id, winner, outcome == CombatOutcome.DefenderWon ? a.Owner : d.Owner, report));
        MilitaryData.Sight(sim);
        return report;
    }
    private static (CombatOutcome Outcome, IReadOnlyList<CombatRound> Rounds) Fight(Simulation sim, Unit a, Unit d, CombatPreview preview)
    {
        int netFirst = preview.AttackerFirstStrikes + Chance(sim, preview.AttackerChanceFirstStrikes)
            - preview.DefenderFirstStrikes - Chance(sim, preview.DefenderChanceFirstStrikes);
        int firstA = Math.Max(0, netFirst), firstD = Math.Max(0, -netFirst), closeCombatRound = 0;
        var rounds = new List<CombatRound>();
        CombatOutcome? outcome = null;
        while (outcome is null)
        {
            if (firstA == 0 && firstD == 0) closeCombatRound++;
            bool defenderHit = sim.Rng.Next(preview.DieSides) < preview.DefenderRoundOdds;
            if (defenderHit && firstA == 0) outcome = HitAttacker(sim, a, preview);
            if (!defenderHit && firstD == 0) outcome = HitDefender(sim, a, d, preview, closeCombatRound);
            rounds.Add(new(rounds.Count + 1, a.Health, d.Health, firstA > 0 || firstD > 0));
            firstA = Math.Max(0, firstA - 1); firstD = Math.Max(0, firstD - 1);
        }
        return (outcome.Value, rounds.AsReadOnly());
    }
    private static void ValidateCombat(Simulation sim, Unit a, Unit d)
    {
        if (a.MovesLeft <= 0 || a.Health <= 0) throw new InvalidOperationException("Attacker cannot act");
        if (!EligibleDefender(sim, a, d)) throw new InvalidOperationException("Invalid defender");
        var movement = sim.Rules().Movement;
        var error = movement.CanEnter(sim, a.Id, sim.State.Grid.TileAt(a.Position), sim.State.Grid.TileAt(d.Position), true);
        if (error is not null) throw new InvalidOperationException(error);
        if (MilitaryData.Constants(sim).MaxHitPoints - d.Health >= MilitaryData.Definition(sim, a).CombatLimit)
            throw new InvalidOperationException("Defender is already at combat limit");
    }
    private static int Chance(Simulation sim, int chance) => chance == 0 ? 0 : sim.Rng.Next(chance + 1);
    private static CombatOutcome? HitAttacker(Simulation sim, Unit a, CombatPreview preview)
    {
        if (a.Health <= preview.DamageToAttacker && sim.Rng.Next(100) < preview.WithdrawalPercent) return CombatOutcome.Withdrawn;
        a.Health = Math.Max(0, a.Health - preview.DamageToAttacker);
        return a.Health == 0 ? CombatOutcome.DefenderWon : null;
    }
    private static CombatOutcome? HitDefender(Simulation sim, Unit a, Unit d, CombatPreview preview, int closeCombatRound)
    {
        int maximum = MilitaryData.Constants(sim).MaxHitPoints;
        if (Math.Min(maximum, maximum - d.Health + preview.DamageToDefender) > preview.CombatLimit)
        {
            d.Health = maximum - preview.CombatLimit;
            return CombatOutcome.LimitedDamage;
        }
        if (TryDefenderWithdrawal(sim, a, d, preview, closeCombatRound)) return CombatOutcome.DefenderWithdrawn;
        d.Health = Math.Max(0, d.Health - preview.DamageToDefender);
        return d.Health == 0 ? CombatOutcome.AttackerWon : null;
    }
    private static void Finish(Simulation sim, Unit a, Unit d, Hex combatPlot, CombatPreview preview, CombatOutcome outcome)
    {
        var state = MilitaryData.Edit(sim, a);
        state.Attacked = true; state.Moved = true; state.BreakActivity();
        sim.Rules().WorkerBuilds?.Cancel(sim, a.Owner, a.Id);
        int cost = sim.Rules().Movement.StepCost(sim, a.Id, sim.State.Grid.TileAt(a.Position), sim.State.Grid.TileAt(combatPlot));
        a.MovesLeft = Math.Max(0, a.MovesLeft - Math.Max(cost, MilitaryData.Constants(sim).MoveDenominator));
        if (outcome == CombatOutcome.DefenderWithdrawn)
        {
            Experience(sim, a, d, combatPlot, VictoryExperience(sim, a, d, preview));
            Experience(sim, d, a, combatPlot, MilitaryData.Raw(sim, "EXPERIENCE_FROM_WITHDRAWL", 1));
            return;
        }
        if (outcome == CombatOutcome.Withdrawn || outcome == CombatOutcome.LimitedDamage)
        {
            Experience(sim, a, d, d.Position, MilitaryData.Raw(sim, "EXPERIENCE_FROM_WITHDRAWL", 3));
            return;
        }
        AwardVictory(sim, a, d, d.Position, preview, outcome);
    }
    private static void AwardVictory(Simulation sim, Unit a, Unit d, Hex combatPlot, CombatPreview preview, CombatOutcome outcome)
    {
        bool attackWon = outcome == CombatOutcome.AttackerWon;
        var winner = attackWon ? a : d; var loser = attackWon ? d : a;
        int experience = VictoryExperience(sim, a, d, preview, attackWon);
        Experience(sim, winner, loser, combatPlot, experience);
        if (PlayerRules.IsHandicapFoe(sim, loser.Owner)) MilitaryData.EditPlayer(sim, winner.Owner).WinsAgainstBarbarians++;
        MilitaryData.RemoveUnit(sim, loser.Id);
        if (MilitaryData.Definition(sim, a).Suicide && sim.State.FindUnit(a.Id) is not null) MilitaryData.RemoveUnit(sim, a.Id);
    }
    private static int VictoryExperience(Simulation sim, Unit a, Unit d, CombatPreview preview, bool attackWon = true)
    {
        var constants = MilitaryData.Constants(sim);
        int baseExperience = attackWon ? MilitaryData.Definition(sim, d).AttackExperience : MilitaryData.Definition(sim, a).DefenseExperience;
        int loserStrength = attackWon ? preview.DefenseStrength.Current : preview.AttackStrength.Current;
        int winnerStrength = attackWon ? preview.AttackStrength.Current : preview.DefenseStrength.Current;
        return Math.Clamp(baseExperience * loserStrength / Math.Max(1, winnerStrength), constants.MinExperiencePerCombat, constants.MaxExperiencePerCombat);
    }
    private static bool TryDefenderWithdrawal(Simulation sim, Unit a, Unit d, CombatPreview preview, int closeCombatRound)
    {
        if (closeCombatRound <= 1 || MilitaryData.Definition(sim, a).Suicide || d.Health > preview.DamageToDefender) return false;
        int withdrawal = Math.Clamp(MilitaryData.Definition(sim, d).WithdrawalPercent
            + MilitaryData.Effect(MilitaryData.Effects(sim, d), "withdrawal"), 0, 100);
        if (withdrawal == 0 || FindSafeRetreatHex(sim, d, a) is not { } retreat || sim.Rng.Next(100) >= withdrawal) return false;
        d.Health = 1;
        MilitaryData.MoveUnit(sim, d.Id, retreat);
        var state = MilitaryData.Edit(sim, d);
        state.Moved = true; state.BreakActivity();
        sim.Rules().WorkerBuilds?.Cancel(sim, d.Owner, d.Id);
        return true;
    }
    private static Hex? FindSafeRetreatHex(Simulation sim, Unit defender, Unit attacker)
    {
        var movement = sim.Rules().Movement;
        var origin = sim.State.Grid.TileAt(defender.Position);
        foreach (var tile in sim.State.Grid.Neighbors(origin).OrderBy(t => t.Value))
        {
            var hex = sim.State.Grid.HexOf(tile);
            if (hex == attacker.Position || movement.CanEnter(sim, defender.Id, origin, tile) is not null) continue;
            if (sim.State.Grid.Range(tile, 1).SelectMany(t => sim.State.UnitsAt(sim.State.Grid.HexOf(t)))
                .Any(u => MilitaryData.Enemy(sim, defender.Owner, u.Owner))) continue;
            return hex;
        }
        return null;
    }
    internal static void Experience(Simulation sim, Unit winner, Unit opponent, Hex combatPlot, int amount)
    {
        int cap = int.MaxValue;
        if (PlayerRules.IsHandicapFoe(sim, opponent.Owner)) cap = MilitaryData.Raw(sim, "BARBARIAN_MAX_XP_VALUE", 40);
        if (MilitaryData.Definition(sim, opponent).Animal) cap = MilitaryData.Raw(sim, "ANIMAL_MAX_XP_VALUE", 20);
        var state = MilitaryData.Edit(sim, winner);
        int change = amount * 100;
        var effects = MilitaryData.Effects(sim, winner);
        if (sim.State.PlotAt(combatPlot).Owner == winner.Owner)
            change += change * MilitaryData.Effect(effects, "experience_in_borders_percent") / 100;
        int percent = MilitaryData.Effect(effects, "experience_percent");
        change = change * Math.Max(0, 100 + percent) / 100;
        long previous = winner.Experience * 100L + state.ExperienceRemainder;
        long next = previous < cap * 100L ? Math.Min(cap * 100L, previous + change) : previous;
        winner.Experience = (int)(next / 100); state.ExperienceRemainder = (int)(next % 100);
        if (!PlayerRules.IsHandicapFoe(sim, opponent.Owner)) AwardGeneralPoints(sim, winner, opponent, combatPlot, amount);
    }
    private static void AwardGeneralPoints(Simulation sim, Unit winner, Unit opponent, Hex combatPlot, int amount)
    {
        var ledger = Ariel.Content.ModifierSink.Collect(new(sim, Ariel.Content.ModifierScope.Player, winner.Owner)).Ledger;
        long percent = 100 + ledger.Total("military:general_rate_percent");
        if (sim.State.PlotAt(combatPlot).Owner == winner.Owner) percent += ledger.Total("military:domestic_general_rate_percent");
        MilitaryData.EditPlayer(sim, winner.Owner).GeneralPoints += amount * Math.Max(0, percent) / 100;
        sim.Rules().CombatLeaders?.Emerge(sim, winner);
    }
    internal static IReadOnlyList<CollateralHit> Collateral(Simulation sim, Unit a, Unit primary)
    {
        var def = MilitaryData.Definition(sim, a);
        int extra = MilitaryData.Effect(MilitaryData.Effects(sim, a), "collateral_percent");
        int strength = (def.Domain == "military:domain_air" ? def.AirCombat : def.Strength) * def.CollateralDamage / 100;
        if (strength == 0 && extra == 0) return [];
        var targets = sim.State.UnitsAt(primary.Position).Where(u => u.Id != primary.Id && EligibleDefender(sim, a, u))
            .Select(u => (Unit: u, Score: u.Health * (1 + sim.Rng.Next(10000))))
            .OrderByDescending(t => t.Score).ThenBy(t => t.Unit.Id).Take(def.CollateralDamageMaxUnits).ToArray();
        var hits = new List<CollateralHit>();
        foreach (var target in targets)
        {
            int damage = CollateralDamage(sim, a, target.Unit, strength, extra);
            target.Unit.Health -= damage;
            if (damage > 0) hits.Add(new(target.Unit.Id, damage));
        }
        return hits.AsReadOnly();
    }
    private static IReadOnlyList<CollateralHit> Flanking(Simulation sim, Unit a, Unit primary, Hex plot, CombatPreview preview)
    {
        var def = MilitaryData.Definition(sim, a);
        var candidates = new List<(Unit Unit, int Damage)>();
        foreach (var target in sim.State.UnitsAt(plot).Where(u => u.Id != primary.Id && EligibleDefender(sim, a, u)).OrderBy(u => u.Id))
        {
            int strength = def.FlankingStrikes.GetValueOrDefault(MilitaryData.Definition(sim, target).DefaultUnit);
            if (strength <= 0 || sim.Rng.Next(preview.DieSides) < preview.DefenderRoundOdds * (100 - preview.WithdrawalPercent) / 100) continue;
            int maximum = MilitaryData.Constants(sim).MaxHitPoints;
            int limit = def.CollateralDamageLimit > 0 ? def.CollateralDamageLimit : maximum;
            int damage = Math.Max(0, Math.Min(strength * preview.DamageToDefender / 100, limit - (maximum - target.Health)));
            if (damage > 0) candidates.Add((target, damage));
        }
        var hits = new List<CollateralHit>();
        int count = def.CollateralDamageMaxUnits > 0 ? Math.Min(def.CollateralDamageMaxUnits, candidates.Count) : candidates.Count;
        for (int i = 0; i < count; i++)
        {
            int index = sim.Rng.Next(candidates.Count);
            var (target, damage) = candidates[index];
            candidates.RemoveAt(index);
            target.Health = Math.Max(0, target.Health - damage);
            if (target.Health == 0) MilitaryData.RemoveUnit(sim, target.Id);
            hits.Add(new(target.Id, damage));
        }
        return hits.AsReadOnly();
    }
    private static int CollateralDamage(Simulation sim, Unit a, Unit target, int strength, int extra)
    {
        var ad = MilitaryData.Definition(sim, a); var td = MilitaryData.Definition(sim, target);
        if (td.CollateralImmuneCombatTypes.GetValueOrDefault(ad.CombatType ?? "") != 0) return 0;
        int factor = (strength + td.Strength + 1) / 2;
        int damage = MilitaryData.Constants(sim).CollateralCombatDamage * (strength + factor) / Math.Max(1, td.Strength + factor);
        damage *= 100 + extra;
        damage = damage * Math.Max(0, 100 - MilitaryData.Effect(MilitaryData.Effects(sim, target), "collateral_protection")) / 100;
        damage = Math.Max(0, damage / 100);
        if (ad.Domain == "military:domain_air" && sim.State.CityAt(target.Position) is { } city)
            damage = damage * Math.Max(0, 100 + MilitaryData.Buildings(sim, city).Sum(b => b.AirModifier)) / 100;
        int cap = Math.Min(ad.CollateralDamageLimit, ad.CollateralDamageLimit * (strength + factor) / Math.Max(1, td.Strength + factor));
        int current = MilitaryData.Constants(sim).MaxHitPoints - target.Health;
        return Math.Max(0, Math.Min(damage, cap - current));
    }
    internal static MilitaryGameState HistoryState(Simulation sim)
    {
        var state = sim.State.Extensions.Get<MilitaryGameState>(sim.Content);
        if (state is not null) return state;
        state = new(); sim.State.Extensions.Set(sim.Content, state); return state;
    }
}
