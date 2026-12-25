using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Presentation;
using UnitDef = Ariel.Content.Schema.UnitDef;
using BuildingDef = Ariel.Content.Schema.BuildingDef;

namespace Ariel.Rules.Economy;

internal sealed class CityHurry : ICityHurryService, IModifierSource
{
    public HurryResult Calculate(Simulation sim, int cityId, string hurry)
    {
        var city = sim.State.CityById(cityId);
        var order = city.ProductionQueue[0];
        var production = sim.Rules().CityProduction.Calculate(sim, cityId, order.Kind, order.ContentId);
        var def = sim.Content.Get<HurryDef>(hurry);
        long left = Math.Max(0, production.Cost - order.Progress);
        int itemModifier = order.Kind switch
        {
            "cities:unit" => sim.Content.Get<UnitDef>(order.ContentId).HurryCostModifier,
            "cities:building" => sim.Content.Get<BuildingDef>(order.ContentId).HurryCostModifier,
            _ => 0, // projects have no surcharge of their own
        };
        long modifier = Math.Max(0, 100 + itemModifier);
        if (order.Progress == 0) modifier = modifier * Math.Max(0, 100 + EconomyData.Rules(sim).Values.NewHurryCostPercent) / 100;
        modifier = modifier * Math.Max(0, 100 + EconomyData.Effects(sim, city.Owner).Ledger.Total("economy:hurry_percent")) / 100;
        modifier = modifier * Math.Max(0, 100 + EconomyData.Civics(sim, city.Owner).Sum(c => c.HurryCostModifier)) / 100;
        modifier = Math.Max(1, modifier);
        long hurryCost = (left * modifier + 99) / 100;
        long gold = def.GoldPerProduction == 0 ? 0 : Math.Max(1, hurryCost * def.GoldPerProduction);
        int population = 0;
        long grant = left;
        if (def.ProductionPerPopulation > 0)
        {
            long extra = hurryCost * production.ModifierPercent / 100;
            long adjusted = extra == 0 ? hurryCost : (hurryCost * hurryCost + extra - 1) / extra;
            long perPopulation = Math.Max(1, def.ProductionPerPopulation * 100 / Math.Max(1, EconomyData.Speed(sim).HurryPercent));
            population = (int)Math.Max(1, (adjusted + perPopulation - 1) / perPopulation);
            grant = 100 * (population * perPopulation * production.ModifierPercent / 100) / modifier;
        }
        return new(gold, population, grant, new([
            new(hurry, "economy:hurry_factor_percent", modifier), new(hurry, "economy:hurry_cost", hurryCost),
            new(hurry, "economy:hurry_gold", gold), new(hurry, "economy:hurry_population", population),
            new(hurry, "economy:hurry_production", grant)]));
    }
    public string? Validate(Simulation sim, int player, int cityId, string hurry)
    {
        var city = sim.State.FindCity(cityId);
        if (city is null || city.Owner != player) return "Not your city";
        if (city.Extensions.TryGet<CityRuleState>(sim.Content)?.IsPuppet == true) return "Puppet cities cannot hurry production";
        if (ValidateMethod(sim, player, hurry) is { } methodError) return methodError;
        if (ValidateProduction(sim, city) is { } productionError) return productionError;
        return ValidatePayment(sim, player, city, Calculate(sim, cityId, hurry));
    }
    private static string? ValidateMethod(Simulation sim, int player, string hurry)
    {
        if (!sim.Content.TryGet<HurryDef>(hurry, out _)) return "Unknown hurry method";
        return EconomyData.Civics(sim, player).Any(c => c.Hurrys.GetValueOrDefault(hurry)) ? null : "No active civic permits this hurry method";
    }
    private static string? ValidateProduction(Simulation sim, City city)
    {
        if (GovernmentStatus.IsDisorder(sim, city)) return "City is in disorder";
        if (city.ProductionQueue.FirstOrDefault() is not { } order) return "No production to hurry";
        if (order.Kind == "economy:process") return "Processes cannot be hurried";
        var service = sim.Rules().CityProduction;
        if (!service.CanProduce(sim, city.Id, order.Kind, order.ContentId)) return "Production requirements are not met";
        return order.Progress >= service.Calculate(sim, city.Id, order.Kind, order.ContentId).Cost ? "Production is already complete" : null;
    }
    private static string? ValidatePayment(Simulation sim, int player, City city, HurryResult result)
    {
        if (sim.State.PlayerById(player).Treasury < result.Gold) return $"Not enough {Currency.Plural}";
        if (result.Population > city.Population / 2) return "Not enough population";
        return null;
    }
    public void Hurry(Simulation sim, int cityId, string hurry)
    {
        var city = sim.State.CityById(cityId);
        var order = city.ProductionQueue[0];
        var result = Calculate(sim, cityId, hurry);
        sim.State.PlayerById(city.Owner).Treasury -= result.Gold;
        city.Population -= result.Population;
        if (result.Population > 0) sim.Rules().CityWork.Assign(sim, cityId);
        city.ProductionQueue[0] = order with { Progress = order.Progress + result.Production };
        EconomyData.Edit(sim, city.Owner).HurriedCount++;
        if (sim.Content.Get<HurryDef>(hurry).Anger)
        {
            var state = city.Extensions.Get<EconomyCityState>(sim.Content) ?? new();
            state.HurryAngerTurns += AngerLength(sim, city);
            city.Extensions.Set(sim.Content, state);
        }
        sim.Events.Publish(new ProductionHurried(cityId, city.Owner, order.Kind, order.ContentId, hurry, result.Gold, result.Population, result.Production));
    }
    internal static int AngerLength(Simulation sim, City city)
    {
        long anger = EconomyData.Rules(sim).Values.HurryAngerDivisor;
        anger = anger * EconomyData.Speed(sim).HurryConscriptAngerPercent / 100;
        long mod = HurryAngerModifier(sim, city);
        anger = anger * Math.Max(0, 100 + mod) / 100;
        return (int)Math.Max(1, anger);
    }
    /// <summary>Hurry anger follows the city's anger turns and its running buildings, never a turn's other tallies, units,
    /// sight or worker orders.</summary>
    public IReadOnlyList<string>? UnreadDomains(ContentDb content) => CityStateDomains.UnreadThroughBuildings(Unread, content);
    private static readonly IReadOnlyList<string> Unread =
        CityStateDomains.NeverReadByBuildings.Where(d => d != EconomyStateDomains.HurryAnger).ToArray();
    /// <summary>Only city calculations.</summary>
    public bool ContributesTo(ModifierScope scope) => scope == ModifierScope.City;
    public void Contribute(ModifierContext context, ModifierSink sink)
    {
        if (context.Scope != ModifierScope.City || context.City is not { } city) return;
        int turns = city.Extensions.Get<EconomyCityState>(context.Sim.Content)?.HurryAngerTurns ?? 0;
        int length = AngerLength(context.Sim, city);
        int anger = (turns + length - 1) / length * EconomyData.Rules(context.Sim).Values.HurryPopulationAnger;
        sink.Add("economy:hurry", "cities:unhappiness", anger);
    }
    internal static void BuildingCompleted(Simulation sim, BuildingCompleted completed)
    {
        var building = sim.Content.Get<BuildingDef>(completed.Building);
        if (building.HurryAngerModifier == 0 || sim.State.FindCity(completed.City) is not { } city) return;
        var state = city.Extensions.Get<EconomyCityState>(sim.Content);
        if (state is not { HurryAngerTurns: > 0 }) return;

        long newMod = HurryAngerModifier(sim, city);
        long oldMod = newMod - building.HurryAngerModifier;
        long oldFactor = Math.Max(1, 100 + oldMod);
        long newFactor = Math.Max(0, 100 + newMod);
        state.HurryAngerTurns = (int)Math.Clamp((long)state.HurryAngerTurns * newFactor / oldFactor, 0, int.MaxValue);
    }
    private static long HurryAngerModifier(Simulation sim, City city) =>
        CityBuildingRules.Running(sim, city).Sum(b => (long)b.HurryAngerModifier);
    /// <summary>The anger decay's declaration: nothing. Most of a player's cities have no hurry anger, so the step usually
    /// writes nothing, and it widens by the anger turns (<see cref="EconomyStateDomains.HurryAnger"/>) only before it
    /// lowers a city's. Kept answers that read the anger turns then survive the turns no city has any.</summary>
    internal static readonly IReadOnlyList<string> DecayWrites = [];
    internal static void DecayAnger(Simulation sim, int player)
    {
        foreach (var city in EconomyData.Cities(sim, player))
        {
            if (city.Extensions.Get<EconomyCityState>(sim.Content) is not { } state) continue;
            int next = Math.Max(0, state.HurryAngerTurns - 1);
            if (next == state.HurryAngerTurns) continue;
            sim.WidenWriteWindow(EconomyStateDomains.HurryAngerOnly);
            state.HurryAngerTurns = next;
        }
    }
}
