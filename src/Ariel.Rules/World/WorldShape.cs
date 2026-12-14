using Ariel.Content;
using Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>What sets one world generator apart from another: where its land lies, what map it draws on, what its poles
/// are, how rugged it is, and where it leans its mountains and rivers. <see cref="WorldGenerator"/> runs the steps every
/// world shares (climate, coasts, rivers, cliffs, features, resources) around it.
///
/// This is the seam a mod draws its own worlds through: it implements the shape and registers
/// <c>new WorldGenerator(id, name, shape)</c> with <see cref="Ariel.Modding.IModContext.MapGenerators"/>. A world drawn
/// from real geography needs no shape of its own: <see cref="AtlasMap"/> registers one from a baked atlas file.</summary>
public interface IWorldShape
{
    /// <summary>The shape's own setup options. The generator adds those every world shares.</summary>
    IReadOnlyList<MapOptionDef> Options => [];

    /// <summary>What the map's top and bottom edges are.</summary>
    PolarCaps Poles { get; }

    /// <summary>How much of the land is hills and peaks.</summary>
    ReliefProfile Relief(HexOverridesDef tuning) => new(tuning.HillsPercent, tuning.PeaksPercent);

    /// <summary>The map drawn on, from the size the world size picks (<see cref="IMapGenerator.Frame"/>).</summary>
    MapSpec Frame(MapSpec sized) => sized;

    /// <summary>Whether the shape survives on a framed map this big (<see cref="IMapGenerator.Fits"/>).</summary>
    bool Fits(MapSpec framed) => true;

    /// <summary>The elevation field (0..999, which rivers drain over) and the land. This takes the first draws from
    /// <paramref name="rng"/>, so a preview of a seed is that seed's coastline.</summary>
    (int[] Elevation, bool[] Land) BuildLand(HexGrid grid, DeterministicRng rng, HexOverridesDef tuning,
        MapOptionValues options);

    /// <summary>Lean the relief noise (0..999 before the hills and peaks cut) toward the shape's mountain ranges. The
    /// seed's noise still decides which tiles rise.</summary>
    void LeanRelief(HexGrid grid, int[] relief) { }

    /// <summary>Lean the drainage toward the shape's rivers: lower <paramref name="elevation"/> along their valleys and
    /// return their courses, each a run of neighbouring land tiles from source to the last before the water, for
    /// <see cref="RiverGenerator"/> to draw first. The seed still picks every other river.</summary>
    IReadOnlyList<IReadOnlyList<TileId>> LeanRivers(HexGrid grid, int[] elevation, bool[] land) => [];

    /// <summary>How much of each tile lies in the shape's named biomes, for the pipeline to lean the climate toward, or
    /// null for a shape without any.</summary>
    BiomeLeans? Biomes(HexGrid grid) => null;

    /// <summary>The peoples the shape starts in their homelands, apart from those chosen (<see cref="IMapGenerator.Homelands"/>).</summary>
    IReadOnlyCollection<string> Homelands(MapSpec framed, HexOverridesDef tuning, MapOptionValues options,
        IReadOnlyCollection<string> chosen) => [];
    /// <summary>Where a people comes from on the map (<see cref="IMapGenerator.Homeland"/>).</summary>
    TileId? Homeland(HexGrid grid, string civilization, MapOptionValues options) => null;
}

/// <summary>Shares of the land, in percent of all tiles' relief noise, that rise to hills and to peaks. A share of zero
/// peaks means none.</summary>
public readonly record struct ReliefProfile(int HillsPercent, int PeaksPercent);
