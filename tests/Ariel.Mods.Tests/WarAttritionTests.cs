using Ariel.Ai;
using Ariel.Content;
using Ariel.Game;
using Ariel.Rules.Relations;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Verifies per-war attrition tracking, siege unhappiness, war weariness integration, and AI peace thresholds.</summary>
public sealed class WarAttritionTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private Simulation ThreePlayerScenario()
    {
        var map = new MapSpec(16, 10);
        var state = new GameState
        {
            Map = map,
            Turn = 30,
            Plots = Enumerable.Range(0, map.Width * map.Height).Select(_ => new Plot { Terrain = "world:grass" }).ToArray(),
        };
        for (int p = 0; p < 3; p++)
        {
            var player = new Player
            {
                Id = p,
                TeamId = p,
                Treasury = 1000,
                Civilization = mods.Content.Get<Ariel.Content.Schema.CivilizationDef>().All.First().Id,
            };
            state.Players.Add(player);
            state.Teams.Add(new() { Id = p, Members = [p] });
            foreach (var plot in state.Plots) plot.Revealed.Add(p);
        }
        state.RebuildIndexes();
        var sim = new Simulation(mods.Content, (GameFactory.Settings(71) with { PlayerCount = 3, Map = map }).Resolve(mods.Content), state, new(71));
        AddCity(sim, 0, HexGrid.FromOffset(3, 4), population: 6);
        AddCity(sim, 1, HexGrid.FromOffset(9, 4), population: 4);
        AddCity(sim, 2, HexGrid.FromOffset(13, 7), population: 4);
        sim.Rules().Relations.EstablishContact(sim, 0, 1);
        sim.Rules().Relations.EstablishContact(sim, 0, 2);
        sim.Rules().Relations.DeclareWar(sim, 0, 1);
        sim.Rules().Relations.DeclareWar(sim, 0, 2);
        return sim;
    }

    private static City AddCity(Simulation sim, int owner, Hex position, int population)
    {
        var city = new City { Id = sim.State.NextCityId++, Owner = owner, Position = position, Population = population };
        sim.State.AddCity(city);
        sim.State.PlotAt(position).Owner = owner;
        return city;
    }

    private static Unit AddUnit(Simulation sim, int owner, string type, Hex position)
    {
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = owner, Type = type, Position = position };
        sim.State.AddUnit(unit);
        sim.Rules().Units.Initialize(sim, unit.Id);
        return unit;
    }

    private static CombatResolved LossEvent(int turn, int loserOwner, string loserType, int winnerOwner, string winnerType)
    {
        var report = new CombatReport(turn, 1, 2, CombatOutcome.DefenderWon, [], [],
            AttackerType: loserType, AttackerOwner: loserOwner,
            DefenderType: winnerType, DefenderOwner: winnerOwner, LoserDied: true);
        return new CombatResolved(1, 2, Winner: 2, LoserOwner: loserOwner, Report: report);
    }

    [Fact]
    public void Attrition_is_tracked_separately_per_war_and_clears_only_for_ended_war()
    {
        var sim = ThreePlayerScenario();
        sim.Events.Publish(LossEvent(30, loserOwner: 0, "military:warrior", winnerOwner: 1, "military:warrior"));
        sim.Events.Publish(LossEvent(30, loserOwner: 0, "military:axeman", winnerOwner: 2, "military:axeman"));

        int attr01 = sim.Rules().Relations.WarAttrition(sim, 0, 1);
        int attr02 = sim.Rules().Relations.WarAttrition(sim, 0, 2);
        Assert.True(attr01 > 0);
        Assert.True(attr02 > 0);
        Assert.Equal(attr01 + attr02, sim.Rules().Relations.TotalWarAttrition(sim, 0));

        // End war 0-1; war 0-2 attrition remains intact.
        sim.Rules().Relations.MakePeace(sim, 0, 1);
        Assert.Equal(0, sim.Rules().Relations.WarAttrition(sim, 0, 1));
        Assert.Equal(attr02, sim.Rules().Relations.WarAttrition(sim, 0, 2));
        Assert.Equal(attr02, sim.Rules().Relations.TotalWarAttrition(sim, 0));
    }

    [Fact]
    public void City_capture_raises_victim_attrition_and_lowers_conqueror_attrition()
    {
        var sim = ThreePlayerScenario();
        for (int i = 0; i < 6; i++)
            sim.Events.Publish(LossEvent(30, loserOwner: 0, "military:axeman", winnerOwner: 1, "military:axeman"));
        int beforeConqueror = sim.Rules().Relations.WarAttrition(sim, 0, 1);
        int beforeVictim = sim.Rules().Relations.WarAttrition(sim, 1, 0);
        Assert.True(beforeConqueror > 0);

        // Player 0 captures Player 1's city (city id 2).
        sim.Events.Publish(new CityCaptured(2, PreviousOwner: 1, Player: 0, CaptureGold: 50, AutoRazed: false));
        int afterConqueror = sim.Rules().Relations.WarAttrition(sim, 0, 1);
        int afterVictim = sim.Rules().Relations.WarAttrition(sim, 1, 0);
        Assert.True(afterConqueror < beforeConqueror);
        Assert.True(afterVictim > beforeVictim);
    }

    [Fact]
    public void Hurrying_military_unit_during_war_raises_attrition_but_building_does_not()
    {
        var sim = ThreePlayerScenario();
        sim.Events.Publish(new ProductionHurried(1, 0, "cities:building", "cities:granary", "economy:hurry_population", 0, 1, 60));
        Assert.Equal(0, sim.Rules().Relations.WarAttrition(sim, 0, 1));

        sim.Events.Publish(new ProductionHurried(1, 0, "cities:unit", "military:axeman", "economy:hurry_population", 0, 1, 60));
        Assert.True(sim.Rules().Relations.WarAttrition(sim, 0, 1) > 0);
        Assert.True(sim.Rules().Relations.WarAttrition(sim, 0, 2) > 0);
    }

    [Fact]
    public void Enemy_military_in_borders_causes_siege_unhappiness_and_ticks_war_attrition()
    {
        var sim = ThreePlayerScenario();
        var city = sim.State.CityById(1);
        foreach (var tile in sim.State.Grid.Range(sim.State.Grid.TileAt(city.Position), 2))
            sim.State.Plots[tile.Value].Owner = 0;

        Assert.Equal(0, WarAttrition.SiegeUnhappiness(sim, city));
        var beforeWellbeing = sim.Rules().CityWellbeing.Calculate(sim, city.Id);

        // Place strong enemy units (strength >= 16) inside city 1's borders.
        var adjacent = HexGrid.FromOffset(4, 4);
        AddUnit(sim, 1, "military:swordsman", adjacent);
        AddUnit(sim, 1, "military:swordsman", adjacent);
        AddUnit(sim, 1, "military:swordsman", adjacent);

        int siegeUnhappy = WarAttrition.SiegeUnhappiness(sim, city);
        Assert.True(siegeUnhappy >= 2);
        var afterWellbeing = sim.Rules().CityWellbeing.Calculate(sim, city.Id);
        Assert.True(afterWellbeing.Unhappy >= beforeWellbeing.Unhappy + siegeUnhappy);
        Assert.Contains(afterWellbeing.Ledger.Lines, l => l.Source == "relations:siege" && l.Amount == siegeUnhappy);

        // Advancing a turn ticks siege war attrition for war 0-1 (not war 0-2).
        int before01 = sim.Rules().Relations.WarAttrition(sim, 0, 1);
        int before02 = sim.Rules().Relations.WarAttrition(sim, 0, 2);
        sim.AdvanceTurn();
        Assert.True(sim.Rules().Relations.WarAttrition(sim, 0, 1) > before01);
        Assert.Equal(before02, sim.Rules().Relations.WarAttrition(sim, 0, 2));
    }

    [Fact]
    public void War_attrition_feeds_city_war_weariness_and_ai_peace_threshold()
    {
        var sim = ThreePlayerScenario();
        var city = sim.State.CityById(1);
        var before = sim.Rules().CityWellbeing.Calculate(sim, city.Id);

        for (int i = 0; i < 25; i++)
            sim.Events.Publish(LossEvent(30, loserOwner: 0, "military:swordsman", winnerOwner: 1, "military:swordsman"));

        int attr = sim.Rules().Relations.WarAttrition(sim, 0, 1);
        Assert.True(attr >= 100);
        var after = sim.Rules().CityWellbeing.Calculate(sim, city.Id);
        Assert.True(after.Unhappy > before.Unhappy);
        Assert.Contains(after.Ledger.Lines, l => l.Source == "relations:war_attrition");

        Assert.False(WarPlanner.WantsPeace(100, 100, score: 0, length: 15, attrition: 50));
        Assert.True(WarPlanner.WantsPeace(100, 100, score: 0, length: 15, attrition: 130));
        Assert.True(WarPlanner.WantsPeace(150, 100, score: 200, length: 15, attrition: 230));
    }
}
