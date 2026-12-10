using System.Globalization;
using System.Runtime.CompilerServices;
using System.Text;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Presentation;

namespace Ariel.Rules.Cities;

/// <summary>One definition's short effect summary per content database, worked out on first use. The text depends on the
/// definition and the database alone, so a city screen that lists hundreds of candidates on every world revision
/// reads a finished string for each instead of walking the definition again.</summary>
internal sealed class SummaryCache<T> where T : ContentDef
{
    private readonly ConditionalWeakTable<ContentDb, ConditionalWeakTable<T, string>> _tables = new();

    public string Of(ContentDb content, T definition, Func<ContentDb, T, string> summarize)
    {
        var table = _tables.GetValue(content, static _ => new());
        return table.TryGetValue(definition, out var text) ? text : table.GetValue(definition, d => summarize(content, d));
    }
}

/// <summary>The short text under an item's name in the production list: its few most important effects, joined into
/// one line. Every part is read from the same data the rules use, so the text cannot drift from what the item does.
/// The full effect list is <c>ContentDescription</c>'s; this is the part that fits beside a row.</summary>
internal static class ProductionSummary
{
    /// <summary>The longest summary, in characters a reader sees (an icon counts as <see cref="Symbols.IconWidth"/>).
    /// Effects are added in rank order while they fit.</summary>
    public const int MaxLength = 40;
    private const int MaxEffects = 3;

    /// <summary>The effects, best first, as one line no longer than <see cref="MaxLength"/>. A first effect that alone
    /// is too long is cut and marked, so the line never overflows the row.</summary>
    public static string Join(IEnumerable<string> ranked)
    {
        var text = new StringBuilder();
        int count = 0;
        foreach (var effect in ranked)
        {
            if (count == MaxEffects) break;
            int length = Symbols.VisibleLength(text.ToString()) + (count > 0 ? 2 : 0) + Symbols.VisibleLength(effect);
            if (length > MaxLength)
            {
                // Cut in words, so the cut never splits an icon's marker.
                if (count == 0) text.Append(Symbols.Plain(effect), 0, MaxLength - 1).Append('…');
                break;
            }
            if (count > 0) text.Append(", ");
            text.Append(effect);
            count++;
        }
        return text.ToString();
    }

    public static string Signed(long value) => value > 0 ? "+" + value.ToString(CultureInfo.InvariantCulture) : value.ToString(CultureInfo.InvariantCulture);
}

/// <summary>A building's summary, read from its <see cref="BuildingLines"/>, the lines the city calculation adds for it.
/// Lines that apply only with a bonus, a tech, power or a vicinity are not in the short text, since what a city gets
/// from them depends on the city, unless the building has nothing else to say, when they are given with their condition.
/// What a building does for all the owner's cities comes after what it does for its own.</summary>
internal static class BuildingSummary
{
    private static readonly SummaryCache<BuildingDef> Cache = new();

    public static string Of(ContentDb content, BuildingDef building) => Cache.Of(content, building, Make);

    // What the lines name, ranked by how much a player weighs it: defence and yields first, then the wellbeing numbers.
    private const int Defence = 0, Flat = 1, Percent = 2, Wellbeing = 3, Specialist = 4, Other = 5, Global = 10;

    private static string Make(ContentDb content, BuildingDef b)
    {
        var lines = BuildingLines.Of(content, b);
        var all = new List<(int Rank, string Text)>();
        if (b.DefensePercent != 0) all.Add((Defence, $"{ProductionSummary.Signed(b.DefensePercent)}% {Symbols.Of(Symbols.Defence)}"));
        Collect(content, lines.Yields, 0, "", all);
        // Commerce kept after obsolescence is paid while the building runs too, so it is an unconditional effect: it is
        // collected with the building's other numbers, which also sums it with any commerce they give of the same kind.
        Collect(content, [.. lines.Numbers, .. lines.Safe], 0, "", all);
        Collect(content, lines.Specialists, 0, "", all);
        Collect(content, lines.Global, Global, " in all cities", all);
        // A building that does nothing unconditionally says what it does with a bonus, a tech or power instead, each effect
        // qualified so it does not read as a flat gain, or the great people points it gives.
        if (all.Count == 0)
        {
            if (b.GreatPeopleRateChange != 0) all.Add((Other, $"{ProductionSummary.Signed(b.GreatPeopleRateChange)} {Symbols.Of(Symbols.GreatPeople)}"));
            Collect(content, lines.Power, 0, " with " + Symbols.Of(Symbols.Power), all);
            foreach (var (bonus, bonusLines) in lines.Bonuses) Collect(content, bonusLines, 0, " with " + Labels.Name<BonusDef>(content, bonus), all);
            foreach (var (bonus, nearLines) in lines.Vicinity) Collect(content, nearLines, 0, " near " + Labels.Name<BonusDef>(content, bonus), all);
            foreach (var (tech, techLines) in lines.Techs) Collect(content, techLines, 0, " with " + Labels.Name<TechDef>(content, tech), all);
        }
        // Ordered by rank, then by where the effect came from, which is the order the lines are added in.
        return ProductionSummary.Join(all.Select((e, i) => (e.Rank, Index: i, e.Text)).OrderBy(e => e.Rank).ThenBy(e => e.Index).Select(e => e.Text));
    }

    /// <summary>Adds one effect per distinct key, its amounts summed, in the order the lines first name it. A flat and a
    /// percent line of one building have different keys, so they stay apart.</summary>
    private static void Collect(ContentDb content, IReadOnlyList<LedgerLine> lines, int rankOffset, string suffix, List<(int, string)> into)
    {
        var totals = new Dictionary<string, long>(StringComparer.Ordinal);
        var order = new List<string>();
        foreach (var line in lines)
        {
            if (line.Amount == 0) continue;
            if (!totals.TryAdd(line.Key, line.Amount)) totals[line.Key] += line.Amount;
            else order.Add(line.Key);
        }
        foreach (var key in order)
            if (Describe(content, key, totals[key]) is { } effect) into.Add((effect.Rank + rankOffset, effect.Text + suffix));
    }

    private static (int Rank, string Text)? Describe(ContentDb content, string key, long amount)
    {
        string signed = ProductionSummary.Signed(amount);
        switch (key)
        {
            case "yield.flat.food": return (Flat, $"{signed} {Symbols.Of(Symbols.Food)}");
            case "yield.flat.production": return (Flat, $"{signed} {Symbols.Of(Symbols.Production)}");
            case "yield.flat.commerce": return (Flat, $"{signed} {Symbols.Of(Symbols.Commerce)}");
            case "yield.percent.food": return (Percent, $"{signed}% {Symbols.Of(Symbols.Food)}");
            case "yield.percent.production": return (Percent, $"{signed}% {Symbols.Of(Symbols.Production)}");
            case "yield.percent.commerce": return (Percent, $"{signed}% {Symbols.Of(Symbols.Commerce)}");
            case "cities:happiness": return (Wellbeing, $"{signed} {Symbols.Of(Symbols.Happy)}");
            case HealthKeys.Building or HealthKeys.Bonus: return (Wellbeing, $"{signed} {Symbols.Of(Symbols.Health)}");
            case "cities:no_unhappiness": return (Wellbeing, "No " + Symbols.Of(Symbols.Unhappy));
            case "cities:no_unhealthy_population": return (Wellbeing, "No " + Symbols.Of(Symbols.Unhealthy));
            case "cities:food_kept_percent": return (Other, $"Keeps {amount}% {Symbols.Of(Symbols.Food)} on growth");
            case "cities:growth_percent": return (Other, $"{signed}% growth");
            case "cities:free_specialists": return (Specialist, $"{signed} free specialist{(amount is 1 or -1 ? "" : "s")}");
            case "cities:great_people_percent": return (Other, $"{signed}% {Symbols.Of(Symbols.GreatPeople)}");
            case "cities:experience": return (Other, $"{signed} {Symbols.Of(Symbols.Experience)}");
            case "cities:military_production_percent": return (Other, $"{signed}% military production");
            case "cities:maintenance_percent": return (Other, $"{signed}% maintenance");
        }
        const string slots = "cities:slots:", free = "cities:free:";
        if (key.StartsWith(slots, StringComparison.Ordinal))
            return (Specialist, $"{signed} {SpecialistName(content, key[slots.Length..])} slot{(amount is 1 or -1 ? "" : "s")}");
        if (key.StartsWith(free, StringComparison.Ordinal))
            return (Specialist, $"{signed} free {SpecialistName(content, key[free.Length..])}");
        if (content.Commerce.IsTypedKey(key) && ModifierSink.CommerceKeyOf(key, out bool percent) is { IsEmpty: false } type)
            return (percent ? Percent : Flat, $"{signed}{(percent ? "%" : "")} {Symbols.Of(type.ToString())}");
        return null;
    }

    private static string SpecialistName(ContentDb content, string id) => Labels.Name<SpecialistDef>(content, id).ToLowerInvariant();
}

/// <summary>A unit's summary: strength, moves and combat class, or the job its flags name when it has no class.</summary>
internal static class UnitSummary
{
    private static readonly SummaryCache<UnitDef> Cache = new();

    public static string Of(ContentDb content, UnitDef unit) => Cache.Of(content, unit, Make);

    private static string Make(ContentDb content, UnitDef u)
    {
        var parts = new List<string>(3);
        if (u.Strength > 0) parts.Add($"{u.Strength} {Symbols.Of(Symbols.Strength)}");
        else if (u.AirCombat > 0) parts.Add($"Air {u.AirCombat}");
        if (u.Moves > 0) parts.Add($"{u.Moves} {Symbols.Of(Symbols.Moves)}");
        if (u.CombatType is { } combat) parts.Add(Labels.Name<UnitCombatDef>(content, combat).Replace(" Units", ""));
        else if (u.CanFoundCity) parts.Add("Founds cities");
        else if (u.Builds.Count > 0) parts.Add("Builds improvements");
        return string.Join(" · ", parts);
    }
}

/// <summary>A process's summary: the commerce its production turns into.</summary>
internal static class ProcessSummary
{
    private static readonly SummaryCache<ProcessDef> Cache = new();

    public static string Of(ContentDb content, ProcessDef process) => Cache.Of(content, process, Make);

    private static string Make(ContentDb content, ProcessDef p)
    {
        var targets = content.Commerce.Where(type => p.ProductionToCommerceModifiers[type] != 0).Select(type => type.Key).ToList();
        return targets.Count == 0 ? "" : Symbols.Of(Symbols.Production) + " → " + string.Join(", ", targets.Select(Symbols.Of));
    }
}
