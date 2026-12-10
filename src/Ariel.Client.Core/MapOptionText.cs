using Ariel.Content;

namespace Ariel.Client;

/// <summary>Map generator settings as one line of text, for screens that show them without letting the reader change
/// them, such as a lobby guest's view of the host's setup.</summary>
public static class MapOptionText
{
    /// <summary>"Continents 3, Sea size Large": each declared option's name and its value (the choice's name for a
    /// choice), defaults filled in, in declaration order. Empty when the generator declares none.</summary>
    public static string Summary(IReadOnlyList<MapOptionDef> options, IReadOnlyDictionary<string, string>? values)
    {
        var resolved = MapOptions.WithDefaults(options, values ?? new Dictionary<string, string>());
        return string.Join(", ", options.Select(option => $"{option.Name} {Value(option, resolved[option.Id])}"));
    }

    private static string Value(MapOptionDef option, string value) =>
        option is ChoiceMapOption list ? list.Choices.FirstOrDefault(c => c.Id == value)?.Name ?? value : value;
}
