using System.Text.Json.Serialization;
using Ariel.Content;

namespace Ariel.Game;

public sealed record ResearchCostResult(long Cost, Ledger Ledger);
public interface IResearchService
{
    ResearchCostResult CalculateCost(Simulation sim, int team, string tech);
    /// <summary>What each technology costs <paramref name="team"/> at the current state, as
    /// <see cref="CalculateCost"/> gives it but without the explanation, for a caller pricing many technologies at once.
    /// Only reads; valid until the next write.</summary>
    IResearchCosts Costs(Simulation sim, int team);
    int RateModifier(Simulation sim, int team, string tech);
    /// <summary>Physical eligibility, independent of optional selection rules and random hands.</summary>
    RequirementResult Validate(Simulation sim, int player, string tech);
    /// <summary>Whether <see cref="Validate"/> would succeed, without explaining a refusal: for a caller that asks it of
    /// many technologies or every turn. Pure query.</summary>
    bool CanResearch(Simulation sim, int player, string tech);
    /// <summary>Whether the player can select this technology now. Pure query.</summary>
    RequirementResult ValidateSelection(Simulation sim, int player, string tech);
    /// <summary>Whether <see cref="ValidateSelection"/> would succeed, without explaining a refusal: for a caller that
    /// asks it of every technology. Pure query.</summary>
    bool CanSelect(Simulation sim, int player, string tech);
    string? ValidateQueue(Simulation sim, int player, IReadOnlyList<string> queue, bool freeTech = false);
    void SetQueue(Simulation sim, int player, IReadOnlyList<string> queue, bool freeTech = false);
    /// <summary>Whole unmodified beakers. Overflow is normalized before moving between technologies.</summary>
    void Contribute(Simulation sim, int player, long beakers);
    /// <summary>Immediate unmodified research for a specific eligible technology, capped at remaining cost.</summary>
    void AddProgress(Simulation sim, int player, string tech, long beakers);
}
/// <summary>One team's technology costs at fixed state (<see cref="IResearchService.Costs"/>). Immutable: it may be
/// asked from several threads at once.</summary>
public interface IResearchCosts
{
    /// <summary>The technology's cost, equal to <see cref="IResearchService.CalculateCost"/>'s.</summary>
    long Cost(string tech);
}
/// <summary>Economy supplies research settled before discoveries and city production.</summary>
public interface IPlayerResearchSource
{
    long ResearchHundredths(Simulation sim, int player);
}
public sealed class ResearchTeamState
{
    private List<string> _queue = [];

    public List<string> Queue
    {
        get => _queue;
        set => _queue = value != null ? SanitizeQueue(value) : [];
    }
    public long Overflow { get; set; }
    public int FreeTechs { get; set; }
    public SortedDictionary<string, int> Completions { get; set; } = new(StringComparer.Ordinal);

    [JsonIgnore]
    public bool HasQueue => _queue.Count > 0;

    [JsonIgnore]
    public string? CurrentTarget => _queue.FirstOrDefault();

    public void Enqueue(string tech)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(tech);
        _queue.Add(tech);
    }

    public bool RemoveFromQueue(string tech)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(tech);
        return _queue.RemoveAll(t => string.Equals(t, tech, StringComparison.Ordinal)) > 0;
    }

    public string? PopQueue()
    {
        if (_queue.Count == 0) return null;
        string top = _queue[0];
        _queue.RemoveAt(0);
        return top;
    }

    private static List<string> SanitizeQueue(IEnumerable<string> items) =>
        items.Where(t => !string.IsNullOrWhiteSpace(t)).ToList();
}
/// <summary>The Research module's state domains (<see cref="Ariel.Content.StateDomain"/>).</summary>
public static class ResearchStateDomains
{
    /// <summary>A team's research: progress by technology, the technology under research and the Research team state
    /// (queue, overflow, free technologies). Private: only research rules and planners read it. A discovery widens.</summary>
    public const string Progress = "research:progress";
    /// <summary>Declarations, one list each, so the kernel resolves each once.</summary>
    public static readonly IReadOnlyList<string> ProgressOnly = [Progress];
}
public sealed class SetTeamResearchCommand : GameCommand
{
    /// <summary>Choosing research writes the team's queue and current technology; a free technology is a discovery,
    /// which widens first.</summary>
    public override IReadOnlyList<string>? WriteDomains => ResearchStateDomains.ProgressOnly;
    public string Tech { get; init; } = "";
    public string[] Queue { get; init; } = [];
    public bool FreeTech { get; init; }
    private IReadOnlyList<string> Targets => Tech.Length == 0 ? Queue : new[] { Tech }.Concat(Queue).ToArray();
    public override string? Validate(Simulation sim) => sim.Rules().Research.ValidateQueue(sim, Player, Targets, FreeTech);
    public override void Apply(Simulation sim) => sim.Rules().Research.SetQueue(sim, Player, Targets, FreeTech);
}
