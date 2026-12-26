using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Military;

internal sealed partial class UnitService(MovementService movement) : IUnitService, IUnitSupportService
{
    public int Effect(Simulation sim, int unit, string effect) =>
        MilitaryData.Effect(MilitaryData.Effects(sim, sim.State.UnitById(unit)), effect);

    public void SpendAttack(Simulation sim, int unit, int moves)
    {
        var target = sim.State.UnitById(unit);
        var state = MilitaryData.Edit(sim, target);
        state.Attacked = true; state.Moved = true; state.BreakActivity();
        sim.Rules().WorkerBuilds?.Cancel(sim, target.Owner, target.Id);
        target.MovesLeft = Math.Max(0, target.MovesLeft - moves);
    }

    public int MaximumMoves(Simulation sim, int unit)
    {
        var u = sim.State.UnitById(unit);
        return MovementService.BaseMoves(sim, u, MilitaryData.Definition(sim, u), MilitaryData.Effects(sim, u)) * MilitaryData.Constants(sim).MoveDenominator;
    }
    public int ExperienceNeeded(Simulation sim, int unit)
    {
        var u = sim.State.UnitById(unit);
        int level = MilitaryData.Read(sim, u).Level;
        int percent = MilitaryData.Effect(MilitaryData.Effects(sim, u), "level_experience_percent");
        int threshold = level * level + 1;
        return Math.Max(0, threshold + (threshold * percent + 99) / 100);
    }
    public int HealRate(Simulation sim, int unit) => UnitHealing.Rate(sim, sim.State.UnitById(unit));
    public long UpgradePrice(Simulation sim, int unit, string target) => UnitUpgrades.Price(sim, sim.State.UnitById(unit), sim.Content.Get<S.UnitDef>(target));
    public bool MayUpgrade(Simulation sim, int unit, string target) => UnitUpgrades.MayUpgrade(sim, sim.State.UnitById(unit), target);
    public string? Validate(Simulation sim, int player, int unitId, UnitAction action, string argument)
    {
        var unit = sim.State.FindUnit(unitId);
        if (unit is null || unit.Owner != player) return "Not your unit";
        return action switch {
            UnitAction.Promote => ValidatePromotion(sim, unit, argument, explain: true),
            UnitAction.Activity => ValidateActivity(sim, unit, argument),
            UnitAction.Pillage => ValidatePillage(sim, unit),
            UnitAction.Upgrade => UnitUpgrades.Validate(sim, unit, argument),
            UnitAction.Disband => null,
            _ => "Unknown unit action",
        };
    }
    public bool CanPromote(Simulation sim, int player, int unitId, string promotion) =>
        sim.State.FindUnit(unitId) is { } unit && unit.Owner == player && ValidatePromotion(sim, unit, promotion, explain: false) is null;
    /// <summary>Why the unit may not take the promotion, or null. Without <paramref name="explain"/> a refusal by the
    /// promotion's requirements is only marked, not explained.</summary>
    private string? ValidatePromotion(Simulation sim, Unit unit, string id, bool explain)
    {
        if (!sim.Content.TryGet<S.PromotionDef>(id, out var promotion)) return "Unknown promotion";
        if (unit.Promotions.Contains(id)) return "Promotion already held";
        if (unit.MovesLeft <= 0) return "Unit has no movement left";
        if (unit.Experience < ExperienceNeeded(sim, unit.Id)) return "Not enough experience";
        return PromotionEligibility(sim, unit, promotion, explain);
    }
    private static string? PromotionEligibility(Simulation sim, Unit unit, S.PromotionDef promotion, bool explain)
    {
        string? type = MilitaryData.Definition(sim, unit).CombatType;
        if (type is null || !promotion.CombatTypes.GetValueOrDefault(type)) return "Promotion not allowed for this combat type";
        if (promotion.Leader && MilitaryData.Read(sim, unit).AttachedLeaderUnitType is null) return "Requires an attached leader";
        if (promotion.ObsoleteTech is { } obsolete && sim.KnowsTech(unit.Owner, obsolete)) return "Promotion is obsolete";
        var context = new Ariel.Content.RequirementContext(sim, unit.Owner, Unit: unit, Plot: sim.State.Grid.TileAt(unit.Position));
        if (!explain) return sim.Content.Requirements.Passes(promotion.Requirements, context) ? null : "Promotion requirements are not met";
        var result = sim.Content.Requirements.Evaluate(promotion.Requirements, context);
        return result.Success ? null : string.Join("; ", result.Failures.Select(f => f.Explanation));
    }
    private static string? ValidateActivity(Simulation sim, Unit unit, string argument)
    {
        if (MilitaryData.Read(sim, unit).TransportId is not null) return "Cargo units cannot change activity";
        if (!Enum.TryParse<UnitActivity>(argument, out var activity) || !Enum.IsDefined(activity)) return "Unknown activity";
        if (activity == UnitActivity.Blockade)
            return unit.MovesLeft <= 0 ? "No moves left" : NavalBlockades.PositionError(sim, unit);
        if (activity == UnitActivity.Fortify && !CombatCalculator.Fortifiable(MilitaryData.Definition(sim, unit))) return "Unit cannot fortify";
        if (activity == UnitActivity.Fortify && MilitaryData.Carriage(sim, unit) == UnitCarriage.Embarked) return "Embarked units cannot fortify";
        return activity == UnitActivity.Intercept ? ValidateIntercept(sim, unit) : null;
    }
    private static string? ValidateIntercept(Simulation sim, Unit unit)
    {
        if (sim.Rules().AirOperations is not { } air || air.InterceptionProbability(sim, unit.Id) <= 0) return "Unit cannot intercept";
        return MilitaryData.Definition(sim, unit).Domain == "military:domain_air" && MilitaryData.Read(sim, unit).Moved ? "Aircraft has moved" : null;
    }
    private static string? ValidatePillage(Simulation sim, Unit unit)
    {
        var def = MilitaryData.Definition(sim, unit); var plot = sim.State.PlotAt(unit.Position);
        if (!def.Pillage) return "Unit cannot pillage";
        if (unit.MovesLeft <= 0) return "No moves left";
        if (MilitaryData.Read(sim, unit).TransportId is not null) return "Loaded cargo cannot pillage";
        if (sim.State.CityAt(unit.Position) is not null) return "Cannot pillage a city";
        return ValidatePillagePlot(sim, unit, def, plot);
    }
    private static string? ValidatePillagePlot(Simulation sim, Unit unit, S.UnitDef unitDef, Plot plot)
    {
        if (!ValidPillageDomain(sim, unitDef, plot)) return "Invalid domain for pillaging";
        if (plot.Improvement is null && plot.Route is null) return "Nothing to pillage";
        if (sim.Rules().PlotClearance.Refusal(sim, sim.State.Grid.TileAt(unit.Position), PillagedPart(plot)) is { } refusal) return refusal;
        if (plot.Owner is { } owner && !MilitaryData.Enemy(sim, unit.Owner, owner) && owner != unit.Owner) return "Cannot pillage at peace";
        return null;
    }
    private static bool ValidPillageDomain(Simulation sim, S.UnitDef unit, Plot plot)
    {
        if (unit.Domain == "military:domain_air") return false;
        if (unit.CanMoveAllTerrain) return true;
        bool water = sim.Content.Get<S.TerrainDef>(plot.Terrain).IsWater;
        return unit.Domain switch
        {
            "military:domain_land" => !water,
            "military:domain_sea" => water,
            "military:domain_immobile" => !water,
            _ => false,
        };
    }
    public void Execute(Simulation sim, int unitId, UnitAction action, string argument)
    {
        var unit = sim.State.UnitById(unitId);
        switch (action)
        {
            case UnitAction.Promote: Promote(sim, unit, argument); break;
            case UnitAction.Activity: SetActivity(sim, unit, Enum.Parse<UnitActivity>(argument)); break;
            case UnitAction.Pillage: Pillage(sim, unit); break;
            case UnitAction.Upgrade: UnitUpgrades.Apply(sim, unit, argument); break;
            case UnitAction.Disband: MilitaryData.RemoveUnit(sim, unitId); MilitaryData.Sight(sim); break;
        }
    }
    private static void SetActivity(Simulation sim, Unit unit, UnitActivity activity)
    {
        var state = MilitaryData.Edit(sim, unit);
        // A blockade's start or end changes what kept readers see of units (UnitStateDomains.Units).
        if (activity == UnitActivity.Blockade || state.Activity == UnitActivity.Blockade) sim.WidenWriteWindow();
        sim.Rules().WorkerBuilds?.Cancel(sim, unit.Owner, unit.Id);
        state.EnterPosture(activity);
        if (activity == UnitActivity.Blockade) { unit.MovesLeft = 0; state.Moved = true; }
    }
    private static void Promote(Simulation sim, Unit unit, string id)
    {
        unit.Promotions.Add(id); MilitaryData.Edit(sim, unit).Level++;
        int maximum = MilitaryData.Constants(sim).MaxHitPoints;
        unit.Health += (maximum - unit.Health) / 2;
        MilitaryData.Sight(sim);
    }
    private static void Pillage(Simulation sim, Unit unit)
    {
        var plot = sim.State.PlotAt(unit.Position);
        var tile = sim.State.Grid.TileAt(unit.Position);
        int gold = 0;
        if (plot.Improvement is { } id && (plot.Owner is not { } owner || sim.TeamOf(owner).Id != sim.TeamOf(unit.Owner).Id))
        {
            gold = PillageGold(sim, unit, sim.Content.Get<S.ImprovementDef>(id));
            sim.State.PlayerById(unit.Owner).Treasury += gold;
        }
        var removal = sim.Rules().PlotClearance.Remove(sim, tile, PillagedPart(plot));
        unit.MovesLeft = Math.Max(0, unit.MovesLeft - MilitaryData.Constants(sim).MoveDenominator);
        var state = MilitaryData.Edit(sim, unit); state.Moved = true; state.BreakActivity();
        sim.Rules().WorkerBuilds?.Cancel(sim, unit.Owner, unit.Id);
        sim.Events.Publish(Dismantles(plot, unit)
            ? new PlotDismantled(unit.Id, unit.Owner, tile, removal.Improvement, removal.Replacement, removal.Route)
            : new PlotPillaged(unit.Id, unit.Owner, tile, removal.Improvement, removal.Replacement, removal.Route, gold));
        if (removal.ActedAsCity) MilitaryData.Sight(sim);
    }
    /// <summary>Whether pillage here is a dismantling: the plot is the unit owner's own, so it pays nothing.</summary>
    internal static bool Dismantles(Plot plot, Unit unit) => plot.Owner == unit.Owner;
    /// <summary>Pillage takes a plot's improvement before its route.</summary>
    private static PlotPart PillagedPart(Plot plot) => plot.Improvement is null ? PlotPart.Route : PlotPart.Improvement;
    private static int PillageGold(Simulation sim, Unit unit, S.ImprovementDef improvement)
    {
        if (improvement.PillageGold <= 0) return 0;
        int gold = sim.Rng.Next(improvement.PillageGold) + sim.Rng.Next(improvement.PillageGold);
        return gold + gold * MilitaryData.Effect(MilitaryData.Effects(sim, unit), "pillage_percent") / 100;
    }
    public void Initialize(Simulation sim, int unitId)
    {
        var unit = sim.State.UnitById(unitId);
        if (unit.Extensions.Get<MilitaryUnitState>(sim.Content) is not null) return;
        // Initial experience is outside the unit domain a refresh declares.
        sim.WidenWriteWindow();
        var state = MilitaryData.Edit(sim, unit); state.CreatedTurn = sim.State.Turn;
        foreach (var promotion in MilitaryData.Definition(sim, unit).FreePromotions.Where(p => p.Value).OrderBy(p => p.Key, StringComparer.Ordinal)) unit.Promotions.Add(promotion.Key);
        var effects = MilitaryData.Effects(sim, unit);
        foreach (var promotion in sim.Content.Get<S.PromotionDef>().All)
            if (MilitaryData.Effect(effects, "free_promotion:" + promotion.Id) > 0) unit.Promotions.Add(promotion.Id);
        unit.Experience += Math.Max(0, MilitaryData.Effect(effects, "initial_experience"));
        unit.MovesLeft = MaximumMoves(sim, unitId);
    }
    public Unit Create(Simulation sim, int owner, string type, Hex position, Action<Unit>? prepare = null)
    {
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = owner, Type = type, Position = position };
        sim.State.AddUnit(unit);
        Initialize(sim, unit.Id);
        prepare?.Invoke(unit);
        // Sight first, so contact discovery and every subscriber see the new unit's sight.
        MilitaryData.Sight(sim);
        sim.Events.Publish(new UnitCreated(unit.Id, owner, type, position));
        return unit;
    }
    public UnitSupportCount Count(Simulation sim, int player)
    {
        int total = 0, military = 0, outside = 0;
        var units = sim.State.Units;
        for (int i = 0; i < units.Count; i++)
        {
            var u = units[i];
            if (u.Owner != player) continue;
            total++;
            if (MilitaryData.Definition(sim, u).MilitarySupport) military++;
            if (!MilitaryData.Friendly(sim, player, sim.State.PlotAt(u.Position).Owner)) outside++;
        }
        return new(total, military, outside);
    }
}

internal sealed class UnitTurnSystem(IUnitService units) : IPlayerTurnSystem
{
    private static readonly IReadOnlyList<string> Writes = [UnitStateDomains.Units];
    public string Id => "military:units";
    public int Order => TurnPhase.Units + 10; // Workers spend their moves before this refresh.
    /// <summary>A refresh writes units' moves, health and Military state: the unit domain. Initializing a unit that has
    /// no Military state yet widens first. A blockading unit keeps what the blockade reads of it: a refresh moves no
    /// unit, heals but never kills, and changes only a sentry's or a fortified unit's activity state.</summary>
    public IReadOnlyList<string>? WriteDomains => Writes;
    public void Run(Simulation sim, int player)
    {
        List<Unit>? owned = null;
        bool sorted = true;
        int prevId = int.MinValue;
        var all = sim.State.Units;
        for (int i = 0; i < all.Count; i++)
        {
            var u = all[i];
            if (u.Owner != player) continue;
            if (u.Id < prevId) sorted = false;
            prevId = u.Id;
            (owned ??= []).Add(u);
        }
        if (owned is null) return;
        if (!sorted) owned.Sort(static (a, b) => a.Id.CompareTo(b.Id));
        for (int i = 0; i < owned.Count; i++) Refresh(sim, owned[i]);
    }
    public void Run(Simulation sim)
    {
        foreach (var player in sim.State.Players.OrderBy(p => p.Id)) Run(sim, player.Id);
    }
    private void Refresh(Simulation sim, Unit unit)
    {
        units.Initialize(sim, unit.Id);
        var state = MilitaryData.Edit(sim, unit);
        int maximum = units.MaximumMoves(sim, unit.Id);
        bool active = state.Moved || state.Attacked || unit.MovesLeft < maximum;
        // The refreshed moves are asked again only after a write below changes something: until then the state, and so
        // the answer, is the one just read.
        bool wrote = false;
        if (state.CreatedTurn != sim.State.Turn)
        {
            // A unit exactly at full health stays there (the rate is never negative and the result is capped), so its
            // heal rate, which reads every friendly unit's ledger nearby, is not asked. Pure reads only are skipped.
            int maxHp = MilitaryData.Constants(sim).MaxHitPoints;
            if (unit.Health != maxHp && (!active || MilitaryData.Effect(MilitaryData.Effects(sim, unit), "always_heal") > 0))
            {
                int health = Math.Min(maxHp, unit.Health + units.HealRate(sim, unit.Id));
                wrote |= health != unit.Health;
                unit.Health = health;
            }
            if (!active && state.Activity == UnitActivity.Fortify && CombatCalculator.FortifiesHere(sim, unit, MilitaryData.Definition(sim, unit)))
            {
                int before = state.FortifyTurns;
                state.AdvanceFortify(MilitaryData.Raw(sim, "MAX_FORTIFY_TURNS", 5));
                wrote |= state.FortifyTurns != before;
            }
        }
        wrote |= WakeSentry(sim, unit, state);
        unit.MovesLeft = wrote ? units.MaximumMoves(sim, unit.Id) : maximum;
        state.ClearForNewTurn();
    }
    /// <summary>Wake a sentry that sees an enemy; whether it woke.</summary>
    private static bool WakeSentry(Simulation sim, Unit unit, MilitaryUnitState state)
    {
        if (state.Activity != UnitActivity.Sentry) return false;
        int team = sim.TeamOf(unit.Owner).Id;
        if (!sim.State.Units.Any(u => MilitaryData.Enemy(sim, unit.Owner, u.Owner)
            && sim.Rules().Visibility.IsUnitVisible(sim, u.Id, team))) return false;
        state.EnterPosture(UnitActivity.Awake);
        return true;
    }
}
