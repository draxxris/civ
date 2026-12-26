using System.Text.Json.Serialization;
using System.Collections.Immutable;

namespace Ariel.Content.Schema;

/// <summary>Era content. All authoritative numbers are integers.</summary>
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
    /// <summary>Where in a game speed's date schedule a game starting in this era begins, as a percentage; null takes
    /// <see cref="StartPercent"/>, which also orders the eras. A set of eras whose first playable one follows an era
    /// that only supplies what it starts with gives that one zero.</summary>
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public int? CalendarPercent { get; init; } = null;
    /// <summary>A game cannot start in this era. It still comes before the later ones, so its technology and buildings
    /// are what a game starting after it begins with.</summary>
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)]
    public bool Hidden { get; init; } = false;
    /// <summary>Cities each nation begins with in a simulated start, the capital included; zero starts it as usual.</summary>
    public int SimulatedStartCities { get; init; } = 0;
    /// <summary>City defenders given to each of those cities.</summary>
    public int SimulatedStartDefenders { get; init; } = 0;
    /// <summary>Whether a simulated start in this era improves the land round its cities with what the nation knows how
    /// to build.</summary>
    public bool SimulatedStartImprovesLand { get; init; } = false;
    /// <summary>How many upgrades a settlement improvement laid by a simulated start has already been through, as far as
    /// its line goes and the nation knows: with a cottage line, 1 is a hamlet and 3 a town.</summary>
    public int SimulatedStartSettlementGrowth { get; init; } = 0;
    /// <summary>Largest size of each of those cities but the capital; zero means the founded size. A city starts at the
    /// largest size up to this that its land holds.</summary>
    public int SimulatedStartPopulation { get; init; } = 0;
    /// <summary>Largest size of the capital; zero means the founded size.</summary>
    public int SimulatedStartCapitalPopulation { get; init; } = 0;
    /// <summary>How many culture levels the cities of a simulated start in this era begin with beyond a new city's, which
    /// widens their borders.</summary>
    public int SimulatedStartCultureLevels { get; init; } = 0;
    /// <summary>How many buildings from earlier eras that make citizens happier a simulated start gives each city.</summary>
    public int SimulatedStartHappinessBuildings { get; init; } = 0;
    /// <summary>How many buildings from earlier eras that make a city healthier a simulated start gives each city.</summary>
    public int SimulatedStartHealthBuildings { get; init; } = 0;
    /// <summary>How many buildings from earlier eras that add gold or research a simulated start gives each city.</summary>
    public int SimulatedStartCommerceBuildings { get; init; } = 0;
    /// <summary>The general production building this era introduces. A simulated start in a later era gives each city
    /// the one of the latest earlier era that names any.</summary>
    [ContentReference(typeof(BuildingDef), ReferencePart.Values)]
    public string? ProductionBuilding { get; init; } = null;
    public int StartPercent { get; init; } = 0;
    public int StartingDefenseUnits { get; init; } = 0;
    public int StartingExploreUnits { get; init; } = 0;
    public int StartingGold { get; init; } = 0;
    public int StartingUnitMultiplier { get; init; } = 0;
    public int StartingWorkerUnits { get; init; } = 0;
    public int TechCostModifier { get; init; } = 0;
    public int TrainPercent { get; init; } = 0;
}
