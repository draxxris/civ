using Schema = Ariel.Content.Schema;

namespace Ariel.Client;

/// <summary>A resource the minimap can mark, with the number of explored tiles the team knows it on.</summary>
public sealed record MinimapResource(string Id, string Name, int Known);

public static class MinimapResources
{
    /// <summary>Every resource that lies on maps and whose reveal technology the team has, by name. Manufactured goods
    /// never lie on a tile, so they are left out.</summary>
    public static IReadOnlyList<MinimapResource> List(GameSession session, MinimapModel model)
    {
        var known = new Dictionary<string, int>(StringComparer.Ordinal);
        foreach (var id in model.Resource)
            if (id is not null) known[id] = known.GetValueOrDefault(id) + 1;
        return session.Sim.Content.Get<Schema.BonusDef>().All
            .Where(b => (b.ConstAppearance > 0 || known.ContainsKey(b.Id)) && session.BonusVisible(b.Id))
            .Select(b => new MinimapResource(b.Id, b.Name, known.GetValueOrDefault(b.Id)))
            .OrderBy(r => r.Name, StringComparer.CurrentCultureIgnoreCase)
            .ToList();
    }

    /// <summary>Whether a name passes the list's text filter: it contains the text, ignoring case.</summary>
    public static bool Matches(string name, string filter) =>
        name.Contains(filter.Trim(), StringComparison.CurrentCultureIgnoreCase);
}
