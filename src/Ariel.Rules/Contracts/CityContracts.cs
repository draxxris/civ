using System.Text.Json.Serialization;
using Ariel.Content;

namespace Ariel.Game;

/// <summary>City output before sliders. Direct commerce is not raw commerce; percentages are additive bonuses.</summary>
public sealed record CityYieldResult(YieldVector BaseYields, YieldVector Yields, CommerceVector DirectCommerceHundredths,
    CommerceVector CommercePercent, Ledger Ledger);
public interface ICityYieldService
{
    CityYieldResult Calculate(Simulation sim, int city);
}
public sealed record CityWellbeing(int Happy, int Unhappy, int Angry, int Healthy, int Unhealthy, int FoodPenalty, Ledger Ledger);
/// <summary>Nonnegative pollution penalties, including building population effects but excluding citizen-count and terrain penalties.</summary>
public sealed record CityEnvironmentalUnhealth(long Buildings, long Bonuses, long Power);
public interface ICityWellbeingService
{
    CityWellbeing Calculate(Simulation sim, int city);
    /// <summary>Source penalties before healthy effects cancel them. Rulesets without pollution may return zero.</summary>
    CityEnvironmentalUnhealth EnvironmentalUnhealth(Simulation sim, int city) => new(0, 0, 0);
}
public sealed record CityGrowthResult(long Threshold, long Consumption, long Difference, int FoodKeptPercent, Ledger Ledger);
public interface ICityGrowthService
{
    CityGrowthResult Calculate(Simulation sim, int city);
}
/// <summary>Economy supplies FINAL culture in hundredths, including direct contributions and modifiers.
/// Without a provider Cities uses direct culture only. Providers must not mutate state.</summary>
public interface ICityCultureSource
{
    long CultureHundredths(Simulation sim, int city);
}
/// <summary>Immediate culture grants use the same border and historical-culture rules as city turns.</summary>
public interface ICityCultureService
{
    void AddCulture(Simulation sim, int city, long culture, int spreadTurns);
    /// <summary>Raise the city by that many culture levels, as far as there are any, and spread its borders to match.</summary>
    void Raise(Simulation sim, int city, int levels);
    int LevelIndex(Simulation sim, int city);
    Ariel.Content.Schema.CultureLevelDef Level(Simulation sim, int city);
    int OwnerCulturePercent(Simulation sim, int city);
    int TeamCulturePercent(Simulation sim, int city);
}
public interface ICityWorkService
{
    string DefaultSpecialist(Simulation sim);
    int Radius(Simulation sim, int city);
    IReadOnlyList<TileId> WorkArea(Simulation sim, int city);
    string? Validate(Simulation sim, int city, IReadOnlyList<TileId> tiles, IReadOnlyDictionary<string, int> specialists);
    void Assign(Simulation sim, int city);
    /// <summary>Reassign every city of a player at once, as the turn does, so none keeps a shared tile merely for having
    /// held it.</summary>
    void AssignPlayer(Simulation sim, int player);
}
public sealed record CityMaintenanceResult(long DistanceHundredths, long CityCountHundredths, long TotalHundredths, Ledger Ledger, long CorporateHundredths = 0);
public interface ICityMaintenanceService
{
    CityMaintenanceResult Calculate(Simulation sim, int city);
}
/// <summary>Read-only building views include empire grants without changing a city's constructed buildings.</summary>
public interface ICityBuildingService
{
    IReadOnlyList<string> EffectiveBuildings(Simulation sim, int city);
    IReadOnlyList<string> ActiveBuildings(Simulation sim, int city);
    /// <summary>What the city has constructed and what empire grants give it: every building it could run, before
    /// power, activity and replacement narrow it to <see cref="ActiveBuildings"/>.</summary>
    IReadOnlyList<string> CandidateBuildings(Simulation sim, int city);
    bool IsPowered(Simulation sim, int city);
    bool IsDirtyPower(Simulation sim, int city);
    /// <summary>Checks whether a candidate building supplies power with the city's current resources.</summary>
    bool ProvidesPower(Simulation sim, int city, string building);
}
public sealed record CityProductionResult(long Cost, long Production, int ModifierPercent, Ledger Ledger);
public interface ICityProductionService
{
    RequirementResult Validate(Simulation sim, int city, string kind, string content);
    /// <summary>Whether the city may produce the item: <see cref="Validate"/>'s success, without the failures. It stops
    /// at the first refusal, for a caller that weighs many items by eligibility alone.</summary>
    bool CanProduce(Simulation sim, int city, string kind, string content);
    /// <summary>Warm kept eligibility tables (such as building-class owners) before parallel scoring.</summary>
    void WarmEligibility(Simulation sim) { }
    CityProductionResult Calculate(Simulation sim, int city, string kind, string content);
}
public sealed record ConscriptResult(string UnitId, int PopulationCost, int MinPopulation, int Experience, int AngerTurns, int MaxPlayerDrafts, Ledger Ledger);
public interface ICityConscriptService
{
    ConscriptResult? Calculate(Simulation sim, int city);
    string? Validate(Simulation sim, int player, int city);
    void Conscript(Simulation sim, int city);
}
/// <summary>Optional city predicates supplied to Foundation, without a dependency on the Cities assembly.</summary>
public interface ICityRequirementService
{
    /// <summary>Null when the leaf holds, otherwise why not.</summary>
    string? Evaluate(Requirement.Leaf leaf, RequirementContext context);
    /// <summary>Whether the leaf holds: true exactly when <see cref="Evaluate"/> returns null, without the explanation.</summary>
    bool Passes(Requirement.Leaf leaf, RequirementContext context);
}
/// <summary>Strongly-typed allocation-free key for paused city production progress.</summary>
public readonly record struct ProductionKey : ICanonicalStringKey<ProductionKey>
{
    public string Kind { get; }
    public string ContentId { get; }

    public ProductionKey(string kind, string contentId)
    {
        Kind = kind ?? string.Empty;
        ContentId = contentId ?? string.Empty;
    }

    public static ProductionKey Of(string kind, string contentId) => new(kind, contentId);

    [JsonIgnore]
    public string Key => $"{Kind}/{ContentId}";

    public override string ToString() => Key;

    public int CompareTo(ProductionKey other)
    {
        int cmp = string.CompareOrdinal(Kind, other.Kind);
        return cmp != 0 ? cmp : string.CompareOrdinal(ContentId, other.ContentId);
    }

    public static ProductionKey Parse(string key)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(key);
        int slash = key.IndexOf('/');
        if (slash < 0) throw new FormatException($"Invalid production key: {key}");
        return new(key[..slash], key[(slash + 1)..]);
    }
}

/// <summary>Queue and founding mutations owned by Cities. Commands call the same validation as previews.</summary>
public enum CityConquestOption { Annex, Puppet, Raze }
public interface ICityCommandService
{
    string? ValidateFound(Simulation sim, int player, int settler);
    void Found(Simulation sim, int player, int settler);
    /// <summary>Why the player may not found a city on the tile, or null: the site rules of <see cref="ValidateFound"/>,
    /// apart from the settler's own.</summary>
    string? ValidateSite(Simulation sim, int player, TileId tile);
    /// <summary>Found the player's city on a valid site, with no settler.</summary>
    City FoundAt(Simulation sim, int player, TileId tile);
    /// <summary>Set the size of a city a game is being set up with; zero or less leaves it.</summary>
    void Resize(Simulation sim, City city, int population);
    /// <summary>Give a city a building at setup, as the civilization's own version of it, without the cost or founding
    /// effects of production. Returns the building added, or null when the city already has it or its civilization has
    /// none.</summary>
    string? Grant(Simulation sim, City city, string building);
    /// <summary>Take back a building <see cref="Grant"/> added.</summary>
    void Revoke(Simulation sim, City city, string building);
    string? ValidateConquestChoice(Simulation sim, int player, int city, CityConquestOption option);
    void ResolveConquestChoice(Simulation sim, int player, int city, CityConquestOption option);
    string? ValidateQueue(Simulation sim, int player, int city, string kind, string content, bool append, int? remove, int? removeOrderId = null);
    void Queue(Simulation sim, int city, string kind, string content, bool append, int? remove, int? removeOrderId = null);
    string? ValidateQueueMove(Simulation sim, int player, int city, int from, int to, int? orderId = null, int? targetOrderId = null);
    void MoveQueue(Simulation sim, int city, int from, int to, int? orderId = null, int? targetOrderId = null);
}
/// <summary>City political and governance relationship to its controlling player.</summary>
public enum CityGovernance
{
    /// <summary>Standard citizen control; queues and citizens are fully managed by the owner.</summary>
    Integrated = 0,
    /// <summary>Captured city awaiting conquest choice (Annex, Puppet, or Raze). Defaults to Puppet at turn end.</summary>
    PendingConquest = 1,
    /// <summary>Semi-autonomous puppet; citizens and production self-manage, cannot be hurried or drafted.</summary>
    Puppet = 2,
}

/// <summary>Atomic production completion payload evaluated at CityProduction and committed at CityCompletion.</summary>
public sealed record CompletedOrderBatch(ProductionOrder Order, long Cost, long Production, int ModifierPercent);

/// <summary>Saved feature-ruleset city state. Culture keeps fractional output separately from the legacy whole value.</summary>
public sealed class CityRuleState
{
    public int TurnAcquired { get; set; }
    public int HighestPopulation { get; set; } = 1;
    public int OccupationTurns { get; set; }
    public CityGovernance Governance { get; set; } = CityGovernance.Integrated;
    [JsonIgnore] public bool IsPuppet => Governance is CityGovernance.Puppet or CityGovernance.PendingConquest;
    [JsonIgnore] public bool PendingConquestChoice => Governance == CityGovernance.PendingConquest;

    /// <summary>Transition a newly captured city into pending conquest with the given occupation duration.</summary>
    public void EnterConquest(int occupationTurns)
    {
        OccupationTurns = Math.Max(0, occupationTurns);
        Governance = CityGovernance.PendingConquest;
    }

    /// <summary>Settle the city as a semi-autonomous puppet.</summary>
    public void SettleAsPuppet() => Governance = CityGovernance.Puppet;

    /// <summary>Integrate or annex the city under direct owner control.</summary>
    public void Annex() => Governance = CityGovernance.Integrated;

    public long FoodKept { get; set; }
    public long Overflow { get; set; }
    public long FeatureProduction { get; set; }
    public bool ManualWork { get; set; }
    public bool AvoidGrowth { get; set; }
    /// <summary>Active disorder source keys (e.g. spy revolt timers). Multiple sources coexist without clobbering each other.</summary>
    public SortedSet<string> DisorderSources { get; set; } = new(StringComparer.Ordinal);
    /// <summary>Whether any active disorder source applies to this city.</summary>
    [JsonIgnore] public bool Disorder => DisorderSources.Count > 0;
    public void AddDisorder(string source) { ArgumentException.ThrowIfNullOrWhiteSpace(source); DisorderSources.Add(source); }
    public void RemoveDisorder(string source) => DisorderSources.Remove(source);
    public void ClearDisorder() => DisorderSources.Clear();
    public int DefenseDamage { get; set; }
    public bool BombardedThisTurn { get; set; }
    public int ConscriptAngerTurns { get; set; }
    public bool DraftedThisTurn { get; set; }
    public string? OriginalCivilization { get; set; }
    /// <summary>The player this city was last captured from; null for a city its owner founded.</summary>
    public int? CapturedFrom { get; set; }
    public long CultureRemainder { get; set; }
    public long LastCultureRateHundredths { get; set; }
    public SortedDictionary<int, long> CultureHundredths { get; set; } = new();
    public long GreatPeopleProgress { get; set; }
    public SortedDictionary<string, long> GreatPeopleWeights { get; set; } = new(StringComparer.Ordinal);
    [JsonConverter(typeof(CanonicalKeyMapConverterFactory))]
    public SortedDictionary<ProductionKey, long> PausedProduction { get; set; } = new();

    public long GetPausedProgress(ProductionKey key) =>
        PausedProduction.GetValueOrDefault(key);

    public void SetPausedProgress(ProductionKey key, long progress) =>
        PausedProduction[key] = progress;

    public bool RemovePausedProgress(ProductionKey key) =>
        PausedProduction.Remove(key);

    /// <summary>Transient two-phase commit payload set at CityProduction and consumed at CityCompletion; never serialized.</summary>
    [JsonIgnore] public CompletedOrderBatch? PendingCommit { get; set; }
}
/// <summary>A player reached <paramref name="Era"/> in full (<see cref="EraStanding"/>).</summary>
public sealed record EraEntered(int Player, string Era) : DomainEvent;

/// <summary>A player's city-wide standing. The era fields are written by era progression; read them through
/// <see cref="EraStanding"/>.</summary>
public sealed class CityPlayerState
{
    /// <summary>The era reached in full; null until research first measures it, which reads as the starting era.</summary>
    public string? CurrentEra { get; set; }
    /// <summary>The era after <see cref="CurrentEra"/>, null in the last era.</summary>
    public string? NextEra { get; set; }
    /// <summary>Progress towards a full transition into <see cref="NextEra"/>, in thousandths (0 to 999).</summary>
    public int NextEraPermille { get; set; }
    public bool GoldenAge { get; set; }
    public int GreatPeopleBorn { get; set; }
    public int ConscriptCountThisTurn { get; set; }
    public int GreatPeopleThresholdModifier { get; set; }
}
public sealed class FoundCityWithSettlerCommand : GameCommand
{
    public int Settler { get; init; }
    public override string? Validate(Simulation sim) => sim.Rules().CityCommands.ValidateFound(sim, Player, Settler);
    public override void Apply(Simulation sim) => sim.Rules().CityCommands.Found(sim, Player, Settler);
}
/// <summary>The Cities module's state domains (<see cref="StateDomain"/>): what its writers declare and
/// what readers that never read them may name.</summary>
public static class CityStateDomains
{
    /// <summary>Who works a city's plots: its worked plots, its specialists and its manual and growth settings.</summary>
    public const string Work = "cities:work";
    /// <summary>A city's production orders: its queue, the next order id and the progress kept for paused orders.</summary>
    public const string Queue = "cities:queue";
    /// <summary>A city's size: its stored and kept food, its population and the highest it has reached.</summary>
    public const string Growth = "cities:growth";
    /// <summary>A city's culture points: its culture, the hundredths carried over, last turn's rate and the points
    /// each player has earned in it. A reader may depend on them through the city's culture level alone and still
    /// count this domain as unread, because every writer that declares this domain widens its window
    /// (<see cref="Simulation.WidenWriteWindow()"/>) before the level changes.</summary>
    public const string Culture = "cities:culture";
    /// <summary>A city's production bookkeeping between the production and completion steps: the order due to complete,
    /// the overflow and the production granted by cleared features.</summary>
    public const string Production = "cities:production";
    /// <summary>The culture every player has spread on each plot. A reader may depend on it through plot owners alone
    /// and still count this domain as unread, because every writer that declares this domain widens its window before
    /// a plot changes owner.</summary>
    public const string PlotCulture = "cities:plot_culture";
    /// <summary>A city's conscription anger turns.</summary>
    public const string ConscriptAnger = "cities:conscript_anger";
    /// <summary>A city's occupation turns: private, read by rules and sources only through whether the city is in
    /// disorder (<see cref="GovernmentStatus.IsDisorder"/>), which every writer that declares it widens before
    /// changing.</summary>
    public const string Occupation = "cities:occupation";
    /// <summary>This turn's drafts: whether each city has drafted and how many the player has. Private: only draft
    /// validation and the turn's reset read them.</summary>
    public const string Drafts = "cities:drafts";
    /// <summary>A city's defense damage and whether it was bombarded this turn. Private: only combat, which is a unit
    /// calculation and never kept, and the recovery step read them.</summary>
    public const string Defense = "cities:defense";
    /// <summary>Declarations, one list each, so the kernel resolves each once.</summary>
    public static readonly IReadOnlyList<string> WorkOnly = [Work], QueueOnly = [Queue],
        GrowthAndWork = [Growth, Work], CultureOnly = [Culture], ProductionWrites = [Production, Queue, EconomyStateDomains.Treasury],
        BordersWrites = [PlotCulture, Work], ConscriptAngerOnly = [ConscriptAnger], OccupationOnly = [Occupation],
        DraftsOnly = [Drafts], DefenseOnly = [Defense];
    /// <summary>The domains a rule that follows a city's buildings, techs, civics, resources, holdings and grants never
    /// reads: who works the city and what it builds, and the tallies a turn counts up and down (food and population,
    /// culture points in cities and on plots, production bookkeeping, conscription and hurry anger, the treasury). Culture points count as unread for a
    /// reader that sees them only through the culture level (<see cref="Culture"/>) or plot owners
    /// (<see cref="PlotCulture"/>). The building seams (<see cref="ICityResourceSupply"/>,
    /// <see cref="IFreeBuildingGrants"/>) bind their implementations to this by default, so every rule that resolves a
    /// city's running buildings may declare it (<see cref="UnreadThroughBuildings"/>).</summary>
    public static readonly IReadOnlyList<string> Tallies = [Work, Queue, Growth, Culture, PlotCulture, Production, ConscriptAnger,
        EconomyStateDomains.HurryAnger, EconomyStateDomains.Treasury];

    /// <summary>What a rule that follows a city's buildings never reads: the <see cref="Tallies"/>, and what a plain
    /// unit move writes (<see cref="UnitStateDomains.MoveWrites"/>: units, which the resource network sees only through
    /// naval blockades, sight, and worker orders). Which plots a team has revealed is read: the resource network
    /// follows it. The building seams (<see cref="ICityResourceSupply"/>, <see cref="IFreeBuildingGrants"/>) bind their
    /// implementations to this by default.</summary>
    public static readonly IReadOnlyList<string> NeverReadByBuildings = [..Tallies, ..UnitStateDomains.MoveWrites];

    /// <summary>Every public domain the base rules register: the <see cref="Tallies"/>, what a plain unit move writes
    /// (<see cref="UnitStateDomains.MoveWrites"/>) and which plots each team has revealed
    /// (<see cref="UnitStateDomains.Revealed"/>). A source whose city calculation reads only content, the game's settings,
    /// the state's remainder and private domains (its own module's stored city or player state, say) declares this list,
    /// less any domain it does read. A domain a mod registers later is not in it, so such a source counts it as read.</summary>
    public static readonly IReadOnlyList<string> AllPublic = [..NeverReadByBuildings, UnitStateDomains.Revealed];

    /// <summary>What a reader that resolves cities' running buildings or resource counts may declare unread, given its
    /// own list: the part of <paramref name="own"/> that every resource supplier and building grant provider also
    /// declares (<see cref="StateDomainRegistry.UnreadByAll(IReadOnlyList{string}, ContentDb, IEnumerable{object})"/>).</summary>
    public static IReadOnlyList<string> UnreadThroughBuildings(IReadOnlyList<string> own, ContentDb content) =>
        StateDomainRegistry.UnreadByAll(own, content,
            content.Services.Get<ICityResourceSupply>().Concat<object>(content.Services.Get<IFreeBuildingGrants>()));
}

public sealed class SetCityAssignmentsCommand : GameCommand
{
    public override IReadOnlyList<string>? WriteDomains => CityStateDomains.WorkOnly;
    public int CityId { get; init; }
    public TileId[] Tiles { get; init; } = [];
    public SortedDictionary<string, int> Specialists { get; init; } = new(StringComparer.Ordinal);
    public bool Automatic { get; init; }
    public bool AvoidGrowth { get; init; }

    public IReadOnlyList<TileId> ResolvedTiles(Simulation sim) => Tiles;

    public override string? Validate(Simulation sim)
    {
        var city = sim.State.FindCity(CityId);
        if (city is null || city.Owner != Player) return "Not your city";
        if (city.Extensions.TryGet<CityRuleState>(sim.Content)?.IsPuppet == true) return "Puppet cities manage their own citizens";
        if (Automatic) return null;
        return sim.Rules().CityWork.Validate(sim, CityId, Tiles, Specialists);
    }
    public override void Apply(Simulation sim)
    {
        var city = sim.State.CityById(CityId);
        var state = city.Extensions.Get<CityRuleState>(sim.Content) ?? new();
        city.Extensions.Set(sim.Content, state);
        state.ManualWork = !Automatic; state.AvoidGrowth = AvoidGrowth;
        city.Worked = Tiles.Distinct().OrderBy(t => t.Value).ToList();
        city.Specialists = new(Specialists, StringComparer.Ordinal);
        sim.Rules().CityWork.Assign(sim, CityId);
    }
}
/// <summary>Moves one queue entry to another position: the entry is taken out and inserted where the target entry stands,
/// so the entries between shift by one. <see cref="OrderId"/> and <see cref="TargetOrderId"/>, when set, name the two
/// entries by order id and win over the indices, so a command sent from a stale screen still moves the entry it meant.</summary>
public sealed class MoveCityQueueCommand : GameCommand
{
    public override IReadOnlyList<string>? WriteDomains => CityStateDomains.QueueOnly;
    public int CityId { get; init; }
    public int From { get; init; }
    public int To { get; init; }
    public int? OrderId { get; init; }
    public int? TargetOrderId { get; init; }
    public override string? Validate(Simulation sim) => sim.Rules().CityCommands.ValidateQueueMove(sim, Player, CityId, From, To, OrderId, TargetOrderId);
    public override void Apply(Simulation sim) => sim.Rules().CityCommands.MoveQueue(sim, CityId, From, To, OrderId, TargetOrderId);
}
public sealed class ResolveCityConquestCommand : GameCommand
{
    public int CityId { get; init; }
    public CityConquestOption Option { get; init; }
    public override string? Validate(Simulation sim) => sim.Rules().CityCommands.ValidateConquestChoice(sim, Player, CityId, Option);
    public override void Apply(Simulation sim) => sim.Rules().CityCommands.ResolveConquestChoice(sim, Player, CityId, Option);
}
public sealed class ConscriptCityCommand : GameCommand
{
    public int CityId { get; init; }
    public override string? Validate(Simulation sim) => sim.Rules().Conscription.Validate(sim, Player, CityId);
    public override void Apply(Simulation sim) => sim.Rules().Conscription.Conscript(sim, CityId);
}
public sealed class SetCityProductionCommand : GameCommand
{
    public override IReadOnlyList<string>? WriteDomains => CityStateDomains.QueueOnly;
    public int CityId { get; init; }
    public string Kind { get; init; } = "";
    public string ContentId { get; init; } = "";
    public bool Append { get; init; }
    public int? RemoveIndex { get; init; }
    public int? RemoveOrderId { get; init; }
    public override string? Validate(Simulation sim) => sim.Rules().CityCommands.ValidateQueue(sim, Player, CityId, Kind, ContentId, Append, RemoveIndex, RemoveOrderId);
    public override void Apply(Simulation sim) => sim.Rules().CityCommands.Queue(sim, CityId, Kind, ContentId, Append, RemoveIndex, RemoveOrderId);
}
