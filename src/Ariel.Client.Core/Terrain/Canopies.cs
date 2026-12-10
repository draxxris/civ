using System.Collections.Concurrent;

namespace Ariel.Client.Terrain;

/// <summary>What a tree sheds on the ground under its crown, where no grass grows.</summary>
public enum Litter
{
    /// <summary>Broad fallen leaves, under broadleaf and jungle trees.</summary>
    Leaves,

    /// <summary>Shed needles, under conifers.</summary>
    Needles,

    /// <summary>Fallen dead fronds, under palms and bananas.</summary>
    Fronds,
}

/// <summary>A tree as the shadow it casts (<see cref="ChunkSunlight"/>): its model's <see cref="TreeShadow"/> at its turn,
/// grown by <see cref="Scale"/> from its foot at (X, <see cref="Base"/>, Z), stopping up to <see cref="Opacity"/> of the
/// light where the model's own shadow is darkest, with <see cref="Litter"/> on the ground under its crown. Its
/// <see cref="Turn"/> about the upright axis, one of <see cref="Canopies.Turns"/>, is the same in every chunk that draws
/// it, whichever copy of the map that chunk is in.</summary>
public readonly record struct Canopy(
    double X, double Z, double Base, double Scale, double Opacity, Litter Litter, int Turn, TreeShadow Shadow);

/// <summary>The trees among a chunk's props (<see cref="ScatterInstance"/>) as the shadows they cast, each model's shadow
/// drawn from its own triangles once per turn bucket and cached. Safe to use from several chunk workers at once.</summary>
public sealed class Canopies(GameCatalog catalog)
{
    /// <summary>The prop sets that are trees, and how much of the light their shadows' darkest parts stop: leafy woods
    /// most, bare winter trees least. What each tree sheds is its own model's (<see cref="GlbTriangles.Litter"/>).</summary>
    private static readonly Dictionary<string, double> Opacities = new(StringComparer.Ordinal)
    {
        ["forest"] = 0.9, ["jungle"] = 0.9, ["forest_snow"] = 0.7,
    };

    /// <summary>How many turns about the upright axis each model's shadow is drawn at; a tree takes the nearest.</summary>
    public const int Turns = 32;

    private readonly ConcurrentDictionary<string, Lazy<GlbTriangles?>> _models = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<(string, int), Lazy<TreeShadow?>> _shadows = new();

    /// <summary>The shadows of the trees among <paramref name="props"/>. They stand upright at their own height, as the
    /// scatter draws trees (no lean, stretch or burial).</summary>
    public List<Canopy> Of(IEnumerable<ScatterInstance> props)
    {
        var result = new List<Canopy>();
        foreach (var prop in props)
        {
            if (!Opacities.TryGetValue(prop.Set, out double opacity)) continue;
            var paths = catalog.ScatterModels(prop.Set);
            if (prop.ModelIndex >= paths.Count) continue;
            int turn = ((int)Math.Round(prop.Yaw / Math.Tau * Turns) % Turns + Turns) % Turns;
            string path = paths[prop.ModelIndex];
            if (Shadow(path, turn) is not { } shadow) continue;
            result.Add(new(prop.X, prop.Z, prop.Y, prop.Scale, opacity, LitterOf(Model(path)!), turn, shadow));
        }
        return result;
    }

    /// <summary>The litter a model names; broad leaves when it names none or one this does not know.</summary>
    private static Litter LitterOf(GlbTriangles model) => model.Litter switch
    {
        "needles" => Litter.Needles,
        "fronds" => Litter.Fronds,
        _ => Litter.Leaves,
    };

    private GlbTriangles? Model(string path) => _models.GetOrAdd(path, p => new(() => GlbTriangles.Read(p))).Value;

    private TreeShadow? Shadow(string path, int turn) => _shadows.GetOrAdd((path, turn), key => new(() =>
        Model(key.Item1) is { } model ? TreeShadow.Of(model, key.Item2 * Math.Tau / Turns) : null)).Value;
}
