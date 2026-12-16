using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

internal static class ProductionEligibility
{
    /// <summary>Every reason the city may not produce the item, in check order; it may when there is none.</summary>
    internal static RequirementResult Validate(Simulation sim, City city, string kind, string id)
    {
        var verdict = new Verdict(explain: true);
        Check(sim, city, kind, id, verdict);
        return new(!verdict.Refused, verdict.Failures!);
    }
    /// <summary>Whether the city may produce the item: <see cref="Validate"/>'s success, from the same checks, stopping
    /// at the first refusal and writing no explanation. A planner asks it of every building for every city.</summary>
    internal static bool Allows(Simulation sim, City city, string kind, string id)
    {
        var verdict = new Verdict(explain: false);
        Check(sim, city, kind, id, verdict);
        return !verdict.Refused;
    }
    private static void Check(Simulation sim, City city, string kind, string id, Verdict verdict)
    {
        if (kind == "cities:building") Building(sim, city, id, verdict);
        else if (kind == "cities:unit") Unit(sim, city, id, verdict);
        else if (kind == "economy:process")
        {
            var processes = sim.Rules().Processes;
            if (processes is null) verdict.Fail("Process service is unavailable");
            else verdict.Fail(processes.Validate(sim, city.Id, id).Failures);
        }
        else if (sim.Content.Services.Get<IProductionKind>().FirstOrDefault(k => k.Id == kind) is { } owner)
            verdict.Fail(owner.Validate(sim, city.Id, id).Failures);
        else verdict.Fail("Unsupported production kind: " + kind);
    }

    /// <summary>The outcome of the checks: every failure when explaining, or only whether one refused when deciding,
    /// in which case <see cref="Open"/> stops the checks after the first.</summary>
    private sealed class Verdict(bool explain)
    {
        public readonly List<RequirementFailure>? Failures = explain ? new() : null;
        public bool Refused { get; private set; }
        /// <summary>Whether the remaining checks can change the outcome: always when explaining, until the first refusal
        /// when deciding.</summary>
        public bool Open => Failures is not null || !Refused;
        public void Fail(string reason)
        {
            Refused = true;
            Failures?.Add(new(null, reason));
        }
        public void Fail(IReadOnlyList<RequirementFailure> failures)
        {
            if (failures.Count == 0) return;
            Refused = true;
            Failures?.AddRange(failures);
        }
        /// <summary>The definition's requirement failures, or, deciding, whether it passes
        /// (<see cref="RequirementService.Passes"/> is false exactly when <see cref="RequirementService.Evaluate"/> lists a
        /// failure).</summary>
        public void Requirements(Simulation sim, City city, ContentDef def)
        {
            var context = new RequirementContext(sim, city.Owner, city, CityData.Tile(sim, city));
            if (Failures is not null) Fail(sim.Content.Requirements.Evaluate(def.Requirements, context).Failures);
            else if (!sim.Content.Requirements.Passes(def.Requirements, context)) Refused = true;
        }
    }

    private static void Building(Simulation sim, City city, string id, Verdict verdict)
    {
        if (!sim.Content.TryGet<S.BuildingDef>(id, out var b)) { verdict.Fail("Unknown building"); return; }
        // Deciding, the commonest cheap refusal goes first: a building the city has built (the existence check below).
        if (verdict.Failures is null && city.Buildings.Contains(id)) { verdict.Fail(Exists); return; }
        verdict.Requirements(sim, city, b);
        if (verdict.Open && b.Cost < 0) verdict.Fail(ProductionFailures.BuildingCost);
        if (verdict.Open && (city.Buildings.Contains(id) || Contains(CityData.EffectiveBuildings(sim, city), id))) verdict.Fail(Exists);
        if (verdict.Open && b.ObsoleteTech is { } obsolete && sim.KnowsTech(city.Owner, obsolete)) verdict.Fail("Building is obsolete");
        if (verdict.Open) Substitution(sim, city, b.DefaultBuilding, id, false, verdict);
        if (verdict.Open) Limits(sim, city, b.DefaultBuilding, b.Limits, false, verdict);
        if (verdict.Open) Location(sim, city, b, verdict);
        if (verdict.Open) WonderCapacity(sim, city, b, verdict);
        foreach (var rule in sim.Rules().BuildingRules)
            if (verdict.Open && rule.RefuseBuilding(sim, city, b) is { } refused) verdict.Fail(refused);
        if (verdict.Open && BuildingFounding.Refuse(sim, city, b) is { } founding) verdict.Fail(founding);
        if (verdict.Open) Upgrade(sim, city, b, verdict);
        if (verdict.Open && b.BonusType is { } bonus && Available(sim, city, bonus) <= 0)
            verdict.Fail("Requires connected resource: " + bonus);
        if (verdict.Open) Power(sim, city, b, verdict);
    }
    private const string Exists = "Building already exists";
    private static bool Contains(IReadOnlyList<S.BuildingDef> buildings, string id)
    {
        for (int i = 0; i < buildings.Count; i++)
            if (buildings[i].Id == id) return true;
        return false;
    }
    private static void Power(Simulation sim, City city, S.BuildingDef b, Verdict verdict)
    {
        if (b.RequiresPower && !CityData.IsPowered(sim, city)) verdict.Fail("Requires power");
        if (verdict.Open && b.NoPower && CityData.IsAreaCleanPower(sim, city)) verdict.Fail("Area already has clean power");
    }
    private static void Upgrade(Simulation sim, City city, S.BuildingDef b, Verdict verdict)
    {
        var active = CityData.Active(sim, city);
        if (active.Any(existing => CityBuildingRules.Replaces(existing, b)))
            verdict.Fail("Replaced by an upgraded building");
        if (verdict.Open && b.ExtendsBuildingClass is { Length: > 0 } category && !active.Any(x => x.DefaultBuilding == category || x.Id == category))
            verdict.Fail("Requires active building class: " + category);
    }
    /// <summary>Connected copies after exchanges with other players. Imports count here; exports reduce the count.</summary>
    private static long Available(Simulation sim, City city, string bonus) =>
        ResourceAccess.Count(sim, city.Owner, city.Id, bonus);
    private static void Unit(Simulation sim, City city, string id, Verdict verdict)
    {
        if (!sim.Content.TryGet<S.UnitDef>(id, out var unit)) { verdict.Fail("Unknown unit"); return; }
        verdict.Requirements(sim, city, unit);
        foreach (var rule in sim.Rules().TrainingRules)
            if (verdict.Open && rule.RefuseUnit(sim, city, unit) is { } refused) verdict.Fail(refused);
        // Without a mod that flies aircraft an aircraft could only sit in its base.
        if (verdict.Open && unit.Domain == "military:domain_air" && sim.Rules().AirOperations is null) verdict.Fail("Air operations are unavailable");
        if (verdict.Open && unit.Cost < 0) verdict.Fail(ProductionFailures.UnitCost);
        if (verdict.Open && unit.ForceObsoleteTech is { } obsolete && sim.KnowsTech(city.Owner, obsolete)) verdict.Fail("Unit is obsolete");
        if (verdict.Open && unit.Domain == "military:domain_sea" && !CityData.Coastal(sim, city)) verdict.Fail("Requires coast");
        if (verdict.Open) Substitution(sim, city, unit.DefaultUnit, id, true, verdict);
        if (verdict.Open) Limits(sim, city, unit.DefaultUnit, unit.Limits, true, verdict);
    }
    private static void Substitution(Simulation sim, City city, string category, string id, bool unit, Verdict verdict)
    {
        string? selected = unit
            ? sim.Content.Get<S.CivilizationDef>(CityTraining.Civilization(sim, city)).UnitOverrides.GetValueOrDefault(category, category)
            : CityData.ResolveBuilding(sim, city, category);
        if (selected != id) verdict.Fail("Civilization class replacement required");
    }
    private static void Limits(Simulation sim, City city, string category, S.ClassLimits limits, bool units, Verdict verdict)
    {
        // An unlimited class costs nothing to check, and most of the catalog declares no limit at all. Without this an
        // eligibility pass walked every unit and every city's buildings for each of them.
        if (limits.World < 0 && limits.Team < 0 && limits.Player < 0) return;
        IReadOnlyList<int> all = units
            ? sim.State.Units.Where(u => sim.Content.Get<S.UnitDef>(u.Type).DefaultUnit == category).Select(u => u.Owner).ToArray()
            : ClassOwners(sim).GetValueOrDefault(category) ?? [];
        CheckLimit(verdict, limits.World, all.Count, "WorldLimitReached");
        if (verdict.Open && limits.Team >= 0)
        {
            int teamId = sim.State.PlayerById(city.Owner).TeamId;
            int teamCount = 0;
            for (int i = 0; i < all.Count; i++)
                if (sim.State.PlayerById(all[i]).TeamId == teamId) teamCount++;
            CheckLimit(verdict, limits.Team, teamCount, "TeamLimitReached");
        }
        int playerLimit = limits.Player < 0 ? -1 : limits.Player + limits.ExtraPlayer;
        if (verdict.Open && playerLimit >= 0)
        {
            int playerCount = 0;
            for (int i = 0; i < all.Count; i++)
                if (all[i] == city.Owner) playerCount++;
            CheckLimit(verdict, playerLimit, playerCount, "PlayerLimitReached");
        }
    }
    /// <summary>Warm the kept building-class owner table before parallel rating so worker threads do not miss together.</summary>
    public static void WarmClassOwners(Simulation sim) => _ = ClassOwners(sim);
    /// <summary>By building class, the owner of every constructed building of that class, one entry per copy, in city
    /// order. Every limited candidate of every city asks it, and each ask scanned all cities' buildings; one scan
    /// answers every class, and it is kept until buildings or city owners change.</summary>
    private static IReadOnlyDictionary<string, int[]> ClassOwners(Simulation sim) => ClassOwnersKept.Get(sim, 0, () =>
    {
        var owners = new Dictionary<string, List<int>>(StringComparer.Ordinal);
        foreach (var city in sim.State.Cities)
            foreach (var id in city.Buildings)
            {
                string category = sim.Content.Get<S.BuildingDef>(id).DefaultBuilding;
                if (!owners.TryGetValue(category, out var list)) owners[category] = list = new();
                list.Add(city.Owner);
            }
        return owners.ToDictionary(pair => pair.Key, pair => pair.Value.ToArray(), StringComparer.Ordinal);
    });
    /// <summary>Keyed by 0: there is one answer, for the whole world.</summary>
    private static readonly KeptQuery<int, IReadOnlyDictionary<string, int[]>> ClassOwnersKept =
        new("cities:building_class_owners", new HoldingsReader(), new ClassOwnersEquality());
    private sealed class ClassOwnersEquality : IEqualityComparer<IReadOnlyDictionary<string, int[]>>
    {
        public bool Equals(IReadOnlyDictionary<string, int[]>? x, IReadOnlyDictionary<string, int[]>? y) =>
            x is not null && y is not null && x.Count == y.Count
            && x.All(pair => y.TryGetValue(pair.Key, out var other) && pair.Value.AsSpan().SequenceEqual(other));
        public int GetHashCode(IReadOnlyDictionary<string, int[]> obj) => obj.Count;
    }
    /// <summary>What the class owners read: each city's constructed buildings and its owner, none of the tallies, units,
    /// sight or worker orders.</summary>
    private sealed class HoldingsReader : IStateReader
    {
        public IReadOnlyList<string>? UnreadDomains(ContentDb content) => CityStateDomains.NeverReadByBuildings;
    }
    private static void CheckLimit(Verdict verdict, int maximum, int count, string reason)
    {
        if (maximum >= 0 && count >= maximum) verdict.Fail(reason);
    }
    private static void Location(Simulation sim, City city, S.BuildingDef b, Verdict verdict)
    {
        // A coastal check scans the neighbouring plots, and its area size the whole map, so it is only worth making when
        // the building asks for a coast at all.
        bool coast = b.CoastalLocation && CityData.Coastal(sim, city, b.MinAreaSize);
        bool river = sim.State.PlotAt(city.Position).RiverEdges != 0;
        bool location = (b.CoastalLocation && coast) || (b.RiverLocation && river);
        if ((b.CoastalLocation || b.RiverLocation) && !location) verdict.Fail("Requires coast or river location");
        if (verdict.Open && city.Population < b.MinimumPopulation) verdict.Fail("Requires population: " + b.MinimumPopulation);
        int latitude = sim.State.Grid.Latitude(CityData.Tile(sim, city));
        if (verdict.Open && (latitude < b.MinLatitude || latitude > b.MaxLatitude)) verdict.Fail("Invalid latitude");
    }
    private static void WonderCapacity(Simulation sim, City city, S.BuildingDef b, Verdict verdict)
    {
        // Only a wonder (a building with a world, team or player limit) takes up capacity, and every other candidate
        // would otherwise resolve all of the city's buildings to find nothing to check.
        if (b.Limits.NoLimit || b.Limits.World < 0 && b.Limits.Team < 0 && b.Limits.Player < 0) return;
        var level = CityData.Level(sim, city);
        var buildings = city.Buildings.Select(sim.Content.Get<S.BuildingDef>).ToArray();
        int extra = buildings.Sum(x => x.WonderCapacityIncrement);
        if (b.Limits.World >= 0) CheckLimit(verdict, level.MaxWorldWonders + extra, buildings.Count(x => x.Limits.World >= 0 && !x.Limits.NoLimit), "CityWorldWonderCapacityReached");
        if (verdict.Open && b.Limits.Team >= 0) CheckLimit(verdict, level.MaxTeamWonders + extra, buildings.Count(x => x.Limits.Team >= 0 && !x.Limits.NoLimit), "CityTeamWonderCapacityReached");
        if (verdict.Open && b.Limits.Player >= 0) CheckLimit(verdict, level.MaxNationalWonders + extra, buildings.Count(x => x.Limits.Player >= 0 && !x.Limits.NoLimit), "CityNationalWonderCapacityReached");
    }
}
