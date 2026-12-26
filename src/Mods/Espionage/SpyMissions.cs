using Ariel.Content.Schema;
using ModifierSink = Ariel.Content.ModifierSink;
using ModifierScope = Ariel.Content.ModifierScope;
using Ariel.Game;
using Ariel.Mods.Revolution;

namespace Ariel.Mods.Espionage;

/// <summary>Mission pricing, validation and execution. Owns no state: it reads and writes the service's saved
/// components, so a mission can only be run through the same paths a query uses.</summary>
internal sealed class SpyMissionRules(EspionageService service)
{
    public long MissionCost(Simulation sim, int player, int city, EspionageMissionKind mission, string? subject = null)
    {
        var rules = EspionageService.Rules(sim);
        long baseline = mission switch
        {
            EspionageMissionKind.StealTreasury => rules.StealTreasuryCost,
            EspionageMissionKind.SabotageProduction => rules.SabotageProductionCost,
            EspionageMissionKind.DestroyBuilding => rules.DestroyBuildingCost,
            EspionageMissionKind.InciteRevolt => rules.InciteRevoltCost,
            EspionageMissionKind.FomentUnhappiness => rules.FomentUnhappinessCost,
            EspionageMissionKind.CounterEspionage => rules.CounterEspionageCost,
            EspionageMissionKind.StealTech => EspionageService.Percent(ResearchCost(sim, player, subject), rules.StealTechCostPercent),
            _ => throw new ArgumentOutOfRangeException(nameof(mission))
        };
        int target = sim.TeamOf(sim.State.CityById(city).Owner).Id;
        return Math.Max(1, EspionageService.Percent(baseline, EspionageService.CostModifier(sim, sim.TeamOf(player).Id, target)));
    }

    /// <summary>A technology steal without a technology cannot be priced. Callers that offer the mission must
    /// supply one; <see cref="Validate"/> rejects the mission before it is costed.</summary>
    private static long ResearchCost(Simulation sim, int player, string? tech) => tech is not null
        ? sim.Rules().Research.CalculateCost(sim, sim.TeamOf(player).Id, tech).Cost
        : throw new ArgumentException("Technology theft requires a technology id", nameof(tech));

    /// <summary>Why a spy cannot run a mission in the city it stands in, or null. The base game has already checked
    /// that the unit is the player's, alive and able to act.</summary>
    public string? Validate(Simulation sim, MissionOrder order, EspionageMissionKind mission)
    {
        var (player, city) = (order.Player, order.City);
        if (!EspionageService.UnitRules(sim.Content, order.Unit.Type).Spy) return "Requires your spy unit";
        if (order.Unit.Extensions.Get<MilitaryUnitState>(sim.Content)?.TransportId is not null)
            return "Loaded cargo cannot perform espionage missions";
        if (sim.TeamOf(city.Owner).Id == sim.TeamOf(player).Id) return "Requires a rival city";
        if (!sim.Rules().Relations.HasMet(sim, sim.TeamOf(player).Id, sim.TeamOf(city.Owner).Id))
            return "Requires a known rival team";
        string? subject = Subject(order);
        if (MissionAvailability(sim, player, city, mission, subject) is { } error) return error;
        if (service.Points(sim, sim.TeamOf(player).Id, sim.TeamOf(city.Owner).Id) < MissionCost(sim, player, city.Id, mission, subject))
            return "Insufficient espionage points";
        return sim.State.Cities.Any(c => c.Owner == player) ? null : "Requires a return city";
    }

    /// <summary>What an order names: the technology to steal or the building to destroy, or null for a mission
    /// without a subject.</summary>
    public static string? Subject(MissionOrder order) => order.Subject.Length == 0 ? null : order.Subject;

    private string? MissionAvailability(Simulation sim, int player, City city, EspionageMissionKind mission, string? subject) => mission switch
    {
        EspionageMissionKind.CounterEspionage => service.CounterEspionage(sim, sim.TeamOf(player).Id, sim.TeamOf(city.Owner).Id) is not null
            ? "Counter-espionage is already active against this team" : null,
        EspionageMissionKind.StealTreasury => sim.State.PlayerById(city.Owner).Treasury <= 0 ? "Target treasury is empty" : null,
        EspionageMissionKind.SabotageProduction => (city.ProductionQueue.FirstOrDefault()?.Progress ?? 0) <= 0
            ? "No production to sabotage" : null,
        // A revolt is a state, not an event: inciting one in a city that is already in disorder cannot stack.
        EspionageMissionKind.InciteRevolt => InRevolt(sim, city) ? "The city is already in revolt" : null,
        EspionageMissionKind.StealTech => ValidateStolenTech(sim, player, city, subject),
        EspionageMissionKind.DestroyBuilding => ValidateDestroyBuilding(sim, city, subject),
        _ => null
    };

    private static string? ValidateDestroyBuilding(Simulation sim, City city, string? buildingId)
    {
        if (buildingId is null || !sim.Content.TryGet<BuildingDef>(buildingId, out var building)) return "Choose a building";
        if (!city.Buildings.Contains(buildingId)) return "City does not have this building";
        if (building.Capital || CityBuildingRules.IsWonder(building)) return "Cannot destroy a capital or wonder";
        return null;
    }

    private static bool InRevolt(Simulation sim, City city) =>
        GovernmentStatus.IsDisorder(sim, city) || sim.Rules().Timers.IsActive(sim, RevoltKind, TimerHolder.OfCity(city.Id));

    private static string? ValidateStolenTech(Simulation sim, int player, City city, string? tech)
    {
        if (tech is null || !sim.Content.TryGet<TechDef>(tech, out _)) return "Choose a technology";
        if (!sim.TeamOf(city.Owner).Techs.Contains(tech) || sim.TeamOf(player).Techs.Contains(tech)) return "Technology must be known only by the target team";
        return sim.Rules().Research.CanResearch(sim, player, tech) ? null : "Technology prerequisites are not met";
    }

    public IReadOnlyList<string> DestroyableBuildings(Simulation sim, int city)
    {
        var target = sim.State.FindCity(city);
        if (target is null) return [];
        return target.Buildings.Order(StringComparer.Ordinal)
            .Where(building => ValidateDestroyBuilding(sim, target, building) is null).ToArray();
    }

    public IReadOnlyList<string> StealableTechnologies(Simulation sim, int player, int city)
    {
        var target = sim.State.FindCity(city);
        if (target is null) return [];
        return sim.TeamOf(target.Owner).Techs.Order(StringComparer.Ordinal)
            .Where(tech => ValidateStolenTech(sim, player, target, tech) is null).ToArray();
    }

    /// <summary>Pay for a valid mission and apply its rolled result. A spy that succeeds slips home; the base game
    /// removes one that fails.</summary>
    public void Resolve(Simulation sim, MissionOrder order, EspionageMissionKind mission, bool success)
    {
        var (player, city, spy) = (order.Player, order.City, order.Unit);
        string? subject = Subject(order);
        long cost = MissionCost(sim, player, city.Id, mission, subject);
        var team = EspionageService.Edit(sim, sim.TeamOf(player).Id);
        int target = sim.TeamOf(city.Owner).Id;
        team.Points[target] = checked(team.Points[target] - cost);
        if (success)
        {
            // A technology theft awards the technology's own research cost, priced once here.
            long effect = mission == EspionageMissionKind.StealTech ? ResearchCost(sim, player, subject) : cost;
            ApplyEffect(sim, player, spy, city, mission, subject, effect);
            // Nearest owned city: success is still a retreat, but not a free intercontinental extraction.
            var home = NearestOwnedCity(sim, player, city.Position);
            sim.Rules().Units.Extract(sim, spy.Id, home.Position);
        }
        sim.Events.Publish(new EspionageMissionResult(spy.Id, city.Id, mission, success, cost, player, subject ?? ""));
    }

    /// <summary>Nearest owned city by hex distance; ties go to the lower city id. Validation guarantees one exists.</summary>
    private static City NearestOwnedCity(Simulation sim, int player, Hex from) =>
        sim.State.Cities.Where(c => c.Owner == player)
            .OrderBy(c => sim.State.Grid.Distance(from, c.Position)).ThenBy(c => c.Id).First();

    private static void ApplyEffect(Simulation sim, int player, Unit spy, City city, EspionageMissionKind mission, string? subject, long amount)
    {
        var rules = EspionageService.Rules(sim);
        switch (mission)
        {
            case EspionageMissionKind.StealTreasury:
                var victim = sim.State.PlayerById(city.Owner);
                long gold = Math.Min(victim.Treasury, Math.Max(1, EspionageService.Percent(victim.Treasury, rules.StealTreasuryPercent)));
                victim.Treasury -= gold; sim.State.PlayerById(player).Treasury = checked(sim.State.PlayerById(player).Treasury + gold);
                break;
            case EspionageMissionKind.SabotageProduction:
                SabotageProduction(city, rules.SabotagePercent);
                break;
            case EspionageMissionKind.CounterEspionage:
                sim.Rules().Timers.Start(sim, new GameTimer
                {
                    Kind = EspionageService.CounterEspionageKind,
                    Holder = TimerHolder.OfTeams(sim.TeamOf(player).Id, sim.TeamOf(city.Owner).Id),
                    ExpiresTurn = sim.Rules().Timers.Expiry(sim, rules.CounterEspionageTurns),
                    Value = checked(rules.CounterEspionagePercent + rules.CounterEspionagePerInterception * SpyInterception(sim, spy)),
                });
                break;
            case EspionageMissionKind.StealTech:
                sim.Rules().Research.AddProgress(sim, player, subject!, amount);
                break;
            case EspionageMissionKind.DestroyBuilding:
                city.Buildings.Remove(subject!);
                break;
            case EspionageMissionKind.InciteRevolt:
                // Tell the Revolution mod first: it refuses cities that are already in disorder, and this mission
                // is about to make this one disordered.
                sim.Service<IRevolutionService>()?.Incite(sim, city.Id);
                sim.Rules().Timers.Start(sim, new GameTimer
                {
                    Kind = RevoltKind, Holder = TimerHolder.OfCity(city.Id), ExpiresTurn = sim.Rules().Timers.Expiry(sim, rules.InciteRevoltTurns),
                });
                break;
            case EspionageMissionKind.FomentUnhappiness:
                // The unrest is the city's, so it ends if the city changes hands; fomenting again restarts it.
                sim.Rules().Timers.Start(sim, new GameTimer
                {
                    Kind = FomentUnhappinessKind, Holder = TimerHolder.OfCity(city.Id),
                    ExpiresTurn = sim.Rules().Timers.Expiry(sim, rules.FomentUnhappinessTurns),
                    Effects = [new() { Scope = ModifierScope.City, Key = "cities:unhappiness", Amount = rules.FomentUnhappiness }],
                });
                break;
        }
    }

    // Native land spies use maximum interception; only air units scale it by health by default.
    // Commander bonuses and the optional ground-health interception setting have no contracts here.
    private static int SpyInterception(Simulation sim, Unit spy)
    {
        var def = sim.Content.Get<UnitDef>(spy.Type);
        var effects = ModifierSink.Collect(new(sim, ModifierScope.Unit, spy.Owner, sim.State.CityAt(spy.Position),
            sim.State.Grid.TileAt(spy.Position), spy, sim.TeamOf(spy.Owner)));
        var constants = sim.Content.Get<RuleConstantsDef>().All.Single();
        int maximum = constants.Int("MAX_INTERCEPTION_PROBABILITY", 100);
        int probability = checked((int)Math.Clamp(def.InterceptionPercent + effects.Ledger.Total("military:intercept"), 0, maximum));
        // Spies have one hit point: a wounded spy is a dead spy, so health never discounts interception.
        return probability;
    }

    private static void SabotageProduction(City city, int percent)
    {
        if (city.ProductionQueue.Count == 0) return;
        var order = city.ProductionQueue[0];
        city.ProductionQueue[0] = order with { Progress = order.Progress - EspionageService.Percent(order.Progress, percent) };
    }

    /// <summary>The timer kind, and the ledger source, of a spy's fomented unhappiness: a timer on the city.</summary>
    internal const string FomentUnhappinessKind = "espionage:foment_unhappiness";

    /// <summary>The timer kind of the disorder a spy imposes on a city: it runs through the last turn of its duration
    /// and ends at that turn's end, in the owner's turn.</summary>
    internal const string RevoltKind = "espionage:revolt";
}

/// <summary>One kind of spy mission. It costs espionage points against the city's team whether it works or not; a
/// spy that fails is caught.</summary>
internal sealed class SpyMission(EspionageService service, SpyMissionRules rules, EspionageMissionKind kind) : IMission
{
    public string Id => EspionageMissions.Of(kind);

    /// <summary>A technology theft and a demolition are chosen in the espionage screen's pickers, which issue the
    /// order themselves, so they are not listed as one order per technology or per building.</summary>
    public IEnumerable<string> Subjects(Simulation sim, Unit unit, City? city) =>
        kind is not (EspionageMissionKind.StealTech or EspionageMissionKind.DestroyBuilding)
        && EspionageService.UnitRules(sim.Content, unit.Type).Spy ? [""] : [];

    public string Label(Simulation sim, string subject) => kind switch
    {
        EspionageMissionKind.StealTreasury => "Steal treasury",
        EspionageMissionKind.SabotageProduction => "Sabotage production",
        EspionageMissionKind.DestroyBuilding => "Destroy " + sim.Content.Get<BuildingDef>(subject).Name,
        EspionageMissionKind.InciteRevolt => "Incite revolt",
        EspionageMissionKind.FomentUnhappiness => "Foment unhappiness",
        EspionageMissionKind.CounterEspionage => "Counter-espionage",
        _ => "Steal " + sim.Content.Get<TechDef>(subject).Name,
    };

    public string? Validate(Simulation sim, MissionOrder order) => rules.Validate(sim, order, kind);

    public MissionTerms Terms(Simulation sim, MissionOrder order) => new(
        service.SuccessChance(sim, order.Player, order.City.Id),
        $"{rules.MissionCost(sim, order.Player, order.City.Id, kind, SpyMissionRules.Subject(order))} points",
        MissionUnitFate.SpentOnFailure);

    public void Resolve(Simulation sim, MissionOrder order, bool success) => rules.Resolve(sim, order, kind, success);
}
