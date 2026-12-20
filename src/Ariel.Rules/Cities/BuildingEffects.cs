using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

/// <summary>Building effects use the same Core modifier boundary as civic and trait effects.
/// <para>Every city calculation collects these for each of the city's buildings and each building of the owner's
/// other cities. A building's lines that depend on its definition alone are built once (<see cref="BuildingLines"/>),
/// so a calculation asks only what the city has: its running and counted buildings, bonuses, techs, power and
/// vicinity. The field-by-field adders they replace are kept as the reference (<see cref="ContributeReference"/>),
/// which <see cref="Simulation.VerifyWrites"/> compares every city calculation with.</para></summary>
internal sealed partial class BuildingEffects : IModifierSource
{
    /// <summary>Building effects follow the city's buildings, techs, power, resources and grants, and its work area
    /// through its culture level, never who works its plots, what it is building or a turn's tallies
    /// (<see cref="CityStateDomains.Tallies"/>), and units only through the naval blockades the resource network asks
    /// about, never sight or worker orders (<see cref="CityStateDomains.NeverReadByBuildings"/>), as long as every
    /// resource supplier and building grant provider says the same.</summary>
    public IReadOnlyList<string>? UnreadDomains(ContentDb content) => CityStateDomains.UnreadThroughBuildings(CityStateDomains.NeverReadByBuildings, content);
    /// <summary>City and player calculations only: a unit or team calculation gets nothing from buildings here, and
    /// asking anyway opened a city read scope for every unit calculation.</summary>
    public bool ContributesTo(ModifierScope scope) => scope is ModifierScope.City or ModifierScope.Player;
    public void Contribute(ModifierContext context, ModifierSink sink) =>
        CityReadScope.Run(context.Sim, _ =>
        {
            ContributeScoped(context, sink);
            if (context.Sim.VerifyWrites && context.Scope == ModifierScope.City) VerifyCity(context);
            return true;
        });
    private static void ContributeScoped(ModifierContext context, ModifierSink sink)
    {
        if (context.Scope == ModifierScope.Player)
        {
            foreach (var ownedCity in CityData.Owned(context.Sim, context.Player))
            {
                if (!CityBuildingRules.MayRun(context.Sim, ownedCity, b => b.GlobalHurryModifier != 0)) continue;
                foreach (var building in CityData.Active(context.Sim, ownedCity))
                    sink.Add(building.Id, "economy:hurry_percent", building.GlobalHurryModifier);
            }
            return;
        }
        if (context.Scope != ModifierScope.City || context.City is not { } city) return;
        var sim = context.Sim;
        var content = sim.Content;
        var bonuses = Bonuses(sim, city);
        var running = CityData.Active(sim, city).ToArray();
        foreach (var building in running) Local(sim, city, building, BuildingLines.Of(content, building), running, bonuses, sink);
        foreach (var (origin, building) in Reaching(sim, city.Owner))
            Global(sim, city, sim.State.CityById(origin), BuildingLines.Of(content, building), running, sink);
        // The counted set is a subset of the buildings the city could run, so a city that could run none with commerce
        // kept after obsolescence is passed over without resolving it.
        if (AnyCandidate(sim, city, static lines => lines.Safe.Length > 0))
            foreach (var building in CityData.EffectiveBuildings(sim, city))
                sink.AddLines(BuildingLines.Of(content, building).Safe);
        AddBonusLines(sim, bonuses, sink);
    }
    private static void Local(Simulation sim, City city, S.BuildingDef b, BuildingLines lines, S.BuildingDef[] running,
        IReadOnlyDictionary<string, int> bonuses, ModifierSink sink)
    {
        sink.AddLines(lines.Yields);
        if (lines.Power.Length > 0 && CityData.IsPowered(sim, city)) sink.AddLines(lines.Power);
        sink.AddLines(lines.Numbers);
        // The city's bonuses and the building's are both in ordinal order, so the bonuses they share come in the same
        // order from either side, and the building's side is the shorter.
        foreach (var (bonus, bonusLines) in lines.Bonuses)
            if (bonuses.ContainsKey(bonus)) sink.AddLines(bonusLines);
        sink.AddLines(lines.Specialists);
        if (!b.BuildingHappinessChanges.IsEmpty)
            foreach (var other in running) sink.Add(b.Id, "cities:happiness", b.BuildingHappinessChanges.GetValueOrDefault(other.DefaultBuilding));
        foreach (var (bonus, vicinityLines) in lines.Vicinity)
            if (VicinityBonuses.Has(sim, city, bonus, bonuses)) sink.AddLines(vicinityLines);
        if (lines.Techs.Length == 0) return;
        // The team's techs are an ordinal set, so the known ones among the building's come in the same order.
        var techs = sim.TeamOf(city.Owner).Techs;
        foreach (var (tech, techLines) in lines.Techs)
            if (techs.Contains(tech)) sink.AddLines(techLines);
    }
    private static void Global(Simulation sim, City city, City origin, BuildingLines lines, S.BuildingDef[] running, ModifierSink sink)
    {
        sink.AddLines(lines.Global);
        // Every building of the owner's cities reaches here, and few have extra commerce for buildings elsewhere.
        if (lines.GlobalByClass.Count > 0)
            foreach (var local in running)
                if (lines.GlobalByClass.TryGetValue(local.DefaultBuilding, out var classLines)) sink.AddLines(classLines);
        if (sim.State.PlotAt(city.Position).AreaId != sim.State.PlotAt(origin.Position).AreaId) return;
        sink.AddLines(lines.Area);
    }
    /// <summary>The running buildings of the player's cities that reach its other cities, each with the id of the city
    /// that runs it, by city id and then in running order: every city of the player adds their lines, the city that
    /// runs one included. Each city's running set is resolved to find them, so the list is kept across scopes, threads
    /// and writes under this source's own promise, as the running sets are, and the player's cities share it.</summary>
    private static IReadOnlyList<(int City, S.BuildingDef Building)> Reaching(Simulation sim, int player) =>
        CityReadScope.Run(sim, scope => CityReadScope.Memo(scope.Reaching, player,
            () => ReachingKept.Get(sim, player, () => ReachingUncached(sim, player))));
    private static readonly KeptQuery<int, IReadOnlyList<(int City, S.BuildingDef Building)>> ReachingKept =
        new("cities:reaching_buildings", new CityData.BuildingsReader(), KeptAnswerEquality.Sequence<(int, S.BuildingDef)>());
    private static IReadOnlyList<(int City, S.BuildingDef Building)> ReachingUncached(Simulation sim, int player)
    {
        var reaching = new List<(int, S.BuildingDef)>();
        foreach (var city in CityData.Owned(sim, player))
        {
            // Most of the player's buildings reach no other city.
            if (!AnyCandidate(sim, city, static lines => lines.ReachesOtherCities)) continue;
            foreach (var building in CityData.Active(sim, city))
                if (BuildingLines.Of(sim.Content, building).ReachesOtherCities) reaching.Add((city.Id, building));
        }
        return reaching.ToArray();
    }
    /// <summary>Whether any building the city could run matches: its running and counted sets only narrow those, so a
    /// city where none does is passed over without resolving either (as <see cref="CityBuildingRules.MayRun"/>).</summary>
    private static bool AnyCandidate(Simulation sim, City city, Func<BuildingLines, bool> match)
    {
        foreach (var id in CityData.Candidates(sim, city))
            if (match(BuildingLines.Of(sim.Content, sim.Content.Get<S.BuildingDef>(id)))) return true;
        return false;
    }
    private static void AddBonusLines(Simulation sim, IReadOnlyDictionary<string, int> bonuses, ModifierSink sink)
    {
        foreach (var bonus in bonuses.Keys.Order(StringComparer.Ordinal))
        {
            var def = sim.Content.Get<S.BonusDef>(bonus);
            sink.Add(bonus, "cities:happiness", def.Happiness);
            sink.Add(bonus, HealthKeys.Bonus, def.Health);
        }
    }
    internal static IReadOnlyDictionary<string, int> Bonuses(Simulation sim, City city) =>
        Bonuses(sim, city, CityData.Active(sim, city).ToArray());
    internal static IReadOnlyDictionary<string, int> Bonuses(Simulation sim, City city, IReadOnlyList<S.BuildingDef> buildings)
    {
        var result = new SortedDictionary<string, int>(StringComparer.Ordinal);
        foreach (var pair in Available(sim, city)) result[pair.Key] = pair.Value;
        foreach (var building in buildings)
        {
            // The totals do not depend on the order, and most buildings grant no extra bonuses.
            if (building.ExtraFreeBonuses.IsEmpty)
            {
                if (building.FreeBonus is { } only) AddFree(sim, building, only, result);
                continue;
            }
            foreach (var bonus in building.ExtraFreeBonuses.Keys.Append(building.FreeBonus).OfType<string>().Distinct(StringComparer.Ordinal))
                AddFree(sim, building, bonus, result);
        }
        foreach (var building in buildings)
            if (building.NoBonus is { } bonus) result.Remove(bonus);
        return result;
    }
    private static void AddFree(Simulation sim, S.BuildingDef building, string bonus, SortedDictionary<string, int> result)
    {
        int count = FreeBonusCount(sim, building, bonus);
        if (count > 0) result[bonus] = result.GetValueOrDefault(bonus) + count;
    }
    // A count of -1 uses the world size. Zero grants no copies.
    internal static int FreeBonusCount(Simulation sim, S.BuildingDef building, string bonus)
    {
        int count = building.FreeBonus == bonus ? building.FreeBonusCount : 0;
        if (count == -1) count = sim.Content.TryGet<S.WorldSizeDef>(sim.Settings.WorldSize ?? "", out var world) ? world.NumFreeBuildingBonuses : 0;
        return Math.Max(0, count) + Math.Max(0, building.ExtraFreeBonuses.GetValueOrDefault(bonus));
    }
    /// <summary>Connected copies after exchanges with other players, plus what the city's own rules supply it
    /// (<see cref="ResourceAccess.Supplied"/>), so this agrees with <see cref="ResourceAccess.Counts"/>. Only resources
    /// the owner exchanges need a second lookup. Kept across scopes, threads and writes as well
    /// (<see cref="KeptQuery{TKey,TValue}"/>), under this source's own promise: every vicinity requirement and power
    /// question of every scoring thread asks it.</summary>
    internal static IReadOnlyDictionary<string, int> Available(Simulation sim, City city) =>
        CityReadScope.Run(sim, scope => CityReadScope.Memo(scope.Available, city,
            () => AvailableKept.Get(sim, city.Id, () => AvailableUncached(sim, city))));
    private static readonly KeptQuery<int, IReadOnlyDictionary<string, int>> AvailableKept =
        new("cities:available_resources", new CityData.BuildingsReader(), KeptAnswerEquality.Dictionary<string, int>());
    private static IReadOnlyDictionary<string, int> AvailableUncached(Simulation sim, City city)
    {
        var network = sim.Rules().Resources;
        var physical = network.ConnectedCounts(sim, city.Owner, city.Id);
        var exchanges = sim.Rules().Diplomacy;
        var traded = exchanges.ExchangedResources(sim, city.Owner);
        var supplied = ResourceAccess.Supplied(sim, city.Owner, city.Id);
        if (traded.Count == 0 && supplied.Count == 0) return physical;
        var result = new SortedDictionary<string, int>(StringComparer.Ordinal);
        if (traded.Count == 0) foreach (var pair in physical) result[pair.Key] = pair.Value;
        else
        {
            // One batched answer: asking per resource repeated the city's connectivity query and every deal scan.
            var wanted = physical.Keys.Concat(traded).Distinct(StringComparer.Ordinal).ToArray();
            foreach (var (bonus, available) in exchanges.AvailableResourceCounts(sim, city.Owner, city.Id, wanted))
                if ((int)available > 0) result[bonus] = (int)available;
        }
        foreach (var (bonus, copies) in supplied) result[bonus] = result.GetValueOrDefault(bonus) + (int)copies;
        return result;
    }
    /// <summary>Whether the building has any line for the owner's other cities (<see cref="BuildingLines.Global"/>, its
    /// class and area lines): every field they read. A field added to them must be added here too.</summary>
    internal static bool ReachesOtherCities(S.BuildingDef b) =>
        b.GlobalYieldModifiers != default || b.GlobalCommerceModifiers != default || b.GlobalHappiness != 0 || b.GlobalHealth != 0
        || b.GlobalFreeSpecialist != 0 || b.GlobalGreatPeopleRateModifier != 0 || b.GlobalMaintenanceModifier != 0
        || b.GlobalExperience != 0 || !b.GlobalBuildingExtraCommerces.IsEmpty
        || b.AreaHappiness != 0 || b.AreaHealth != 0 || b.AreaFreeSpecialist != 0 || b.AreaMaintenanceModifier != 0;
}
