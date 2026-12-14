using Ariel.Composition;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>A mod adds worlds through the base rules' public world seam: a world shape of its own (a desert disc on a
/// square map) and an atlas it ships as data (a hand-drawn islet). Both run the shared world pipeline.</summary>
public sealed class WorldShapeModTests
{
    private const string Disc = "world_shape:disc", Islet = "world_shape:islet";
    private static string Rules => Path.Combine(AppContext.BaseDirectory, GameContent.RulesFolder);

    private static readonly Lazy<ContentDb> Content = new(() => GameContent.Build(Rules,
        ModLoader.FromDirectories([Path.Combine(AppContext.BaseDirectory, "test-mods", "WorldShape")])));

    private static Simulation Create(string generator, ulong seed) => new(Content.Value, new SimulationSettings
    {
        Seed = seed, WorldSize = "foundation:worldsize_small", MapGenerator = generator,
        GameSpeed = "foundation:gamespeed_normal", Handicap = "foundation:handicap_noble",
        StartingEra = "foundation:era_ancient", PlayerCount = 2, Leaders = ["peoples:leader_julius_caesar", "peoples:leader_julius_caesar"],
    });

    /// <summary>Whether a tile lies on the disc, as the mod draws it: within a third of the width of the middle.</summary>
    private static bool OnDisc(HexGrid grid, TileId tile)
    {
        var (col, row) = grid.OffsetOf(tile);
        int x = 2 * col - grid.Spec.Width, y = 2 * row - grid.Spec.Height, r = 2 * grid.Spec.Width / 3;
        return x * x + y * y <= r * r;
    }

    private static bool Land(Simulation sim, Plot plot) => !sim.Content.Get<TerrainDef>(plot.Terrain).IsWater;

    [Fact]
    public void Both_worlds_register_under_the_mods_namespace()
    {
        Assert.Equal("Desert Disc", Content.Value.MapGenerators.Get(Disc).Name);
        Assert.Equal("Islet", Content.Value.MapGenerators.Get(Islet).Name);
    }

    [Theory]
    [InlineData(1UL)]
    [InlineData(2UL)]
    public void A_shape_of_its_own_draws_its_land_frame_and_biomes(ulong seed)
    {
        var sim = Create(Disc, seed);
        var grid = sim.State.Grid;
        Assert.Equal(grid.Spec.Width, grid.Spec.Height);
        Assert.False(grid.Spec.Wrap);
        var land = grid.Tiles.Where(t => Land(sim, sim.State.Plots[t.Value])).ToList();
        Assert.Equal(grid.Tiles.Where(t => OnDisc(grid, t)).Select(t => t.Value),
            land.Select(t => t.Value));
        // The named desert holds at every latitude: most of the disc is desert, and none of it rises to a peak.
        int desert = land.Count(t => sim.State.Plots[t.Value].Terrain == "world:desert");
        Assert.True(desert * 100 >= land.Count * 60, $"{desert} of {land.Count} land tiles are desert");
        Assert.DoesNotContain(land, t => sim.State.Plots[t.Value].Height == Levels.Peak);
    }

    [Theory]
    [InlineData(1UL)]
    [InlineData(2UL)]
    public void An_atlas_shipped_as_data_draws_its_geography(ulong seed)
    {
        var sim = Create(Islet, seed);
        var grid = sim.State.Grid;
        int width = grid.Spec.Width, height = grid.Spec.Height;
        // Square on the screen, as the map block asks: hex rows stand 0.866 of a tile apart, so there are more of them.
        Assert.InRange(width * 1000 / height, 816, 916);
        Assert.True(Land(sim, sim.State.Plots[grid.TileAt(width / 2, height / 2).Value]), "the islet's middle is sea");
        foreach (var tile in grid.Tiles)
        {
            var (col, row) = grid.OffsetOf(tile);
            if (Land(sim, sim.State.Plots[tile.Value]))
                Assert.True(col >= width / 5 && col <= width * 4 / 5 && row >= height / 5 && row <= height * 4 / 5,
                    $"land at ({col}, {row}) lies outside the islet");
        }
    }
}
