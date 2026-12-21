using Ariel.Ai;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;
using Xunit;
using static Ariel.Mods.Tests.AiBindings;

namespace Ariel.Mods.Tests;

/// <summary>Verifies data-driven strategic resource ranking, strategic resource trading, and peacetime spy tech-steal focus.</summary>
public sealed class StrategicResourceAndSpyTests
{
    private static readonly Lazy<ContentDb> Content = new(() =>
    {
        var mods = new LoadedMods();
        var espionage = ModLoader.FromDirectory(Path.Combine(AppContext.BaseDirectory, "optional-mods", "Espionage"));
        return ModLoader.Build(mods.Sources.Append(espionage));
    });

    private static Simulation Scenario(int players = 3)
    {
        var content = Content.Value;
        var map = new MapSpec(20, 10);
        var state = new GameState
        {
            Map = map,
            Turn = 40,
            Plots = Enumerable.Range(0, map.Width * map.Height).Select(_ => new Plot { Terrain = "world:grass" }).ToArray(),
        };
        for (int p = 0; p < players; p++)
        {
            var player = new Player
            {
                Id = p,
                TeamId = p,
                Treasury = 500,
                Civilization = content.Get<CivilizationDef>().All.First().Id,
            };
            state.Players.Add(player);
            state.Teams.Add(new() { Id = p, Members = [p] });
            foreach (var plot in state.Plots) plot.Revealed.Add(p);
        }
        state.RebuildIndexes();
        return new Simulation(content, (GameFactory.Settings(73) with { PlayerCount = players, Map = map }).Resolve(content), state, new(73));
    }

    private static City AddCity(Simulation sim, int owner, Hex position, bool capital = true)
    {
        var city = new City { Id = sim.State.NextCityId++, Owner = owner, Position = position, Population = 4 };
        if (capital) city.Buildings.Add("cities:palace");
        sim.State.AddCity(city);
        sim.State.PlotAt(position).Owner = owner;
        return city;
    }

    [Fact]
    public void Strategic_resource_valuer_ranks_missing_iron_and_horses_high_and_drops_when_held()
    {
        var sim = Scenario(players: 2);
        AddCity(sim, 0, HexGrid.FromOffset(3, 4));
        var team = sim.TeamOf(0);
        team.Techs.Add("research:iron_working");
        team.Techs.Add("research:animal_husbandry");
        team.Techs.Add("research:horse_breeding");
        team.Techs.Add("research:the_wheel");

        var ctx = new AiContext(sim, 0);
        var iron = sim.Content.Get<BonusDef>("world:iron");
        var horse = sim.Content.Get<BonusDef>("world:horse");

        int ironMissing = ctx.Adjustment(new ResourceSubject(iron, Held: 0, Plot: null));
        int ironHeld = ctx.Adjustment(new ResourceSubject(iron, Held: 1, Plot: null));
        int horseMissing = ctx.Adjustment(new ResourceSubject(horse, Held: 0, Plot: null));

        Assert.True(ironMissing >= 80, $"Expected high Iron value when missing, got {ironMissing}");
        Assert.Equal(0, ironHeld);
        Assert.True(horseMissing >= 80, $"Expected high Horse value when missing mounted units, got {horseMissing}");
    }

    [Fact]
    public void Horses_are_valued_higher_without_alternative_mounted_resources()
    {
        var sim = Scenario(players: 2);
        var city = AddCity(sim, 0, HexGrid.FromOffset(3, 4));
        var team = sim.TeamOf(0);
        team.Techs.Add("research:hunting");
        team.Techs.Add("research:animal_husbandry");
        team.Techs.Add("research:horse_breeding");
        team.Techs.Add("research:stirrup");
        team.Techs.Add("research:the_wheel");

        var horse = sim.Content.Get<BonusDef>("world:horse");
        int withoutElephants = new AiContext(sim, 0).Adjustment(new ResourceSubject(horse, Held: 0, Plot: null));

        // Grant ivory (enabling War Elephant) connected to the city.
        var ivoryTile = HexGrid.FromOffset(4, 4);
        var plot = sim.State.PlotAt(ivoryTile);
        plot.Owner = 0;
        plot.Bonus = "world:ivory";
        plot.Improvement = "world:improvement_improvement_camp";
        plot.Route = "world:route_route_road";
        sim.State.PlotAt(city.Position).Route = "world:route_route_road";

        int withElephants = new AiContext(sim, 0).Adjustment(new ResourceSubject(horse, Held: 0, Plot: null));
        Assert.True(withoutElephants > withElephants,
            $"Expected Horses without War Elephants ({withoutElephants}) > with War Elephants ({withElephants})");
    }

    [Fact]
    public void Diplomacy_proposes_to_buy_missing_critical_strategic_resource_with_gpt()
    {
        var sim = Scenario(players: 2);
        var city0 = AddCity(sim, 0, HexGrid.FromOffset(3, 4));
        var city1 = AddCity(sim, 1, HexGrid.FromOffset(10, 4));
        sim.Rules().Relations.EstablishContact(sim, 0, 1);

        // Give both players tech to reveal/trade Iron and trade gold per turn (Currency + Iron Working).
        foreach (int p in new[] { 0, 1 })
        {
            var t = sim.TeamOf(p).Techs;
            t.Add("research:iron_working");
            t.Add("research:currency");
            t.Add("research:the_wheel");
            t.Add("research:mining");
        }

        // Give player 1 two connected Iron plots so player 1 has a spare copy to trade.
        sim.State.PlotAt(city1.Position).Route = "world:route_route_road";
        foreach (var hex in new[] { HexGrid.FromOffset(11, 4), HexGrid.FromOffset(9, 4) })
        {
            var p = sim.State.PlotAt(hex);
            p.Owner = 1;
            p.Bonus = "world:iron";
            p.Improvement = "world:improvement_improvement_mine";
            p.Route = "world:route_route_road";
        }

        var ctx = NewAi(sim, "AiContext", sim, 0);
        Call(NewAi(sim, "DiplomacyPlanner", ctx), "Plan");

        var deals = sim.Rules().Diplomacy.Deals(sim);
        Assert.Contains(deals, d => d.Proposer == 0 && d.Recipient == 1
            && d.Items.Any(i => i.Kind == TradeItemKind.Resource && i.ContentId == "world:iron" && i.FromPlayer == 1)
            && d.Items.Any(i => i.Kind == TradeItemKind.GoldPerTurn && i.FromPlayer == 0));
    }

    [Fact]
    public void Peacetime_espionage_focuses_on_rival_with_stealable_techs_over_closer_backward_rival()
    {
        var sim = Scenario(players: 3);
        AddCity(sim, 0, HexGrid.FromOffset(2, 4));
        // Player 1 is very close, but has NO extra techs.
        AddCity(sim, 1, HexGrid.FromOffset(5, 4));
        // Player 2 is farther away, but knows techs player 0 can steal.
        AddCity(sim, 2, HexGrid.FromOffset(16, 4));
        sim.Rules().Relations.EstablishContact(sim, 0, 1);
        sim.Rules().Relations.EstablishContact(sim, 0, 2);

        sim.TeamOf(2).Techs.Add("research:mysticism");
        sim.TeamOf(2).Techs.Add("research:fishing");
        sim.TeamOf(2).Techs.Add("research:agriculture");

        var ctx = new AiContext(sim, 0);
        var plannerType = sim.Service<Ariel.Mods.Espionage.IEspionageService>()!.GetType().Assembly
            .GetType("Ariel.Mods.Espionage.EspionagePlanner")!;
        var planner = Activator.CreateInstance(plannerType, ctx)!;
        var focus = (int?)plannerType.GetMethod("FocusTeam")!.Invoke(planner, null);

        Assert.Equal(2, focus);
    }
}
