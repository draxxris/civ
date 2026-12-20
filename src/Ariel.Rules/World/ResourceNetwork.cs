using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>Plot group connectivity. Recomputed per query outside kernel work, so host edits of techs, routes and
/// ownership never leave stale caches; inside a read epoch, where nothing can change, a city's counts are kept per
/// thread, and inside kernel work a city's counts and reached plots are kept until something the flood reads is written
/// (<see cref="ConnectedCounts"/>, <see cref="ConnectedTiles"/>).</summary>
internal sealed class ResourceNetwork : IResourceNetwork, ICityConnectionService
{
    public int ConnectedCount(Simulation sim, int player, int city, string bonus) => ConnectedCounts(sim, player, city).GetValueOrDefault(bonus);
    /// <summary>Inside a read epoch (<see cref="Simulation.OpenReadEpoch"/>) the state cannot change, so a thread keeps
    /// the epoch's answers: an AI segment asks the same city again for every view, eligibility check and exporter's
    /// city group. Across epochs, threads and writes the player's whole layout is also kept
    /// (<see cref="KeptQuery{TKey,TValue}"/>) until something the flood reads is written: a city's production choice, a
    /// citizen reassignment or a plain unit move leaves it standing. Every city's counts go stale together, and each
    /// building calculation asks its city's again, so the layout answers all of the player's cities with one flood per
    /// network (<see cref="Layout"/>). Where nothing would be kept (outside kernel work, or while a window writes what
    /// the flood reads) the city alone is flooded.</summary>
    public IReadOnlyDictionary<string, int> ConnectedCounts(Simulation sim, int player, int city) =>
        _counts.GetOrAdd(sim, (player, city), this, static (sim, key, network) => network._layouts.Keeps(sim)
            ? network._layouts.Get(sim, key.Player, () => Layout.Of(sim, key.Player)).Counts(key.City)
            : ConnectedCountsUncached(sim, key.Player, key.City));
    private readonly ReadEpochMemo<(int Player, int City), IReadOnlyDictionary<string, int>> _counts = new();
    private readonly KeptQuery<int, Layout> _layouts = new("world:connected_counts", new FloodReader(), Layout.Equality);

    /// <summary>A player's cities in id order, split into networks as <see cref="Groups"/> splits them, with each city's
    /// connected counts. The layout floods once per network, from its first city in id order, and every city that flood
    /// reaches joins it. The network's edges are symmetric (routes, water and city nodes are properties of one plot, and
    /// river edges are mirrored on both plots: the "Network Floods" note under Pass 17 in docs/OPTIMIZE.md), so a flood
    /// from any member reaches exactly the plots the first member's did, and the members share its counts.
    /// <see cref="Simulation.VerifyWrites"/> floods every member as well, and throws when its own flood counts
    /// differently.</summary>
    private sealed class Layout
    {
        private static readonly IReadOnlyDictionary<string, int> None = new SortedDictionary<string, int>(StringComparer.Ordinal);
        private readonly int[] _cities;
        private readonly IReadOnlyDictionary<string, int>[] _counts;
        private readonly int[] _leaders;

        private Layout(int[] cities, IReadOnlyDictionary<string, int>[] counts, IReadOnlyList<IReadOnlyList<int>> groups)
        {
            _cities = cities; _counts = counts; Groups = groups;
            _leaders = new int[cities.Length];
            foreach (var group in groups)
                foreach (var member in group) _leaders[Array.BinarySearch(cities, member)] = group[0];
        }

        /// <summary>The player's cities grouped by network, each group in id order and led by its first city.</summary>
        public IReadOnlyList<IReadOnlyList<int>> Groups { get; }

        /// <summary>The city's counts; none for a city the player does not own.</summary>
        public IReadOnlyDictionary<string, int> Counts(int city)
        {
            int index = Array.BinarySearch(_cities, city);
            return index >= 0 ? _counts[index] : None;
        }

        /// <summary>The first city of the city's network, whose flood reaches exactly the plots the city's own does;
        /// null for a city the player does not own.</summary>
        public int? Leader(int city)
        {
            int index = Array.BinarySearch(_cities, city);
            return index >= 0 ? _leaders[index] : null;
        }

        public static Layout Of(Simulation sim, int player)
        {
            var owned = sim.State.Cities.Where(c => c.Owner == player).OrderBy(c => c.Id).ToArray();
            var counts = new IReadOnlyDictionary<string, int>[owned.Length];
            var groups = new List<IReadOnlyList<int>>();
            // Foreign plots can carry the network, but ConnectedBonus only counts owned sources.
            bool sources = sim.State.Plots.Any(p => p.Owner == player && p.Bonus is not null);
            for (int i = 0; i < owned.Length; i++)
            {
                if (counts[i] is not null) continue;
                var group = new List<int> { owned[i].Id };
                groups.Add(group);
                using var search = Reach(sim, player, owned[i]);
                var found = sources ? Count(sim, player, search) : None;
                counts[i] = found;
                for (int j = i + 1; j < owned.Length; j++)
                {
                    if (counts[j] is not null || !search.Seen[sim.State.Grid.TileAt(owned[j].Position).Value]) continue;
                    counts[j] = found;
                    group.Add(owned[j].Id);
                }
            }
            if (sim.VerifyWrites && sources)
                foreach (var group in groups)
                    for (int k = 1; k < group.Count; k++)
                        if (!Equality.Counts.Equals(counts[Array.FindIndex(owned, c => c.Id == group[k])], ConnectedCountsUncached(sim, player, group[k])))
                            throw new InvalidOperationException($"City {group[k]} counts its own network's resources differently from "
                                + $"city {group[0]}, whose network reaches it, for player {player} on turn {sim.State.Turn}: the "
                                + "network's edges are not symmetric.");
            return new Layout(owned.Select(c => c.Id).ToArray(), counts, groups);
        }

        /// <summary>The same cities, groups and counts, for verifying a kept layout.</summary>
        public static readonly LayoutEquality Equality = new();

        internal sealed class LayoutEquality : IEqualityComparer<Layout>
        {
            public readonly IEqualityComparer<IReadOnlyDictionary<string, int>> Counts = KeptAnswerEquality.Dictionary<string, int>();
            public bool Equals(Layout? x, Layout? y)
            {
                if (ReferenceEquals(x, y)) return true;
                if (x is null || y is null || !x._cities.AsSpan().SequenceEqual(y._cities) || x.Groups.Count != y.Groups.Count) return false;
                for (int i = 0; i < x.Groups.Count; i++)
                    if (!x.Groups[i].SequenceEqual(y.Groups[i])) return false;
                for (int i = 0; i < x._counts.Length; i++)
                    if (!Counts.Equals(x._counts[i], y._counts[i])) return false;
                return true;
            }
            public int GetHashCode(Layout obj) => obj._cities.Length;
        }
    }
    /// <summary>What the flood reads: plots' owners, terrain, routes, rivers, improvements, resources and which teams
    /// revealed them, cities' places and owners, techs, wars, and units only through naval blockades. It reads none of
    /// <see cref="CityStateDomains.NeverReadByBuildings"/> (owners only through plot culture's threshold, blockading
    /// units only through the units domain's), the same promise building effects make for the counts they ask.</summary>
    private sealed class FloodReader : IStateReader
    {
        public IReadOnlyList<string>? UnreadDomains(ContentDb content) => CityStateDomains.NeverReadByBuildings;
    }
    private static IReadOnlyDictionary<string, int> ConnectedCountsUncached(Simulation sim, int player, int city)
    {
        var target = sim.State.FindCity(city);
        if (target is null || target.Owner != player) return new SortedDictionary<string, int>(StringComparer.Ordinal);
        // Foreign plots can carry the network, but ConnectedBonus only counts owned sources.
        if (!sim.State.Plots.Any(p => p.Owner == player && p.Bonus is not null)) return new SortedDictionary<string, int>(StringComparer.Ordinal);
        using var search = Reach(sim, player, target);
        return Count(sim, player, search);
    }
    /// <summary>The player's connected copies among the plots a flood reached.</summary>
    private static SortedDictionary<string, int> Count(Simulation sim, int player, Search search)
    {
        var counts = new SortedDictionary<string, int>(StringComparer.Ordinal);
        foreach (var tile in search.Tiles)
            if (sim.State.Plots[tile.Value].Bonus is { } bonus && ConnectedBonus(sim, player, tile, bonus))
                counts[bonus] = counts.GetValueOrDefault(bonus) + 1;
        return counts;
    }
    public bool Connected(Simulation sim, int firstCity, int secondCity)
    {
        var first = sim.State.CityById(firstCity);
        var second = sim.State.CityById(secondCity);
        if (sim.TeamOf(first.Owner).Wars.Contains(sim.TeamOf(second.Owner).Id)) return false;
        // The kept flood from the first city is exactly the set such a flood reaches.
        return ConnectedTiles(sim, first.Owner, first.Id).Contains(sim.State.Grid.TileAt(second.Position));
    }
    /// <summary>One flood from <paramref name="city"/> answers every other city, exactly as <see cref="Connected"/>
    /// from it would: the flood depends only on the first city.</summary>
    public bool[] ConnectedFrom(Simulation sim, int city, IReadOnlyList<int> others)
    {
        var first = sim.State.CityById(city);
        var wars = sim.TeamOf(first.Owner).Wars;
        var result = new bool[others.Count];
        using var search = Reach(sim, first.Owner, first);
        for (int i = 0; i < result.Length; i++)
        {
            var second = sim.State.CityById(others[i]);
            result[i] = !wars.Contains(sim.TeamOf(second.Owner).Id) && search.Seen[sim.State.Grid.TileAt(second.Position).Value];
        }
        return result;
    }
    /// <summary>The player's layout, kept with the connected counts, is exactly <see cref="Groups"/> of the player's
    /// cities in id order. Where it would not be kept, the cities are grouped afresh.</summary>
    public IReadOnlyList<IReadOnlyList<int>> PlayerGroups(Simulation sim, int player) => _layouts.Keeps(sim)
        ? _layouts.Get(sim, player, () => Layout.Of(sim, player)).Groups
        : Groups(sim, sim.State.Cities.Where(c => c.Owner == player).OrderBy(c => c.Id).Select(c => c.Id).ToArray());
    /// <summary>Each group's first member is the first city no earlier group reached, so one flood from it decides
    /// every later city still without a group, exactly as <see cref="Connected"/> from it would.</summary>
    public IReadOnlyList<IReadOnlyList<int>> Groups(Simulation sim, IReadOnlyList<int> cities)
    {
        var groups = new List<IReadOnlyList<int>>();
        var members = cities.Select(sim.State.CityById).ToArray();
        var grouped = new bool[members.Length];
        for (int i = 0; i < members.Length; i++)
        {
            if (grouped[i]) continue;
            var first = members[i];
            var group = new List<int> { first.Id };
            grouped[i] = true;
            groups.Add(group);
            var wars = sim.TeamOf(first.Owner).Wars;
            using var search = Reach(sim, first.Owner, first);
            for (int j = i + 1; j < members.Length; j++)
            {
                if (grouped[j] || wars.Contains(sim.TeamOf(members[j].Owner).Id)
                    || !search.Seen[sim.State.Grid.TileAt(members[j].Position).Value]) continue;
                grouped[j] = true;
                group.Add(members[j].Id);
            }
        }
        return groups;
    }
    /// <summary>The plots the city's network reaches, kept as <see cref="ConnectedCounts"/> is: vicinity resources ask it
    /// for every candidate building that needs one. Where answers are kept, the cities of one network share the flood
    /// of its first city (<see cref="Layout.Leader"/>), which reaches exactly the plots each member's own would, as the
    /// counts do; <see cref="Simulation.VerifyWrites"/> floods the member as well and throws on a difference.</summary>
    public IReadOnlySet<TileId> ConnectedTiles(Simulation sim, int player, int city)
    {
        if (!_layouts.Keeps(sim) || _layouts.Get(sim, player, () => Layout.Of(sim, player)).Leader(city) is not { } leader || leader == city)
            return _tiles.Get(sim, (player, city), () => ConnectedTilesUncached(sim, player, city));
        var tiles = _tiles.Get(sim, (player, leader), () => ConnectedTilesUncached(sim, player, leader));
        if (sim.VerifyWrites && !tiles.SetEquals(ConnectedTilesUncached(sim, player, city)))
            throw new InvalidOperationException($"City {city} reaches other plots than city {leader}, whose network reaches it, "
                + $"for player {player} on turn {sim.State.Turn}: the network's edges are not symmetric.");
        return tiles;
    }
    private readonly KeptQuery<(int Player, int City), IReadOnlySet<TileId>> _tiles =
        new("world:connected_tiles", new FloodReader(), KeptAnswerEquality.Set<TileId>());
    private static IReadOnlySet<TileId> ConnectedTilesUncached(Simulation sim, int player, int city)
    {
        var target = sim.State.FindCity(city);
        if (target is null || target.Owner != player) return new HashSet<TileId>();
        using var search = Reach(sim, player, target);
        return search.Tiles.ToHashSet();
    }
    public bool IsTileBlockaded(Simulation sim, TileId tile, int team) =>
        sim.Content.Services.Get<INavalBlockadeService>().Any(s => s.IsBlockaded(sim, tile, team));
    public bool IsCityBlockaded(Simulation sim, int city)
    {
        var target = sim.State.CityById(city);
        return sim.State.Grid.Neighbors(sim.State.Grid.TileAt(target.Position))
            .Any(t => IsTileBlockaded(sim, t, sim.TeamOf(target.Owner).Id));
    }
    /// <summary>Flood the network from a city. The result borrows this thread's buffers: dispose it before the next
    /// search on the thread, which every caller does by reading it at once.</summary>
    private static Search Reach(Simulation sim, int player, City target)
    {
        var search = Search.Begin(sim, player);
        var start = sim.State.Grid.TileAt(target.Position);
        if (search.ModeOf(start.Value) == NetworkMode.None) return search;
        var queue = search.Queue;
        queue.Enqueue(start);
        search.Seen[start.Value] = true;
        while (queue.TryDequeue(out var tile))
        {
            search.Tiles.Add(tile);
            foreach (var neighbor in sim.State.Grid.Neighbors(tile))
            {
                if (search.Seen[neighbor.Value] || !Edge(sim, tile, neighbor, search)) continue;
                search.Seen[neighbor.Value] = true;
                queue.Enqueue(neighbor);
            }
        }
        return search;
    }
    [Flags] private enum NetworkMode : byte { None = 0, Route = 1, River = 2, Water = 4, City = 8, Resolved = 0x80 }
    /// <summary>One network search: plot modes, resolved on first use so a search only pays for the plots it reaches,
    /// and the tiles reached in breadth-first order. Searches run thousands of times a turn, so each thread keeps one
    /// set of map-sized buffers and reuses it; a search started while another is open on the thread gets its own.</summary>
    private sealed class Search : IDisposable
    {
        [ThreadStatic] private static Search? _spare;
        private Simulation _sim = null!;
        private int _player;
        private bool _river, _open;
        private readonly HashSet<string> _terrainTrade = new(StringComparer.Ordinal);
        private IReadOnlySet<TileId>[] _blockaded = [];
        private NetworkMode[] _modes = [];
        /// <summary>Tiles the flood has queued or reached.</summary>
        public bool[] Seen { get; private set; } = [];
        public Queue<TileId> Queue { get; } = new();
        /// <summary>Reached tiles, nearest first.</summary>
        public List<TileId> Tiles { get; } = new();

        public static Search Begin(Simulation sim, int player)
        {
            var search = _spare is { _open: false } spare ? spare : new Search();
            _spare ??= search;
            search.Reset(sim, player);
            return search;
        }

        private void Reset(Simulation sim, int player)
        {
            _sim = sim; _player = player; _open = true;
            _river = false;
            _terrainTrade.Clear();
            foreach (var id in sim.TeamOf(player).Techs)
            {
                var tech = sim.Content.Get<S.TechDef>(id);
                _river |= tech.RiverTrade;
                foreach (var (terrain, trades) in tech.TradeTerrains) if (trades) _terrainTrade.Add(terrain);
            }
            // Resolve blockades once for the whole query instead of scanning every unit for every plot.
            int team = sim.TeamOf(player).Id;
            var blockades = sim.Content.Services.Get<INavalBlockadeService>();
            if (_blockaded.Length != blockades.Count) _blockaded = new IReadOnlySet<TileId>[blockades.Count];
            for (int i = 0; i < blockades.Count; i++) _blockaded[i] = blockades[i].BlockadedTiles(sim, team);
            int count = sim.State.Grid.Count;
            if (_modes.Length != count) { _modes = new NetworkMode[count]; Seen = new bool[count]; }
            else { Array.Clear(_modes); Array.Clear(Seen); }
            Queue.Clear();
            Tiles.Clear();
        }

        public NetworkMode ModeOf(int tile)
        {
            var mode = _modes[tile];
            if (mode != NetworkMode.None) return mode & ~NetworkMode.Resolved;
            mode = Mode(_sim, _player, new TileId(tile), _river, _terrainTrade, _blockaded);
            _modes[tile] = mode | NetworkMode.Resolved;
            return mode;
        }

        public void Dispose()
        {
            _open = false;
            _sim = null!; // A parked search must not keep a finished simulation fork alive.
            Array.Clear(_blockaded);
        }
    }
    private static NetworkMode Mode(Simulation sim, int player, TileId tile, bool river, HashSet<string> terrains,
        IReadOnlySet<TileId>[] blockaded)
    {
        var plot = sim.State.Plots[tile.Value];
        foreach (var blockade in blockaded) if (blockade.Contains(tile)) return NetworkMode.None;
        if (!Access(sim, player, tile, plot) || Geography.Impassable(sim.Content, plot))
            return NetworkMode.None;

        if (Geography.Water(sim.Content, plot)) return terrains.Contains(plot.Terrain) || plot.Owner == player ? NetworkMode.Water : NetworkMode.None;
        var mode = NetworkMode.None;
        if (plot.ActiveRoute is not null) mode |= NetworkMode.Route;
        if (river && plot.RiverEdges != 0) mode |= NetworkMode.River;
        if (CityNode(sim, player, tile, peacefulForeign: true)) mode |= NetworkMode.City;
        return mode;
    }
    private static bool Access(Simulation sim, int player, TileId tile, Plot plot)
    {
        if (plot.Owner is { } owner) return sim.TeamOf(owner).Id == sim.TeamOf(player).Id
            || (!sim.TeamOf(player).Wars.Contains(sim.TeamOf(owner).Id)
            && plot.Revealed.Contains(sim.State.PlayerById(player).TeamId));
        return plot.Revealed.Contains(sim.State.PlayerById(player).TeamId);
    }

    private static bool Edge(Simulation sim, TileId from, TileId to, Search search)
    {
        var a = search.ModeOf(from.Value); var b = search.ModeOf(to.Value);
        if (a == NetworkMode.None || b == NetworkMode.None) return false;
        if (((a & b) & (NetworkMode.Route | NetworkMode.Water)) != 0) return true;
        if (a.HasFlag(NetworkMode.City) || b.HasFlag(NetworkMode.City)) return true;
        return RiverEdge(sim, from, to, a, b);
    }
    private static bool RiverEdge(Simulation sim, TileId from, TileId to, NetworkMode a, NetworkMode b)
    {
        if (((a | b) & NetworkMode.River) == 0) return false;
        if ((a & (NetworkMode.River | NetworkMode.Water)) == 0 || (b & (NetworkMode.River | NetworkMode.Water)) == 0) return false;
        int direction = 0;
        while (sim.State.Grid.Neighbor(from, direction) != to) direction++;
        int fromEdges = sim.State.Plots[from.Value].RiverEdges, toEdges = sim.State.Plots[to.Value].RiverEdges;
        // Same river corridor: the shared edge, or an edge meeting it at either shared vertex.
        return (fromEdges & (1 << direction)) != 0
            || (fromEdges & ((1 << ((direction + 1) % 6)) | (1 << ((direction + 5) % 6)))) != 0
            || (toEdges & ((1 << ((direction + 2) % 6)) | (1 << ((direction + 4) % 6)))) != 0;
    }
    private static bool CityNode(Simulation sim, int player, TileId tile, bool peacefulForeign = false)
    {
        if (sim.State.CityAt(sim.State.Grid.HexOf(tile)) is { } city) return sim.TeamOf(city.Owner).Id == sim.TeamOf(player).Id
            || (peacefulForeign && !sim.TeamOf(player).Wars.Contains(sim.TeamOf(city.Owner).Id));
        var plot = sim.State.Plots[tile.Value];
        return plot.Owner == player && plot.ActiveImprovement is { } id && sim.Content.Get<S.ImprovementDef>(id).ActsAsCity;
    }
    private static bool ConnectedBonus(Simulation sim, int player, TileId tile, string id)
    {
        var plot = sim.State.Plots[tile.Value];
        // Most resource tiles a flood passes are other players'; their owner settles them before any content lookup.
        if (plot.Owner != player || plot.Bonus != id) return false;
        var bonus = PlotYieldService.RevealedBonus(sim, player, plot);
        return bonus is not null && Collection(sim, player, tile, plot, bonus) is null;
    }
    /// <summary>The first rule that keeps a revealed resource from being collected for the player's network, or null
    /// when it is collected: the count and <see cref="Link"/> both ask this, so the reason shown is the rule applied.</summary>
    private static ResourceLinkState? Collection(Simulation sim, int player, TileId tile, Plot plot, S.BonusDef bonus)
    {
        if (plot.Owner != player) return ResourceLinkState.OutsideBorders;
        if (bonus.TradeTech is { } tech && !sim.KnowsTech(player, tech)) return ResourceLinkState.NeedsTech;
        if (CityNode(sim, player, tile)) return null;
        if (plot.ActiveImprovement is { } active && Collects(sim, active, bonus.Id)) return null;
        return plot.Improvement is { } idle && Collects(sim, idle, bonus.Id) ? ResourceLinkState.ImprovementInactive : ResourceLinkState.NeedsImprovement;
    }
    private static bool Collects(Simulation sim, string improvement, string bonus) =>
        sim.Content.Get<S.ImprovementDef>(improvement).BonusEffects.GetValueOrDefault(bonus)?.Connects == true;

    /// <summary>The improvements that would collect the resource, narrowed to those a build the player's technologies
    /// allow lays down, unless it can lay none of them yet: then all of them, so the player learns what to aim for.</summary>
    private static IReadOnlyList<string> Collectors(Simulation sim, int player, string bonus)
    {
        var all = sim.Content.Get<S.ImprovementDef>().All.Where(i => Collects(sim, i.Id, bonus)).Select(i => i.Id).Order(StringComparer.Ordinal).ToList();
        var context = new RequirementContext(sim, player);
        var buildable = all.Where(id => sim.Content.Get<S.BuildDef>().All
            .Any(b => b.ImprovementType == id && sim.Content.Requirements.PassesKind(b.Requirements, context, "tech"))).ToList();
        return buildable.Count > 0 ? buildable : all;
    }

    public ResourceLink? Link(Simulation sim, int player, TileId tile)
    {
        var plot = sim.State.Plots[tile.Value];
        if (plot.Bonus is null || PlotYieldService.RevealedBonus(sim, player, plot) is not { } bonus) return null;
        switch (Collection(sim, player, tile, plot, bonus))
        {
            case ResourceLinkState.NeedsTech: return new(ResourceLinkState.NeedsTech, Tech: bonus.TradeTech);
            case ResourceLinkState.ImprovementInactive: return new(ResourceLinkState.ImprovementInactive, Improvements: [plot.Improvement!]);
            case ResourceLinkState.NeedsImprovement:
                return new(ResourceLinkState.NeedsImprovement, Improvements: Collectors(sim, player, bonus.Id));
            case { } other: return new(other);
        }
        // Cities of one network share its flood, so each network is flooded once.
        var reached = new List<int>();
        foreach (var group in PlayerGroups(sim, player))
            if (group.Count > 0 && ConnectedTiles(sim, player, group[0]).Contains(tile)) reached.AddRange(group);
        reached.Sort();
        return reached.Count > 0 ? new(ResourceLinkState.Connected, Cities: reached) : new(ResourceLinkState.NotLinked);
    }
}

internal sealed class BonusEvaluator : IContentRequirementEvaluator
{
    public string Kind => "bonus";
    public Type DefinitionType => typeof(S.BonusDef);
    public string? Evaluate(Requirement.Leaf leaf, RequirementContext context)
    {
        if (leaf.Param == 2)
        {
            var service = context.Sim.Rules().CityRequirements;
            return service is null ? "Vicinity resources require Cities scope rules" : service.Evaluate(leaf, context);
        }
        return Connected(leaf, context) ? null : $"Required connected bonus: {leaf.Id}";
    }
    public bool Passes(Requirement.Leaf leaf, RequirementContext context) => leaf.Param == 2
        ? context.Sim.Rules().CityRequirements is { } service && service.Passes(leaf, context)
        : Connected(leaf, context);
    /// <summary>Whether the subject city, or without one the best connected of the player's cities, has the leaf's count
    /// of the resource; a player without cities has none of it.</summary>
    private static bool Connected(Requirement.Leaf leaf, RequirementContext context)
    {
        long needed = leaf.Count ?? 1;
        var sim = context.Sim;
        if (context.City is { } city) return ResourceAccess.Count(sim, context.Player, city.Id, leaf.Id) >= needed;
        // The largest count reaches the need exactly when one city's does, so the first such city answers.
        bool any = false;
        foreach (var owned in sim.State.Cities)
        {
            if (owned.Owner != context.Player) continue;
            if (ResourceAccess.Count(sim, context.Player, owned.Id, leaf.Id) >= needed) return true;
            any = true;
        }
        return !any && 0 >= needed;
    }
}
