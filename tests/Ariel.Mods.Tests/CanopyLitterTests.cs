using Ariel.Client;
using Ariel.Client.Terrain;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The leaf litter the terrain lays where tree crowns close the sky and grass cannot grow
/// (<see cref="ChunkSunlight.CanopyShade"/>): the open sky (the shade image's second channel), the smooth shares of
/// needles and fronds (its third and fourth), as each tree model names its own, and the trees whose own patches meet at
/// each texel (the litter image).</summary>
public sealed class CanopyLitterTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private readonly TerrainPalette _palette = new(mods.Catalog);

    // A chunk well inside the map: columns 4 to 7, rows 2 to 5; and one two columns east of it.
    private static readonly TerrainChunk Chunk = new(0, 1, 1, 4, 8, 2, 6);
    private static readonly TerrainChunk Shifted = new(1, 2, 1, 6, 10, 2, 6);

    private (CanopyImages Images, IReadOnlyList<Canopy> Trees) Bake(string? feature, TerrainChunk? chunk = null)
    {
        var session = TerrainTestMaps.RevealedSession(mods.Content, 16, 12);
        foreach (var plot in session.Sim.State.Plots) plot.Feature = feature;
        var snapshot = TerrainSnapshot.From(session, _palette.LayerOf, _palette.FeatureGroundOf);
        var field = new TerrainField(snapshot, 17, new TerrainTuning { WarpAmplitude = 0, FlatNoise = 0 });
        var whole = new TerrainChunk(0, 0, 0, 0, snapshot.Width, -2, snapshot.Height + 1);
        var props = new ScatterPlanner(mods.Catalog).Plan(whole, snapshot, field, _palette);
        var trees = new Canopies(mods.Catalog).Of(props);
        var images = ChunkSunlight.Build(chunk ?? Chunk, field, trees).CanopyShade();
        int texels = ChunkSunlight.ShadeColumns * ChunkSunlight.ShadeRows;
        Assert.Equal(texels * ChunkSunlight.ShadeChannels, images.Shade.Length);
        Assert.Equal(texels * ChunkSunlight.LitterChannels, images.Litter.Length);
        return (images, trees);
    }

    /// <summary>One channel of an image of the given bytes a texel.</summary>
    private static byte[] Channel(byte[] image, int channels, int channel) =>
        [.. image.Where((_, i) => i % channels == channel)];

    private static byte[] Sky(CanopyImages images) => Channel(images.Shade, ChunkSunlight.ShadeChannels, 1);

    /// <summary>A channel's byte at the texel over a world point of <see cref="Chunk"/>.</summary>
    private static byte At(byte[] channel, double x, double z)
    {
        int c = (int)((x - Chunk.X0) / ChunkSunlight.ShadeWidth * ChunkSunlight.ShadeColumns);
        int r = (int)((z - Chunk.Z0) / ChunkSunlight.ShadeDepth * ChunkSunlight.ShadeRows);
        return channel[r * ChunkSunlight.ShadeColumns + c];
    }

    [Fact]
    public void Open_land_has_its_whole_sky_and_no_litter()
    {
        var (images, _) = Bake(null);
        Assert.All(Sky(images), open => Assert.Equal(255, open));
        Assert.All(images.Litter, owner => Assert.Equal(0, owner));
    }

    [Fact]
    public void The_ground_at_every_trees_foot_is_roofed()
    {
        var (images, trees) = Bake("world:forest");
        var sky = Sky(images);
        var inside = Inside(trees);
        Assert.True(inside.Length > 20, $"Too few trees in the chunk: {inside.Length}");
        Assert.All(inside, tree => Assert.True(At(sky, tree.X, tree.Z) < 64, $"Open sky at the foot of {tree}"));
    }

    [Theory]
    [InlineData("forest")]
    [InlineData("forest_snow")]
    [InlineData("jungle")]
    public void Each_tree_model_sheds_its_species_litter(string set)
    {
        var paths = mods.Catalog.ScatterModels(set);
        Assert.NotEmpty(paths);
        var canopies = new Canopies(mods.Catalog);
        for (int i = 0; i < paths.Count; i++)
        {
            string species = Path.GetFileNameWithoutExtension(paths[i]).Split('_')[0];
            var expected = species switch
            {
                "Fir" or "Spruce" or "YoungFir" or "SnowFir" => Litter.Needles,
                "Palm" or "Banana" => Litter.Fronds,
                _ => Litter.Leaves,
            };
            var tree = Assert.Single(canopies.Of([new ScatterInstance(set, i, 0, 0, 0, 0, 1, 0)]));
            Assert.True(expected == tree.Litter, $"{paths[i]} sheds {tree.Litter}, not {expected}");
        }
    }

    [Theory]
    [InlineData("world:forest")]
    [InlineData("world:jungle")]
    public void Most_canopy_trees_lay_their_own_litter_at_their_feet(string feature)
    {
        var (images, trees) = Bake(feature);
        var needles = Channel(images.Shade, ChunkSunlight.ShadeChannels, 2);
        var fronds = Channel(images.Shade, ChunkSunlight.ShadeChannels, 3);
        var owner = Channel(images.Litter, ChunkSunlight.LitterChannels, 0);
        // The canopy trees, the larger half by crown: undergrowth under a bigger crown rightly lies in that crown's litter.
        var all = Inside(trees);
        var canopy = all.OrderByDescending(t => t.Shadow.Crown * t.Scale).Take(all.Length / 2).ToArray();
        Assert.NotEmpty(canopy);
        int ownKind = canopy.Count(tree =>
        {
            int n = At(needles, tree.X, tree.Z), f = At(fronds, tree.X, tree.Z);
            int share = tree.Litter switch
            {
                Litter.Needles => n,
                Litter.Fronds => f,
                _ => 255 - n - f,
            };
            return share >= 128;
        });
        int ownPatch = canopy.Count(tree => At(owner, tree.X, tree.Z) == ChunkSunlight.LitterCode(tree));
        // Where crowns overlap, a neighbour's litter mixes in; but each tree's own covers most of the ground at its foot.
        Assert.True(ownKind >= canopy.Length * 0.8, $"Only {ownKind} of {canopy.Length} trees have their kind at their foot");
        Assert.True(ownPatch >= canopy.Length * 0.8, $"Only {ownPatch} of {canopy.Length} trees have their patch at their foot");
    }

    [Fact]
    public void A_trees_patch_is_the_same_whichever_chunk_bakes_it()
    {
        // A chunk two tiles east of Chunk, so its west half covers the very texels of Chunk's east half.
        var (west, _) = Bake("world:jungle");
        var (shifted, _) = Bake("world:jungle", Shifted);
        int half = ChunkSunlight.ShadeColumns / 2, c = ChunkSunlight.LitterChannels;
        Assert.Equal(Chunk.X0 + ChunkSunlight.ShadeWidth / 2, Shifted.X0, 9);
        int texels = 0, same = 0;
        for (int r = 0; r < ChunkSunlight.ShadeRows; r++)
            for (int k = 0; k < half; k++)
            {
                int w = (r * ChunkSunlight.ShadeColumns + half + k) * c, e = (r * ChunkSunlight.ShadeColumns + k) * c;
                if (west.Litter[w + 2] == 0 && shifted.Litter[e + 2] == 0) continue;
                texels++;
                if (west.Litter.AsSpan(w, c).SequenceEqual(shifted.Litter.AsSpan(e, c))) same++;
            }
        Assert.True(texels > 1000, $"Too little litter where the chunks overlap: {texels} texels");
        Assert.True(same >= texels * 0.999, $"Only {same} of {texels} texels agree between the two chunks");
    }

    private static Canopy[] Inside(IReadOnlyList<Canopy> trees) => [.. trees.Where(t => t.X > Chunk.X0 + 0.1
        && t.X < Chunk.X1 - 0.1 && t.Z > Chunk.Z0 + 0.1 && t.Z < Chunk.Z1 - 0.1)];
}
