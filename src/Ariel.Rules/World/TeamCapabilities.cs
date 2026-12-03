using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>Whether a player's team knows a technology that grants a capability (passing peaks, carrying or ignoring
/// irrigation). Plot yields and worker checks ask it for every plot they weigh, so it walks the team's technologies
/// without building a closure; callers pass a static lambda.</summary>
internal static class TeamCapabilities
{
    internal static bool Any(Simulation sim, int player, Func<S.TechDef, bool> capability)
    {
        foreach (var id in sim.TeamOf(player).Techs)
            if (capability(sim.Content.Get<S.TechDef>(id))) return true;
        return false;
    }
}
