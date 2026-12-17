using System.Reflection;
using Ariel.Content;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Verifies that <c>WarPlanner</c> carefully gates overseas offensive war declarations on lift capacity,
/// naval combat parity, and the overseas power surcharge, and stages overseas wars at a coastal port.</summary>
public sealed class AiOverseasWarTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private readonly ContentDb _content = mods.Content;

    private Simulation SetupOverseasScenario(int transports, int ourWarships, int enemyWarships, int ourSoldiers)
    {
        var spec = new MapSpec(20, 10, false);
        var plots = Enumerable.Range(0, spec.Width * spec.Height).Select(_ => new Plot { Terrain = "world:coast" }).ToArray();
        var sim = Simulation.CreateScenario(_content, GameFactory.Settings(1, []), spec, plots, _ => { });
        var grid = sim.State.Grid;

        foreach (var t in grid.Tiles)
        {
            var p = sim.State.Plots[t.Value];
            p.Terrain = "world:coast";
            p.AreaId = 0;
            p.Revealed.Add(0);
            p.Visible.Add(0);
        }

        // Player 0 island (AreaId = 1): inland city at (1,4), coastal port at (3,4).
        for (int x = 1; x <= 3; x++)
            for (int y = 3; y <= 5; y++)
            {
                var p = sim.State.Plots[grid.TileAt(x, y).Value];
                p.Terrain = "world:grass";
                p.AreaId = 1;
            }

        // Player 1 island (AreaId = 2): coastal city at (14,4).
        for (int x = 13; x <= 16; x++)
            for (int y = 3; y <= 5; y++)
            {
                var p = sim.State.Plots[grid.TileAt(x, y).Value];
                p.Terrain = "world:grass";
                p.AreaId = 2;
            }

        var inlandHex = grid.HexOf(grid.TileAt(1, 4));
        var portHex = grid.HexOf(grid.TileAt(3, 4));
        var enemyHex = grid.HexOf(grid.TileAt(14, 4));
        var seaHex = grid.HexOf(grid.TileAt(5, 4));
        var enemySeaHex = grid.HexOf(grid.TileAt(12, 4));

        var inland = new City { Id = sim.State.NextCityId++, Owner = 0, Population = 4, Position = inlandHex };
        inland.Buildings.Add("cities:palace");
        sim.State.AddCity(inland);
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Population = 4, Position = portHex });
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 1, Population = 4, Position = enemyHex });

        for (int i = 0; i < ourSoldiers; i++)
            sim.State.AddUnit(new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:swordsman", Position = portHex, MovesLeft = 100 });
        for (int i = 0; i < transports; i++)
            sim.State.AddUnit(new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:galley", Position = portHex, MovesLeft = 200 });
        for (int i = 0; i < ourWarships; i++)
            sim.State.AddUnit(new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:trireme", Position = seaHex, MovesLeft = 200 });
        for (int i = 0; i < enemyWarships; i++)
            sim.State.AddUnit(new Unit { Id = sim.State.NextUnitId++, Owner = 1, Type = "military:trireme", Position = enemySeaHex, MovesLeft = 200 });

        sim.State.AddUnit(new Unit { Id = sim.State.NextUnitId++, Owner = 1, Type = "military:warrior", Position = enemyHex, MovesLeft = 100 });
        sim.Rules().Relations.EstablishContact(sim, 0, 1);
        sim.State.Turn = 80;
        sim.State.RebuildIndexes();
        return sim;
    }

    private static (object WarPlanner, Type Type) CreateWarPlanner(Simulation sim, int player)
    {
        var aiAsm = sim.Content.PlayerAIs.All.First(a => a.Id == "ai:standard").GetType().Assembly;
        var ctxType = aiAsm.GetType("Ariel.Ai.AiContext", throwOnError: true)!;
        var armyType = aiAsm.GetType("Ariel.Ai.ArmyPlan", throwOnError: true)!;
        var warType = aiAsm.GetType("Ariel.Ai.WarPlanner", throwOnError: true)!;
        var ctx = Activator.CreateInstance(ctxType, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance, null, [sim, player], null)!;
        var army = Activator.CreateInstance(armyType, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance, null, [ctx], null)!;
        var war = Activator.CreateInstance(warType, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance, null, [ctx, army], null)!;
        return (war, warType);
    }

    [Fact]
    public void Overseas_war_rejected_without_transports_or_naval_parity()
    {
        // Only 1 transport (need >= 2): must refuse overseas war even with 15 swordsmen vs 1 warrior.
        var noLift = SetupOverseasScenario(transports: 1, ourWarships: 2, enemyWarships: 0, ourSoldiers: 15);
        var (warNoLift, warType) = CreateWarPlanner(noLift, 0);
        Assert.Null(warType.GetMethod("ChooseTarget")!.Invoke(warNoLift, null));

        // Enough transports, but enemy navy is stronger (2 triremes vs 1): must refuse overseas war.
        var outgunnedAtSea = SetupOverseasScenario(transports: 2, ourWarships: 1, enemyWarships: 2, ourSoldiers: 15);
        var (warOutgunned, _) = CreateWarPlanner(outgunnedAtSea, 0);
        Assert.Null(warType.GetMethod("ChooseTarget")!.Invoke(warOutgunned, null));
    }

    [Fact]
    public void Overseas_war_selected_and_staged_at_coastal_port_when_fleet_and_power_ready()
    {
        var sim = SetupOverseasScenario(transports: 2, ourWarships: 2, enemyWarships: 1, ourSoldiers: 15);
        var (war, warType) = CreateWarPlanner(sim, 0);
        Assert.Equal(1, (int?)warType.GetMethod("ChooseTarget")!.Invoke(war, null));
        var border = (City?)warType.GetMethod("BorderCity")!.Invoke(war, [1]);
        Assert.NotNull(border);
        Assert.Equal(sim.State.Grid.HexOf(sim.State.Grid.TileAt(3, 4)), border!.Position);
    }
}
