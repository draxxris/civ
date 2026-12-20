using System.Text.RegularExpressions;

namespace Ariel.Presentation;

/// <summary>
/// The quantities a player reads as icons rather than words (food, happiness, research…), and the marker that puts
/// one inside UI text: <c>[icon=food]</c>. A renderer with art for the key draws the icon in the line; any other
/// reader (a test, a log, a renderer without that art) gets the word through <see cref="Plain"/>. Commerce types use
/// their own keys (<c>gold</c>, <c>research</c>, <c>culture</c>, and whatever a mod adds), so a new commerce type is
/// a word until someone draws it.
/// </summary>
public static partial class Symbols
{
    public const string Food = "food", Production = "production", Commerce = "commerce";
    public const string Happy = "happy", Unhappy = "unhappy", Health = "health", Unhealthy = "unhealthy";
    public const string GreatPeople = "great_people", Defence = "defence", Experience = "experience", Power = "power";
    public const string Strength = "strength", Moves = "moves";

    /// <summary>How many characters an icon takes up in a line, for length budgets: about a wide letter and a space.</summary>
    public const int IconWidth = 2;

    /// <summary>The marker for <paramref name="key"/>.</summary>
    public static string Of(string key) => $"[icon={key}]";

    /// <summary>The word a key stands for when no icon is drawn: the key itself, except where players know the quantity
    /// by another name (the <c>gold</c> commerce is the <see cref="Currency"/>).</summary>
    public static string Word(string key) => key == "gold" ? Currency.Plural : key.Replace('_', ' ');

    /// <summary>The text with every marker replaced by its word.</summary>
    public static string Plain(string text) => Marker().Replace(text, m => Word(m.Groups[1].Value));

    /// <summary>The characters a reader sees, counting each icon as <see cref="IconWidth"/>.</summary>
    public static int VisibleLength(string text)
    {
        int length = text.Length;
        foreach (Match m in Marker().Matches(text)) length += IconWidth - m.Length;
        return length;
    }

    /// <summary>The text split into plain runs and icon keys, in order, for a renderer to draw.</summary>
    public static IEnumerable<(string Text, bool IsIcon)> Parts(string text)
    {
        int at = 0;
        foreach (Match m in Marker().Matches(text))
        {
            if (m.Index > at) yield return (text[at..m.Index], false);
            yield return (m.Groups[1].Value, true);
            at = m.Index + m.Length;
        }
        if (at < text.Length) yield return (text[at..], false);
    }

    [GeneratedRegex(@"\[icon=([a-z0-9_]+)\]")]
    private static partial Regex Marker();
}
