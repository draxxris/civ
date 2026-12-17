using Ariel.Content;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>High-level empire posture chosen by <see cref="StrategyPlanner"/> and shared across all built-in and
/// mod-contributed planners via <see cref="AiContext.Strategy"/>.</summary>
public enum StrategicPosture
{
    Expand,
    Develop,
    PrepareWar,
    TotalWar,
    Defend,
    Stabilize,
}

/// <summary>Persistent multi-turn strategic plan stored in <see cref="AiPlayerState"/>. Planners read it to align
/// research, production, workers, diplomacy, military, and mod features toward one coherent goal.</summary>
public sealed record StrategicPlan(
    StrategicPosture Posture,
    int? TargetPlayer,
    string? VictoryGoal,
    int EvaluatedTurn,
    int ReviewTurn,
    int MilitaryBudgetPercent,
    int EconomyBudgetPercent);

/// <summary>Mutable accumulator passed to each <see cref="IStrategicAdvisor"/> during strategic evaluation.</summary>
public sealed class StrategicAdvice
{
    private readonly Dictionary<StrategicPosture, int> _postures = new();
    private readonly Dictionary<string, int> _victoryGoals = new(StringComparer.Ordinal);
    private readonly Dictionary<int, int> _targets = new();

    public void AddPostureScore(StrategicPosture posture, int delta) =>
        _postures[posture] = _postures.GetValueOrDefault(posture) + delta;

    public void SuggestVictoryGoal(string goalId, int score) =>
        _victoryGoals[goalId] = _victoryGoals.GetValueOrDefault(goalId) + score;

    public void SuggestTarget(int playerId, int score) =>
        _targets[playerId] = _targets.GetValueOrDefault(playerId) + score;

    internal int PostureScore(StrategicPosture posture) => _postures.GetValueOrDefault(posture);

    internal string? BestVictoryGoal() => _victoryGoals.Count == 0 ? null
        : _victoryGoals.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).First().Key;

    internal int? BestTarget() => _targets.Count == 0 ? null
        : _targets.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key).First().Key;
}

/// <summary>Mod extension point for influencing the AI's global <see cref="StrategicPlan"/>. Registered via
/// <c>context.RegisterService&lt;IStrategicAdvisor&gt;(name, advisor)</c>. Implementations must be stateless,
/// deterministic, and never issue commands or draw from the RNG.</summary>
public interface IStrategicAdvisor : IHasId
{
    void Advise(AiContext ctx, StrategicAdvice advice);
}

/// <summary>Commits a new <see cref="StrategicPlan"/> to the player's private AI intent state.</summary>
public sealed class SetStrategicPlanCommand : GameCommand
{
    public StrategicPlan? Plan { get; init; }
    public override IReadOnlyList<string>? WriteDomains => IntentCommandRules.IntentOnly;
    public override string? Validate(Simulation sim) => IntentCommandRules.Validate(sim, Player);

    public override void Apply(Simulation sim)
    {
        var ctx = new AiContext(sim, Player);
        if (Plan is null)
        {
            if (ctx.Self.Extensions.Get<AiPlayerState>(sim.Content) is { } state)
            {
                state.Strategy = null;
                AiIntent.RemoveIfEmpty(ctx);
            }
            return;
        }
        AiIntent.Write(ctx).Strategy = Plan;
    }
}

/// <summary>Evaluates the empire's global <see cref="StrategicPlan"/> at the start of the turn
/// (<see cref="AiPlannerOrder.Strategy"/>) so every downstream core and mod planner shares one coherent posture.</summary>
internal sealed class StrategyPlanner(AiContext ctx)
{
    private const int ReviewInterval = 8;
    private const int HysteresisBonus = 25;

    public void Plan()
    {
        if (!ctx.StrategicEnabled) return;
        var current = AiIntent.Read(ctx).Strategy;
        var advice = new StrategicAdvice();

        ScoreCorePostures(advice, current);

        // Query mod-contributed strategic advisors in deterministic ordinal Id order.
        foreach (var advisor in ctx.Sim.Content.Services.Get<IStrategicAdvisor>().OrderBy(a => a.Id, StringComparer.Ordinal))
            advisor.Advise(ctx, advice);

        var bestPosture = Enum.GetValues<StrategicPosture>()
            .OrderByDescending(p => advice.PostureScore(p))
            .ThenBy(p => (int)p)
            .First();

        int? target = AiIntent.Read(ctx).War?.Target ?? advice.BestTarget();
        string? victoryGoal = advice.BestVictoryGoal() ?? current?.VictoryGoal ?? ChooseVictoryGoal();
        var (milBudget, econBudget) = BudgetsFor(bestPosture);

        // Keep existing plan if posture, target, and victory goal haven't changed and review isn't due.
        if (current is not null
            && current.Posture == bestPosture
            && current.TargetPlayer == target
            && current.VictoryGoal == victoryGoal
            && ctx.Turn < current.ReviewTurn)
        {
            return;
        }

        var next = new StrategicPlan(
            bestPosture,
            target,
            victoryGoal,
            ctx.Turn,
            ctx.Turn + ReviewInterval,
            milBudget,
            econBudget);
        ctx.Issue(new SetStrategicPlanCommand { Player = ctx.PlayerId, Plan = next });
    }

    private void ScoreCorePostures(StrategicAdvice advice, StrategicPlan? current)
    {
        int econStatus = AiIntent.EconomicStatus(ctx);
        bool inStrike = (econStatus & 4) != 0;
        bool unpaidGold = (econStatus & 2) != 0;
        bool lowTreasuryDeficit = (econStatus & 1) != 0 && (econStatus & 8) != 0;
        bool preparingWar = AiIntent.Read(ctx).War is not null;

        int threatenedCities = ctx.Cities.Count(c => CityView.ThreatOf(ctx, c) > 0);
        int cityCount = ctx.Cities.Count;

        // 1. Active war: TotalWar vs Defend
        if (ctx.AtWarWithPlayers)
        {
            if (threatenedCities > 0 && threatenedCities * 2 >= Math.Max(1, cityCount))
                advice.AddPostureScore(StrategicPosture.Defend, 120);
            else
                advice.AddPostureScore(StrategicPosture.TotalWar, 110);
            advice.AddPostureScore(StrategicPosture.Defend, threatenedCities * 25);
        }

        // 2. Preparing war
        if (preparingWar && !ctx.AtWarWithPlayers)
            advice.AddPostureScore(StrategicPosture.PrepareWar, 100);

        // 3. Economic crisis
        if (inStrike) advice.AddPostureScore(StrategicPosture.Stabilize, 130);
        else if (unpaidGold) advice.AddPostureScore(StrategicPosture.Stabilize, 95);
        else if (lowTreasuryDeficit && cityCount >= 5) advice.AddPostureScore(StrategicPosture.Stabilize, 65);

        // 4. Early expansion vs development
        if (!ctx.AtWarWithPlayers && !preparingWar)
        {
            if (cityCount < 5 && ctx.Turn < 90 && !inStrike && !unpaidGold)
                advice.AddPostureScore(StrategicPosture.Expand, 82 - cityCount * 7);
            advice.AddPostureScore(StrategicPosture.Develop, 55 + Math.Min(35, cityCount * 6));
        }

        // 5. Runaway-rival detection: focus espionage, embargoes, and war planning on a rival pulling far ahead
        if (ctx.Turn >= 100 && FindRunawayRival() is { } runaway)
            advice.SuggestTarget(runaway, 50);

        // 6. Hysteresis: avoid flip-flopping between non-emergency postures
        if (current is not null && ctx.Turn < current.ReviewTurn && !inStrike && !ctx.AtWarWithPlayers)
            advice.AddPostureScore(current.Posture, HysteresisBonus);
    }

    private int? FindRunawayRival()
    {
        int ourCities = ctx.Cities.Count;
        int ourTechs = ctx.Team.Techs.Count;
        var relations = ctx.Sim.Rules().Relations;
        int? best = null;
        int bestLead = 0;
        foreach (var other in ctx.Sim.State.Players)
        {
            if (other.Id == ctx.PlayerId || other.TeamId == ctx.Team.Id || !PlayerRules.IsNation(ctx.Sim, other.Id)) continue;
            if (!relations.HasMet(ctx.Sim, ctx.Team.Id, other.TeamId) || relations.Allied(ctx.Sim, ctx.Team.Id, other.TeamId)) continue;
            int theirCities = ctx.Sim.State.Cities.Count(c => c.Owner == other.Id);
            int theirTechs = ctx.Sim.State.TeamById(other.TeamId).Techs.Count;
            int lead = (theirCities - ourCities) * 3 + (theirTechs - ourTechs);
            if (lead >= 8 && lead > bestLead) { best = other.Id; bestLead = lead; }
        }
        return best;
    }

    private string? ChooseVictoryGoal()
    {
        if (ctx.Turn < 180) return null;
        var rivals = ctx.Sim.State.Players
            .Where(p => p.Id != ctx.PlayerId && p.TeamId != ctx.Team.Id && PlayerRules.IsNation(ctx.Sim, p.Id))
            .ToArray();
        if (rivals.Length == 0) return "victory:science";
        double avgCities = rivals.Average(p => ctx.Sim.State.Cities.Count(c => c.Owner == p.Id));
        double avgTechs = rivals.Average(p => ctx.Sim.State.TeamById(p.TeamId).Techs.Count);
        if (ctx.Cities.Count >= avgCities + 2 && ctx.Team.Techs.Count < avgTechs + 2)
            return "victory:domination";
        return "victory:science";
    }

    private static (int Military, int Economy) BudgetsFor(StrategicPosture posture) => posture switch
    {
        StrategicPosture.Expand => (25, 75),
        StrategicPosture.Develop => (20, 80),
        StrategicPosture.PrepareWar => (65, 35),
        StrategicPosture.TotalWar => (80, 20),
        StrategicPosture.Defend => (85, 15),
        StrategicPosture.Stabilize => (15, 85),
        _ => (30, 70),
    };
}

/// <summary>Baseline computer player (<c>ai:baseline</c>): runs the standard planner pipeline without
/// <see cref="StrategyPlanner"/> for head-to-head A/B arena benchmarking against <see cref="StandardAi"/>.</summary>
public sealed class BaselineAi : IPlayerAI
{
    public string Id => "ai:baseline";

    public IEnumerable<GameCommand> Decide(Simulation sim, int playerId)
    {
        var ctx = AiContext.ForTurn(sim, playerId);
        ctx.StrategicEnabled = false;
        try
        {
            if (ctx.Self.Extensions.Get<AiPlayerState>(sim.Content) is not null)
                ctx.Issue(new PruneAiIntentCommand { Player = playerId });
            if (ctx.Cities.Count == 0 && ctx.Units.Count == 0) return [];
            foreach (var planner in ctx.Catalog.Planners)
                using (sim.Profiler.Measure(ProfileKind.AiPlanner, planner)) planner.Plan(ctx);
            return [];
        }
        finally { ctx.EndTurn(); }
    }
}
