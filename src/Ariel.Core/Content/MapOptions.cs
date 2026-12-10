using System.Globalization;

namespace Ariel.Content;

/// <summary>A setting a map generator offers at setup, such as how many continents to build. Values travel as text in
/// <see cref="Ariel.Game.SimulationSettings.MapOptions"/>: a whole number in invariant form for an
/// <see cref="IntegerMapOption"/>, a choice id for a <see cref="ChoiceMapOption"/>.</summary>
public abstract record MapOptionDef(string Id, string Name, string Help)
{
    /// <summary>The value a game gets when the player leaves the option alone, in its canonical text form.</summary>
    public abstract string DefaultValue { get; }

    /// <summary>The canonical form of <paramref name="value"/>, or an <see cref="ArgumentException"/> naming the option
    /// when this option does not accept it.</summary>
    public abstract string Validate(string value);
}

/// <summary>A whole number from <see cref="Min"/> to <see cref="Max"/> in steps of <see cref="Step"/> counted from
/// <see cref="Min"/>.</summary>
public sealed record IntegerMapOption : MapOptionDef
{
    public int Min { get; }
    public int Max { get; }
    public int Step { get; }
    public int Default { get; }

    public IntegerMapOption(string id, string name, int min, int max, int @default, int step = 1, string help = "")
        : base(id, name, help)
    {
        if (step <= 0) throw new ArgumentOutOfRangeException(nameof(step), $"Map option '{id}': the step must be positive.");
        if (min > max) throw new ArgumentException($"Map option '{id}': the minimum {min} is above the maximum {max}.");
        (Min, Max, Step, Default) = (min, max, step, @default);
        Validate(DefaultValue);
    }

    public override string DefaultValue => Format(Default);

    public override string Validate(string value)
    {
        if (!int.TryParse(value, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture, out int number))
            throw new ArgumentException($"Map option '{Id}' takes a whole number, not '{value}'.");
        if (number < Min || number > Max)
            throw new ArgumentException($"Map option '{Id}' must be from {Min} to {Max}, not {number}.");
        if ((number - (long)Min) % Step != 0)
            throw new ArgumentException($"Map option '{Id}' moves in steps of {Step} from {Min}; {number} is between steps.");
        return Format(number);
    }

    /// <summary>The canonical text of a whole number.</summary>
    public static string Format(int value) => value.ToString(CultureInfo.InvariantCulture);
}

/// <summary>One named choice of a <see cref="ChoiceMapOption"/>.</summary>
public sealed record MapOptionChoice(string Id, string Name);

/// <summary>One of a list of named choices, stored by choice id.</summary>
public sealed record ChoiceMapOption : MapOptionDef
{
    public IReadOnlyList<MapOptionChoice> Choices { get; }
    public string Default { get; }

    public ChoiceMapOption(string id, string name, IReadOnlyList<MapOptionChoice> choices, string @default, string help = "")
        : base(id, name, help)
    {
        if (choices.Count == 0) throw new ArgumentException($"Map option '{id}' offers no choice.");
        if (choices.Select(c => c.Id).Distinct(StringComparer.Ordinal).Count() != choices.Count)
            throw new ArgumentException($"Map option '{id}' repeats a choice id.");
        (Choices, Default) = (choices, @default);
        Validate(DefaultValue);
    }

    public override string DefaultValue => Default;

    public override string Validate(string value) => Choices.Any(c => c.Id == value) ? value
        : throw new ArgumentException($"Map option '{Id}' has no choice '{value}'; it offers {string.Join(", ", Choices.Select(c => c.Id))}.");
}

/// <summary>The resolved option values one generation reads, by option id. Built from
/// <see cref="MapOptions.Resolve"/>, so every declared option has a valid value.</summary>
public sealed class MapOptionValues
{
    /// <summary>No values, for a generator that declares no options.</summary>
    public static MapOptionValues None { get; } = new(new SortedDictionary<string, string>(StringComparer.Ordinal));

    private readonly SortedDictionary<string, string> _values;

    /// <summary>Wrap resolved values; the map is copied, so later changes to it do not reach a running generation.</summary>
    public MapOptionValues(IReadOnlyDictionary<string, string> values) =>
        _values = new SortedDictionary<string, string>(values.ToDictionary(v => v.Key, v => v.Value), StringComparer.Ordinal);

    /// <summary>Every value, in ordinal id order.</summary>
    public IReadOnlyDictionary<string, string> All => _values;

    /// <summary>The value of a choice option, or of any option as text.</summary>
    public string Text(string id) => _values.TryGetValue(id, out var value) ? value
        : throw new KeyNotFoundException($"Map option '{id}' has no value; the generator does not declare it.");

    /// <summary>The value of an <see cref="IntegerMapOption"/>.</summary>
    public int Integer(string id) => int.Parse(Text(id), NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);
}

/// <summary>The one place map option values are resolved, the way game options are: each declared option's default,
/// then the player's choices over it.</summary>
public static class MapOptions
{
    /// <summary>Defaults for every option in <paramref name="options"/>, overridden by <paramref name="chosen"/>. A
    /// chosen id the generator does not declare, or a value its option does not accept, throws an
    /// <see cref="ArgumentException"/>. Resolving resolved values returns them unchanged.</summary>
    public static SortedDictionary<string, string> Resolve(IReadOnlyList<MapOptionDef> options,
        IReadOnlyDictionary<string, string>? chosen, string generator = "")
    {
        var resolved = Defaults(options);
        if (chosen is null) return resolved;
        foreach (var (id, value) in chosen)
        {
            var option = options.FirstOrDefault(o => o.Id == id) ?? throw new ArgumentException(generator.Length == 0
                ? $"Unknown map option '{id}'."
                : $"Map generator '{generator}' has no option '{id}'; it offers {Offered(options)}.");
            resolved[id] = option.Validate(value);
        }
        return resolved;
    }

    /// <summary>Each option's default, by id.</summary>
    public static SortedDictionary<string, string> Defaults(IReadOnlyList<MapOptionDef> options)
    {
        var values = new SortedDictionary<string, string>(StringComparer.Ordinal);
        foreach (var option in options)
            if (!values.TryAdd(option.Id, option.DefaultValue))
                throw new InvalidOperationException($"Map option '{option.Id}' is declared twice.");
        return values;
    }

    /// <summary>Saved values with a default added for each declared option they lack, as a save written before the
    /// generator declared it is read. Values already there are kept as they are, without validation: the world was
    /// generated from them, and a later narrower range must not stop the save from loading.</summary>
    public static SortedDictionary<string, string> WithDefaults(IReadOnlyList<MapOptionDef> options, IReadOnlyDictionary<string, string> saved)
    {
        var values = new SortedDictionary<string, string>(saved.ToDictionary(v => v.Key, v => v.Value), StringComparer.Ordinal);
        foreach (var option in options) values.TryAdd(option.Id, option.DefaultValue);
        return values;
    }

    private static string Offered(IReadOnlyList<MapOptionDef> options) =>
        options.Count == 0 ? "none" : string.Join(", ", options.Select(o => o.Id));
}
