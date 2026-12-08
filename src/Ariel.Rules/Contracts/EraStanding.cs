using Ariel.Content.Schema;

namespace Ariel.Game;

/// <summary>A player's era. A team reaches an era in full once it knows <see cref="RuleConstants.EraTransitionPercent"/>
/// of that era's technologies; the full era names the player's era for discrete rules (city appearance, era
/// requirements, the AI's per-era handicap). Scaled era numbers instead slide from the full era towards the next one
/// by the share of that threshold the team has reached there.</summary>
public static class EraStanding
{
    /// <summary>The era the player has reached in full: the starting era until research moves it on.</summary>
    public static EraDef Current(Simulation sim, int player) => sim.Content.Get<EraDef>(CurrentId(sim, player));

    /// <summary>The id of the era the player has reached in full, for content that may hold no eras.</summary>
    public static string CurrentId(Simulation sim, int player) => State(sim, player)?.CurrentEra ?? sim.Settings.StartingEra;

    /// <summary>An era number for the player, slid from the full era's value towards the next era's by the progress
    /// into the next era. Rounds towards the full era's value, so a partial transition never overshoots.</summary>
    public static int Blend(Simulation sim, int player, Func<EraDef, int> value)
    {
        var state = State(sim, player);
        int now = value(sim.Content.Get<EraDef>(state?.CurrentEra ?? sim.Settings.StartingEra));
        if (state is not { NextEra: { } next, NextEraPermille: > 0 and var permille }) return now;
        return checked(now + (value(sim.Content.Get<EraDef>(next)) - now) * permille / 1000);
    }

    /// <summary>Measure a team's standing from the technologies it knows: the latest era with at least the transition
    /// share of its technologies known (never before the starting era), the era after it, and how far towards that
    /// era's threshold the team is, in thousandths below 1000. A transition share of zero or less moves on at the
    /// first technology of a later era. Eras order by start percent, then id.</summary>
    public static (string Era, string? Next, int NextPermille) Measure(Simulation sim, Team team)
    {
        var eras = sim.Content.Get<EraDef>().All.OrderBy(e => e.StartPercent).ThenBy(e => e.Id, StringComparer.Ordinal).ToArray();
        var index = new Dictionary<string, int>(eras.Length, StringComparer.Ordinal);
        for (int i = 0; i < eras.Length; i++) index[eras[i].Id] = i;
        var total = new int[eras.Length];
        var known = new int[eras.Length];
        foreach (var tech in sim.Content.Get<TechDef>().All)
        {
            if (tech.Era is not { } era || !index.TryGetValue(era, out int i)) continue;
            total[i]++;
            if (team.Techs.Contains(tech.Id)) known[i]++;
        }
        int percent = sim.Content.Get<RuleConstantsDef>().All.Single().Values.EraTransitionPercent;
        int full = Math.Max(0, index.GetValueOrDefault(sim.Settings.StartingEra, 0));
        for (int i = full + 1; i < eras.Length; i++)
            if (known[i] > 0 && (long)known[i] * 100 >= (long)percent * total[i]) full = i;
        int next = full + 1;
        if (next >= eras.Length) return (eras[full].Id, null, 0);
        int permille = percent <= 0 || total[next] == 0 ? 0
            : (int)Math.Min(999, (long)known[next] * 100 * 1000 / ((long)percent * total[next]));
        return (eras[full].Id, eras[next].Id, permille);
    }

    private static CityPlayerState? State(Simulation sim, int player) =>
        sim.State.PlayerById(player).Extensions.TryGet<CityPlayerState>(sim.Content);
}
