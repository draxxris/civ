using Ariel.Ai;
using Ariel.Composition;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Verifies late-game victory commitment: Space Race project wishes & tech valuation in
/// <c>ProjectsVictory</c>.</summary>
public sealed class VictoryCommitmentTests
{
    private static ContentDb LoadWithProjectsVictory() =>
        ModLoader.Build(GameContent.Staged(AppContext.BaseDirectory, "ProjectsVictory"));

    [Fact]
    public void ProjectsVictory_RegistersProjectWishesAndTechValuer()
    {
        var content = LoadWithProjectsVictory();
        Assert.Contains(content.Services.Get<IProductionWishes>(), w => w.Id == "projects_victory:wishes");
        Assert.Contains(content.Services.Get<IAiValuer<TechSubject>>(), v => v.Id == "projects_victory:tech_valuer");
    }

    [Fact]
    public void ScientificLeader_QueuesApolloProgramWhenUnlocked()
    {
        var content = LoadWithProjectsVictory();
        var spec = new MapSpec(12, 8, false);
        var plots = Enumerable.Range(0, spec.Width * spec.Height).Select(_ => new Plot { Terrain = "world:grass", AreaId = 1 }).ToArray();
        var sim = Simulation.CreateScenario(content, GameFactory.Settings(1, []), spec, plots, _ => { });
        var grid = sim.State.Grid;
        var pos = grid.HexOf(grid.TileAt(4, 4));
        var city = new City { Id = sim.State.NextCityId++, Owner = 0, Population = 10, Position = pos };
        city.Buildings.Add("cities:palace");
        sim.State.AddCity(city);
        foreach (var t in grid.Tiles) sim.State.Plots[t.Value].Owner = 0;

        var team = sim.TeamOf(0);
        foreach (var t in content.Get<TechDef>().All) team.Techs.Add(t.Id);
        // Provide garrisons and workers; owning the tiny map leaves no expansion sites so the city builds Apollo Program.
        for (int i = 0; i < 4; i++) sim.Rules().Units.Create(sim, 0, "military:mechanized_infantry", pos);
        sim.Rules().Units.Create(sim, 0, "military:worker", pos);
        sim.Rules().Units.Create(sim, 0, "military:worker", pos);
        sim.State.PlayerById(0).Treasury = 10_000;
        sim.State.Turn = 220;

        sim.Content.PlayerAIs.Get("ai:standard").Decide(sim, 0).ToArray();
        Assert.Contains(city.ProductionQueue, o => o.Kind == "projects_victory:project" && o.ContentId == "projects_victory:apollo_program");
    }
}
