using System.Collections.Concurrent;

namespace Ariel.Client.Terrain;

/// <summary>What a tree sheds on the ground under its crown, where no grass grows.</summary>
public enum Litter
{
    /// <summary>Broad fallen leaves, under broadleaf and jungle trees.</summary>
    Leaves,

    /// <summary>Shed needles, under conifers.</summary>
    Needles,
}

/// <summary>A tree as the shadow it casts (<see cref="ChunkSunlight"/>): its model's <see cref="TreeShadow"/> at its turn,
/// grown by <see cref="Scale"/> from its foot at (X, <see cref="Base"/>, Z), stopping up to <see cref="Opacity"/> of the
/// light where the model's own shadow is darkest, with <see cref="Litter"/> on the ground under its crown.</summary>
public readonly record struct Canopy(
    double X, double Z, double Base, double Scale, double Opacity, Litter Litter, TreeShadow Shadow);

/// <summary>The trees among a chunk's props (<see cref="ScatterInstance"/>) as the shadows they cast, each model's shadow
/// drawn from its own triangles once per turn bucket and cached. Safe to use from several chunk workers at once.</summary>
public sealed class Canopies(GameCatalog catalog)
{
    /// <summary>The prop sets that are trees: how much of the light their shadows' darkest parts stop (leafy woods
    /// most, bare winter trees least), and what they shed. The forests are conifers (tools/art/trees/species.py).</summary>
    private static readonly Dictionary<string, (double Opacity, Litter Litter)> Sets = new(StringComparer.Ordinal)
    {
        ["forest"] = (0.9, Litter.Needles), ["jungle"] = (0.9, Litter.Leaves), ["forest_snow"] = (0.7, Litter.Needles),
    };

    /// <summary>How many turns about the upright axis each model's shadow is drawn at; a tree takes the nearest.</summary>
    private const int Turns = 32;

    private readonly ConcurrentDictionary<string, Lazy<GlbTriangles?>> _models = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<(string, int), Lazy<TreeShadow?>> _shadows = new();

    /// <summary>The shadows of the trees among <paramref name="props"/>. They stand upright at their own height, as the
    /// scatter draws trees (no lean, stretch or burial).</summary>
    public List<Canopy> Of(IEnumerable<ScatterInstance> props)
    {
        var result = new List<Canopy>();
        foreach (var prop in props)
        {
            if (!Sets.TryGetValue(prop.Set, out var set)) continue;
            var paths = catalog.ScatterModels(prop.Set);
            if (prop.ModelIndex >= paths.Count) continue;
            int turn = ((int)Math.Round(prop.Yaw / Math.Tau * Turns) % Turns + Turns) % Turns;
            if (Shadow(paths[prop.ModelIndex], turn) is not { } shadow) continue;
            result.Add(new(prop.X, prop.Z, prop.Y, prop.Scale, set.Opacity, set.Litter, shadow));
        }
        return result;
    }

    private TreeShadow? Shadow(string path, int turn) => _shadows.GetOrAdd((path, turn), key => new(() =>
        _models.GetOrAdd(key.Item1, p => new(() => GlbTriangles.Read(p))).Value is { } model
            ? TreeShadow.Of(model, key.Item2 * Math.Tau / Turns)
            : null)).Value;
}
