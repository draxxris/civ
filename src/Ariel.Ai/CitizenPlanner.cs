using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Use the Cities governor for growth. When soldiers are urgently needed, emphasize production
/// without assigning more citizens or less food than the city can support.</summary>
internal sealed class CitizenPlanner(AiContext ctx, ArmyPlan army)
{
    private sealed record Choice(TileId Tile, YieldVector Yield);

    public void Plan()
    {
        int? gpFarmId = SelectGreatPersonFarm();
        foreach (var city in ctx.Cities.OrderBy(c => c.Id))
        {
            var wellbeing = ctx.Service<ICityWellbeingService>().Calculate(ctx.Sim, city.Id);
            bool isGpFarm = gpFarmId == city.Id && !TrainingSoldiers(city) && city.Population >= 10 && wellbeing.FoodPenalty == 0;
            bool avoid = (wellbeing.Happy <= wellbeing.Unhappy && city.Population >= 4) || isGpFarm;
            ctx.Issue(new SetCityAssignmentsCommand { Player = ctx.PlayerId, CityId = city.Id, Automatic = true, AvoidGrowth = avoid });
            // Only the garrison and threat matter here; the full view would recalculate yields and wellbeing.
            if (CityView.GarrisonOf(ctx, city) < army.DesiredGarrisonAt(city.Position, CityView.ThreatOf(ctx, city)) || TrainingSoldiers(city))
                Emphasize(city, wellbeing, avoid, prodWeight: 12, foodWeight: 4, commerceWeight: 1);
            else if (!avoid && ctx.Strategy?.Posture is StrategicPosture.Develop or StrategicPosture.Stabilize
                && city.Population >= 6 && !TrainingExpansion(city))
            {
                var (pw, fw, cw) = ctx.Personality.Archetype switch
                {
                    PersonalityArchetype.Scientific => (6, 6, 12),
                    PersonalityArchetype.Aggressive => (10, 6, 6),
                    PersonalityArchetype.Cultural or PersonalityArchetype.Economic => (7, 6, 10),
                    _ => (8, 6, 8),
                };
                Emphasize(city, wellbeing, avoid, prodWeight: pw, foodWeight: fw, commerceWeight: cw);
            }
        }
    }

    /// <summary>Designate one mature, non-capital high-food city with non-citizen specialist slots as the empire's
    /// Great Person farm so <see cref="ICityWorkService"/> converts its food surplus into Great People for Golden Ages.</summary>
    private int? SelectGreatPersonFarm()
    {
        if (ctx.Cities.Count < 5) return null;
        var yields = ctx.Service<ICityYieldService>();
        int? bestId = null;
        long bestFood = -1;
        foreach (var city in ctx.Cities.OrderBy(c => c.Id))
        {
            if (city.Population < 10 || !HasGreatPersonSlots(city)) continue;
            if (city.Buildings.Any(b => ctx.Sim.Content.Get<BuildingDef>(b).Capital)) continue;
            long food = yields.Calculate(ctx.Sim, city.Id).Yields.Food;
            if (food > bestFood) { bestFood = food; bestId = city.Id; }
        }
        return bestId;
    }

    private bool HasGreatPersonSlots(City city) => city.Buildings.Any(b =>
        ctx.Sim.Content.Get<BuildingDef>(b).SpecialistSlots.Any(kv => kv.Value > 0 && kv.Key != "foundation:specialist_citizen"));

    private bool TrainingSoldiers(City city) => city.ProductionQueue.FirstOrDefault() is { Kind: "cities:unit" } head
        && ctx.Catalog.Roles.GetValueOrDefault(head.ContentId) is UnitRole.Melee or UnitRole.Siege;

    private bool TrainingExpansion(City city) => city.ProductionQueue.FirstOrDefault() is { Kind: "cities:unit" } head
        && ctx.Catalog.Roles.GetValueOrDefault(head.ContentId) is UnitRole.Settler or UnitRole.Worker;

    private void Emphasize(City city, CityWellbeing wellbeing, bool avoid, int prodWeight, int foodWeight, int commerceWeight)
    {
        int citizens = Math.Max(0, city.Population - wellbeing.Angry);
        var choices = Choices(city);
        var chosen = choices.OrderByDescending(c => c.Yield.Production * prodWeight + c.Yield.Food * foodWeight + c.Yield.Commerce * commerceWeight)
            .ThenBy(c => c.Tile.Value).Take(citizens).ToList();
        // Repair a production-heavy assignment before it starves the city. Consumption and center minima come from content.
        var rules = ctx.Sim.Content.Get<RuleConstantsDef>().All.Single().Values;
        long needed = Math.Max(0, (long)rules.FoodConsumptionPerPopulation * city.Population + wellbeing.FoodPenalty - CenterFood(city));
        SupplyFood(chosen, choices, needed);
        ctx.Issue(new SetCityAssignmentsCommand
        {
            Player = ctx.PlayerId, CityId = city.Id, Tiles = chosen.Select(c => c.Tile).ToArray(), AvoidGrowth = avoid,
        });
    }

    private long CenterFood(City city)
    {
        long natural = ctx.Service<IPlotYieldService>().Calculate(ctx.Sim, ctx.PlayerId, ctx.Tile(city.Position)).Yields.Food;
        return Math.Max(natural, ctx.Sim.Content.Get<YieldDef>("foundation:yield_food").MinCity);
    }

    private List<Choice> Choices(City city)
    {
        var blocked = ctx.Cities.Where(c => c.Id != city.Id).SelectMany(c => c.Worked).ToHashSet();
        var yields = ctx.Service<IPlotYieldService>();
        return ctx.Service<ICityWorkService>().WorkArea(ctx.Sim, city.Id)
            .Where(t => !blocked.Contains(t) && ctx.Sim.State.Plots[t.Value].Owner == ctx.PlayerId && ctx.Sim.State.CityAtTile(t) is null)
            .Select(t => new Choice(t, yields.Calculate(ctx.Sim, ctx.PlayerId, t).Yields))
            .Where(c => c.Yield != default).ToList();
    }

    private static void SupplyFood(List<Choice> chosen, List<Choice> available, long needed)
    {
        while (chosen.Sum(c => c.Yield.Food) < needed && chosen.Count > 0)
        {
            var least = chosen.OrderBy(c => c.Yield.Food).ThenBy(c => c.Yield.Production).ThenBy(c => c.Tile.Value).First();
            var more = available.Where(c => !chosen.Contains(c) && c.Yield.Food > least.Yield.Food)
                .OrderByDescending(c => c.Yield.Food).ThenByDescending(c => c.Yield.Production).ThenBy(c => c.Tile.Value).FirstOrDefault();
            if (more is null) break;
            chosen.Remove(least); chosen.Add(more);
        }
    }
}
