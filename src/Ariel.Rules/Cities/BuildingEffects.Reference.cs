using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

/// <summary>A city calculation's building lines as every field of every building adds them, one call per field: the
/// reference the built lines (<see cref="BuildingLines"/>) must equal, line for line and in the same order, with the
/// same typed vectors. <see cref="Simulation.VerifyWrites"/> compares each city calculation with it.</summary>
internal sealed partial class BuildingEffects
{
    private static void VerifyCity(ModifierContext context)
    {
        var made = new ModifierSink(context.Sim.Content.Commerce);
        ContributeScoped(context, made);
        var reference = new ModifierSink(context.Sim.Content.Commerce);
        ContributeReference(context, reference);
        if (Same(made, reference)) return;
        int at = 0;
        while (at < made.Lines.Count && at < reference.Lines.Count && made.Lines[at] == reference.Lines[at]) at++;
        throw new InvalidOperationException($"Building effects for city {context.City?.Id} on turn {context.Sim.State.Turn} "
            + $"differ from the field-by-field reference: line {at} is {(at < made.Lines.Count ? made.Lines[at] : null)}, "
            + $"the reference has {(at < reference.Lines.Count ? reference.Lines[at] : null)}, or the typed vectors differ.");
    }
    /// <summary>Whether two sinks hold the same lines in the same order and the same typed vectors.</summary>
    internal static bool Same(ModifierSink a, ModifierSink b) => a.Lines.SequenceEqual(b.Lines)
        && a.FlatYield == b.FlatYield && a.PercentYield == b.PercentYield
        && a.FlatCommerce == b.FlatCommerce && a.PercentCommerce == b.PercentCommerce;
    /// <summary>The city calculation's lines, field by field.</summary>
    internal static void ContributeReference(ModifierContext context, ModifierSink sink) =>
        CityReadScope.Run(context.Sim, _ => { ContributeReferenceScoped(context, sink); return true; });
    private static void ContributeReferenceScoped(ModifierContext context, ModifierSink sink)
    {
        if (context.Scope != ModifierScope.City || context.City is not { } city) return;
        var sim = context.Sim;
        var bonuses = Bonuses(sim, city);
        var running = CityData.Active(sim, city).ToArray();
        foreach (var building in running) LocalReference(sim, city, building, running, bonuses, sink);
        foreach (var other in CityData.Owned(sim, city.Owner))
        {
            if (other != city && !CityBuildingRules.MayRun(sim, other, ReachesOtherCities)) continue;
            foreach (var building in CityData.Active(sim, other))
                if (ReachesOtherCities(building)) GlobalReference(sim, city, other, building, running, sink);
        }
        foreach (var building in CityData.EffectiveBuildings(sim, city))
            if (building.ObsoleteSafeCommerceChanges != default)
                sink.AddCommerce(building.Id + ":safe", building.ObsoleteSafeCommerceChanges);
        AddBonusLines(sim, bonuses, sink);
    }
    private static void LocalReference(Simulation sim, City city, S.BuildingDef b, S.BuildingDef[] running, IReadOnlyDictionary<string, int> bonuses, ModifierSink sink)
    {
        sink.AddYield(b.Id, b.YieldChanges); sink.AddYield(b.Id, b.YieldModifiers, true);
        if (b.PowerYieldModifiers != default && CityData.IsPowered(sim, city))
            sink.AddYield(b.Id + ":power", b.PowerYieldModifiers, true);
        sink.AddCommerce(b.Id, b.CommerceChanges); sink.AddCommerce(b.Id, b.CommerceModifiers, true);
        sink.Add(b.Id, "cities:hurry_anger_percent", b.HurryAngerModifier);
        AddNumbers(b, sink);
        AddMaps(b, running, bonuses, sink);
        AddVicinity(sim, city, b, bonuses, sink);
        if (b.TechYieldChanges.IsEmpty && b.TechYieldModifiers.IsEmpty && b.TechCommerceChanges.IsEmpty && b.TechSpecialistChanges.IsEmpty)
            return;
        foreach (var tech in sim.TeamOf(city.Owner).Techs)
        {
            var yields = b.TechYieldChanges.GetValueOrDefault(tech);
            var percent = b.TechYieldModifiers.GetValueOrDefault(tech);
            var commerce = b.TechCommerceChanges.GetValueOrDefault(tech);
            if (yields != default || percent != default || commerce != default)
            {
                string source = b.Id + ":" + tech;
                sink.AddYield(source, yields);
                sink.AddYield(source, percent, true);
                sink.AddCommerce(source, commerce);
            }
            if (b.TechSpecialistChanges.TryGetValue(tech, out var changes))
                foreach (var slot in changes.Slots.OrderBy(p => p.Key, StringComparer.Ordinal)) sink.Add(b.Id, "cities:slots:" + slot.Key, slot.Value);
        }
    }
    private static void AddNumbers(S.BuildingDef b, ModifierSink sink)
    {
        sink.Add(b.Id, "cities:happiness", b.Happiness);
        sink.Add(b.Id, "cities:food_kept_percent", b.FoodKept);
        sink.Add(b.Id, "cities:growth_percent", b.PopulationGrowthPercent);
        sink.Add(b.Id, "cities:free_specialists", b.FreeSpecialist);
        sink.Add(b.Id, "cities:maintenance_percent", b.MaintenanceModifier);
        sink.Add(b.Id, "cities:distance_maintenance_percent", b.DistanceMaintenanceModifier);
        sink.Add(b.Id, "cities:coastal_maintenance_percent", b.CoastalDistanceMaintenanceModifier);
        sink.Add(b.Id, "cities:count_maintenance_percent", b.CityCountMaintenancePercent);
        sink.Add(b.Id, "cities:great_people_percent", b.GreatPeopleRateModifier);
        sink.Add(b.Id, "cities:experience", b.Experience);
        sink.Add(b.Id, "cities:military_production_percent", b.MilitaryProductionModifier);
        sink.Add(b.Id, "cities:no_unhappiness", b.NoUnhappiness ? 1 : 0);
        sink.Add(b.Id, "cities:no_unhealthy_population", b.NoUnhealthyPopulation ? 1 : 0);
        sink.Add(b.Id, "cities:building_only_healthy", b.BuildingOnlyHealthy ? 1 : 0);
        sink.Add(b.Id, HealthKeys.Building, b.Health);
    }
    private static void AddMaps(S.BuildingDef b, S.BuildingDef[] running, IReadOnlyDictionary<string, int> bonuses, ModifierSink sink)
    {
        if (!b.BonusYieldChanges.IsEmpty || !b.BonusYieldModifiers.IsEmpty || !b.BonusHappinessChanges.IsEmpty || !b.BonusHealthChanges.IsEmpty)
        {
            foreach (var bonus in bonuses.Keys.Order(StringComparer.Ordinal))
            {
                var yields = b.BonusYieldChanges.GetValueOrDefault(bonus);
                var percent = b.BonusYieldModifiers.GetValueOrDefault(bonus);
                if (yields != default || percent != default)
                {
                    string source = b.Id + ":" + bonus;
                    sink.AddYield(source, yields);
                    sink.AddYield(source, percent, true);
                }
                sink.Add(b.Id, "cities:happiness", b.BonusHappinessChanges.GetValueOrDefault(bonus));
                sink.Add(b.Id, HealthKeys.Bonus, b.BonusHealthChanges.GetValueOrDefault(bonus));
            }
        }
        if (!b.SpecialistSlots.IsEmpty)
            foreach (var slot in b.SpecialistSlots.OrderBy(p => p.Key, StringComparer.Ordinal)) sink.Add(b.Id, "cities:slots:" + slot.Key, slot.Value);
        if (!b.FreeSpecialistCounts.IsEmpty)
            foreach (var free in b.FreeSpecialistCounts.OrderBy(p => p.Key, StringComparer.Ordinal)) sink.Add(b.Id, "cities:free:" + free.Key, free.Value);
        if (!b.BuildingHappinessChanges.IsEmpty)
            foreach (var other in running) sink.Add(b.Id, "cities:happiness", b.BuildingHappinessChanges.GetValueOrDefault(other.DefaultBuilding));
    }
    private static void AddVicinity(Simulation sim, City city, S.BuildingDef b, IReadOnlyDictionary<string, int> bonuses, ModifierSink sink)
    {
        if (b.VicinityBonusYieldChanges.IsEmpty) return;
        foreach (var pair in b.VicinityBonusYieldChanges.OrderBy(p => p.Key, StringComparer.Ordinal))
            if (VicinityBonuses.Has(sim, city, pair.Key, bonuses)) sink.AddYield(b.Id + ":vicinity:" + pair.Key, pair.Value);
    }
    private static void GlobalReference(Simulation sim, City city, City origin, S.BuildingDef b, S.BuildingDef[] running, ModifierSink sink)
    {
        if (b.GlobalYieldModifiers != default) sink.AddYield(b.Id + ":global", b.GlobalYieldModifiers, true);
        if (b.GlobalCommerceModifiers != default) sink.AddCommerce(b.Id + ":global", b.GlobalCommerceModifiers, true);
        sink.Add(b.Id, "cities:happiness", b.GlobalHappiness); sink.Add(b.Id, HealthKeys.Building, b.GlobalHealth);
        sink.Add(b.Id, "cities:free_specialists", b.GlobalFreeSpecialist);
        sink.Add(b.Id, "cities:great_people_percent", b.GlobalGreatPeopleRateModifier);
        sink.Add(b.Id, "cities:maintenance_percent", b.GlobalMaintenanceModifier);
        sink.Add(b.Id, "cities:experience", b.GlobalExperience);
        if (!b.GlobalBuildingExtraCommerces.IsEmpty)
            foreach (var local in running) sink.AddCommerce(b.Id, b.GlobalBuildingExtraCommerces.GetValueOrDefault(local.DefaultBuilding));
        if (sim.State.PlotAt(city.Position).AreaId != sim.State.PlotAt(origin.Position).AreaId) return;
        sink.Add(b.Id, "cities:happiness", b.AreaHappiness); sink.Add(b.Id, HealthKeys.Building, b.AreaHealth);
        sink.Add(b.Id, "cities:free_specialists", b.AreaFreeSpecialist);
        sink.Add(b.Id, "cities:maintenance_percent", b.AreaMaintenanceModifier);
    }
}
