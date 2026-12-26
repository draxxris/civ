using Ariel.Modding;

namespace Ariel.Content;

/// <summary>The catalogs the loaded mods replace (<see cref="ModManifest.Replaces"/>), known from the manifests before
/// any mod registers, so that a replaced row is never read or registered.</summary>
internal sealed class CatalogReplacements
{
    public static readonly CatalogReplacements None = new([]);

    private readonly Dictionary<(string Mod, string Type), string> _replacedBy = new();
    private readonly HashSet<(string Mod, string Type)> _found = new();

    public CatalogReplacements(IReadOnlyCollection<ModManifest> manifests)
    {
        var loaded = manifests.Select(m => m.Id).ToHashSet(StringComparer.Ordinal);
        foreach (var manifest in manifests.OrderBy(m => m.Id, StringComparer.Ordinal))
        {
            foreach (var excluded in manifest.Excludes)
                if (loaded.Contains(excluded))
                    throw new InvalidOperationException($"Mod '{manifest.Id}' excludes mod '{excluded}', which is loaded");
            foreach (var catalog in manifest.Replaces)
            {
                var parts = catalog.Split(':');
                if (parts.Length != 2 || parts[0] == manifest.Id || !manifest.Dependencies.Contains(parts[0]))
                    throw new InvalidOperationException($"Mod '{manifest.Id}' replaces '{catalog}': name it modid:TypeName, "
                        + "with the other mod among its dependencies");
                if (!_replacedBy.TryAdd((parts[0], parts[1]), manifest.Id))
                    throw new InvalidOperationException(
                        $"Mods '{_replacedBy[(parts[0], parts[1])]}' and '{manifest.Id}' both replace '{catalog}'");
            }
        }
    }

    public bool IsEmpty => _replacedBy.Count == 0;

    public bool Covers(string mod, Type type) => _replacedBy.ContainsKey((mod, type.Name));

    /// <summary>Whether any of a mod's catalogs is replaced.</summary>
    public bool Touches(string mod) => _replacedBy.Keys.Any(k => k.Mod == mod);

    /// <summary>As <see cref="Covers"/>, noting that the mod does have such a catalog.</summary>
    public bool Take(string mod, Type type)
    {
        if (!Covers(mod, type)) return false;
        _found.Add((mod, type.Name));
        return true;
    }

    /// <summary>A replaced catalog the named mod never registered is a mistake in the manifest.</summary>
    public void CheckAllFound()
    {
        var missing = _replacedBy.Keys.Where(k => !_found.Contains(k)).Select(k => $"'{_replacedBy[k]}' replaces '{k.Mod}:{k.Type}'")
            .Order(StringComparer.Ordinal).ToArray();
        if (missing.Length > 0)
            throw new InvalidOperationException("No such catalog: " + string.Join("; ", missing));
    }
}
