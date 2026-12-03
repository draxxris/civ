using System.Runtime.CompilerServices;
using Ariel.Content;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

/// <summary>A building's ledger lines that depend on its definition alone, in the order <see cref="BuildingEffects"/>
/// adds them, built once per definition and content database. Every city calculation adds these for each of the
/// city's running buildings (about 36 late in a game) and each building of the owner's other cities that reaches
/// them, and most of a building's fields are zero: building the lines once leaves only the city's own questions
/// (which bonuses, techs, power and buildings it has) to each calculation, and no source name is concatenated again.
/// <para>Each part is made by the sink's own add calls on a sink that starts with the content's commerce types, as a
/// city calculation's sink does (<see cref="ModifierSink.Collect(ModifierContext)"/>), so the lines, their order and
/// the typed vectors they add are those the calls would make there (<see cref="ModifierSink.AddLines"/>). A map is
/// ordered by key here, which is the order the contribution visits it in.</para></summary>
internal sealed class BuildingLines
{
    /// <summary>Flat and percent yields.</summary>
    public LedgerLine[] Yields { get; }
    /// <summary>Percent yields while the city is powered.</summary>
    public LedgerLine[] Power { get; }
    /// <summary>Commerce, hurry anger and the city numbers, after <see cref="Power"/>.</summary>
    public LedgerLine[] Numbers { get; }
    /// <summary>Lines for each bonus the building names in its bonus yield, happiness or health maps, in ordinal
    /// order: for a city that has the bonus.</summary>
    public (string Bonus, LedgerLine[] Lines)[] Bonuses { get; }
    /// <summary>Specialist slots and free specialists, after the bonus lines.</summary>
    public LedgerLine[] Specialists { get; }
    /// <summary>Yields for each vicinity bonus, in ordinal order: for a city with that bonus in its vicinity.</summary>
    public (string Bonus, LedgerLine[] Lines)[] Vicinity { get; }
    /// <summary>Lines for each tech the building names in its tech maps, in ordinal order: for a team that knows it.</summary>
    public (string Tech, LedgerLine[] Lines)[] Techs { get; }
    /// <summary>Commerce the counted building keeps after it is obsolete.</summary>
    public LedgerLine[] Safe { get; }
    /// <summary>Whether the building adds anything to the owner's other cities (<see cref="BuildingEffects.ReachesOtherCities"/>).</summary>
    public bool ReachesOtherCities { get; }
    /// <summary>Global yields, commerce and numbers, for every city of the owner.</summary>
    public LedgerLine[] Global { get; }
    /// <summary>Commerce for each class of building a city runs, by class.</summary>
    public IReadOnlyDictionary<string, LedgerLine[]> GlobalByClass { get; }
    /// <summary>Numbers for every city of the owner on the building's own area.</summary>
    public LedgerLine[] Area { get; }

    /// <summary>The definition's lines in this content database.</summary>
    public static BuildingLines Of(ContentDb content, S.BuildingDef building)
    {
        // Asked for every building of every city calculation, so a hit makes no closure.
        var table = Tables.GetValue(content, static _ => new());
        return table.TryGetValue(building, out var lines) ? lines : table.GetValue(building, b => new BuildingLines(content, b));
    }
    // Definitions are frozen with their database. The commerce types are the database's, so the lines are kept per
    // database as well as per definition.
    private static readonly ConditionalWeakTable<ContentDb, ConditionalWeakTable<S.BuildingDef, BuildingLines>> Tables = new();

    private BuildingLines(ContentDb content, S.BuildingDef b)
    {
        LedgerLine[] Make(Action<ModifierSink> add)
        {
            var sink = new ModifierSink(content.Commerce);
            add(sink);
            return sink.Lines.ToArray();
        }
        Yields = Make(sink => { sink.AddYield(b.Id, b.YieldChanges); sink.AddYield(b.Id, b.YieldModifiers, true); });
        Power = Make(sink => sink.AddYield(b.Id + ":power", b.PowerYieldModifiers, true));
        Numbers = Make(sink =>
        {
            sink.AddCommerce(b.Id, b.CommerceChanges); sink.AddCommerce(b.Id, b.CommerceModifiers, true);
            sink.Add(b.Id, "cities:hurry_anger_percent", b.HurryAngerModifier);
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
        });
        Bonuses = Keyed(b.BonusYieldChanges.Keys.Concat(b.BonusYieldModifiers.Keys).Concat(b.BonusHappinessChanges.Keys)
            .Concat(b.BonusHealthChanges.Keys), bonus => Make(sink =>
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
        }));
        Specialists = Make(sink =>
        {
            foreach (var slot in b.SpecialistSlots.OrderBy(p => p.Key, StringComparer.Ordinal)) sink.Add(b.Id, "cities:slots:" + slot.Key, slot.Value);
            foreach (var free in b.FreeSpecialistCounts.OrderBy(p => p.Key, StringComparer.Ordinal)) sink.Add(b.Id, "cities:free:" + free.Key, free.Value);
        });
        Vicinity = Keyed(b.VicinityBonusYieldChanges.Keys,
            bonus => Make(sink => sink.AddYield(b.Id + ":vicinity:" + bonus, b.VicinityBonusYieldChanges[bonus])));
        Techs = Keyed(b.TechYieldChanges.Keys.Concat(b.TechYieldModifiers.Keys).Concat(b.TechCommerceChanges.Keys)
            .Concat(b.TechSpecialistChanges.Keys), tech => Make(sink =>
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
        }));
        Safe = Make(sink => sink.AddCommerce(b.Id + ":safe", b.ObsoleteSafeCommerceChanges));
        ReachesOtherCities = BuildingEffects.ReachesOtherCities(b);
        Global = Make(sink =>
        {
            if (b.GlobalYieldModifiers != default) sink.AddYield(b.Id + ":global", b.GlobalYieldModifiers, true);
            if (b.GlobalCommerceModifiers != default) sink.AddCommerce(b.Id + ":global", b.GlobalCommerceModifiers, true);
            sink.Add(b.Id, "cities:happiness", b.GlobalHappiness); sink.Add(b.Id, HealthKeys.Building, b.GlobalHealth);
            sink.Add(b.Id, "cities:free_specialists", b.GlobalFreeSpecialist);
            sink.Add(b.Id, "cities:great_people_percent", b.GlobalGreatPeopleRateModifier);
            sink.Add(b.Id, "cities:maintenance_percent", b.GlobalMaintenanceModifier);
            sink.Add(b.Id, "cities:experience", b.GlobalExperience);
        });
        GlobalByClass = b.GlobalBuildingExtraCommerces
            .Select(pair => (pair.Key, Lines: Make(sink => sink.AddCommerce(b.Id, pair.Value))))
            .Where(pair => pair.Lines.Length > 0)
            .ToDictionary(pair => pair.Key, pair => pair.Lines, StringComparer.Ordinal);
        Area = Make(sink =>
        {
            sink.Add(b.Id, "cities:happiness", b.AreaHappiness); sink.Add(b.Id, HealthKeys.Building, b.AreaHealth);
            sink.Add(b.Id, "cities:free_specialists", b.AreaFreeSpecialist);
            sink.Add(b.Id, "cities:maintenance_percent", b.AreaMaintenanceModifier);
        });
    }

    // Each key once, in ordinal order, with its lines; a key whose lines are all zero is left out, since it adds
    // nothing wherever it applies.
    private static (string, LedgerLine[])[] Keyed(IEnumerable<string> keys, Func<string, LedgerLine[]> lines) =>
        keys.Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal)
            .Select(key => (key, lines(key))).Where(entry => entry.Item2.Length > 0).ToArray();
}
