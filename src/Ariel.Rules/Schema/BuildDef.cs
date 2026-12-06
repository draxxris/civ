using System.Collections.Immutable;

namespace Ariel.Content.Schema;

/// <summary>Build content. All authoritative numbers are integers.</summary>
[ContentLeafKind("build")]
public sealed class BuildDef : GameContentDef
{
    [ContentReference(typeof(FeatureDef), ReferencePart.Values)]
    public string? FeatureChange { get; init; } = null;
    [ContentReference(typeof(FeatureDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, BuildFeature> FeatureEffects { get; init; } = ImmutableDictionary<string, BuildFeature>.Empty;
    [ContentReference(typeof(ImprovementDef), ReferencePart.Values)]
    public string? ImprovementType { get; init; } = null;
    [ContentReference(typeof(TechDef), ReferencePart.Values)]
    public string? ObsoleteTech { get; init; } = null;
    [ContentReference(typeof(RouteDef), ReferencePart.Values)]
    public string? RouteType { get; init; } = null;
    [ContentReference(typeof(TerrainDef), ReferencePart.Values)]
    public string? TerrainChange { get; init; } = null;
    /// <summary>The part the build takes off its plot, as pillage would but for no gold
    /// (<see cref="Ariel.Game.IPlotClearance"/>).</summary>
    public Ariel.Game.PlotPart? Dismantles { get; init; } = null;
    /// <summary>The part the build brings back from disrepair (<see cref="Ariel.Game.Plot.Disrepair"/>).</summary>
    public Ariel.Game.PlotPart? Repairs { get; init; } = null;
    public bool Kill { get; init; } = false;
    public bool Mine { get; init; } = false;
    public int Cost { get; init; } = 0;
    public int Time { get; init; } = 0;
}
