using Ariel.Content.Schema;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The setup options and shore rules every generator shares: the moisture setting trades desert and plains for
/// grassland and jungle, and the coast band runs one or two tiles out from land.</summary>
public sealed class WorldClimateTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    [Theory]
    [InlineData("world:continents")]
    [InlineData("world:inland_sea")]
    [InlineData("world:king_of_the_hill")]
    [InlineData("world:great_plains")]
    [Trait("Category", "WorldGen")]
    public void A_wetter_world_has_more_jungle_and_less_desert_and_plains(string generator)
    {
        Assert.Contains(mods.Catalog.MapOptionsOf(generator), o => o.Id == "moisture");
        var levels = new[] { "arid", "dry", "normal", "wet", "lush" }.Select(level => Count(generator, level)).ToArray();
        for (int i = 1; i < levels.Length; i++)
        {
            Assert.True(levels[i].Dry < levels[i - 1].Dry, $"{generator}: level {i} has no less desert and plains");
            Assert.True(levels[i].Jungle > levels[i - 1].Jungle, $"{generator}: level {i} has no more jungle");
        }
    }

    [Theory]
    [InlineData("world:continents", 1UL)]
    [InlineData("world:king_of_the_hill", 2UL)]
    [Trait("Category", "WorldGen")]
    public void The_coast_runs_one_or_two_tiles_out_from_land(string generator, ulong seed)
    {
        var sim = Create(generator, seed, "normal");
        var grid = sim.State.Grid;
        var land = sim.State.Plots.Select(p => !sim.Content.Get<TerrainDef>(p.Terrain).IsWater).ToArray();
        int wide = 0;
        foreach (var tile in grid.Tiles)
        {
            var plot = sim.State.Plots[tile.Value];
            if (land[tile.Value] || plot.IsLake) continue;
            int reach = grid.Range(tile, 2).Where(t => land[t.Value]).Select(t => grid.Distance(tile, t)).DefaultIfEmpty(3).Min();
            if (reach == 1) Assert.Equal("world:coast", plot.Terrain);
            if (reach == 3) Assert.Equal("world:ocean", plot.Terrain);
            if (reach == 2 && plot.Terrain == "world:coast") wide++;
        }
        Assert.True(wide > 0, "the coast is never two tiles wide");
    }

    private (int Dry, int Jungle) Count(string generator, string moisture)
    {
        int dry = 0, jungle = 0;
        foreach (ulong seed in new[] { 1UL, 2UL })
            foreach (var plot in Create(generator, seed, moisture).State.Plots)
            {
                if (plot.Terrain is "world:desert" or "world:plains") dry++;
                if (plot.Feature == "world:jungle") jungle++;
            }
        return (dry, jungle);
    }

    private Simulation Create(string generator, ulong seed, string moisture)
    {
        var catalog = mods.Catalog;
        var settings = (catalog.DefaultOptions() with
        {
            MapGenerator = generator, Seed = seed, Opponents = 1, WorldSize = "foundation:worldsize_standard",
            MapOptions = new Dictionary<string, string> { ["moisture"] = moisture },
        }).ToSettings(catalog) with { PlayerAis = [] };
        return new Simulation(catalog.Content, settings);
    }
}
