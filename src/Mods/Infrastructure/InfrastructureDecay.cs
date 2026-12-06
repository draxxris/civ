using Ariel.Game;

namespace Ariel.Mods.Infrastructure;

/// <summary>A player's routes and defensive works fell into disrepair because the treasury could not keep them up.</summary>
public sealed record InfrastructureDecayed(int Player, IReadOnlyList<TileId> Routes, IReadOnlyList<TileId> Improvements) : DomainEvent;

/// <summary>When a player ends a turn in debt, puts upkept routes and works into disrepair until net gold is no longer
/// negative, least useful first (<see cref="IDeficitRelief"/>, asked before Economy disbands any unit). What decays stays
/// built and costs nothing until a worker repairs it.
/// <para>The order, by tier:</para>
/// <list type="number">
/// <item>Routes on no path the network needs: each group of connected cities keeps one shortest-path tree from its
/// first city to its other cities and to the player's resource plots on the network. Dearest first, then farthest from
/// a city, then by tile.</item>
/// <item>Defensive works, dearest first, then farthest from a city.</item>
/// <item>Resource spurs, then city links: a whole branch at a time (the stretch of tree only that target needs), so a
/// cut never leaves the rest of a severed road charged. The tree is rebuilt after each branch.</item>
/// </list></summary>
internal sealed class InfrastructureDecay : IDeficitRelief
{
    public bool Relieve(Simulation sim, int player, int strikeTurns)
    {
        long net = sim.Rules().Economy.Calculate(sim, player).NetGold;
        if (net >= 0) return false;
        int scale = InfrastructureUpkeep.Scale(sim, player);
        if (scale <= 0) return false;
        // The charge is in hundredths before scaling; shed until the scaled saving covers the deficit.
        long need = -net * 100 * 100;
        var routes = new List<TileId>();
        var works = new List<TileId>();
        sim.WidenWriteWindow();
        while (need > 0)
        {
            var network = new Network(sim, player);
            foreach (var (tile, part) in Loose(sim, network))
            {
                need -= Decay(sim, tile, part, part == PlotPart.Route ? routes : works) * scale;
                if (need <= 0) break;
            }
            if (need <= 0) need = Confirm(sim, player);
            if (need <= 0) break;
            // Only what the network needs is left: one branch, then the tree again.
            var branch = network.Branch();
            if (branch is null) break;
            foreach (var tile in branch) need -= Decay(sim, tile, PlotPart.Route, routes) * scale;
            if (need <= 0) need = Confirm(sim, player);
        }
        if (routes.Count == 0 && works.Count == 0) return false;
        sim.Rules().Visibility.Recompute(sim);
        sim.Events.Publish(new InfrastructureDecayed(player, routes, works));
        return true;
    }

    /// <summary>What still has to be shed once the estimate says enough: nothing when net gold is no longer negative,
    /// else a token amount, since rounding the empire's total down can leave a gold short.</summary>
    private static long Confirm(Simulation sim, int player) => sim.Rules().Economy.Calculate(sim, player).NetGold >= 0 ? 0 : 1;

    /// <summary>The first two tiers in order: routes the network does not need, then defensive works; dearest first, then
    /// farthest from a city, then by tile.</summary>
    private static IEnumerable<(TileId, PlotPart)> Loose(Simulation sim, Network network)
    {
        long RoutePrice(TileId t) => InfrastructureUpkeep.RoutePrice(sim, sim.State.Plots[t.Value].Route, sim.State.Plots[t.Value].Disrepair);
        long WorkPrice(TileId t) => InfrastructureUpkeep.ImprovementPrice(sim, sim.State.Plots[t.Value].Improvement, sim.State.Plots[t.Value].Disrepair);
        foreach (var tile in Order(network, network.Charged.Where(t => !network.Needed(t)), RoutePrice)) yield return (tile, PlotPart.Route);
        foreach (var tile in Order(network, network.Works, WorkPrice)) yield return (tile, PlotPart.Improvement);
    }

    private static List<TileId> Order(Network network, IEnumerable<TileId> tiles, Func<TileId, long> price) =>
        tiles.OrderByDescending(price).ThenByDescending(network.CityDistance).ThenBy(t => t.Value).ToList();

    private static long Decay(Simulation sim, TileId tile, PlotPart part, List<TileId> into)
    {
        var plot = sim.State.Plots[tile.Value];
        long price = part == PlotPart.Route
            ? InfrastructureUpkeep.RoutePrice(sim, plot.Route, plot.Disrepair)
            : InfrastructureUpkeep.ImprovementPrice(sim, plot.Improvement, plot.Disrepair);
        plot.Disrepair |= part.Disrepair();
        into.Add(tile);
        return price;
    }

    /// <summary>A player's working network as it stands: the plots whose upkeep could be shed and the shortest-path
    /// trees that connect the player's cities to each other and to their resources.</summary>
    private sealed class Network
    {
        private readonly Simulation _sim;
        private readonly int _player;
        private readonly List<City> _cities;
        /// <summary>Per tree target (a city or a resource plot), its path back to its tree's root, and whether it is a city.</summary>
        private readonly List<(TileId Target, bool City, List<TileId> Path)> _branches = new();
        private readonly Dictionary<TileId, int> _uses = new();
        public List<TileId> Charged { get; } = new();
        public List<TileId> Works { get; } = new();

        public Network(Simulation sim, int player)
        {
            _sim = sim;
            _player = player;
            _cities = sim.State.Cities.Where(c => c.Owner == player).OrderBy(c => c.Id).ToList();
            foreach (var tile in sim.State.Grid.Tiles)
            {
                var plot = sim.State.Plots[tile.Value];
                if (plot.Owner != player || !InfrastructureUpkeep.Charged(sim, tile)) continue;
                if (InfrastructureUpkeep.RoutePrice(sim, plot.Route, plot.Disrepair) > 0) Charged.Add(tile);
                if (InfrastructureUpkeep.ImprovementPrice(sim, plot.Improvement, plot.Disrepair) > 0) Works.Add(tile);
            }
            if (Charged.Count > 0) BuildTrees();
        }

        public bool Needed(TileId tile) => _uses.ContainsKey(tile);

        public int CityDistance(TileId tile)
        {
            var grid = _sim.State.Grid;
            return _cities.Count == 0 ? 0 : _cities.Min(c => grid.Distance(tile, grid.TileAt(c.Position)));
        }

        /// <summary>The charged plots only one branch needs, of the branch to shed next: a resource spur before a city
        /// link, the dearest stretch first, ties to the lowest target tile.</summary>
        public List<TileId>? Branch()
        {
            List<TileId>? best = null;
            (bool City, long Price, int Target) bestKey = default;
            foreach (var (target, city, path) in _branches)
            {
                var own = path.Where(t => _uses[t] == 1 && Charged.Contains(t)).ToList();
                if (own.Count == 0) continue;
                long price = own.Sum(t => InfrastructureUpkeep.RoutePrice(_sim, _sim.State.Plots[t.Value].Route, _sim.State.Plots[t.Value].Disrepair));
                var key = (city, price, target.Value);
                if (best is null || Better(key, bestKey)) { best = own; bestKey = key; }
            }
            if (best is not null) return best;
            // Every needed plot is shared between branches (two targets on one road): the dearest alone.
            var shared = Charged.Where(Needed).OrderByDescending(t => InfrastructureUpkeep.RoutePrice(_sim, _sim.State.Plots[t.Value].Route,
                _sim.State.Plots[t.Value].Disrepair)).ThenBy(t => t.Value).Take(1).ToList();
            return shared.Count > 0 ? shared : null;
        }

        private static bool Better((bool City, long Price, int Target) a, (bool City, long Price, int Target) b) =>
            a.City != b.City ? !a.City : a.Price != b.Price ? a.Price > b.Price : a.Target < b.Target;

        /// <summary>One breadth-first tree per group of connected cities, from its lowest-id city, through plots with a
        /// working route and city plots, neighbours in tile order. Every other city and every resource plot of the player
        /// the tree reaches is a target; its path marks the plots it uses.</summary>
        private void BuildTrees()
        {
            var grid = _sim.State.Grid;
            var reached = new HashSet<TileId>();
            foreach (var root in _cities)
            {
                var start = grid.TileAt(root.Position);
                if (reached.Contains(start)) continue;
                var parent = new Dictionary<TileId, TileId> { [start] = start };
                var queue = new Queue<TileId>();
                queue.Enqueue(start);
                while (queue.Count > 0)
                {
                    var tile = queue.Dequeue();
                    reached.Add(tile);
                    var next = new List<TileId>();
                    foreach (var neighbour in grid.Neighbors(tile)) next.Add(neighbour);
                    next.Sort((a, b) => a.Value.CompareTo(b.Value));
                    foreach (var neighbour in next)
                    {
                        if (parent.ContainsKey(neighbour) || !Passable(neighbour)) continue;
                        parent[neighbour] = tile;
                        queue.Enqueue(neighbour);
                    }
                }
                foreach (var (tile, _) in parent.OrderBy(p => p.Key.Value))
                {
                    if (tile == start) continue;
                    bool city = _sim.State.CityAt(grid.HexOf(tile)) is { } c && c.Owner == _player;
                    var plot = _sim.State.Plots[tile.Value];
                    if (!city && (plot.Bonus is null || plot.Owner != _player)) continue;
                    var path = new List<TileId>();
                    for (var at = tile; at != start; at = parent[at]) path.Add(at);
                    foreach (var step in path) _uses[step] = _uses.GetValueOrDefault(step) + 1;
                    _branches.Add((tile, city, path));
                }
            }
        }

        private bool Passable(TileId tile) =>
            _sim.State.Plots[tile.Value].ActiveRoute is not null || _sim.State.CityAt(_sim.State.Grid.HexOf(tile)) is not null;
    }
}
