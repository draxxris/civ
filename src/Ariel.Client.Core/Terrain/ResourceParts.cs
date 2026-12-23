namespace Ariel.Client.Terrain;

/// <summary>
/// The parts of an improvement's model that stand only beside a certain resource, such as a quarry's rock in the stone it is cut
/// from (the scene extra <c>beside</c>). Parts are listed by the resource's content id; those listed under
/// <see cref="Otherwise"/> stand beside every resource that is not listed, and where there is none or it is not known.
/// A part that is not listed at all always stands.
/// </summary>
public sealed class ResourceParts
{
    /// <summary>The key of the parts for every resource without parts of its own.</summary>
    public const string Otherwise = "";

    private readonly Dictionary<string, HashSet<int>> _byResource = new(StringComparer.Ordinal);
    private readonly HashSet<int> _listed = [];

    /// <summary>A model all of whose parts stand beside anything.</summary>
    public static ResourceParts None { get; } = new(new Dictionary<string, IEnumerable<int>>());

    /// <param name="parts">Part numbers by resource. A part may be listed for several.</param>
    public ResourceParts(IReadOnlyDictionary<string, IEnumerable<int>> parts)
    {
        foreach (var (resource, numbers) in parts)
        {
            _byResource[resource] = numbers.ToHashSet();
            _listed.UnionWith(_byResource[resource]);
        }
    }

    /// <summary>Whether a part stands on a tile with this resource, null for none or one the player does not know of.</summary>
    public bool Stands(int part, string? resource)
    {
        if (!_listed.Contains(part)) return true;
        if (resource != null && _byResource.TryGetValue(resource, out var own)) return own.Contains(part);
        return _byResource.TryGetValue(Otherwise, out var others) && others.Contains(part);
    }
}
