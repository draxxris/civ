using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>High-level empire posture chosen by <see cref="StrategyPlanner"/> through
/// <see cref="StrategyStateMachine"/> and shared across all built-in and mod-contributed planners via
/// <see cref="AiContext.Strategy"/>. Planners ask the groupings in <see cref="StrategicPostures"/> rather than list
/// postures themselves.</summary>
public enum StrategicPosture
{
    Expand,
    Develop,
    PrepareWar,
    TotalWar,
    Defend,
    Stabilize,
}

/// <summary>The groupings of <see cref="StrategicPosture"/> planners act on, named once so every planner agrees on
/// which postures they hold. A null posture (no plan yet) belongs to none of them.</summary>
public static class StrategicPostures
{
    /// <summary>Preparing, waging or defending a war: <see cref="StrategicPosture.PrepareWar"/>,
    /// <see cref="StrategicPosture.TotalWar"/> or <see cref="StrategicPosture.Defend"/>.</summary>
    public static bool IsMilitary(this StrategicPosture? posture) => posture is { } p && p.IsMilitary();
    public static bool IsMilitary(this StrategicPosture posture) =>
        posture is StrategicPosture.PrepareWar or StrategicPosture.TotalWar or StrategicPosture.Defend;

    /// <summary>Building toward or waging an attack: <see cref="StrategicPosture.PrepareWar"/> or
    /// <see cref="StrategicPosture.TotalWar"/>.</summary>
    public static bool IsOffensive(this StrategicPosture? posture) => posture is { } p && p.IsOffensive();
    public static bool IsOffensive(this StrategicPosture posture) =>
        posture is StrategicPosture.PrepareWar or StrategicPosture.TotalWar;

    /// <summary>A war is being fought: <see cref="StrategicPosture.TotalWar"/> or <see cref="StrategicPosture.Defend"/>.</summary>
    public static bool IsFighting(this StrategicPosture? posture) => posture is { } p && p.IsFighting();
    public static bool IsFighting(this StrategicPosture posture) =>
        posture is StrategicPosture.TotalWar or StrategicPosture.Defend;

    /// <summary>Survival comes first: <see cref="StrategicPosture.Defend"/> or <see cref="StrategicPosture.Stabilize"/>.</summary>
    public static bool IsEmergency(this StrategicPosture? posture) => posture is { } p && p.IsEmergency();
    public static bool IsEmergency(this StrategicPosture posture) =>
        posture is StrategicPosture.Defend or StrategicPosture.Stabilize;

    /// <summary>Peacetime growth: <see cref="StrategicPosture.Expand"/> or <see cref="StrategicPosture.Develop"/>.</summary>
    public static bool IsPeaceful(this StrategicPosture? posture) => posture is { } p && p.IsPeaceful();
    public static bool IsPeaceful(this StrategicPosture posture) =>
        posture is StrategicPosture.Expand or StrategicPosture.Develop;
}

/// <summary>How badly an empire's economy or order is failing, as <see cref="StrategyStateMachine"/> weighs it. A
/// severe crisis outranks a war; a mild one outranks only peacetime growth.</summary>
public enum StrategicCrisis { None, Mild, Severe }

/// <summary>Persistent multi-turn strategic plan stored in <see cref="AiPlayerState"/>. Planners read it to align
/// research, production, workers, diplomacy, military, and mod features toward one coherent goal.</summary>
/// <param name="Posture">The current state of <see cref="StrategyStateMachine"/>.</param>
/// <param name="TargetPlayer">The rival the empire works against: the war being prepared, else an advisor's choice.</param>
/// <param name="VictoryGoal">The victory pursued, chosen again at every review from turn 180.</param>
/// <param name="EvaluatedTurn">The turn this plan was written.</param>
/// <param name="ReviewTurn">From this turn the peacetime posture, target and victory goal are reconsidered.</param>
/// <param name="WarDiscouraged">An advisor asked for no new war (unrest, a council session): the war planner neither
/// starts nor continues preparing one.</param>
/// <param name="GreatPersonFarm">The city designated to grow Great People (see <see cref="GreatPersonFarm"/>).</param>
public sealed record StrategicPlan(
    StrategicPosture Posture,
    int? TargetPlayer,
    string? VictoryGoal,
    int EvaluatedTurn,
    int ReviewTurn,
    bool WarDiscouraged = false,
    int? GreatPersonFarm = null);

/// <summary>Mutable accumulator passed to each <see cref="IStrategicAdvisor"/> during strategic evaluation. Advisors
/// report facts the posture machine weighs (a crisis, a reason to avoid war) and suggest targets and victory goals;
/// they never pick a posture themselves.</summary>
public sealed class StrategicAdvice
{
    private readonly Dictionary<string, int> _victoryGoals = new(StringComparer.Ordinal);
    private readonly Dictionary<int, int> _targets = new();

    /// <summary>The worst crisis any advisor reported.</summary>
    public StrategicCrisis Crisis { get; private set; }
    /// <summary>Whether any advisor asked the empire not to go to war now.</summary>
    public bool WarDiscouraged { get; private set; }

    public void ReportCrisis(StrategicCrisis crisis)
    {
        if (crisis > Crisis) Crisis = crisis;
    }

    public void DiscourageWar() => WarDiscouraged = true;

    public void SuggestVictoryGoal(string goalId, int score) =>
        _victoryGoals[goalId] = _victoryGoals.GetValueOrDefault(goalId) + score;

    public void SuggestTarget(int playerId, int score) =>
        _targets[playerId] = _targets.GetValueOrDefault(playerId) + score;

    internal string? BestVictoryGoal() => _victoryGoals.Count == 0 ? null
        : _victoryGoals.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).First().Key;

    internal int? BestTarget() => _targets.Count == 0 ? null
        : _targets.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key).First().Key;
}

/// <summary>Mod extension point for influencing the AI's global <see cref="StrategicPlan"/>. Registered via
/// <c>context.RegisterService&lt;IStrategicAdvisor&gt;(name, advisor)</c>. Runs every turn, so it must be cheap.
/// Implementations must be stateless, deterministic, and never issue commands or draw from the RNG.</summary>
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

/// <summary>What <see cref="StrategyStateMachine"/> decides on: the empire's situation this turn.</summary>
/// <param name="ReviewDue">The plan's review turn has come (or there is no plan): peacetime postures may change.</param>
/// <param name="ExpandCityLimit">Below this many cities the empire still expands (<see cref="AiPersonality.ExpandCityLimit"/>).</param>
internal readonly record struct StrategySignals(
    bool AtWar,
    int ThreatenedCities,
    int Cities,
    bool PreparingWar,
    bool WarDiscouraged,
    StrategicCrisis Crisis,
    int Turn,
    int ExpandCityLimit,
    bool ReviewDue);

/// <summary>The posture transitions, in priority order. Emergencies and wars are entered and left the turn their
/// condition changes; the two peacetime postures change only on a review turn, so the empire does not flip between
/// them.
/// <list type="number">
/// <item>At war with at least half the cities threatened: <see cref="StrategicPosture.Defend"/>.</item>
/// <item>A severe crisis (a strike, widespread unrest): <see cref="StrategicPosture.Stabilize"/>.</item>
/// <item>At war: <see cref="StrategicPosture.TotalWar"/>.</item>
/// <item>Preparing a war no advisor discourages: <see cref="StrategicPosture.PrepareWar"/>.</item>
/// <item>A mild crisis (unpaid gold, a deficit on a low treasury): <see cref="StrategicPosture.Stabilize"/>.</item>
/// <item>Otherwise, on a review turn or when leaving any other posture: <see cref="StrategicPosture.Expand"/> below
/// the personality's city limit before <see cref="ExpandUntilTurn"/>, else <see cref="StrategicPosture.Develop"/>;
/// between reviews the current peacetime posture holds.</item>
/// </list></summary>
internal static class StrategyStateMachine
{
    internal const int ExpandUntilTurn = 90;

    public static StrategicPosture Next(StrategicPosture? current, in StrategySignals s)
    {
        if (s.AtWar && s.ThreatenedCities > 0 && s.ThreatenedCities * 2 >= s.Cities) return StrategicPosture.Defend;
        if (s.Crisis == StrategicCrisis.Severe) return StrategicPosture.Stabilize;
        if (s.AtWar) return StrategicPosture.TotalWar;
        if (s.PreparingWar && !s.WarDiscouraged) return StrategicPosture.PrepareWar;
        if (s.Crisis == StrategicCrisis.Mild) return StrategicPosture.Stabilize;
        if (current.IsPeaceful() && !s.ReviewDue) return current!.Value;
        return s.Cities < s.ExpandCityLimit && s.Turn < ExpandUntilTurn ? StrategicPosture.Expand : StrategicPosture.Develop;
    }
}

/// <summary>Evaluates the empire's global <see cref="StrategicPlan"/> at the start of the turn
/// (<see cref="AiPlannerOrder.Strategy"/>) so every downstream core and mod planner shares one coherent posture: it
/// gathers the advice, lets <see cref="WarPlanner"/> decide on war and peace with it, then sets the posture from
/// <see cref="StrategyStateMachine"/>. The target and victory goal are reconsidered on review turns only, and a
/// command is issued only when the plan changes.</summary>
internal sealed class StrategyPlanner(AiContext ctx)
{
    internal const int ReviewInterval = 8;

    public void Plan()
    {
        var current = AiIntent.Read(ctx).Strategy;
        bool reviewDue = current is null || ctx.Turn >= current.ReviewTurn;
        var advice = new StrategicAdvice();
        AdviseCore(advice, reviewDue);
        // Query mod-contributed strategic advisors in deterministic ordinal Id order.
        foreach (var advisor in ctx.Sim.Content.Services.Get<IStrategicAdvisor>().OrderBy(a => a.Id, StringComparer.Ordinal))
            advisor.Advise(ctx, advice);
        // War and peace are decided before the posture, so the posture reads this turn's decision: a preparation
        // started, ended or turned into a declaration here sets PrepareWar, the peacetime postures or TotalWar now,
        // not a turn later.
        new WarPlanner(ctx, ctx.Army).Plan(advice.WarDiscouraged);

        var war = AiIntent.Read(ctx).War;
        bool atWar = ctx.AtWarWithPlayers;
        var signals = new StrategySignals(
            atWar,
            atWar ? ctx.Cities.Count(c => CityView.ThreatOf(ctx, c) > 0) : 0,
            ctx.Cities.Count,
            war is not null,
            advice.WarDiscouraged,
            advice.Crisis,
            ctx.Turn,
            ctx.Personality.ExpandCityLimit,
            reviewDue);
        var posture = StrategyStateMachine.Next(current?.Posture, signals);

        int? target = war?.Target ?? (reviewDue ? advice.BestTarget() : current?.TargetPlayer);
        string? victoryGoal = reviewDue
            ? advice.BestVictoryGoal() ?? ChooseVictoryGoal() ?? current?.VictoryGoal
            : current?.VictoryGoal;
        int? farm = GreatPersonFarm.Keep(ctx, current?.GreatPersonFarm) ?? GreatPersonFarm.Choose(ctx);

        if (current is not null && !reviewDue && current.Posture == posture && current.TargetPlayer == target
            && current.VictoryGoal == victoryGoal && current.WarDiscouraged == advice.WarDiscouraged
            && current.GreatPersonFarm == farm)
            return;
        // A new posture starts a new review period; anything else keeps the period it is in.
        int review = reviewDue || current!.Posture != posture ? ctx.Turn + ReviewInterval : current.ReviewTurn;
        ctx.Issue(new SetStrategicPlanCommand
        {
            Player = ctx.PlayerId,
            Plan = new(posture, target, victoryGoal, ctx.Turn, review, advice.WarDiscouraged, farm),
        });
    }

    /// <summary>The core's own advice: the economy's crisis level every turn, and a runaway rival on review turns.</summary>
    private void AdviseCore(StrategicAdvice advice, bool reviewDue)
    {
        int econStatus = AiIntent.EconomicStatus(ctx);
        if ((econStatus & AiIntent.InStrike) != 0) advice.ReportCrisis(StrategicCrisis.Severe);
        else if ((econStatus & AiIntent.UnpaidGold) != 0) advice.ReportCrisis(StrategicCrisis.Mild);
        else if ((econStatus & AiIntent.LowTreasury) != 0 && (econStatus & AiIntent.Deficit) != 0 && ctx.Cities.Count >= 5)
            advice.ReportCrisis(StrategicCrisis.Mild);
        // Runaway-rival detection: focus espionage, embargoes, and war planning on a rival pulling far ahead.
        if (reviewDue && ctx.Turn >= 100 && FindRunawayRival() is { } runaway)
            advice.SuggestTarget(runaway, 50);
    }

    private int? FindRunawayRival()
    {
        var cityCounts = CityCounts();
        int ourCities = ctx.Cities.Count;
        int ourTechs = ctx.Team.Techs.Count;
        var relations = ctx.Sim.Rules().Relations;
        int? best = null;
        int bestLead = 0;
        foreach (var other in ctx.Sim.State.Players)
        {
            if (other.Id == ctx.PlayerId || other.TeamId == ctx.Team.Id || !PlayerRules.IsNation(ctx.Sim, other.Id)) continue;
            if (!relations.HasMet(ctx.Sim, ctx.Team.Id, other.TeamId) || relations.Allied(ctx.Sim, ctx.Team.Id, other.TeamId)) continue;
            int theirCities = cityCounts.GetValueOrDefault(other.Id);
            int theirTechs = ctx.Sim.State.TeamById(other.TeamId).Techs.Count;
            int lead = (theirCities - ourCities) * 3 + (theirTechs - ourTechs);
            if (lead >= 8 && lead > bestLead) { best = other.Id; bestLead = lead; }
        }
        return best;
    }

    /// <summary>Cities per owner, counted in one pass over the cities.</summary>
    private Dictionary<int, int> CityCounts()
    {
        var counts = new Dictionary<int, int>();
        foreach (var city in ctx.Sim.State.Cities) counts[city.Owner] = counts.GetValueOrDefault(city.Owner) + 1;
        return counts;
    }

    /// <summary>From turn 180: conquest for an empire well ahead in cities but not in techs, or for an aggressive
    /// leader at least level in cities; otherwise the personality's preferred victory. Null before turn 180.</summary>
    private string? ChooseVictoryGoal()
    {
        if (ctx.Turn < 180) return null;
        var cityCounts = CityCounts();
        var rivals = ctx.Sim.State.Players
            .Where(p => p.Id != ctx.PlayerId && p.TeamId != ctx.Team.Id && PlayerRules.IsNation(ctx.Sim, p.Id))
            .ToArray();
        if (rivals.Length == 0) return ctx.Personality.PreferredVictory;
        // Compare totals against our value times the rival count, so no division (and no fractions) is needed.
        long rivalCities = rivals.Sum(p => (long)cityCounts.GetValueOrDefault(p.Id));
        long rivalTechs = rivals.Sum(p => (long)ctx.Sim.State.TeamById(p.TeamId).Techs.Count);
        long n = rivals.Length;
        if (ctx.Cities.Count * n >= rivalCities + 2 * n && ctx.Team.Techs.Count * n < rivalTechs + 2 * n)
            return "victory:domination";
        if (ctx.Personality.Archetype == PersonalityArchetype.Aggressive && ctx.Cities.Count * n >= rivalCities)
            return "victory:domination";
        return ctx.Personality.PreferredVictory;
    }
}

/// <summary>The one city the empire grows Great People in: a mature, non-capital, non-puppet city with specialist
/// slots beyond plain citizens, the one with the most food when it is designated. The designation is kept while the
/// city stays eligible, so the city planner (its national wonders) and the citizen planner (holding its growth) work
/// on the same city across turns.</summary>
internal static class GreatPersonFarm
{
    internal const int MinimumCities = 5, MinimumPopulation = 6;

    /// <summary>The current farm, or null when there is none or it no longer qualifies.</summary>
    public static int? Keep(AiContext ctx, int? current) =>
        current is { } id && ctx.Cities.Count >= MinimumCities && ctx.Cities.FirstOrDefault(c => c.Id == id) is { } city
            && Eligible(ctx, city) ? id : null;

    /// <summary>The eligible city with the most food, lowest id on a tie; null below <see cref="MinimumCities"/>.</summary>
    public static int? Choose(AiContext ctx)
    {
        if (ctx.Cities.Count < MinimumCities) return null;
        var yields = ctx.Service<ICityYieldService>();
        int? best = null;
        long bestFood = long.MinValue;
        foreach (var city in ctx.Cities.OrderBy(c => c.Id))
        {
            if (!Eligible(ctx, city)) continue;
            long food = yields.Calculate(ctx.Sim, city.Id).Yields.Food;
            if (food > bestFood) { best = city.Id; bestFood = food; }
        }
        return best;
    }

    private static bool Eligible(AiContext ctx, City city) => city.Population >= MinimumPopulation
        && city.Extensions.Get<CityRuleState>(ctx.Sim.Content)?.IsPuppet != true
        && !city.Buildings.Any(b => ctx.Sim.Content.Get<BuildingDef>(b).Capital)
        && city.Buildings.Any(b => ctx.Sim.Content.Get<BuildingDef>(b).SpecialistSlots
            .Any(kv => kv.Value > 0 && kv.Key != "foundation:specialist_citizen"));
}
