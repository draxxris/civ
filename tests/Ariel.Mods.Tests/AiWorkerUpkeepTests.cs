using Ariel.Ai;
using Ariel.Content;
using Ariel.Game;
using Xunit;
using static Ariel.Mods.Tests.AiBindings;

namespace Ariel.Mods.Tests;

/// <summary>The worker planner with disrepair and build upkeep: it repairs before it builds anew, and a build's upkeep
/// counts against it. A grass map wholly the player's, a city at (2,3) and a worker beside it.</summary>
public sealed class AiWorkerUpkeepTests(EconomySeamMods mods) : IClassFixture<EconomySeamMods>
{
    private const string Pig = "world:pig", Pasture = "world:improvement_improvement_pasture";

    private Simulation Grass(out int worker)
    {
        mods.Probe.Reset();
        var sim = Simulation.CreateScenario(mods.Content, GameFactory.Settings(71), new(12, 6, true),
            Enumerable.Range(0, 72).Select(_ => new Plot { Terrain = "world:grass" }).ToArray(), game =>
            {
                GameFactory.NeutralPolitics(game);
                game.TeamOf(0).Techs.UnionWith(["research:hunting", "research:animal_husbandry", "research:agriculture"]);
                foreach (var plot in game.State.Plots) { plot.Owner = 0; plot.Revealed.Add(game.TeamOf(0).Id); }
            });
        var city = new City { Id = sim.State.NextCityId++, Owner = 0, Position = HexGrid.FromOffset(2, 3), Population = 3 };
        sim.State.AddCity(city);
        city.Extensions.Set(sim.Content, new CityRuleState { ManualWork = true });
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:worker", Position = HexGrid.FromOffset(3, 3) };
        sim.State.AddUnit(unit);
        sim.Rules().Units.Initialize(sim, unit.Id);
        worker = unit.Id;
        return sim;
    }

    private static UnitMission? Mission(Simulation sim, int worker)
    {
        var ctx = NewAi(sim, "AiContext", sim, 0);
        var missions = (SortedDictionary<int, UnitMission>)Call(NewAi(sim, "WorkerPlanner", ctx), "EvaluateMissions")!;
        return missions.GetValueOrDefault(worker);
    }

    [Fact]
    public void A_worker_repairs_a_pasture_in_disrepair_rather_than_build_elsewhere()
    {
        var sim = Grass(out int worker);
        var plot = sim.State.PlotAt(HexGrid.FromOffset(3, 3));
        plot.Bonus = Pig; plot.Improvement = Pasture; plot.Disrepair = PlotDisrepair.Improvement;
        var mission = Mission(sim, worker);
        Assert.NotNull(mission);
        Assert.Equal(sim.State.Grid.TileAt(HexGrid.FromOffset(3, 3)), mission!.Target);
        Assert.Equal("world:repair_improvement", mission.Build);
    }

    [Fact]
    public void A_worker_pays_a_small_upkeep_but_adds_none_while_the_player_is_in_debt()
    {
        var sim = Grass(out int worker);
        sim.State.PlotAt(HexGrid.FromOffset(3, 3)).Bonus = Pig;
        mods.Probe.Price = build => build == "world:build_build_pasture" ? 25 : 0;
        Assert.Equal("world:build_build_pasture", Mission(sim, worker)?.Build);
        mods.Probe.Charge = 100000;
        Assert.True(sim.Rules().Economy.Calculate(sim, 0).NetGold < 0);
        Assert.NotEqual("world:build_build_pasture", Mission(sim, worker)?.Build);
        mods.Probe.Price = _ => 0;
        Assert.Equal("world:build_build_pasture", Mission(sim, worker)?.Build);
    }
}
