using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>What a civic does to how other leaders regard the player, added to the civic planner's score
/// (<see cref="CivicSubject"/>). A leader whose civic carries an <see cref="CivicDiplomacyDef.AttitudeChanges"/> entry
/// for this civic likes or dislikes a player running it; that attitude decides the deals the leader accepts, the
/// agreements it signs and whether it picks the player as a war target. Each point of it, from each computer leader
/// the player's team has met that still holds a city, is worth <see cref="PointsPerAttitude"/>, on the planner's
/// scale. Only the leaders that judge count: a human's attitude decides nothing.
/// <para>A civic's own entries and its <see cref="CivicDiplomacyDef.GlobalRelationsChange"/> are not priced. They change
/// how the player's own leader regards others, which steers its own diplomacy but gains or costs its empire
/// nothing.</para></summary>
internal sealed class DiplomacyCivicValuer : IAiValuer<CivicSubject>
{
    /// <summary>Points per point of attitude from one leader. Attitude tiers are 3 and 10 points wide, so −4 from one
    /// leader (about a tier) costs 20, more than the 15 a civic needs over another to be preferred.</summary>
    internal const int PointsPerAttitude = 5;

    public string Id => "ai:diplomacy_civic_valuer";

    public int Adjust(AiContext ctx, in CivicSubject subject)
    {
        long attitude = ctx.Derived("ai:diplomacy_civic_valuer:attitudes", () => Attitudes(ctx)).GetValueOrDefault(subject.Civic.Id);
        return (int)Math.Clamp(attitude * PointsPerAttitude, -AiValuation.Limit, AiValuation.Limit);
    }

    /// <summary>For each civic some judging leader has an opinion of, the sum of those leaders' attitude changes toward
    /// a player running it: the same for every civic weighed, so gathered once per state rather than once per civic.</summary>
    private static Dictionary<string, long> Attitudes(AiContext ctx)
    {
        var sim = ctx.Sim;
        var relations = sim.Rules().Relations;
        var owners = new HashSet<int>();
        foreach (var city in sim.State.Cities) owners.Add(city.Owner);
        var attitudes = new Dictionary<string, long>(StringComparer.Ordinal);
        foreach (var leader in sim.State.Players)
        {
            if (leader.Ai is null || leader.TeamId == ctx.Self.TeamId || !relations.HasMet(sim, ctx.Self.TeamId, leader.TeamId)
                || !owners.Contains(leader.Id)) continue;
            foreach (var held in leader.Civics.Values)
                if (sim.Content.Attachment<CivicDiplomacyDef>(held) is { } rules)
                    foreach (var (civic, effect) in rules.AttitudeChanges)
                        attitudes[civic] = attitudes.GetValueOrDefault(civic) + effect.Change;
        }
        return attitudes;
    }
}
