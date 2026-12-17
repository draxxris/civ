using Ariel.Ai;
using Ariel.Game;

namespace Ariel.Mods.Revolution;

/// <summary>The computer player's answer to unrest, run in the standard AI's turn at
/// <see cref="AiPlannerOrder.Stability"/>, after the military planner has placed its garrisons.</summary>
internal sealed class StabilityAiPlanner : IAiPlanner
{
    public string Id => "revolution:planner";
    public int Order => AiPlannerOrder.Stability;
    public void Plan(AiContext ctx) => new StabilityPlanner(ctx).Plan();
}

/// <summary>Advises <see cref="StrategyPlanner"/> when cities approach rebellion: a crisis (mild for two unstable
/// cities, severe from three) and no new war while any is unstable. Runs every turn, so it reads only each city's
/// instability index against the warning threshold, not the full stability description and its wellbeing ledger.</summary>
internal sealed class StabilityStrategicAdvisor : IStrategicAdvisor
{
    internal const int MildCrisisCities = 2, SevereCrisisCities = 3;

    public string Id => "revolution:strategic_advisor";

    public void Advise(AiContext ctx, StrategicAdvice advice)
    {
        if (ctx.Sim.Service<IRevolutionService>() is null || ctx.Cities.Count == 0) return;
        int warning = RevolutionService.Rules(ctx.Sim).WarningThreshold;
        int unstable = 0;
        foreach (var city in ctx.Cities)
            if ((city.Extensions.Get<RevolutionCityState>(ctx.Sim.Content)?.InstabilityIndex ?? 0) >= Math.Max(1, warning))
                unstable++;
        if (unstable == 0) return;
        advice.DiscourageWar();
        if (unstable >= SevereCrisisCities) advice.ReportCrisis(StrategicCrisis.Severe);
        else if (unstable >= MildCrisisCities) advice.ReportCrisis(StrategicCrisis.Mild);
    }
}

/// <summary>Suppresses rebellion in the computer player's own cities: a free garrison when one qualifies, otherwise
/// gold, city id order first. Runs every few turns because describing a city's stability costs a wellbeing ledger.</summary>
internal sealed class StabilityPlanner(AiContext ctx)
{
    internal const int ReviewInterval = 3;

    public void Plan()
    {
        var revolution = ctx.Sim.Service<IRevolutionService>();
        if (revolution is null || ctx.Sim.State.PlayerById(ctx.PlayerId).EndedTurn || ctx.Cities.Count == 0) return;
        if ((ctx.Turn + ctx.PlayerId) % ReviewInterval != 0) return;
        foreach (var city in ctx.Cities.OrderBy(c => c.Id))
        {
            // Cheap pre-filter: a city with no recorded instability cannot be worth suppressing.
            if ((city.Extensions.Get<RevolutionCityState>(ctx.Sim.Content)?.InstabilityIndex ?? 0) <= 0) continue;
            var description = revolution.DescribeCityStability(ctx.Sim, city.Id);
            if (description.Status < CityStabilityStatus.Warning) continue;
            if (Suppress(revolution, city)) continue;
            // Gold may run out mid-loop; stop rather than retrying every city.
            if (ctx.Sim.State.PlayerById(ctx.PlayerId).Treasury < description.SuppressionGold) return;
        }
    }

    private bool Suppress(IRevolutionService revolution, City city)
    {
        int? garrison = null;
        foreach (var unit in ctx.Sim.State.UnitsAt(city.Position).Where(u => u.Owner == ctx.PlayerId).OrderBy(u => u.Id))
            if (revolution.ValidateSuppression(ctx.Sim, ctx.PlayerId, city.Id, unit.Id) is null) { garrison = unit.Id; break; }
        var command = new SuppressRebellionCommand { Player = ctx.PlayerId, CityId = city.Id, Garrison = garrison };
        return command.Validate(ctx.Sim) is null && ctx.Issue(command);
    }
}
