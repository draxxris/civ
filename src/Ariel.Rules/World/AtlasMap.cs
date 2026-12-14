using Ariel.Content;
using Ariel.Modding;

namespace Ariel.Rules.World;

/// <summary>A world drawn from real geography: one atlas file that <c>tools/atlas/bake.py</c> bakes from Natural Earth
/// (<c>mise run world:atlas</c>, regions listed in <c>tools/atlas/regions.json</c>), shipped as a mod's data. The file
/// carries everything the map needs, so a mod adds one with two lines: list <see cref="File"/> among its
/// <see cref="IPreparableMod.PreparationFiles"/> and call <see cref="Register"/>. The generator's id is the mod's id and
/// the atlas's (<c>world:earth</c>), and its name, poles, wrap, aspect and fewest tiles come from the file's map block.
/// Famous rivers and ranges, named biomes and historical starts come with the atlas; the seed still draws every tile.</summary>
public sealed class AtlasMap(string path)
{
    private readonly ModJsonFile<AtlasFile> _file = new(path);

    /// <summary>The atlas file, relative to the mod's root, for the mod's preparation files.</summary>
    public ModJsonFile File => _file;

    /// <summary>Read the atlas and register its world generator in the mod's namespace.</summary>
    public void Register(IModContext context)
    {
        var file = _file.Read(context.Data);
        context.MapGenerators.Register(Generator(context.ModId, file));
    }

    internal static WorldGenerator Generator(string modId, AtlasFile file)
    {
        var map = file.Map ?? throw new InvalidDataException($"Atlas '{file.Id}' has no map block.");
        var poles = map.Poles switch
        {
            "globe" => PolarCaps.Globe,
            "open" => PolarCaps.Open,
            "capped" => PolarCaps.Capped(map.CapDegrees),
            _ => throw new InvalidDataException($"Atlas '{file.Id}' has poles '{map.Poles}', not globe, open or capped."),
        };
        var shape = new AtlasShape(new Atlas(file), poles, map.Wrap, map.AspectPercent, map.MinimumTiles);
        return new WorldGenerator($"{modId}:{file.Id}", map.Name, shape);
    }
}
