using Ariel.Game;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

// Behavioral owners: dismantling and repairing a plot's route or improvement, by a worker's build or a unit's pillage.
public sealed partial class WorldRulesTests
{
    private const string Road = "world:route_route_road", Farm = "world:improvement_improvement_farm";

    [Fact]
    public void A_worker_dismantles_a_route_under_a_farm_and_leaves_the_farm_for_no_gold()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        var plot = sim.State.Plots[tile.Value];
        plot.Owner = 0; plot.Route = Road; plot.Improvement = Farm;
        var worker = AddWorker(sim, tile);
        var builds = Service<IWorkerBuildService>(sim);
        var preview = builds.Preview(sim, 0, worker.Id, tile, "world:dismantle_route");
        Assert.Null(preview.Error);
        long treasury = sim.State.PlayerById(0).Treasury;

        Assert.True(sim.TryApply(new StartBuildCommand { Player = 0, Unit = worker.Id, Build = "world:dismantle_route" }, out var error), error);
        for (int i = 0; i < 6 && plot.Route is not null; i++) sim.AdvanceTurn();

        Assert.Null(plot.Route);
        Assert.Equal(Farm, plot.Improvement);
        Assert.Equal(treasury, sim.State.PlayerById(0).Treasury);
        var removed = Assert.Single(sim.Events.PreviousTurn.OfType<PlotDismantled>());
        Assert.Equal(new PlotDismantled(worker.Id, 0, tile, null, null, Road), removed);
        Assert.Equal(preview.Yields, Service<IPlotYieldService>(sim).Calculate(sim, 0, tile).Yields);
        Assert.Equal("No route here", builds.Validate(sim, 0, worker.Id, "world:dismantle_route"));
    }

    [Fact]
    public void Dismantling_an_improvement_leaves_what_pillage_would()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        var plot = sim.State.Plots[tile.Value];
        var improvement = Content.Get<S.ImprovementDef>().All.First(i => i.ImprovementPillage is not null && !i.Goody && !i.Permanent && !i.IsWater);
        plot.Owner = 0; plot.Improvement = improvement.Id; plot.Route = Road;
        var worker = AddWorker(sim, tile);
        Assert.True(sim.TryApply(new StartBuildCommand { Player = 0, Unit = worker.Id, Build = "world:dismantle_improvement" }, out var error), error);
        for (int i = 0; i < 12 && plot.Improvement == improvement.Id; i++) sim.AdvanceTurn();
        Assert.Equal(improvement.ImprovementPillage, plot.Improvement);
        Assert.Equal(Road, plot.Route);
        var removed = Assert.Single(sim.Events.PreviousTurn.OfType<PlotDismantled>());
        Assert.Equal(improvement.Id, removed.Improvement);
        Assert.Equal(improvement.ImprovementPillage, removed.ReplacementImprovement);
    }

    [Fact]
    public void Dismantling_is_refused_on_a_city_a_foreign_plot_a_goody_hut_and_a_bare_plot()
    {
        var sim = GameFactory.Scenario(Content);
        var builds = Service<IWorkerBuildService>(sim);
        var bare = sim.State.Grid.TileAt(3, 3);
        Assert.Equal("No route here", builds.ValidatePlot(sim, 0, bare, "world:dismantle_route"));
        Assert.Equal("No improvement here", builds.ValidatePlot(sim, 0, bare, "world:dismantle_improvement"));

        var cityTile = sim.State.Grid.TileAt(5, 3);
        AddCity(sim, cityTile);
        sim.State.Plots[cityTile.Value].Owner = 0; sim.State.Plots[cityTile.Value].Route = Road;
        Assert.Equal("Cannot clear a city plot", builds.ValidatePlot(sim, 0, cityTile, "world:dismantle_route"));

        var foreign = sim.State.Plots[bare.Value];
        foreign.Owner = 1; foreign.Route = Road;
        Assert.Equal("Cannot build in foreign territory", builds.ValidatePlot(sim, 0, bare, "world:dismantle_route"));

        foreign.Owner = 0; foreign.Improvement = Content.Get<S.ImprovementDef>().All.First(i => i.Goody).Id;
        Assert.Equal("Cannot remove a goody hut", builds.ValidatePlot(sim, 0, bare, "world:dismantle_improvement"));
    }

    // Owner: repair is the first writer that changes only a plot's disrepair, so every network reading must follow it
    // within the same game, not only after a reload.
    [Fact]
    public void Repairing_a_decayed_road_reconnects_the_resource_it_carries()
    {
        var sim = GameFactory.Scenario(Content);
        var city = AddCity(sim, sim.State.Grid.TileAt(2, 3));
        var mine = sim.State.Plots[sim.State.Grid.TileAt(5, 3).Value];
        mine.Bonus = "world:copper"; mine.Improvement = "world:improvement_improvement_mine";
        foreach (int x in new[] { 3, 4, 5 })
        {
            var plot = sim.State.Plots[sim.State.Grid.TileAt(x, 3).Value];
            plot.Route = Road; plot.Owner = 0;
        }
        sim.TeamOf(0).Techs.Add("research:bronze_working"); sim.TeamOf(0).Techs.Add("research:mining");
        var network = Service<IResourceNetwork>(sim);
        Assert.Equal(1, network.ConnectedCount(sim, 0, city.Id, "world:copper"));

        var gap = sim.State.Grid.TileAt(4, 3);
        var builds = Service<IWorkerBuildService>(sim);
        var worker = AddWorker(sim, gap);
        Assert.Equal("Nothing here is in disrepair", builds.Validate(sim, 0, worker.Id, "world:repair_route"));
        sim.State.Plots[gap.Value].Disrepair = PlotDisrepair.Route;
        Assert.Equal(0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        Assert.Equal("Nothing here is in disrepair", builds.Validate(sim, 0, worker.Id, "world:repair_improvement"));

        Assert.True(sim.TryApply(new StartBuildCommand { Player = 0, Unit = worker.Id, Build = "world:repair_route" }, out var error), error);
        for (int i = 0; i < 6 && sim.State.Plots[gap.Value].Disrepair != PlotDisrepair.None; i++) sim.AdvanceTurn();

        Assert.Equal(PlotDisrepair.None, sim.State.Plots[gap.Value].Disrepair);
        Assert.Equal(Road, sim.State.Plots[gap.Value].Route);
        Assert.Equal(new PlotRepaired(worker.Id, 0, gap, PlotPart.Route), Assert.Single(sim.Events.PreviousTurn.OfType<PlotRepaired>()));
        Assert.Equal(1, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
    }

    [Fact]
    public void A_repair_preview_counts_the_improvement_back_in()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        sim.State.SetRiver(tile, 0, true);
        var plot = sim.State.Plots[tile.Value];
        plot.Owner = 0; plot.Improvement = Farm;
        var yields = Service<IPlotYieldService>(sim);
        var sound = yields.Calculate(sim, 0, tile).Yields;
        plot.Disrepair = PlotDisrepair.Improvement;
        Assert.NotEqual(sound, yields.Calculate(sim, 0, tile).Yields);
        var worker = AddWorker(sim, tile);
        var preview = Service<IWorkerBuildService>(sim).Preview(sim, 0, worker.Id, tile, "world:repair_improvement");
        Assert.Null(preview.Error);
        Assert.Equal(sound, preview.Yields);
    }

    [Fact]
    public void A_unit_pillaging_its_own_road_dismantles_it_and_is_offered_as_such()
    {
        var sim = GameFactory.Scenario(Content);
        var land = Content.Get<S.UnitDef>().All.First(u => u.Pillage && u.Domain == "military:domain_land");
        var tile = sim.State.Grid.TileAt(3, 3);
        var plot = sim.State.Plots[tile.Value];
        plot.Owner = 0; plot.Route = Road;
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = land.Id, Position = sim.State.Grid.HexOf(tile) };
        sim.State.AddUnit(unit); Service<IUnitService>(sim).Initialize(sim, unit.Id);

        var offer = Assert.Single(sim.Rules().UnitActions.SelectMany(s => s.Offers(sim, 0, unit)), o => o.Id == "pillage");
        Assert.Equal("Dismantle: " + Content.Get<S.RouteDef>(Road).Name, offer.Label);
        long treasury = sim.State.PlayerById(0).Treasury;
        Assert.True(sim.TryApply(offer.Command, out var error), error);

        Assert.Null(plot.Route);
        Assert.Equal(treasury, sim.State.PlayerById(0).Treasury);
        Assert.Empty(sim.Events.Published.OfType<PlotPillaged>());
        Assert.Equal(Road, Assert.Single(sim.Events.Published.OfType<PlotDismantled>()).Route);

        plot.Owner = 1; plot.Route = Road;
        Assert.Equal("Pillage", Assert.Single(sim.Rules().UnitActions.SelectMany(s => s.Offers(sim, 0, unit)), o => o.Id == "pillage").Label);
    }
}
