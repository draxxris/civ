using System.Globalization;

namespace Ariel.Presentation;

/// <summary>
/// The treasury's money as players read it: the dinar. The rules and the data call it gold (the commerce key
/// <c>gold</c>, <c>Treasury</c>, <c>TradeItemKind.Gold</c>), so that a change of name here touches no key, save or
/// modifier. Text that shows an amount of money goes through <see cref="Amount(long)"/>, so every screen counts it the
/// same way; the commerce type's own name in its data row (<c>foundation:commerce_gold</c>) is <see cref="Name"/>.
/// </summary>
public static class Currency
{
    /// <summary>The currency's name as a heading or label: "Dinar".</summary>
    public const string Name = "Dinar";

    /// <summary>The word for an amount of it, in running text: "dinars".</summary>
    public const string Plural = "dinars";

    /// <summary>The word for exactly one: "dinar".</summary>
    public const string Singular = "dinar";

    /// <summary>The count's own noun: "dinar" for 1 or -1, otherwise "dinars".</summary>
    public static string Noun(decimal amount) => amount is 1 or -1 ? Singular : Plural;

    /// <summary>An amount with its noun: "1 dinar", "276 dinars".</summary>
    public static string Amount(long amount) => $"{amount.ToString(CultureInfo.InvariantCulture)} {Noun(amount)}";
}
