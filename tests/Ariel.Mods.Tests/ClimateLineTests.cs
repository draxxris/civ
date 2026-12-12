using Ariel;
using Ariel.Content.Schema;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The climate lines wander: tundra does not stop on one row of the map. Somewhere flat tundra reaches toward the
/// equator past the tundra latitude, and somewhere flat land beyond that latitude stays temperate.</summary>
public sealed class ClimateLineTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    [Theory]
    [InlineData(1UL)]
    [InlineData(2UL)]
    [InlineData(3UL)]
    [Trait("Category", "WorldGen")]
    public void Tundra_line_moves_above_and_below_its_latitude(ulong seed)
    {
        var settings = (mods.Catalog.DefaultOptions() with { MapGenerator = "world:continents", Seed = seed })
            .ToSettings(mods.Catalog) with { PlayerAis = [] };
        var state = new Simulation(mods.Catalog.Content, settings).State;
        var tuning = mods.Catalog.Content.Get<HexOverridesDef>("foundation:hex_overrides");
        int height = state.Grid.Spec.Height;
        bool tundraBelow = false, temperateAbove = false;
        foreach (var tile in state.Grid.Tiles)
        {
            var plot = state.Plots[tile.Value];
            if (plot.Kind != PlotKind.Flat) continue;
            int latitude = Math.Abs(2 * state.Grid.OffsetOf(tile).Row - (height - 1)) * 90 / Math.Max(1, height - 1);
            bool cold = plot.Terrain is "world:tundra" or "world:snow";
            bool land = !mods.Catalog.Content.Get<TerrainDef>(plot.Terrain).IsWater;
            if (plot.Terrain == "world:tundra" && latitude < tuning.TundraLatitude) tundraBelow = true;
            if (land && !cold && latitude >= tuning.TundraLatitude) temperateAbove = true;
        }
        Assert.True(tundraBelow, "no flat tundra reaches toward the equator past the tundra latitude");
        Assert.True(temperateAbove, "no flat land beyond the tundra latitude stays temperate");
    }
}
