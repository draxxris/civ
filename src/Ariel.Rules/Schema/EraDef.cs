using System.Collections.Immutable;

namespace Ariel.Content.Schema;

/// <summary>Era content. All authoritative numbers are integers.</summary>
[ContentLeafKind("era")]
public sealed class EraDef : GameContentDef
{
    public bool NoGoodies { get; init; } = false;
    public int AdvancedStartPoints { get; init; } = 0;
    public int AnarchyPercent { get; init; } = 0;
    public int BuildPercent { get; init; } = 0;
    /// <summary>The improvement a destroyed city of a nation in this era leaves on its tile; null leaves nothing.</summary>
    [ContentReference(typeof(ImprovementDef), ReferencePart.Values)]
    public string? CityRuins { get; init; } = null;
    public int ConstructPercent { get; init; } = 0;
    public int FreePopulation { get; init; } = 0;
    public int GrowthPercent { get; init; } = 0;
    public int ImprovementPercent { get; init; } = 0;
    public int ResearchPercent { get; init; } = 0;
    /// <summary>Cities each nation begins with in a simulated start, the capital included; zero starts it as usual.</summary>
    public int SimulatedStartCities { get; init; } = 0;
    /// <summary>City defenders given to each of those cities.</summary>
    public int SimulatedStartDefenders { get; init; } = 0;
    public int StartPercent { get; init; } = 0;
    public int StartingDefenseUnits { get; init; } = 0;
    public int StartingExploreUnits { get; init; } = 0;
    public int StartingGold { get; init; } = 0;
    public int StartingUnitMultiplier { get; init; } = 0;
    public int StartingWorkerUnits { get; init; } = 0;
    public int TechCostModifier { get; init; } = 0;
    public int TrainPercent { get; init; } = 0;
}
