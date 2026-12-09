using Ariel.Client;
using Ariel.Client.Terrain;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The sky the tree crowns leave open over the ground (the second channel of
/// <see cref="ChunkSunlight.CanopyShade"/>), which the terrain turns to leaf litter where grass cannot grow, and the
/// share of that litter that is needles (the third).</summary>
public sealed class CanopyLitterTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private readonly TerrainPalette _palette = new(mods.Catalog);

    // A chunk well inside the map: columns 4 to 7, rows 2 to 5.
    private static readonly TerrainChunk Chunk = new(0, 1, 1, 4, 8, 2, 6);

    private (byte[] Sky, byte[] Needles, IReadOnlyList<Canopy> Trees) Sky(string? feature)
    {
        var session = TerrainTestMaps.RevealedSession(mods.Content, 16, 12);
        foreach (var plot in session.Sim.State.Plots) plot.Feature = feature;
        var snapshot = TerrainSnapshot.From(session, _palette.LayerOf, _palette.FeatureGroundOf);
        var field = new TerrainField(snapshot, 17, new TerrainTuning { WarpAmplitude = 0, FlatNoise = 0 });
        var whole = new TerrainChunk(0, 0, 0, 0, snapshot.Width, -2, snapshot.Height + 1);
        var props = new ScatterPlanner(mods.Catalog).Plan(whole, snapshot, field, _palette);
        var trees = new Canopies(mods.Catalog).Of(props);
        var shade = ChunkSunlight.Build(Chunk, field, trees).CanopyShade();
        Assert.Equal(ChunkSunlight.ShadeColumns * ChunkSunlight.ShadeRows * ChunkSunlight.ShadeChannels, shade.Length);
        return ([.. shade.Where((_, i) => i % ChunkSunlight.ShadeChannels == 1)],
            [.. shade.Where((_, i) => i % ChunkSunlight.ShadeChannels == 2)], trees);
    }

    /// <summary>A channel's byte at the texel over a world point.</summary>
    private static byte At(byte[] sky, double x, double z)
    {
        int c = (int)((x - Chunk.X0) / ChunkSunlight.ShadeWidth * ChunkSunlight.ShadeColumns);
        int r = (int)((z - Chunk.Z0) / ChunkSunlight.ShadeDepth * ChunkSunlight.ShadeRows);
        return sky[r * ChunkSunlight.ShadeColumns + c];
    }

    [Fact]
    public void Open_land_has_its_whole_sky()
    {
        Assert.All(Sky(null).Sky, open => Assert.Equal(255, open));
    }

    [Fact]
    public void The_ground_at_every_trees_foot_is_roofed()
    {
        var (sky, _, trees) = Sky("world:forest");
        var inside = Inside(trees);
        Assert.True(inside.Length > 20, $"Too few trees in the chunk: {inside.Length}");
        Assert.All(inside, tree => Assert.True(At(sky, tree.X, tree.Z) < 64, $"Open sky at the foot of {tree}"));
    }

    [Theory]
    [InlineData("world:forest", 255)]
    [InlineData("world:jungle", 0)]
    public void Conifers_shed_needles_and_jungle_trees_leaves(string feature, int expected)
    {
        var (_, needles, trees) = Sky(feature);
        var inside = Inside(trees);
        Assert.NotEmpty(inside);
        Assert.All(inside, tree => Assert.Equal(expected, At(needles, tree.X, tree.Z)));
    }

    private static Canopy[] Inside(IReadOnlyList<Canopy> trees) => [.. trees.Where(t => t.X > Chunk.X0 + 0.1
        && t.X < Chunk.X1 - 0.1 && t.Z > Chunk.Z0 + 0.1 && t.Z < Chunk.Z1 - 0.1)];
}
