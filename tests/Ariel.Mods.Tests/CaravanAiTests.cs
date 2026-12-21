using Ariel.Ai;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Mods.GreatPeople;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Verifies that established cities wish for caravans to rush World Wonders or jumpstart young cities,
/// and that GreatPersonPlanner uses caravans to hurry those buildings.</summary>
public sealed class CaravanAiTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private Simulation TwoCityScenario()
    {
        var map = new MapSpec(14, 10);
        var state = new GameState
        {
            Map = map,
            Turn = 50,
            Plots = Enumerable.Range(0, map.Width * map.Height)
                .Select(_ => new Plot { Terrain = "world:plains", Kind = PlotKind.Hills }).ToArray(),
        };
        var player = new Player
        {
            Id = 0,
            TeamId = 0,
            Treasury = 200,
            Civilization = mods.Content.Get<CivilizationDef>().All.First().Id,
        };
        state.Players.Add(player);
        state.Teams.Add(new() { Id = 0, Members = [0] });
        foreach (var plot in state.Plots) { plot.Revealed.Add(0); plot.Owner = 0; }
        state.RebuildIndexes();

        var sim = new Simulation(mods.Content, (GameFactory.Settings(79) with { PlayerCount = 1, Map = map }).Resolve(mods.Content), state, new(79));
        // Unlock Trade Caravan (Trade / Currency / The Wheel).
        foreach (var tech in mods.Content.Get<TechDef>().All)
            if (tech.Id is "research:the_wheel" or "research:trade" or "research:currency" or "research:pottery" or "research:masonry" or "research:mysticism")
                sim.TeamOf(0).Techs.Add(tech.Id);

        var helper = new City { Id = sim.State.NextCityId++, Owner = 0, Position = HexGrid.FromOffset(3, 4), Population = 6 };
        helper.Buildings.Add("cities:palace");
        sim.State.AddCity(helper);
        sim.Rules().CityWork.Assign(sim, helper.Id);

        var young = new City { Id = sim.State.NextCityId++, Owner = 0, Position = HexGrid.FromOffset(7, 4), Population = 2 };
        sim.State.AddCity(young);
        sim.Rules().CityWork.Assign(sim, young.Id);
        return sim;
    }

    [Fact]
    public void Established_city_wishes_for_caravan_to_help_young_city_starter_building()
    {
        var sim = TwoCityScenario();
        var helper = sim.State.CityById(1);
        var young = sim.State.CityById(2);
        young.ProductionQueue.Add(new ProductionOrder(1, "cities:building", "cities:granary", 0));

        var ctx = new AiContext(sim, 0);
        var wishes = sim.Content.Services.Get<IProductionWishes>()
            .Where(w => w.Id == "great_people:caravans")
            .SelectMany(w => w.Wishes(ctx, helper))
            .ToArray();

        Assert.Contains(wishes, w => w.Kind == "cities:unit" && w.ContentId == "military:trade_caravan");
    }

    [Fact]
    public void Caravan_hurries_young_city_granary_instead_of_requiring_half_cost()
    {
        var sim = TwoCityScenario();
        var young = sim.State.CityById(2);
        young.ProductionQueue.Add(new ProductionOrder(1, "cities:building", "cities:granary", 0));

        var caravan = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:trade_caravan", Position = young.Position };
        sim.State.AddUnit(caravan);
        sim.Rules().Units.Initialize(sim, caravan.Id);

        var ctx = new AiContext(sim, 0);
        var planner = sim.Content.Services.Get<IAiPlanner>().Single(p => p.Id == "great_people:planner");
        planner.Plan(ctx);

        // Caravan was consumed hurrying the granary, adding >= 45 progress.
        Assert.DoesNotContain(sim.State.Units, u => u.Id == caravan.Id);
        Assert.True(young.ProductionQueue[0].Progress >= 45, $"Expected >= 45 hurry progress, got {young.ProductionQueue[0].Progress}");
    }
}
