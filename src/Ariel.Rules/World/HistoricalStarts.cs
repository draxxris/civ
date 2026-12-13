using Ariel.Content;

namespace Ariel.Rules.World;

/// <summary>The setup choice a map of real geography offers: each people starts where it comes from (Germany in central
/// Europe, the Aztecs in Mexico), or wherever the map's best separated starts lie, as on any other map.</summary>
internal static class HistoricalStarts
{
    internal static readonly ChoiceMapOption Option = new("starts", "Starts",
        [new("balanced", "Balanced"), new("historical", "Historical")], "balanced",
        help: "Historical starts each people in its homeland and picks the opponents among the peoples of this map. "
            + "Balanced starts everyone on the best separated land, as on any map.");

    /// <summary>How close, in percent of the usual start spacing, historical starts may stand: peoples lived closer
    /// than a fair game spaces them (Germany and France, England and Scotland).</summary>
    private const int SpacingPercent = 40;

    /// <summary>The fewest tiles between two historical starts, and between the homelands of two peoples setup picks.</summary>
    internal static int Spacing(Ariel.Content.Schema.HexOverridesDef tuning) =>
        Math.Max(3, tuning.StartSpacing * SpacingPercent / 100);

    internal static bool Chosen(MapOptionValues options) =>
        options.All.TryGetValue(Option.Id, out var value) && value == "historical";
}
