using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using TechDef = Ariel.Content.Schema.TechDef;

namespace Ariel.Rules.Research;

internal static class ResearchCosts
{
    internal static ResearchCostResult Calculate(Simulation sim, int teamId, string tech)
    {
        var lines = new List<LedgerLine>();
        long cost = Team(sim, teamId).Price(tech, lines);
        return new(cost, new(lines));
    }

    /// <summary>The cost factors of <paramref name="teamId"/> that no technology changes, read once.</summary>
    internal static TeamCosts Team(Simulation sim, int teamId) => new(sim, sim.State.TeamById(teamId));

    /// <summary>What every technology costs one team at the current state. Only the base cost and the era's percent
    /// depend on the technology; the handicap, map, speed, start era, team size, team modifiers, revolution, timeline
    /// and faction percents are the team's, so they are read when this is made and applied to each technology in the
    /// same order, with the same truncation after each step, as <see cref="Calculate"/> applies them. Read-only and
    /// immutable after construction: a caller pricing many technologies at once may share it across threads, and must
    /// make a new one after any write.</summary>
    internal sealed class TeamCosts : IResearchCosts
    {
        private const string TimelineKey = "research:timeline_percent";
        private readonly ContentDb _content;
        private readonly long _globalPercent;
        /// <summary>The team's percents after the era's, in the order they apply.</summary>
        private readonly (string Key, long Percent)[] _steps;
        /// <summary>The lines the timeline percent explains itself with, written just before its step.</summary>
        private readonly LedgerLine[] _timeline;

        internal TeamCosts(Simulation sim, Team team)
        {
            _content = sim.Content;
            var handicap = sim.Content.Get<HandicapDef>(sim.Settings.Handicap);
            var constants = sim.Content.Get<RuleConstantsDef>().All.Single().Values;
            _globalPercent = Math.Max(0, 100L + constants.ResearchCostPercent);
            var steps = new List<(string, long)>(10)
            {
                ("research:handicap_percent", team.Members.Any(p => sim.State.PlayerById(p).Ai is null) ? handicap.ResearchPercent : handicap.AiResearchPercent),
                ("research:world_percent", sim.Content.Get<WorldSizeDef>(sim.Settings.WorldSize!).ResearchPercent),
                ("research:speed_percent", sim.Content.Get<GameSpeedDef>(sim.Settings.GameSpeed).ResearchPercent),
                ("research:start_era_percent", sim.Content.Get<EraDef>(sim.Settings.StartingEra).ResearchPercent),
                ("research:team_percent", Math.Max(0, 100L + (long)constants.ResearchExtraTeamMemberPercent * (team.Members.Count - 1))),
            };
            var modifiers = ModifierSink.Collect(new(sim, ModifierScope.Team, team.Members.Min, Team: team));
            steps.Add(("research:cost_percent", Math.Max(0, 100 + modifiers.Ledger.Total("research:cost_percent"))));
            if (!sim.IsOptionEnabled("foundation:gameoption_no_revolution"))
                steps.Add(("research:revolution_percent", constants.RevolutionResearchCostPercent));
            var timeline = new List<LedgerLine>();
            steps.Add((TimelineKey, ResearchTimeline.Percent(sim, team, timeline)));
            steps.Add(("research:barbarian_percent", BarbarianPercent(sim, team)));
            _steps = steps.ToArray();
            _timeline = timeline.ToArray();
        }

        public long Cost(string tech) => Price(tech, null);

        /// <summary>The technology's cost, writing the explanation to <paramref name="lines"/> when given.</summary>
        internal long Price(string tech, List<LedgerLine>? lines)
        {
            var definition = _content.Get<TechDef>(tech);
            long cost = definition.Cost;
            lines?.Add(new(tech, "research:base_cost", cost));
            Scale(ref cost, "research:global_percent", _globalPercent, lines);
            int eraModifier = _content.TryGet<EraDef>(definition.Era ?? "", out var era) ? era.TechCostModifier : 0;
            Scale(ref cost, "research:technology_era_percent", Math.Max(0, 100L + eraModifier), lines);
            // Preserve the native large-cost guard as well as each sequential truncation.
            int finalMultiplier = cost > int.MaxValue / 10000 ? 10000 : 1;
            cost /= finalMultiplier;
            foreach (var (key, percent) in _steps)
            {
                if (lines is not null && key == TimelineKey) lines.AddRange(_timeline);
                Scale(ref cost, key, percent, lines);
            }
            cost = Math.Max(1, checked(cost * finalMultiplier));
            lines?.Add(new(tech, "research:cost", cost));
            return cost;
        }

        private static void Scale(ref long cost, string key, long percent, List<LedgerLine>? lines)
        {
            if (percent < 0) throw new InvalidDataException("Research cost percentages must not be negative");
            cost = checked((long)((Int128)cost * percent / 100));
            if (lines is null) return;
            lines.Add(new("research:rules", key, percent));
            lines.Add(new("research:rules", key + ":cost", cost));
        }
    }

    /// <summary>What research costs a faction's team, from the faction's row: its percentage, or the highest one listed
    /// for a game option that is on. A team of nations pays the normal cost.</summary>
    private static int BarbarianPercent(Simulation sim, Team team)
    {
        int percent = 100;
        foreach (int member in team.Members)
        {
            if (PlayerRules.Faction(sim, member) is not { } faction) continue;
            int cost = faction.ResearchCostPercent;
            foreach (var option in faction.ResearchCostPercentWithOption)
                if (sim.IsOptionEnabled(option.Key)) cost = Math.Max(cost, option.Value);
            percent = Math.Max(percent, cost);
        }
        return percent;
    }

    internal static int RateModifier(Simulation sim, Team team, string tech)
    {
        return ResearchDiffusion.RateModifier(sim, team, tech);
    }
}
