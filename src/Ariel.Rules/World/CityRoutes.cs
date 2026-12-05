using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>
/// A city's tile carries a route for free: the best land route its owner has researched, a real route for movement and
/// trade like one a worker builds. Researched means the owner may start a build that lays it (the build's requirements,
/// which name its tech, and it is not obsolete); the route's own resource requirements are ignored, so a city without
/// iron still has a railroad once its owner knows railroads. A city's route never goes down a grade, so a better route a
/// worker laid stays. The route is settled when a city is founded, captured or secedes, and on every city of a team that
/// discovers a tech.
/// </summary>
internal sealed class CityRoutes(VisibilityService visibility)
{
    internal void Founded(Simulation sim, CityFounded founded) => Settle(sim, [sim.State.CityById(founded.City)]);

    internal void ChangedHands(Simulation sim, int city)
    {
        if (sim.State.FindCity(city) is { } found) Settle(sim, [found]);
    }

    internal void Discovered(Simulation sim, TechDiscovered discovery) =>
        Settle(sim, sim.State.Cities.Where(c => sim.TeamOf(c.Owner).Id == discovery.Team).OrderBy(c => c.Id));

    /// <summary>Give each city's tile its owner's best route where that is better than the one there, then refresh
    /// sight once if any changed, so the owner sees the new route at once.</summary>
    private void Settle(Simulation sim, IEnumerable<City> cities)
    {
        bool changed = false;
        foreach (var city in cities)
        {
            var tile = sim.State.Grid.TileAt(city.Position);
            var plot = sim.State.Plots[tile.Value];
            if (Best(sim, city.Owner, tile) is not { } best) continue;
            if (plot.Route is { } current && sim.Content.Get<S.RouteDef>(current).Value >= best.Value) continue;
            sim.WidenWriteWindow();
            plot.Route = best.Id;
            changed = true;
        }
        if (changed) visibility.Recompute(sim);
    }

    /// <summary>The highest-value land route a build the player may start lays on this tile, ignoring the route's
    /// resource requirements; ties go to the lower id. Null before the player knows any route.</summary>
    internal static S.RouteDef? Best(Simulation sim, int player, TileId tile)
    {
        S.RouteDef? best = null;
        var context = new Ariel.Content.RequirementContext(sim, player, Plot: tile);
        foreach (var build in sim.Content.Get<S.BuildDef>().All)
        {
            if (build.RouteType is not { } id) continue;
            var route = sim.Content.Get<S.RouteDef>(id);
            if (route.SeaTunnel) continue;
            if (best is not null && (route.Value < best.Value
                || route.Value == best.Value && string.CompareOrdinal(route.Id, best.Id) >= 0)) continue;
            if (build.ObsoleteTech is { } obsolete && sim.KnowsTech(player, obsolete)) continue;
            if (!sim.Content.Requirements.Passes(build.Requirements, context)) continue;
            best = route;
        }
        return best;
    }
}
