using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>A city's tile carries its owner's best researched land route, free, resources ignored, never downgraded.</summary>
public sealed class CityRouteTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private const string Road = "world:route_route_road", Railroad = "world:route_route_railroad",
        Maglev = "world:route_route_gravtube";

    private Simulation Founded(params string[] techs)
    {
        var sim = GameFactory.Scenario(mods.Content);
        foreach (var tech in techs) sim.TeamOf(0).Techs.Add(tech);
        var position = sim.State.Grid.HexOf(new TileId(39));
        sim.State.AddUnit(new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:settler", Position = position });
        Assert.True(sim.TryApply(new FoundCityWithSettlerCommand { Player = 0, Settler = 1 }, out var error), error);
        return sim;
    }

    private static Plot CityPlot(Simulation sim) => sim.State.PlotAt(sim.State.Cities.Single().Position);

    [Fact]
    public void A_founded_city_gets_its_owners_best_road()
    {
        var sim = Founded("research:the_wheel");
        Assert.Equal(Road, CityPlot(sim).Route);
    }

    [Fact]
    public void Discovering_a_route_tech_upgrades_the_city_without_the_routes_resources()
    {
        var sim = Founded("research:the_wheel");
        Assert.DoesNotContain(sim.State.Plots, p => p.Bonus == "world:iron");
        sim.TeamOf(0).Techs.Add("research:railroad");
        sim.Events.Publish(new TechDiscovered(sim.TeamOf(0).Id, "research:railroad"));
        Assert.Equal(Railroad, CityPlot(sim).Route);
    }

    [Fact]
    public void A_better_route_already_on_the_city_stays()
    {
        var sim = Founded("research:the_wheel");
        CityPlot(sim).Route = Maglev;
        sim.TeamOf(0).Techs.Add("research:railroad");
        sim.Events.Publish(new TechDiscovered(sim.TeamOf(0).Id, "research:railroad"));
        Assert.Equal(Maglev, CityPlot(sim).Route);
    }
}
