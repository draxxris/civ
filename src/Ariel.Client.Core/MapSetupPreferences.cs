using Ariel.Content;
using Ariel.Game;

namespace Ariel.Client;

/// <summary>The world setup choices the new-game screen last showed on this computer
/// (<see cref="ClientPreferences.MapSetup"/>): the map generator, every generator's option values, so switching
/// layouts finds each one's own values again after a restart, and the game options. Only setup defaults: nothing here reaches a game until
/// the player starts one with them, and then through <see cref="NewGameOptions"/> like any choice.</summary>
public sealed record MapSetupPreferences
{
    private static readonly IReadOnlyDictionary<string, IReadOnlyDictionary<string, string>> NoValues =
        new Dictionary<string, IReadOnlyDictionary<string, string>>(StringComparer.Ordinal);

    /// <summary>The last chosen map generator id; empty for the ruleset's default.</summary>
    public string Generator { get; init; } = "";

    /// <summary>Option values by generator id, then option id, as text (a whole number or a choice id).</summary>
    public IReadOnlyDictionary<string, IReadOnlyDictionary<string, string>> Options { get; init; } = NoValues;

    /// <summary>Game options the player set away from their default, by option id. Only those are kept, so a mod that
    /// changes a default reaches every player who never chose otherwise.</summary>
    public IReadOnlyDictionary<string, bool> GameOptions { get; init; } = new Dictionary<string, bool>(StringComparer.Ordinal);

    /// <summary>The remembered choice of a game option, or its default.</summary>
    public bool GameOption(SetupGameOption option) => GameOptions.TryGetValue(option.Id, out var value) ? value : option.Default;

    /// <summary>These choices with the option set, forgetting it when that is its default.</summary>
    public MapSetupPreferences WithGameOption(SetupGameOption option, bool value)
    {
        var options = new SortedDictionary<string, bool>(StringComparer.Ordinal);
        foreach (var (id, chosen) in GameOptions) options[id] = chosen;
        if (value == option.Default) options.Remove(option.Id);
        else options[option.Id] = value;
        return this with { GameOptions = options };
    }

    /// <summary>The remembered generator when the catalog still has it, otherwise <paramref name="fallback"/>.</summary>
    public string GeneratorIn(GameCatalog catalog, string fallback) =>
        catalog.MapGenerators.Any(g => g.Id == Generator) ? Generator : fallback;

    /// <summary>The remembered values of one generator, each checked against what the generator declares now: an
    /// option it no longer has is dropped, and a value it no longer accepts gives that one option's default. The
    /// result always resolves, so a remembered value can never keep a game from starting.</summary>
    public IReadOnlyDictionary<string, string> ValuesFor(IReadOnlyList<MapOptionDef> options, string generator)
    {
        var values = MapOptions.Defaults(options);
        if (!Options.TryGetValue(generator, out var remembered)) return values;
        foreach (var option in options)
        {
            if (!remembered.TryGetValue(option.Id, out var value)) continue;
            try { values[option.Id] = option.Validate(value); }
            catch (ArgumentException) { }
        }
        return values;
    }

    /// <summary>Every generator of the catalog that has remembered values, with <see cref="ValuesFor"/> applied;
    /// generators the catalog no longer has are left out.</summary>
    public Dictionary<string, IReadOnlyDictionary<string, string>> ValuesIn(GameCatalog catalog) =>
        catalog.MapGenerators.Where(g => Options.ContainsKey(g.Id))
            .ToDictionary(g => g.Id, g => ValuesFor(g.Options, g.Id), StringComparer.Ordinal);

    /// <summary>These choices with <paramref name="generator"/> chosen and, when given, its values replaced. Other
    /// generators' values are kept, even those of a generator not loaded now, for when it is again.</summary>
    public MapSetupPreferences With(string generator, IReadOnlyDictionary<string, string>? values = null)
    {
        if (values is null) return this with { Generator = generator };
        var options = new Dictionary<string, IReadOnlyDictionary<string, string>>(Options, StringComparer.Ordinal)
        {
            [generator] = new SortedDictionary<string, string>(values.ToDictionary(v => v.Key, v => v.Value), StringComparer.Ordinal),
        };
        return this with { Generator = generator, Options = options };
    }

    /// <summary>Equal when the generator and every value match, so an unchanged choice is not stored again.</summary>
    public bool Equals(MapSetupPreferences? other) =>
        other is not null && Generator == other.Generator && Options.Count == other.Options.Count
        && Options.All(g => other.Options.TryGetValue(g.Key, out var values) && values.Count == g.Value.Count
            && g.Value.All(v => values.TryGetValue(v.Key, out var value) && value == v.Value))
        && GameOptions.Count == other.GameOptions.Count
        && GameOptions.All(o => other.GameOptions.TryGetValue(o.Key, out var chosen) && chosen == o.Value);

    public override int GetHashCode() => HashCode.Combine(Generator, Options.Count);
}
