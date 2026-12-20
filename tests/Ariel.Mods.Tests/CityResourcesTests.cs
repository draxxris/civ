using Ariel.Game;
using Ariel.Presentation;
using S = Ariel.Content.Schema;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The city screen's resources panel and the map tooltip's reason a resource does or does not reach a city.</summary>
public sealed class CityResourcesTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private static T Service<T>(Simulation sim) where T : class => sim.Content.Services.Get<T>().Single();

    private Simulation Scenario(out City city)
    {
        var sim = GameFactory.Scenario(mods.Content);
        GameFactory.NeutralPolitics(sim);
        city = new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(new TileId(39)), Name = "Test" };
        sim.State.AddCity(city);
        return sim;
    }

    /// <summary>Copper on a mine at tile 42, joined to the city at 39 by road.</summary>
    private static Plot LinkedCopper(Simulation sim)
    {
        sim.TeamOf(0).Techs.UnionWith(["research:mining", "research:bronze_working"]);
        foreach (int tile in new[] { 39, 40, 41, 42 })
        {
            sim.State.Plots[tile].Owner = 0;
            sim.State.Plots[tile].Route = "world:route_route_road";
        }
        var copper = sim.State.Plots[42];
        copper.Bonus = "world:copper";
        copper.Improvement = "world:improvement_improvement_mine";
        return copper;
    }

    private static IReadOnlyList<ViewElement> Panel(Simulation sim, City city) =>
        sim.Content.Services.Get<ICityPanel>().Single(p => p.Id == "cities:resources")
            .Describe(new ScreenContext(sim, 0, City: city.Id), city);

    private static ResourceLink? Link(Simulation sim, int tile = 42) => Service<IResourceNetwork>(sim).Link(sim, 0, new TileId(tile));

    [Fact]
    public void Link_names_the_first_rule_that_keeps_a_resource_from_its_cities_and_agrees_with_the_count()
    {
        var sim = Scenario(out var city);
        var copper = LinkedCopper(sim);
        var network = Service<IResourceNetwork>(sim);
        void Expect(ResourceLinkState state)
        {
            Assert.Equal(state, Link(sim)!.State);
            Assert.Equal(state == ResourceLinkState.Connected ? 1 : 0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        }

        Expect(ResourceLinkState.Connected);
        Assert.Equal([city.Id], Link(sim)!.Cities!);

        sim.State.Plots[41].Route = null;
        Expect(ResourceLinkState.NotLinked);
        sim.State.Plots[41].Route = "world:route_route_road";

        copper.Disrepair = PlotDisrepair.Improvement;
        Expect(ResourceLinkState.ImprovementInactive);
        Assert.Equal(["world:improvement_improvement_mine"], Link(sim)!.Improvements!);
        copper.Disrepair = 0;

        copper.Improvement = null;
        Expect(ResourceLinkState.NeedsImprovement);
        Assert.Contains("world:improvement_improvement_mine", Link(sim)!.Improvements!);
        copper.Improvement = "world:improvement_improvement_mine";

        var trade = sim.Content.Get<S.BonusDef>("world:copper").TradeTech;
        if (trade is not null)
        {
            sim.TeamOf(0).Techs.Remove(trade);
            if (sim.Content.Get<S.BonusDef>("world:copper").RevealTech != trade)
            {
                Expect(ResourceLinkState.NeedsTech);
                Assert.Equal(trade, Link(sim)!.Tech);
            }
            sim.TeamOf(0).Techs.Add(trade);
        }

        copper.Owner = null;
        Expect(ResourceLinkState.OutsideBorders);
        copper.Owner = 0;
        Expect(ResourceLinkState.Connected);

        Assert.Null(Link(sim, 40));
    }

    [Fact]
    public void Panel_lists_a_linked_resource_with_its_source_and_its_own_effect()
    {
        var sim = Scenario(out var city);
        Assert.Contains(Panel(sim, city), e => e is Paragraph { Id: "none" });
        LinkedCopper(sim);
        var panel = Panel(sim, city);
        var row = Assert.Single(panel.OfType<StatLine>(), s => s.Id == "bonus:world:copper");
        Assert.Equal(sim.Content.Get<S.BonusDef>("world:copper").Name, row.Label);
        Assert.Contains("1 from your tiles", row.Tooltip);
        Assert.Equal("Resources (1)", Assert.IsType<Heading>(panel[0]).Text);
    }

    /// <summary>Puts the resource on the city's own tile, which collects it, with the technologies it needs.</summary>
    private static void OnCityTile(Simulation sim, City city, string bonus)
    {
        var def = sim.Content.Get<S.BonusDef>(bonus);
        foreach (var tech in new[] { def.RevealTech, def.TradeTech }.OfType<string>()) sim.TeamOf(0).Techs.Add(tech);
        sim.State.PlotAt(city.Position).Owner = 0;
        sim.State.PlotAt(city.Position).Bonus = bonus;
    }

    [Fact]
    public void A_buildings_resource_happiness_is_attributed_to_the_resource_and_itemised_in_its_tooltip()
    {
        var sim = Scenario(out var city);
        // A building that makes some resource happier.
        var (building, bonus) = sim.Content.Get<S.BuildingDef>().All
            .Where(b => b.ObsoleteTech is null && !b.RequiresActiveCivics && b.PowerYieldModifiers == default)
            .SelectMany(b => b.BonusHappinessChanges.Where(p => p.Value > 0).Select(p => (b, p.Key)))
            .First();
        var def = sim.Content.Get<S.BonusDef>(bonus);
        OnCityTile(sim, city, bonus);
        city.Buildings.Add(building.Id);
        Assert.Contains(building.Id, Service<ICityBuildingService>(sim).ActiveBuildings(sim, city.Id));

        string source = building.Id + ":" + bonus;
        var wellbeing = Service<ICityWellbeingService>(sim).Calculate(sim, city.Id).Ledger.Lines;
        var line = Assert.Single(wellbeing, l => l.Source == source && l.Key == "cities:happiness_good");
        Assert.Equal(building.BonusHappinessChanges[bonus], line.Amount);
        Assert.Equal($"{building.Name} ({def.Name})", Labels.Source(sim, source));

        var row = Assert.Single(Panel(sim, city).OfType<StatLine>(), s => s.Id == "bonus:" + bonus);
        Assert.Equal(bonus, row.Icon);
        long total = def.Happiness + building.BonusHappinessChanges[bonus];
        Assert.Contains($"+{total} {Symbols.Of(Symbols.Happy)}", row.Value);
        Assert.Contains(row.Tooltip!.Split('\n'), l => l.StartsWith(building.Name + ": ", StringComparison.Ordinal)
            && l.Contains($"+{building.BonusHappinessChanges[bonus]} happy"));
        Assert.DoesNotContain(Panel(sim, city), e => e.Id.StartsWith($"bonus:{bonus}:", StringComparison.Ordinal));
    }

    [Fact]
    public void A_resource_a_building_makes_unhealthy_shows_the_net_loss_as_harm()
    {
        var sim = Scenario(out var city);
        var (building, bonus) = sim.Content.Get<S.BuildingDef>().All
            .Where(b => b.ObsoleteTech is null && !b.RequiresActiveCivics && b.PowerYieldModifiers == default)
            .SelectMany(b => b.BonusHealthChanges.Where(p => p.Value < 0).Select(p => (b, p.Key)))
            .First(p => sim.Content.Get<S.BonusDef>(p.Key).Health + p.b.BonusHealthChanges[p.Key] < 0);
        OnCityTile(sim, city, bonus);
        city.Buildings.Add(building.Id);
        var def = sim.Content.Get<S.BonusDef>(bonus);
        long loss = -(def.Health + building.BonusHealthChanges[bonus]);

        var row = Assert.Single(Panel(sim, city).OfType<StatLine>(), s => s.Id == "bonus:" + bonus);
        Assert.Contains($"+{loss} {Symbols.Of(Symbols.Unhealthy)}", row.Value);
        Assert.Equal(def.Happiness > 0 ? Tone.Warn : Tone.Bad, row.Tone);
        Assert.Contains(row.Tooltip!.Split('\n'), l => l.StartsWith(building.Name + ": ", StringComparison.Ordinal)
            && l.Contains($"+{-building.BonusHealthChanges[bonus]} unhealthy"));
    }

    [Fact]
    public void The_tile_tooltip_says_why_a_resource_does_or_does_not_reach_a_city()
    {
        var sim = Scenario(out _);
        var copper = LinkedCopper(sim);
        int team = sim.TeamOf(0).Id;
        foreach (var plot in sim.State.Plots) { plot.Revealed.Add(team); plot.Visible.Add(team); }
        var session = new Ariel.Client.GameSession(sim);
        var hex = sim.State.Grid.HexOf(new TileId(42));
        IReadOnlyList<string> Lines() => session.DescribeTile(hex)!.Lines;

        string name = sim.Content.Get<S.BonusDef>("world:copper").Name;
        Assert.Contains("Resource: " + name, Lines());
        Assert.Contains("   Connected: supplies Test", Lines());
        sim.State.Plots[41].Route = null;
        Assert.Contains("   Not linked: connect it to a city by road, river or coast", Lines());
        copper.Improvement = null;
        Assert.Contains(Lines(), l => l.StartsWith("   Not collected: build ", StringComparison.Ordinal)
            && l.Contains(sim.Content.Get<S.ImprovementDef>("world:improvement_improvement_mine").Name));
    }
}
