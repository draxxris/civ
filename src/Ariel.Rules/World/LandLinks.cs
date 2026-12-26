using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>Land a unit can walk from one tile to the next (no water, nothing impassable, no cliff between), and the
/// roads that join a nation's cities across it.</summary>
internal static class LandLinks
{
    /// <summary>Every tile walkable from <paramref name="start"/>, itself included.</summary>
    internal static HashSet<TileId> Region(Simulation sim, TileId start)
    {
        var region = new HashSet<TileId> { start };
        var frontier = new Queue<TileId>();
        frontier.Enqueue(start);
        while (frontier.TryDequeue(out var tile))
            foreach (var next in sim.State.Grid.Neighbors(tile))
                if (Step(sim, tile, next) && region.Add(next)) frontier.Enqueue(next);
        return region;
    }

    /// <summary>Lay the player's road from its first city to the rest, each time along the shortest walk from the roads
    /// laid so far to the nearest city not yet joined. A city no walk reaches stays unjoined. Each tile gets the best
    /// route the player knows, or before it knows any, the most basic road there is; a better route stays. The player's
    /// team learns the tiles, as trade only crosses land it has seen.</summary>
    internal static void Join(Simulation sim, int player, IReadOnlyList<TileId> cities)
    {
        if (cities.Count < 2) return;
        var basic = sim.Content.Get<S.BuildDef>().All.Where(b => b.RouteType is not null)
            .Select(b => sim.Content.Get<S.RouteDef>(b.RouteType!)).Where(r => !r.SeaTunnel)
            .OrderBy(r => r.Value).ThenBy(r => r.Id, StringComparer.Ordinal).FirstOrDefault();
        var network = new List<TileId> { cities[0] };
        var unjoined = cities.Skip(1).ToHashSet();
        while (unjoined.Count > 0)
        {
            var from = network.ToDictionary(t => t, t => t);
            var frontier = new Queue<TileId>(network);
            TileId? found = null;
            while (found is null && frontier.TryDequeue(out var tile))
                foreach (var next in sim.State.Grid.Neighbors(tile))
                {
                    if (!Step(sim, tile, next) || !from.TryAdd(next, tile)) continue;
                    if (unjoined.Contains(next)) { found = next; break; }
                    frontier.Enqueue(next);
                }
            if (found is not { } city) break;
            unjoined.Remove(city);
            for (var tile = city; from[tile] != tile; tile = from[tile]) network.Add(tile);
        }
        foreach (var tile in network)
        {
            if ((CityRoutes.Best(sim, player, tile) ?? basic) is not { } route) continue;
            var plot = sim.State.Plots[tile.Value];
            if (plot.Route is not { } current || sim.Content.Get<S.RouteDef>(current).Value < route.Value) plot.Route = route.Id;
            sim.Rules().Visibility.RevealPlot(sim, tile, sim.TeamOf(player).Id);
        }
    }

    private static bool Step(Simulation sim, TileId from, TileId to)
    {
        var plot = sim.State.Plots[to.Value];
        return !Geography.Water(sim.Content, plot) && !Geography.Impassable(sim.Content, plot) && !sim.State.HasCliff(from, to);
    }
}
