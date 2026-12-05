using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using CivicDef = Ariel.Content.Schema.CivicDef;
using BuildingDef = Ariel.Content.Schema.BuildingDef;
using UnitDef = Ariel.Content.Schema.UnitDef;

namespace Ariel.Rules.Government;

internal sealed class CivicEffects : IModifierSource, IPlotStateReader
{
    // Civics read populations (the largest cities), plot owners and the work area, which follows the culture level alone.
    private static readonly IReadOnlyList<string> Unread =
        [CityStateDomains.Work, CityStateDomains.Queue, CityStateDomains.Culture, CityStateDomains.PlotCulture, CityStateDomains.Production,
            EconomyStateDomains.Treasury];

    /// <summary>Civic effects follow civics, buildings, units, plots, the work area and city sizes, never who works a
    /// city, what it builds, its culture points beyond its level, its production bookkeeping or the treasury.</summary>
    public IReadOnlyList<string>? UnreadDomains(ContentDb content) => CityStateDomains.UnreadThroughBuildings(Unread, content);
    /// <summary>A plot's civic changes follow the player's civics and the plot's improvement alone: the units, sizes and
    /// other nations a city's civic effects weigh are not asked for a plot.</summary>
    public IReadOnlyList<string>? UnreadForPlots(ContentDb content) => WorldStateDomains.NeverReadByPlotYields;

    public void Contribute(ModifierContext context, ModifierSink sink)
    {
        // A city's running buildings are the same for every civic it runs, so they are resolved once per calculation.
        var buildings = context.Scope == ModifierScope.City && context.City is { } subject ? ActiveBuildings(context.Sim, subject) : null;
        // Every plot calculation asks this too, so the held civics are sorted in one array rather than through LINQ.
        var held = context.Sim.State.PlayerById(context.Player).Civics.Values.ToArray();
        Array.Sort(held, StringComparer.Ordinal);
        foreach (var id in held) Contribute(context, context.Sim.Content.Get<CivicDef>(id), buildings, sink);
        if (context.Scope == ModifierScope.City && context.City is { } affectedCity)
            CivicAnger(context.Sim, affectedCity, sink);
        if (context.Scope != ModifierScope.Player) return;
        foreach (var city in context.Sim.State.Cities.Where(city => city.Owner == context.Player))
        {
            // Few buildings change anarchy, and resolving every city's running buildings is most of a player calculation.
            if (!CityBuildingRules.MayRun(context.Sim, city, b => b.AnarchyModifier != 0)) continue;
            foreach (var building in ActiveBuildings(context.Sim, city)) sink.Add(building.Id, "government:anarchy_percent", building.AnarchyModifier);
        }
    }
    private static void Contribute(ModifierContext context, CivicDef civic, IReadOnlyList<BuildingDef>? buildings, ModifierSink sink)
    {
        // The civic's plain modifiers are data; the typed rules below need more than the calculation's subject.
        foreach (var effect in civic.Effects)
            if (effect.Scope == context.Scope) sink.Apply(civic.Id, effect);
        if (context.Scope == ModifierScope.City && context.City is { } city) City(context.Sim, city, civic, buildings!, sink);
        if (context.Scope == ModifierScope.Player) Player(context.Sim, civic, sink);
        if (context.Scope == ModifierScope.Plot && context.Plot is { } tile)
        {
            var plot = context.ProposedPlot ?? context.Sim.State.Plots[tile.Value];
            if (plot.ActiveImprovement is { } improvement) sink.AddYield(civic.Id, civic.ImprovementYieldChanges.GetValueOrDefault(improvement));
        }
    }
    private static void Player(Simulation sim, CivicDef c, ModifierSink sink)
    {
        sink.Add(c.Id, "cities:max_conscript", GetWorldSizeMaxConscript(sim, c));
        // Unit support, supply, hurry permissions and civic upkeep already use the active definitions in Economy.
    }
    private static int GetWorldSizeMaxConscript(Simulation sim, CivicDef civic)
    {
        int modifier = string.IsNullOrEmpty(sim.Settings.WorldSize) ? 0
            : sim.Content.Get<WorldSizeDef>(sim.Settings.WorldSize).MaxConscriptModifier;
        return civic.MaxConscript * Math.Max(0, 100 + modifier) / 100;
    }
    private static IReadOnlyList<BuildingDef> ActiveBuildings(Simulation sim, City city) => CityBuildingRules.Running(sim, city);
    private static void City(Simulation sim, City city, CivicDef c, IReadOnlyList<BuildingDef> buildings, ModifierSink sink)
    {
        Capital(city, c, buildings, sink);
        Wellbeing(sim, city, c, buildings, sink);
        // Every city calculation asks every civic the player runs, and few civics change specialists or buildings, so a
        // civic without such changes is passed over: it would add only zero lines.
        if (!c.SpecialistExtraCommerces.IsZero) SpecialistCommerce(sim.Rules().Commerce, c.Id, c.SpecialistExtraCommerces * 100, sink);
        if (c.BuildingClassCommerceChanges.IsEmpty && c.BuildingHappinessChanges.IsEmpty && c.BuildingHealthChanges.IsEmpty) return;
        foreach (var b in buildings)
        {
            sink.AddCommerce(c.Id, c.BuildingClassCommerceChanges.GetValueOrDefault(b.DefaultBuilding));
            sink.Add(c.Id, "cities:happiness", c.BuildingHappinessChanges.GetValueOrDefault(b.DefaultBuilding));
            // Cities counts a civic's change to a kind of building as building health (HealthKeys.Building).
            sink.Add(c.Id, "cities:building_health", c.BuildingHealthChanges.GetValueOrDefault(b.DefaultBuilding));
        }
    }
    private static void CivicAnger(Simulation sim, City city, ModifierSink sink)
    {
        var others = sim.State.Players.Where(p => p.Id != city.Owner && PlayerRules.IsNation(sim, p.Id)
            && sim.TeamOf(p.Id).Id != sim.TeamOf(city.Owner).Id)
            .Select(p => new { Player = p, Cities = sim.State.Cities.Count(c => c.Owner == p.Id) }).ToArray();
        int possible = others.Sum(p => p.Cities);
        if (possible == 0) return;
        var owner = sim.State.PlayerById(city.Owner);
        foreach (var civic in sim.Content.Get<CivicDef>().All.Where(c => c.CivicPercentAnger != 0 && c.Option is not null))
        {
            if (owner.Civics.GetValueOrDefault(civic.Option!) == civic.Id) continue;
            int count = others.Where(p => p.Player.Civics.GetValueOrDefault(civic.Option!) == civic.Id).Sum(p => p.Cities);
            sink.Add(civic.Id, "cities:civic_percent_anger", (long)civic.CivicPercentAnger * count / possible);
        }
    }
    private static void Capital(City city, CivicDef c, IReadOnlyList<BuildingDef> buildings, ModifierSink sink)
    {
        if (!buildings.Any(b => b.Capital)) return;
        if (c.CapitalYieldModifiers != default) sink.AddYield(c.Id + ":capital", c.CapitalYieldModifiers, true);
        if (c.CapitalCommerceModifiers != default) sink.AddCommerce(c.Id + ":capital", c.CapitalCommerceModifiers, true);
        sink.Add(c.Id, "cities:no_unhappiness", c.NoCapitalUnhappiness ? 1 : 0);
    }
    private static void Wellbeing(Simulation sim, City city, CivicDef c, IReadOnlyList<BuildingDef> buildings, ModifierSink sink)
    {
        if (c.HappyPerMilitaryUnit != 0)
        {
            int military = sim.State.UnitsAt(city.Position).Count(u => u.Owner == city.Owner && sim.Content.Get<UnitDef>(u.Type).MilitaryHappiness);
            sink.Add(c.Id, "cities:happiness", military * c.HappyPerMilitaryUnit);
        }
        if (c.LargestCityHappiness != 0) LargestCities(sim, city, c, sink);
        if (c.FeatureHappinessChanges.Count == 0 && c.ImprovementHealthPercentChanges.Count == 0) return;
        long featureHappy = 0, improvementHealth = 0;
        foreach (var tile in sim.Rules().CityWork.WorkArea(sim, city.Id))
        {
            var plot = sim.State.Plots[tile.Value];
            if (plot.Owner != city.Owner) continue;
            if (plot.Feature is { } f) featureHappy += c.FeatureHappinessChanges.GetValueOrDefault(f);
            if (plot.ActiveImprovement is { } i) improvementHealth += c.ImprovementHealthPercentChanges.GetValueOrDefault(i);
        }
        sink.Add(c.Id + ":features", "cities:happiness", featureHappy);
        sink.Add(c.Id + ":improvements", "cities:health", improvementHealth / 100);
    }
    private static void LargestCities(Simulation sim, City city, CivicDef c, ModifierSink sink)
    {
        int count = sim.Content.Get<WorldSizeDef>(sim.Settings.WorldSize!).TargetNumCities;
        bool largest = sim.State.Cities.Where(x => x.Owner == city.Owner).OrderByDescending(x => x.Population).ThenBy(x => x.Id)
            .Take(count).Any(x => x.Id == city.Id);
        if (largest) sink.Add(c.Id + ":largest", "cities:happiness", c.LargestCityHappiness);
    }
    // Every specialist's extra commerce, under each type's targeted specialist key aimed at all specialists.
    private static void SpecialistCommerce(CommerceRoster commerce, string source, CommerceVector value, ModifierSink sink)
    {
        var keys = commerce.Names("cities:specialist_", "_hundredths:all");
        for (int i = 0; i < keys.Length; i++) sink.Add(source, keys[i], value[commerce.Types[i]]);
    }
}
