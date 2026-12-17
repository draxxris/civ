using Ariel.Content;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Verifies that both <c>ai:baseline</c> and <c>ai:standard</c> discover overseas colonization sites beyond
/// the 9-tile local radius, sealift settlers aboard naval transports, and found overseas cities.</summary>
public sealed class AiOverseasColonizationTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private readonly ContentDb _content = mods.Content;

    [Theory]
    [InlineData("ai:baseline")]
    [InlineData("ai:standard")]
    public void Ai_colonizes_overseas_island_beyond_nine_tiles_by_transport(string aiId)
    {
        var spec = new MapSpec(22, 10, false);
        var plots = Enumerable.Range(0, spec.Width * spec.Height).Select(_ => new Plot { Terrain = "world:coast" }).ToArray();
        var sim = Simulation.CreateScenario(_content, GameFactory.Settings(1, []), spec, plots, _ => { });
        var grid = sim.State.Grid;

        // Fill map with passable coast water, then place two separate islands > 9 hexes apart.
        foreach (var t in grid.Tiles)
        {
            var plot = sim.State.Plots[t.Value];
            plot.Terrain = "world:coast";
            plot.Feature = null;
            plot.Bonus = null;
            plot.Improvement = null;
            plot.Kind = PlotKind.Flat;
            plot.AreaId = 0;
            plot.Revealed.Add(0);
            plot.Visible.Add(0);
        }

        // Home island (AreaId = 1) at cols 1..2, rows 3..5.
        for (int x = 1; x <= 2; x++)
            for (int y = 3; y <= 5; y++)
            {
                var p = sim.State.Plots[grid.TileAt(x, y).Value];
                p.Terrain = "world:grass";
                p.AreaId = 1;
            }

        // Distant fertile island (AreaId = 2) at cols 14..17, rows 3..6 (12+ hexes away, outside SearchRadius = 9).
        for (int x = 14; x <= 17; x++)
            for (int y = 3; y <= 6; y++)
            {
                var p = sim.State.Plots[grid.TileAt(x, y).Value];
                p.Terrain = "world:grass";
                p.AreaId = 2;
            }
        sim.State.Plots[grid.TileAt(15, 4).Value].Bonus = "world:corn";
        sim.State.Plots[grid.TileAt(16, 5).Value].Bonus = "world:cow";

        // Keep Player 1 alive on a tiny corner tile so the game does not end immediately.
        var p1Tile = grid.TileAt(20, 8);
        sim.State.Plots[p1Tile.Value].Terrain = "world:grass";
        sim.State.Plots[p1Tile.Value].AreaId = 3;
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 1, Population = 1, Position = grid.HexOf(p1Tile) });

        // Player 0 coastal capital, inland settler, and galley transport in port.
        var portHex = grid.HexOf(grid.TileAt(2, 4));
        var capital = new City { Id = sim.State.NextCityId++, Owner = 0, Population = 4, Culture = 100, Position = portHex };
        capital.Buildings.Add("cities:palace");
        sim.State.AddCity(capital);

        // Give Player 0 Sailing/Optics-like transport already in port, plus a settler and garrison.
        var settler = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:settler", Position = grid.HexOf(grid.TileAt(1, 4)), MovesLeft = 200 };
        var garrison = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:archer", Position = portHex, MovesLeft = 100 };
        var galley = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:galley", Position = portHex, MovesLeft = 200 };
        sim.State.AddUnit(settler);
        sim.State.AddUnit(garrison);
        sim.State.AddUnit(galley);
        sim.State.PlayerById(0).Ai = aiId;
        sim.State.PlayerById(0).Treasury = 500;
        sim.State.PlayerById(1).Ai = null;
        sim.State.Turn = 60;
        sim.State.RebuildIndexes();

        bool colonized = false;
        for (int turn = 0; turn < 20; turn++)
        {
            sim.AdvanceTurn();
            if (sim.State.Cities.Any(c => c.Owner == 0 && sim.State.PlotAt(c.Position).AreaId == 2))
            {
                colonized = true;
                break;
            }
        }

        Assert.True(colonized, $"Expected {aiId} to sealift its settler and found a city on overseas island (AreaId=2).");
    }
}
