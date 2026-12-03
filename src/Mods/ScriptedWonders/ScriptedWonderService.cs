using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.ScriptedWonders;

internal sealed class ScriptedWonderService : IScriptedWonderService, IModifierSource, IFreeBuildingGrants, IMovementBarrier
{
    private static IEnumerable<WonderScriptDef> Rules(Simulation sim) => sim.Content.Get<WonderScriptDef>().All;

    public ScriptedWonderService() => _activeCity = new("scripted_wonders:active_city", this);

    /// <summary>Wonder scripts follow buildings, civics and plots, never who works a city's plots, what it is building,
    /// a turn's tallies, units, sight or worker orders (<see cref="CityStateDomains.NeverReadByBuildings"/>), as a
    /// building grant provider, for the kept answer of each team's first active wonder city, and as a modifier source
    /// in kept calculations: it contributes to unit calculations only, which read the unit but are never kept.</summary>
    public IReadOnlyList<string>? UnreadDomains(ContentDb content) => CityStateDomains.NeverReadByBuildings;
    /// <summary>The wonders' modifiers change units; a plot calculation does not ask them.</summary>
    public bool ContributesTo(ModifierScope scope) => scope != ModifierScope.Plot;

    public bool IsActive(Simulation sim, int cityId, string building)
    {
        var city = sim.State.CityById(cityId);
        // Activity only narrows the constructed set, so a city without the building is not resolved.
        return city.Buildings.Contains(building) && CityBuildingRules.Active(sim, city, city.Buildings).Any(b => b.Id == building);
    }

    /// <summary>Building classes granted while an owned or team-shared constructed wonder is active.</summary>
    public IReadOnlyList<string> Grants(Simulation sim, int player) => Rules(sim)
        .Where(r => r.EmpireFreeBuilding is not null && HasFreeBuildingSource(sim, player, r))
        .Select(r => r.EmpireFreeBuilding!).Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray();

    private bool HasFreeBuildingSource(Simulation sim, int player, WonderScriptDef rule) => sim.State.Cities
        .Where(c => c.Owner == player || (sim.TeamOf(c.Owner).Id == sim.TeamOf(player).Id
            && sim.Content.Get<S.BuildingDef>(rule.Building).TeamShare))
        .Any(c => IsActive(sim, c.Id, rule.Building));

    private static int Interval(Simulation sim, WonderScriptDef rule) => rule.IntervalTurns == 0 ? 0
        : Math.Max(1, rule.IntervalTurns * sim.Content.Get<S.GameSpeedDef>(sim.Settings.GameSpeed).TrainPercent / 100);

    public IReadOnlyList<ScriptedWonderStatus> DescribeCity(Simulation sim, int cityId)
    {
        var city = sim.State.CityById(cityId);
        var state = city.Extensions.TryGet<ScriptedWonderCityState>(sim.Content);
        return Rules(sim).Where(r => city.Buildings.Contains(r.Building)).Select(r =>
        {
            var progress = state?.Wonders.GetValueOrDefault(r.Building);
            return new ScriptedWonderStatus(r.Building, IsActive(sim, cityId, r.Building),
                progress?.CompletionApplied ?? false, progress?.ElapsedTurns ?? 0, Interval(sim, r), r.Unit);
        }).ToArray();
    }

    private static ScriptedWonderProgress Edit(Simulation sim, City city, string building)
    {
        var state = city.Extensions.Get<ScriptedWonderCityState>(sim.Content);
        if (state is null) { state = new(); city.Extensions.Set(sim.Content, state); }
        if (!state.Wonders.TryGetValue(building, out var progress)) state.Wonders[building] = progress = new();
        return progress;
    }

    internal void Completed(Simulation sim, BuildingCompleted message)
    {
        var city = sim.State.FindCity(message.City);
        var rule = Rules(sim).SingleOrDefault(r => r.Building == message.Building);
        // An inactive wonder, such as one finished during anarchy, is granted later by Tick.
        if (city is null || rule is null || !IsActive(sim, city.Id, rule.Building)) return;
        ApplyCompletion(sim, city, rule);
    }

    private static void ApplyCompletion(Simulation sim, City city, WonderScriptDef rule)
    {
        var progress = Edit(sim, city, rule.Building);
        if (progress.CompletionApplied) return;
        progress.CompletionApplied = true;
        progress.LastProcessedTurn = sim.State.Turn; // The completion turn is not a full active turn.
        for (int i = 0; i < rule.CompletionUnits; i++) sim.Rules().Units.Create(sim, city.Owner, rule.Unit!, city.Position);
        if (rule.CompletionUnits > 0) Effect(sim, city, rule, "units", rule.CompletionUnits);
        if (rule.CompletionCulture > 0)
        {
            AddCulture(sim, city, rule.CompletionCulture);
            Effect(sim, city, rule, "culture", rule.CompletionCulture);
        }
        GrantBuildings(sim, city, rule);
    }

    private static void GrantBuildings(Simulation sim, City city, WonderScriptDef rule)
    {
        if (rule.EmpireFreeBuilding is not null) Effect(sim, city, rule, "free_building", 1);
    }

    private static bool CompletionPending(Simulation sim, City city, WonderScriptDef rule) =>
        city.Extensions.TryGet<ScriptedWonderCityState>(sim.Content)?.Wonders.GetValueOrDefault(rule.Building)?.CompletionApplied != true;

    internal void Tick(Simulation sim, City city)
    {
        foreach (var rule in Rules(sim).Where(r => IsActive(sim, city.Id, r.Building) && CompletionPending(sim, city, r)).ToArray())
        {
            // The step declares only the scripts' private progress: a completion's units, culture and buildings are
            // writes beyond it.
            sim.WidenWriteWindow();
            ApplyCompletion(sim, city, rule);
        }
        foreach (var rule in Rules(sim).Where(r => r.IntervalTurns > 0 && IsActive(sim, city.Id, r.Building)))
        {
            var progress = Edit(sim, city, rule.Building);
            if (progress.LastProcessedTurn == sim.State.Turn) continue;
            progress.LastProcessedTurn = sim.State.Turn;
            progress.ElapsedTurns++;
            int interval = Interval(sim, rule);
            if (progress.ElapsedTurns < interval) continue;
            progress.ElapsedTurns -= interval;
            sim.WidenWriteWindow();
            sim.Rules().Units.Create(sim, city.Owner, rule.Unit!, city.Position);
            Effect(sim, city, rule, "periodic_unit", 1);
        }
    }

    internal void Victory(Simulation sim, CombatResolved message)
    {
        var winner = sim.State.FindUnit(message.Winner);
        int loser = message.Winner == message.Attacker ? message.Defender : message.Attacker;
        // Withdrawals and damaging attacks leave the loser alive, so they grant no victory experience.
        if (winner is null || sim.State.FindUnit(loser) is not null) return;
        foreach (var rule in Rules(sim).Where(r => r.VictoryExperience > 0))
        {
            var city = ActiveCity(sim, winner.Owner, rule);
            if (city is null) continue;
            int grant = rule.VictoryExperience;
            if (message.LoserOwner >= 0 && PlayerRules.IsHandicapFoe(sim, message.LoserOwner))
                grant = Math.Clamp(BarbarianXpCap(sim) - winner.Experience, 0, grant);
            if (grant == 0) continue;
            winner.Experience += grant;
            Effect(sim, city, rule, "victory_experience", grant);
        }
    }

    private static bool Barbarian(Simulation sim, int player) => !PlayerRules.IsNation(sim, player);

    private static int BarbarianXpCap(Simulation sim) =>
        sim.Content.Get<S.RuleConstantsDef>().All.Single().Raw.TryGetValue("BARBARIAN_MAX_XP_VALUE", out var v)
        && int.TryParse(v, System.Globalization.NumberStyles.Integer, System.Globalization.CultureInfo.InvariantCulture, out var n) ? n : 40;

    /// <summary>True when the unit is a barbarian land unit and an active border wonder bars it from entering the
    /// target hex. Every other unit passes: the base game asks this for every unit's move.</summary>
    public bool Blocks(Simulation sim, int unitId, Hex targetHex)
    {
        var unit = sim.State.UnitById(unitId);
        if (!Barbarian(sim, unit.Owner) || sim.Content.Get<S.UnitDef>(unit.Type).Domain != "military:domain_land") return false;
        return sim.State.PlotAt(targetHex).Owner is { } owner && owner != unit.Owner
            && Rules(sim).Any(r => r.BarbarianBorderPenalty > 0 && ActiveCity(sim, owner, r) is not null);
    }

    /// <summary>The first active wonder city of the player's team, so team wonders reach teammates. Every unit
    /// calculation asks it for the upgrade discount, and every barbarian move for the border wall, and the answer
    /// resolves the holder city's running buildings, so it is kept per team and wonder across writes that leave
    /// buildings alone.</summary>
    private City? ActiveCity(Simulation sim, int player, WonderScriptDef rule)
    {
        int team = sim.TeamOf(player).Id;
        int id = _activeCity.Get(sim, (team, rule.Building), () => ActiveCityId(sim, team, rule.Building));
        return id < 0 ? null : sim.State.CityById(id);
    }

    private int ActiveCityId(Simulation sim, int team, string building)
    {
        int first = -1;
        foreach (var city in sim.State.Cities)
            if ((first < 0 || city.Id < first) && sim.TeamOf(city.Owner).Id == team && IsActive(sim, city.Id, building)) first = city.Id;
        return first;
    }

    // The first active city's id, or -1, by team and wonder: the activity the building grants resolve too, so it reads
    // what the service declares.
    private readonly KeptQuery<(int Team, string Building), int> _activeCity;

    public void Contribute(ModifierContext context, ModifierSink sink)
    {
        if (context.Scope != ModifierScope.Unit || context.Unit is not { } unit) return;
        var sim = context.Sim;
        foreach (var rule in Rules(sim))
        {
            if (rule.UpgradeDiscount > 0 && ActiveCity(sim, unit.Owner, rule) is not null)
                sink.Add(rule.Building, "military:upgrade_discount", rule.UpgradeDiscount);
            if (rule.BarbarianBorderPenalty > 0 && ProtectedBarbarian(sim, unit, rule))
                sink.Add(rule.Building, "military:combat_percent", -rule.BarbarianBorderPenalty);
        }
    }

    private bool ProtectedBarbarian(Simulation sim, Unit unit, WonderScriptDef rule)
    {
        if (!Barbarian(sim, unit.Owner)) return false;
        if (sim.Content.Get<S.UnitDef>(unit.Type).Domain != "military:domain_land") return false;
        if (sim.State.PlotAt(unit.Position).Owner is { } owner && owner != unit.Owner && ActiveCity(sim, owner, rule) is not null) return true;
        if (sim.State.PlotAt(unit.Position).Owner == unit.Owner) return false;
        // Cross-border: next to a protected tile that holds a unit or city of the wall's team.
        return sim.State.Grid.Neighbors(sim.State.Grid.TileAt(unit.Position)).Any(t =>
        {
            var hex = sim.State.Grid.HexOf(t);
            return sim.State.PlotAt(hex).Owner is { } o && o != unit.Owner && ActiveCity(sim, o, rule) is not null
                && (sim.State.CityAt(hex)?.Owner == o || sim.State.UnitsAt(hex).Any(u => u.Owner == o));
        });
    }

    private static void AddCulture(Simulation sim, City city, int amount) =>
        sim.Rules().CityCulture.AddCulture(sim, city.Id, amount, 1);


    private static void Effect(Simulation sim, City city, WonderScriptDef rule, string effect, long amount) =>
        sim.Events.Publish(new ScriptedWonderEffectApplied(city.Id, rule.Building, effect, amount));
}
