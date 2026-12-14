using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Modding;
using Ariel.Rules.World;

namespace Ariel.TestMods.WorldShape;

/// <summary>Adds two worlds through the base rules' public world seam alone: a shape of its own, a desert disc in an open
/// sea on a square map, and an atlas it ships as data, a hand-drawn islet.</summary>
public sealed class WorldShapeMod : IPreparableMod
{
    private static readonly AtlasMap Islet = new("data/islet.json");

    public IReadOnlyList<ModJsonFile> PreparationFiles => [Islet.File];

    public void Register(IModContext context)
    {
        context.MapGenerators.Register(new WorldGenerator("world_shape:disc", "Desert Disc", new DiscShape()));
        Islet.Register(context);
    }
}

/// <summary>Land within a third of the map's width of its centre, all of it named desert, on a square map with no poles
/// and no peaks.</summary>
internal sealed class DiscShape : IWorldShape
{
    public PolarCaps Poles => PolarCaps.Open;

    public ReliefProfile Relief(HexOverridesDef tuning) => new(tuning.HillsPercent, 0);

    public MapSpec Frame(MapSpec sized) => sized with { Height = sized.Width, Wrap = false };

    public bool Fits(MapSpec framed) => framed.Width >= 20;

    public (int[] Elevation, bool[] Land) BuildLand(HexGrid grid, DeterministicRng rng, HexOverridesDef tuning,
        MapOptionValues options)
    {
        var elevation = FractalNoise.Generate(grid, rng, tuning.NoiseScale, tuning.NoiseOctaves);
        var land = new bool[grid.Count];
        foreach (var tile in grid.Tiles) land[tile.Value] = Inside(grid, tile);
        return (elevation, land);
    }

    public BiomeLeans? Biomes(HexGrid grid)
    {
        var leans = new BiomeLeans(grid.Count);
        foreach (var tile in grid.Tiles)
            if (Inside(grid, tile)) leans[Biome.Desert][tile.Value] = 1000;
        return leans;
    }

    /// <summary>Whether a tile lies on the disc.</summary>
    internal static bool Inside(HexGrid grid, TileId tile)
    {
        var (col, row) = grid.OffsetOf(tile);
        int x = 2 * col - grid.Spec.Width, y = 2 * row - grid.Spec.Height, r = 2 * grid.Spec.Width / 3;
        return x * x + y * y <= r * r;
    }
}
