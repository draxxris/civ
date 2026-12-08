using Ariel.Game;

namespace Ariel.Rules.Cities;

/// <summary>Moves a team's members through the eras as it learns technologies (<see cref="EraStanding"/>). Recounted
/// from the team's technologies at each discovery, so technologies granted without a discovery event are counted at
/// the next one.</summary>
internal static class EraProgression
{
    internal static void Discovered(Simulation sim, TechDiscovered discovery)
    {
        var team = sim.State.TeamById(discovery.Team);
        var (era, next, permille) = EraStanding.Measure(sim, team);
        foreach (int member in team.Members)
        {
            var player = sim.State.PlayerById(member);
            var state = player.Extensions.Get<CityPlayerState>(sim.Content) ?? new();
            if (state.CurrentEra == era && state.NextEra == next && state.NextEraPermille == permille) continue;
            bool entered = (state.CurrentEra ?? sim.Settings.StartingEra) != era;
            state.CurrentEra = era;
            state.NextEra = next;
            state.NextEraPermille = permille;
            player.Extensions.Set(sim.Content, state);
            if (entered) sim.Events.Publish(new EraEntered(member, era));
        }
    }
}
