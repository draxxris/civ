using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using TechDef = Ariel.Content.Schema.TechDef;
using UnitDef = Ariel.Content.Schema.UnitDef;

namespace Ariel.Rules.Research;

internal sealed class ResearchService : IResearchService
{
    public ResearchCostResult CalculateCost(Simulation sim, int team, string tech) => ResearchCosts.Calculate(sim, team, tech);
    public IResearchCosts Costs(Simulation sim, int team) => ResearchCosts.Team(sim, team);
    public int RateModifier(Simulation sim, int team, string tech) => ResearchCosts.RateModifier(sim, sim.State.TeamById(team), tech);
    public RequirementResult Validate(Simulation sim, int player, string tech)
    {
        if (Availability(sim, player, tech) is { } reason) return Reject(reason);
        return sim.Content.Requirements.Evaluate(sim.Content.Get<TechDef>(tech).Requirements, new(sim, player));
    }
    public RequirementResult ValidateSelection(Simulation sim, int player, string tech)
    {
        var result = Validate(sim, player, tech);
        if (!result.Success) return result;
        var error = SelectionError(sim, player, [tech]);
        return error is null ? result : Reject(error);
    }
    public bool CanResearch(Simulation sim, int player, string tech) => Availability(sim, player, tech) is null
        && sim.Content.Requirements.Passes(sim.Content.Get<TechDef>(tech).Requirements, new(sim, player));
    public bool CanSelect(Simulation sim, int player, string tech) => CanResearch(sim, player, tech)
        && SelectionError(sim, player, [tech]) is null;
    private static string? SelectionError(Simulation sim, int player, IReadOnlyList<string> queue)
    {
        foreach (var policy in sim.Content.Services.Get<IResearchSelectionPolicy>())
            if (policy.ValidateQueue(sim, player, queue) is { } error) return error;
        return null;
    }

    public string? ValidateQueue(Simulation sim, int player, IReadOnlyList<string> queue, bool freeTech = false)
    {
        if (!sim.State.Players.Any(p => p.Id == player)) return "Unknown player";
        if (freeTech && ValidateFreeSelection(sim, player, queue) is { } freeError) return freeError;
        if (SelectionError(sim, player, queue) is { } selectionError) return selectionError;
        if (ValidateQueueDuplicates(sim, queue) is { } duplicateError) return duplicateError;
        // Future entries may depend on earlier entries. Recheck actual requirements at activation.
        foreach (var id in queue)
        {
            if (Availability(sim, player, id) is { } reason) return reason + ": " + id;
        }
        if (queue.Count == 0) return null;
        var result = Validate(sim, player, queue[0]);
        return result.Success ? null : string.Join("; ", result.Failures.Select(f => f.Explanation));
    }

    private static string? ValidateQueueDuplicates(Simulation sim, IReadOnlyList<string> queue)
    {
        var seen = new HashSet<string>(StringComparer.Ordinal);
        foreach (var id in queue)
        {
            if (!sim.Content.TryGet<TechDef>(id, out var def)) continue;
            if (!def.Repeat && !seen.Add(id))
                return $"Duplicate non-repeatable technology in research queue: {id}";
        }
        return null;
    }
    private static string? Availability(Simulation sim, int player, string tech)
    {
        if (!sim.Content.TryGet<TechDef>(tech, out var def)) return "Unknown technology";
        if (def.Disable) return "Technology is disabled";
        return sim.KnowsTech(player, tech) && !def.Repeat ? "Technology is already known" : null;
    }
    private static string? ValidateFreeSelection(Simulation sim, int player, IReadOnlyList<string> queue)
    {
        if (queue.Count != 1) return "Choose one free technology";
        return Read(sim, sim.TeamOf(player)).FreeTechs <= 0 ? "No free technologies available" : null;
    }
    public void SetQueue(Simulation sim, int player, IReadOnlyList<string> queue, bool freeTech = false)
    {
        if (ValidateQueue(sim, player, queue, freeTech) is { } error) throw new InvalidOperationException(error);
        var team = sim.TeamOf(player);
        var state = Edit(sim, team);
        if (freeTech)
        {
            state.FreeTechs--;
            Discover(sim, player, team, queue[0]);
            sim.Events.Publish(new ResearchCompleted(team.Id, queue[0]));
            return;
        }
        state.Queue = queue.ToList();
        team.Researching = queue.FirstOrDefault();
    }
    public void Contribute(Simulation sim, int player, long beakers)
    {
        if (GovernmentStatus.IsAnarchy(sim, player)) return;
        var team = sim.TeamOf(player);
        var policies = sim.Content.Services.Get<IResearchSelectionPolicy>();
        // A selection policy keeps state of its own, beyond the research step's declared progress.
        if (policies.Count > 0) sim.WidenWriteWindow();
        foreach (var policy in policies) policy.Refresh(sim, team.Id);
        var state = Edit(sim, team);
        SelectNext(sim, player, team, state);
        if (team.Researching is not { } tech) { state.Overflow = checked(state.Overflow + beakers); return; }
        int modifier = RateModifier(sim, team.Id, tech);
        long amount = checked((long)((Int128)beakers * modifier / 100 + (Int128)state.Overflow * modifier / 100));
        state.Overflow = 0;
        long progress = checked(team.Research.GetValueOrDefault(tech) + amount);
        long cost = CalculateCost(sim, team.Id, tech).Cost;
        team.Research[tech] = progress;
        if (progress < cost) return;
        state.Overflow = checked((long)((Int128)(progress - cost) * 100 / modifier));
        team.Research[tech] = 0;
        Discover(sim, player, team, tech);
        if (state.CurrentTarget == tech) state.PopQueue();
        team.Researching = null;
        sim.Events.Publish(new ResearchCompleted(team.Id, tech));
        SelectNext(sim, player, team, state);
        // Overflow is spent on the next contribution, not recursively this turn.
    }
    public void AddProgress(Simulation sim, int player, string tech, long beakers)
    {
        if (!CanResearch(sim, player, tech) || beakers <= 0) return;
        var team = sim.TeamOf(player);
        long cost = CalculateCost(sim, team.Id, tech).Cost;
        team.Research[tech] = (long)Int128.Min(cost, (Int128)team.Research.GetValueOrDefault(tech) + beakers);
        if (team.Research[tech] < cost) return;
        team.Research[tech] = 0;
        Discover(sim, player, team, tech);
        var state = Edit(sim, team);
        state.RemoveFromQueue(tech);
        if (team.Researching == tech) team.Researching = null;
        sim.Events.Publish(new ResearchCompleted(team.Id, tech));
        SelectNext(sim, player, team, state);
    }
    private void SelectNext(Simulation sim, int player, Team team, ResearchTeamState state)
    {
        if (team.Researching is { } active && CanSelect(sim, player, active)) return;
        team.Researching = null;
        while (state.HasQueue)
        {
            string id = state.Queue[0];
            if (CanSelect(sim, player, id)) { team.Researching = id; return; }
            if (!team.Techs.Contains(id)) return; // Retain an unmet prerequisite rather than silently dropping it.
            state.PopQueue();
        }
    }
    private static void Discover(Simulation sim, int player, Team team, string tech)
    {
        // A new technology changes what nearly every rule reads: a write beyond any narrow declaration.
        sim.WidenWriteWindow();
        var def = sim.Content.Get<TechDef>(tech);
        bool first = !sim.State.Teams.Any(t => t.Techs.Contains(tech));
        var state = Edit(sim, team);
        team.Techs.Add(tech);
        state.Completions[tech] = state.Completions.GetValueOrDefault(tech) + 1;
        if (first) state.FreeTechs += def.FirstFreeTechs;

        sim.Events.Publish(new TechDiscovered(team.Id, tech, ResearchCompletion: true));
        if (first && def.FirstFreeUnit is { } unit) GrantUnit(sim, player, unit);
    }

    private static void GrantUnit(Simulation sim, int player, string type)
    {
        var city = sim.State.Cities.Where(c => c.Owner == player).OrderBy(c => c.Id).FirstOrDefault();
        var tile = sim.State.PlayerById(player).StartingPlot;
        if (city is null && tile is null) return;
        sim.Rules().Units.Create(sim, player, type, city?.Position ?? sim.State.Grid.HexOf(tile!.Value));
    }
    private static RequirementResult Reject(string reason) => new(false, [new(null, reason)]);
    private static ResearchTeamState Read(Simulation sim, Team team) => team.Extensions.Get<ResearchTeamState>(sim.Content) ?? new();
    private static ResearchTeamState Edit(Simulation sim, Team team)
    {
        var state = Read(sim, team);
        team.Extensions.Set(sim.Content, state);
        return state;
    }
}

internal sealed class ResearchPhase(IResearchService research) : IPlayerTurnSystem
{
    public string Id => "research:progress";
    public int Order => TurnPhase.Research;
    public IReadOnlyList<string>? WriteDomains => ResearchStateDomains.ProgressOnly;
    public void Run(Simulation sim, int player)
    {
        if (GovernmentStatus.IsAnarchy(sim, player)) return;
        // Players without cities cannot accumulate the otherwise unconditional base research.
        bool hasCity = false;
        var cities = sim.State.Cities;
        for (int i = 0; i < cities.Count; i++)
            if (cities[i].Owner == player) { hasCity = true; break; }
        if (!hasCity) return;
        long commerce = sim.Rules().ResearchSource?.ResearchHundredths(sim, player) ?? 0;
        long baseRate = sim.Content.Get<RuleConstantsDef>().All.Single().Values.BaseResearchRate;
        research.Contribute(sim, player, Math.Max(0, baseRate + commerce / 100));
    }
    public void Run(Simulation sim) { foreach (var player in sim.State.Players.OrderBy(p => p.Id)) Run(sim, player.Id); }
}
