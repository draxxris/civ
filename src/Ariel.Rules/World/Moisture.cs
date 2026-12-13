using Ariel.Content;

namespace Ariel.Rules.World;

/// <summary>The world's wetness, a setup option every generator offers. Each level away from Normal moves the desert and
/// plains moisture lines by <see cref="Ariel.Content.Schema.HexOverridesDef.MoistureStep"/>, so a wetter world turns
/// desert and plains into grassland, and moves the far edge of each feature band that follows moisture (jungle) by
/// <see cref="Ariel.Content.Schema.FeatureClimate.MoistureLatitude"/> degrees. Normal changes nothing.</summary>
internal static class Moisture
{
    private static readonly MapOptionChoice[] Levels =
    [
        new("arid", "Arid"), new("dry", "Dry"), new("normal", "Normal"), new("wet", "Wet"), new("lush", "Lush"),
    ];
    private const int NormalIndex = 2;

    internal static readonly ChoiceMapOption Option = new("moisture", "Moisture", Levels, "normal",
        help: "How wet the world is. Wetter worlds have more jungle and grassland and less desert and plains.");

    /// <summary>The chosen level as steps from Normal: -2 for Arid up to +2 for Lush.</summary>
    internal static int Level(MapOptionValues options)
    {
        string id = options.Text(Option.Id);
        return Array.FindIndex(Levels, c => c.Id == id) - NormalIndex;
    }
}
