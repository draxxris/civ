using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

internal static class CityData
{
    internal static CityRuleState Read(Simulation sim, City city) => city.Extensions.Get<CityRuleState>(sim.Content) ?? new();
    internal static CityRuleState Edit(Simulation sim, City city)
    {
        var state = city.Extensions.Get<CityRuleState>(sim.Content);
        if (state is not null) return state;
        state = new(); city.Extensions.Set(sim.Content, state); return state;
    }
    internal static CityPlayerState PlayerState(Simulation sim, int player) => sim.State.PlayerById(player).Extensions.Get<CityPlayerState>(sim.Content) ?? new();
    internal static S.EraDef Era(Simulation sim, int player) => EraStanding.Current(sim, player);
    internal static S.GameSpeedDef Speed(Simulation sim) => sim.Content.Get<S.GameSpeedDef>(sim.Settings.GameSpeed);
    internal static S.HandicapDef Handicap(Simulation sim) => sim.Content.Get<S.HandicapDef>(sim.Settings.Handicap);
    internal static S.WorldSizeDef World(Simulation sim) =>
        sim.Content.TryGet<S.WorldSizeDef>(sim.Settings.WorldSize ?? "", out var chosen) ? chosen
        : sim.Content.Get<S.WorldSizeDef>().All.First();
    internal static S.RuleConstants Constants(Simulation sim) => sim.Content.Get<S.RuleConstantsDef>().All.Single().Values;
    internal static int Raw(Simulation sim, string key, int fallback) => sim.Content.Get<S.RuleConstantsDef>().All.Single().Int(key, fallback);
    internal static IEnumerable<City> Owned(Simulation sim, int player) => sim.State.Cities.Where(c => c.Owner == player).OrderBy(c => c.Id);
    /// <summary>Constructed and granted buildings: every building the city could run. The running sets below only
    /// narrow it.</summary>
    internal static IEnumerable<string> Candidates(Simulation sim, City city) => city.Buildings.Concat(FreeBuildings(sim, city));
    /// <summary>The buildings the city runs. Kept across scopes, threads and writes that leave buildings, grants and power
    /// alone, as <see cref="EffectiveBuildings"/> is: production eligibility asks it of each city once per scoring
    /// thread.</summary>
    internal static IEnumerable<S.BuildingDef> Active(Simulation sim, City city) => CityReadScope.Run(sim, scope =>
        CityReadScope.Memo(scope.Active, city, () => ActiveKept.Get(sim, city.Id, () =>
        {
            // Power is a whole-area question (clean power anywhere in the team's area, or the city's own sources and
            // their resources), so it is asked only of a city that holds a building needing it.
            bool? powered = null;
            var buildings = Candidates(sim, city)
                .Where(id => !sim.Content.Get<S.BuildingDef>(id).RequiresPower || (powered ??= IsPowered(sim, city)));
            return CityBuildingRules.Active(sim, city, buildings);
        })));
    private static readonly KeptQuery<int, IReadOnlyList<S.BuildingDef>> ActiveKept =
        new("cities:active_buildings", new BuildingsReader(), KeptAnswerEquality.Sequence<S.BuildingDef>());
    // Power sources do not require power. Exclude consumers before resolving sources and their resources.
    internal static IReadOnlyList<S.BuildingDef> ActiveWithoutPower(Simulation sim, City city) => CityReadScope.Run(sim, scope =>
        CityReadScope.Memo(scope.ActiveWithoutPower, city, () => CityBuildingRules.Active(sim, city, Candidates(sim, city)
            .Where(id => !sim.Content.Get<S.BuildingDef>(id).RequiresPower))));
    /// <summary>What power and building-set answers read: cities' owners, places and running buildings, with those
    /// buildings' requirements, grants and resources, as building effects do (<see cref="BuildingEffects"/>), and nothing
    /// a turn tallies, units, sight or worker orders.</summary>
    internal sealed class BuildingsReader : IStateReader
    {
        public IReadOnlyList<string>? UnreadDomains(ContentDb content) =>
            CityStateDomains.UnreadThroughBuildings(CityStateDomains.NeverReadByBuildings, content);
    }
    // Every wellbeing, building and yield query asks for power, each in a read span of its own, and the area question
    // resolves the buildings of every city the team has in the area: kept across writes, it is answered once per
    // building, grant or resource change instead.
    private static readonly KeptQuery<(int Team, int Area), bool> AreaCleanPowerKept = new("cities:area_clean_power", new BuildingsReader());
    private static readonly KeptQuery<int, (bool Powered, bool Dirty)> LocalPowerKept = new("cities:local_power", new BuildingsReader());
    internal static bool IsAreaCleanPower(Simulation sim, City city) => CityReadScope.Run(sim, scope =>
    {
        int team = sim.TeamOf(city.Owner).Id, area = sim.State.PlotAt(city.Position).AreaId;
        return CityReadScope.Memo(scope.AreaCleanPower, (team, area), () => AreaCleanPowerKept.Get(sim, (team, area), () => sim.State.Cities
            .Where(c => sim.TeamOf(c.Owner).Id == team && sim.State.PlotAt(c.Position).AreaId == area)
            .Any(c => ActiveWithoutPower(sim, c).Any(b => b.AreaCleanPower))));
    });
    internal static bool ProvidesLocalPower(Simulation sim, City city, S.BuildingDef building, IReadOnlyDictionary<string, int> bonuses) =>
        building.ProducesPower || building.PowerBonus is { } bonus && bonuses.GetValueOrDefault(bonus) > 0;
    /// <summary>Whether the city's own running buildings power it, and whether every such source is dirty.</summary>
    private static (bool Powered, bool Dirty) LocalPower(Simulation sim, City city) => CityReadScope.Run(sim, scope =>
        CityReadScope.Memo(scope.LocalPower, city, () => LocalPowerKept.Get(sim, city.Id, () =>
        {
            var buildings = ActiveWithoutPower(sim, city);
            var bonuses = BuildingEffects.Bonuses(sim, city, buildings);
            var sources = buildings.Where(b => ProvidesLocalPower(sim, city, b, bonuses)).ToArray();
            return (sources.Length > 0, sources.Length > 0 && sources.All(b => b.DirtyPower));
        })));
    internal static bool IsPowered(Simulation sim, City city) =>
        IsAreaCleanPower(sim, city) || LocalPower(sim, city).Powered;
    internal static bool IsDirtyPower(Simulation sim, City city) => !IsAreaCleanPower(sim, city) && LocalPower(sim, city).Dirty;
    /// <summary>Every building the city runs, free grants included. The whole-empire building, grant and power work is
    /// shared by the scope: an eligibility pass asks this once per candidate and would otherwise repeat it 600 times.
    /// It is also kept across scopes, threads and writes that leave buildings and grants alone: an empire-wide building
    /// class requirement asks it of every city the player owns, from every AI scoring thread.</summary>
    internal static IReadOnlyList<S.BuildingDef> EffectiveBuildings(Simulation sim, City city) => CityReadScope.Run(sim, scope =>
        CityReadScope.Memo(scope.Effective, city, () => EffectiveKept.Get(sim, city.Id,
            () => CityBuildingRules.Effective(sim, city, city.Buildings.Concat(FreeBuildings(sim, city))).ToArray())));
    private static readonly KeptQuery<int, IReadOnlyList<S.BuildingDef>> EffectiveKept =
        new("cities:effective_buildings", new BuildingsReader(), KeptAnswerEquality.Sequence<S.BuildingDef>());
    /// <summary>How many buildings of each class the player's cities run, free grants included
    /// (<see cref="EffectiveBuildings"/>): what an empire-wide building class requirement counts. Every candidate
    /// building with such a requirement asks it, from every AI scoring thread, so it is memoized in the scope and kept
    /// across writes that leave buildings, grants and city owners alone.</summary>
    internal static IReadOnlyDictionary<string, int> EmpireClassCounts(Simulation sim, int player) => CityReadScope.Run(sim, scope =>
        CityReadScope.Memo(scope.EmpireClasses, player, () => EmpireClassesKept.Get(sim, player, () =>
        {
            var counts = new Dictionary<string, int>(StringComparer.Ordinal);
            foreach (var city in sim.State.Cities)
                if (city.Owner == player)
                    foreach (var building in EffectiveBuildings(sim, city))
                        counts[building.DefaultBuilding] = counts.GetValueOrDefault(building.DefaultBuilding) + 1;
            return counts;
        })));
    private static readonly KeptQuery<int, IReadOnlyDictionary<string, int>> EmpireClassesKept =
        new("cities:empire_building_classes", new BuildingsReader(), KeptAnswerEquality.Dictionary<string, int>());
    internal static string? ResolveBuilding(Simulation sim, City city, string category)
    {
        string civilization = sim.State.PlayerById(city.Owner).Civilization;
        if (sim.IsOptionEnabled("foundation:gameoption_assimilation") && Read(sim, city).OriginalCivilization is { Length: > 0 } original)
            civilization = original;
        var overrides = sim.Content.Get<S.CivilizationDef>(civilization).BuildingOverrides;
        string? resolved = overrides.GetValueOrDefault(category, category);
        return resolved is { Length: > 0 } && sim.Content.TryGet<S.BuildingDef>(resolved, out _) ? resolved : null;
    }
    internal static IEnumerable<string> FreeBuildings(Simulation sim, City city) => CityReadScope.Run(sim, scope =>
        CityReadScope.Memo(scope.FreeBuildings, city, () => GrantCategories(sim, scope, city.Owner)
            .Select(category => ResolveBuilding(sim, city, category)).OfType<string>().Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToArray()));
    // Grants depend only on the receiving owner: its team's constructed sources and what features grant it.
    private static SortedSet<string> GrantCategories(Simulation sim, CityReadScope scope, int owner) => CityReadScope.Memo(scope.GrantCategories, owner, () =>
    {
        var categories = new SortedSet<string>(StringComparer.Ordinal);
        int team = sim.TeamOf(owner).Id;
        foreach (var source in sim.State.Cities.Where(c => sim.TeamOf(c.Owner).Id == team).OrderBy(c => c.Id))
        {
            // Only constructed sources initiate grants. This keeps grant cycles from creating their own sources.
            // Activity only narrows the constructed set, so a city that built no granting building is not resolved.
            if (!source.Buildings.Any(id => sim.Content.Get<S.BuildingDef>(id).FreeBuilding is { Length: > 0 })) continue;
            foreach (var building in CityBuildingRules.Active(sim, source, source.Buildings))
                if (building.FreeBuilding is { Length: > 0 } category && (source.Owner == owner || building.TeamShare))
                    categories.Add(category);
        }
        foreach (var grants in sim.Rules().FreeBuildingGrants)
            categories.UnionWith(grants.Grants(sim, owner));
        return categories;
    });
    internal static ModifierSink Effects(Simulation sim, City city) => ModifierSink.Collect(ModifierContext.ForCity(sim, city.Owner, city));
    internal static TileId Tile(Simulation sim, City city) => sim.State.Grid.TileAt(city.Position);
    internal static IEnumerable<Player> LivingPlayers(Simulation sim)
    {
        var owners = sim.State.Cities.Select(c => c.Owner).Concat(sim.State.Units.Select(u => u.Owner)).ToHashSet();
        return sim.State.Players.Where(p => owners.Contains(p.Id));
    }
    internal static int OwnerCulturePercent(Simulation sim, City city)
    {
        var plot = sim.State.PlotAt(city.Position);
        long total = plot.Culture.Values.Sum();
        return total > 0 ? (int)(plot.Culture.GetValueOrDefault(city.Owner) * 100 / total) : 100;
    }
    internal static bool Coastal(Simulation sim, City city, int minimum = 0) => Coastal(sim, Tile(sim, city), minimum);
    internal static bool Coastal(Simulation sim, TileId tile, int minimum = 0)
    {
        foreach (var n in sim.State.Grid.Neighbors(tile))
        {
            var plot = sim.State.Plots[n.Value];
            if (!sim.Content.Get<S.TerrainDef>(plot.Terrain).IsWater || plot.IsLake) continue;
            if (minimum <= 0) return true;
            // Areas are all water or all land, so the size of a water plot's area counts only water.
            if (sim.State.AreaSize(plot.AreaId) >= minimum) return true;
        }
        return false;
    }
    private static readonly System.Collections.Concurrent.ConcurrentDictionary<string, string> EffectKeys = new(StringComparer.Ordinal);
    internal static long Effect(ModifierSink sink, string key) =>
        sink.Total(EffectKeys.GetOrAdd(key, static k => "cities:" + k));
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<ContentDb, System.Collections.Concurrent.ConcurrentDictionary<string, (S.CultureLevelDef[] Levels, bool HasRequirements)>> SortedCultureLevels = new();
    internal static IReadOnlyList<S.CultureLevelDef> Levels(Simulation sim, int player = 0, City? city = null)
    {
        var bySpeed = SortedCultureLevels.GetValue(sim.Content, static _ => new(StringComparer.Ordinal));
        var entry = bySpeed.GetOrAdd(sim.Settings.GameSpeed, static (speed, content) =>
        {
            var sorted = content.Get<S.CultureLevelDef>().All
                .OrderBy(l => l.SpeedThresholds[speed]).ThenBy(l => l.Id, StringComparer.Ordinal).ToArray();
            bool hasReqs = false;
            foreach (var l in sorted) if (l.Requirements is not Requirement.All { Items.Count: 0 }) { hasReqs = true; break; }
            return (sorted, hasReqs);
        }, sim.Content);
        if (!entry.HasRequirements) return entry.Levels;
        var filtered = new List<S.CultureLevelDef>(entry.Levels.Length);
        var ctx = new RequirementContext(sim, player, city);
        foreach (var l in entry.Levels)
            if (sim.Content.Requirements.Passes(l.Requirements, ctx)) filtered.Add(l);
        return filtered;
    }
    internal static int LevelIndex(Simulation sim, City city) => LevelIndex(sim, city, Levels(sim, city.Owner, city));
    internal static int LevelIndex(Simulation sim, City city, IReadOnlyList<S.CultureLevelDef> levels) => LevelIndex(sim, levels, city.Culture);
    /// <summary>The index among <paramref name="levels"/> of the level a city with <paramref name="culture"/> points has.</summary>
    internal static int LevelIndex(Simulation sim, IReadOnlyList<S.CultureLevelDef> levels, long culture)
    {
        int result = 0;
        for (int i = 0; i < levels.Count; i++)
            if (culture >= levels[i].SpeedThresholds[sim.Settings.GameSpeed]) result = i;
        return result;
    }
    internal static S.CultureLevelDef Level(Simulation sim, City city) => CityReadScope.Run(sim, scope => CityReadScope.Memo(scope.Level, city,
        () =>
        {
            var levels = Levels(sim, city.Owner, city);
            return levels[LevelIndex(sim, levels, city.Culture)];
        }));
}

/// <summary>Reusable ordered player/city phase adapter; calculations remain in small owning services. A phase that
/// names the state domains its step writes (<see cref="ITurnSystem.WriteDomains"/>) lets kept modifier contributions
/// survive it; null writes anything.</summary>
internal sealed class CityPhase(string name, int order, Action<Simulation, City> run, IReadOnlyList<string>? writes = null) : IPlayerTurnSystem
{
    public string Id => "cities:" + name;
    public int Order => order;
    public IReadOnlyList<string>? WriteDomains => writes;
    public void Run(Simulation sim, int player)
    {
        List<City>? owned = null;
        bool sorted = true;
        int prevId = int.MinValue;
        var cities = sim.State.Cities;
        for (int i = 0; i < cities.Count; i++)
        {
            var c = cities[i];
            if (c.Owner != player) continue;
            if (c.Id < prevId) sorted = false;
            prevId = c.Id;
            (owned ??= []).Add(c);
        }
        if (owned is null) return;
        if (!sorted) owned.Sort(static (a, b) => a.Id.CompareTo(b.Id));
        for (int i = 0; i < owned.Count; i++) run(sim, owned[i]);
    }
    public void Run(Simulation sim)
    {
        foreach (var player in sim.State.Players.OrderBy(p => p.Id)) Run(sim, player.Id);
    }
}
