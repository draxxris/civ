using System.Collections.Immutable;

namespace Ariel.Content.Schema;

/// <summary>Hand-authored hex adaptation, never emitted by the importer.</summary>
public sealed class HexOverridesDef : ContentDef
{
    public int SourceGridScale { get; init; }
    public int WaterPercent { get; init; }
    public int NoiseScale { get; init; }
    public int NoiseOctaves { get; init; }
    public int PolarPenalty { get; init; }
    // The Continental layout (ContinentalLand). Distances are percentages of the spacing between continent centres, so
    // a world of any size gets the same look.
    /// <summary>First-octave cell of the coastline noise, in percent of the continent spacing.</summary>
    public int ContinentNoiseScale { get; init; }
    public int ContinentNoiseOctaves { get; init; }
    /// <summary>How hard the coastline noise pushes a tile's height against its depth inside its continent: at 100 the
    /// noise's full swing matches the whole climb from a border to the core.</summary>
    public int ContinentNoisePercent { get; init; }
    /// <summary>Depth inside a continent at which a tile is lifted fully, in percent of the continent spacing.</summary>
    public int ContinentCorePercent { get; init; }
    /// <summary>First-octave cell of the noise that makes continents grow faster one way than another, in percent of the
    /// continent spacing.</summary>
    public int ContinentBorderScale { get; init; }
    /// <summary>How much slower growth is through the slowest ground than the fastest, in percent: 400 makes it five
    /// times slower, which bends the borders between continents.</summary>
    public int ContinentBorderNoise { get; init; }
    /// <summary>How far each continent's growth pace may differ from the average, in percent, so continents come out in
    /// different sizes.</summary>
    public int ContinentSizeVariation { get; init; }
    /// <summary>Height taken from a tile at a pole (0..999 scale), falling with the square of the latitude to none at the
    /// equator.</summary>
    public int ContinentPolarPenalty { get; init; }
    /// <summary>Farthest latitude a continent centre may lie at.</summary>
    public int ContinentMaxLatitude { get; init; }
    public int HillsPercent { get; init; }
    public int PeaksPercent { get; init; }
    public int SnowLatitude { get; init; }
    public int TundraLatitude { get; init; }
    /// <summary>First-octave cell, in tiles, of the noise that moves the climate lines (snow, tundra, the desert band)
    /// toward the poles in some places and toward the equator in others.</summary>
    public int ClimateNoiseScale { get; init; }
    /// <summary>How far, in degrees of latitude, the climate noise may move a tile's climate either way.</summary>
    public int ClimateShift { get; init; }
    /// <summary>Degrees of latitude added to the climate of a hills tile, so the cold reaches further toward the equator
    /// on high ground.</summary>
    public int HillsClimateShift { get; init; }
    public int DesertMinLatitude { get; init; }
    public int DesertMaxLatitude { get; init; }
    public int DesertMoisture { get; init; }
    public int PlainsMoisture { get; init; }
    public int MarshMoisture { get; init; }
    /// <summary>How far each moisture setting level away from Normal moves the desert and plains moisture lines, in
    /// moisture-noise units (0..999): a wetter world lowers them, so less land is dry enough for desert or plains.</summary>
    public int MoistureStep { get; init; }
    /// <summary>Share, in percent, of the water two tiles from land that is coast too, so the coast band is one or two
    /// tiles wide.</summary>
    public int CoastWidePercent { get; init; }
    /// <summary>How far the seed's noise moves a coast drawn from an atlas, in percent of the noise's swing against a
    /// tile's share of land: at 50 a tile three-quarters land may still turn to sea, and one a quarter land to land.</summary>
    public int AtlasCoastNoise { get; init; }
    public int RiverSourceOneIn { get; init; }
    /// <summary>Chance, in percent, that a side valley draining into a river becomes a tributary (a fork).</summary>
    public int RiverTributaryPercent { get; init; }
    /// <summary>Fewest edges a side valley needs to become a tributary.</summary>
    public int RiverTributaryMinEdges { get; init; }
    public int LakeMaxSize { get; init; }
    public int StartRadius { get; init; }
    public int StartOuterRadius { get; init; }
    public int StartSpacing { get; init; }
    /// <summary>Fewest land tiles a landmass needs for a player to start on it, so no one starts on a tiny island.</summary>
    public int StartMinArea { get; init; }
    public int StartFoodWeight { get; init; }
    public int StartProductionWeight { get; init; }
    public int StartCoastWeight { get; init; }
    public int StartFreshWaterWeight { get; init; }
    public int StartQualityPercent { get; init; }
    public int UnitSight { get; init; }
    public int CitySight { get; init; }
    public int AiMinimumGarrison { get; init; } = 2;
    public int AiThreatStrengthPerDefender { get; init; } = 3;
    public int AiMaximumGarrison { get; init; } = 8;
    public int GovernorFoodWeight { get; init; } = 10;
    public int GovernorProductionWeight { get; init; } = 6;
    public int GovernorCommerceWeight { get; init; } = 4;
    [ContentReference(typeof(FeatureDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, FeatureClimate> FeatureClimate { get; init; } = ImmutableDictionary<string, FeatureClimate>.Empty;
}
/// <summary>The latitude band a feature grows in and its chance per eligible tile. <see cref="MoistureLatitude"/> is
/// how many degrees the band's far edge moves toward the poles per moisture setting level above Normal (and back toward
/// the equator per level below it), for a feature such as jungle that spreads with rain.</summary>
public sealed record FeatureClimate(int MinLatitude, int MaxLatitude, int Appearance, int MoistureLatitude = 0);
