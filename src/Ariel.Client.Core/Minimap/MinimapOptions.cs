namespace Ariel.Client;

/// <summary>What colours the minimap's tiles.</summary>
public enum MinimapView { Terrain, Political, Diplomacy }

/// <summary>What the minimap shows. A choice of this computer's player (<see cref="ClientPreferences.Minimap"/>);
/// it never enters a command or a save.</summary>
public sealed record MinimapOptions
{
    public MinimapView View { get; init; } = MinimapView.Terrain;
    public bool Cities { get; init; } = true;
    public bool Military { get; init; } = true;
    public bool Civilian { get; init; } = true;
    public bool Borders { get; init; } = true;
    public bool Routes { get; init; }
    /// <summary>The one resource marked on the map, by content id, or null for none. An id the loaded content lacks
    /// marks nothing.</summary>
    public string? Resource { get; init; }

    /// <summary>Options from a capture switch: comma-separated layer names that are on (<c>cities</c>, <c>military</c>,
    /// <c>civilian</c>, <c>borders</c>, <c>routes</c>), a view name, and <c>resource=id</c>.</summary>
    public static MinimapOptions Parse(string list)
    {
        var options = new MinimapOptions { Cities = false, Military = false, Civilian = false, Borders = false };
        foreach (var name in list.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
            options = name.ToLowerInvariant() switch
            {
                "terrain" => options with { View = MinimapView.Terrain },
                "political" => options with { View = MinimapView.Political },
                "diplomacy" => options with { View = MinimapView.Diplomacy },
                "cities" => options with { Cities = true },
                "military" => options with { Military = true },
                "civilian" => options with { Civilian = true },
                "borders" => options with { Borders = true },
                "routes" => options with { Routes = true },
                var other when other.StartsWith("resource=", StringComparison.Ordinal) =>
                    options with { Resource = other["resource=".Length..] },
                _ => throw new ArgumentException($"Unknown minimap option '{name}'."),
            };
        return options;
    }
}
