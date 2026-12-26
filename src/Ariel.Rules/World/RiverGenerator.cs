using Ariel.Content;
using Ariel.Game;

namespace Ariel.Rules.World;

/// <summary>Rivers run along tile edges from corner to corner, down the seams between tiles. A priority flood from every
/// coast corner over the edges between two land tiles gives each corner one downstream neighbour, so the flow cannot form
/// a cycle; a source on a hill or peak follows it to the sea, a lake, or a river already drawn. A river never runs along
/// a shore: it ends at the first corner that touches water, its mouth. A river is kept only when it is at least
/// <see cref="MinEdges"/> edges long and leaves every tile it touches with one unbroken run of at most
/// <see cref="MaxTileEdges"/> river edges, so no river is a stub, wraps around one tile, or splits a tile between two
/// separate runs; a source whose whole course breaks that is moved down the course until the rest fits.</summary>
internal static class RiverGenerator
{
    /// <summary>Fewest edges a river, or a tributary up to where it joins another, may have.</summary>
    internal const int MinEdges = 4;
    /// <summary>Most river edges one tile may carry.</summary>
    internal const int MaxTileEdges = 3;
    // How much higher a corner stands for each hill or peak at it, in elevation-noise units (0..999), so rivers run off
    // the mountains rather than along them.
    private const int HillRise = 150, PeakRise = 300;

    /// <summary>The drainage: for every corner the next corner downstream and the edge to it (tile * 6 + direction), or
    /// -1, and how many edges it lies from its mouth (0 at a mouth, -1 where no water drains it).</summary>
    private sealed record Flow(int[] Down, int[] Edge, int[] Reach)
    {
        /// <summary>The corners that drain straight into each corner, in corner order.</summary>
        public List<int>[] Inflow { get; } = Children(Down);

        private static List<int>[] Children(int[] down)
        {
            var children = new List<int>[down.Length];
            for (int c = 0; c < down.Length; c++) children[c] = [];
            for (int c = 0; c < down.Length; c++)
                if (down[c] >= 0) children[down[c]].Add(c);
            return children;
        }
    }

    /// <summary>Draw the rivers. <paramref name="courses"/> are a map's famous rivers, each a run of neighbouring land
    /// tiles from source to mouth: each becomes a channel of corners (<see cref="Channel"/>) that the drainage follows,
    /// drawn first in order and without a draw from <paramref name="rng"/>. The seed then scatters the rest over the hills
    /// and peaks, and they drain into the famous rivers as into any other.</summary>
    internal static void Generate(HexGrid grid, Plot[] plots, int[] elevation, IReadOnlyList<IReadOnlyList<TileId>> courses,
        DeterministicRng rng, ContentDb content)
    {
        var corners = new HexCorners(grid);
        var land = plots.Select(p => !Geography.Water(content, p)).ToArray();
        var channels = Channels(grid, corners, land, courses);
        var flow = Drain(grid, corners, plots, land, elevation, channels);
        var state = new GameState { Map = grid.Spec, Plots = plots };
        // Edges of drawn river above each corner along its longest branch, or -1 off the rivers.
        var upstream = Enumerable.Repeat(-1, corners.Count).ToArray();
        var course = new List<int>();
        var masks = new Dictionary<int, int>();
        var tuning = Geography.Tuning(content);
        foreach (var channel in channels)
            if (flow.Reach[channel.Corners[0]] > 0) Draw(state, flow, channel.Corners[0], upstream, course, masks);
        foreach (var tile in grid.Tiles)
        {
            if (!land[tile.Value] || plots[tile.Value].Kind == PlotKind.Flat) continue;
            if (rng.Next(tuning.RiverSourceOneIn) != 0) continue;
            Draw(state, flow, Source(corners, flow, tile), upstream, course, masks);
        }
        AddTributaries(flow, rng, tuning.RiverTributaryPercent, tuning.RiverTributaryMinEdges, state, upstream, course, masks);
    }

    /// <summary>Forks: wherever a side valley at least <paramref name="minEdges"/> long drains into a drawn river, draw
    /// it, with a <paramref name="percent"/> chance per valley, from its farthest point upstream down to the join. Two
    /// passes, so a tributary may gain tributaries of its own. Sources fall at random, so without this two rivers meet
    /// only when two sources happen to share a basin, and long rivers would hardly ever fork.</summary>
    private static void AddTributaries(Flow flow, DeterministicRng rng, int percent, int minEdges, GameState state,
        int[] upstream, List<int> course, Dictionary<int, int> masks)
    {
        if (percent <= 0) return;
        var deepest = Deepest(flow);
        var joins = new List<int>();
        for (int pass = 0; pass < 2; pass++)
        {
            joins.Clear();
            for (int corner = 0; corner < flow.Down.Length; corner++)
                if (upstream[corner] >= 0) joins.Add(corner);
            foreach (int join in joins)
                foreach (int branch in flow.Inflow[join])
                {
                    if (upstream[branch] >= 0) continue;
                    int source = deepest[branch];
                    if (flow.Reach[source] - flow.Reach[join] < minEdges || rng.Next(100) >= percent) continue;
                    Draw(state, flow, source, upstream, course, masks);
                }
        }
    }

    /// <summary>For every drained corner, the corner farthest upstream among those that drain through it (itself when
    /// none does); ties go to the lower corner index.</summary>
    private static int[] Deepest(Flow flow)
    {
        var deepest = Enumerable.Range(0, flow.Down.Length).ToArray();
        // Children lie one edge farther from the mouth than their parent, so visiting by falling reach settles each
        // corner before the one it drains into.
        foreach (int corner in Enumerable.Range(0, flow.Down.Length).Where(c => flow.Reach[c] > 0)
                     .OrderByDescending(c => flow.Reach[c]).ThenBy(c => c))
        {
            int down = flow.Down[corner];
            if (down < 0) continue;
            int mine = deepest[corner], theirs = deepest[down];
            if (flow.Reach[mine] > flow.Reach[theirs] || (flow.Reach[mine] == flow.Reach[theirs] && mine < theirs))
                deepest[down] = mine;
        }
        return deepest;
    }

    /// <summary>A famous river's corners, source first, and whether it is anchored: it ends at the water or where it
    /// joins a channel laid before it, so the flood can climb it from there corner by corner.</summary>
    private sealed record RiverChannel(List<int> Corners, bool Anchored);

    /// <summary>The famous rivers' channels, in order, none sharing a corner with another but where it ends: each keeps
    /// the longest anchored stretch of its <see cref="Channel"/> clear of those laid before it, ending at the water or
    /// where it meets one of them (a tributary's join, or where two rivers rising side by side would cross). A course
    /// that reaches neither keeps its longest clear stretch unanchored, which only lies low for the flood to find.</summary>
    private static List<RiverChannel> Channels(HexGrid grid, HexCorners corners, bool[] land, IReadOnlyList<IReadOnlyList<TileId>> courses)
    {
        var channels = new List<RiverChannel>();
        var taken = new HashSet<int>();
        foreach (var course in courses)
        {
            var chain = Channel(grid, corners, land, course);
            List<int> anchored = [], loose = [], run = [];
            foreach (int corner in chain.Append(-1))
            {
                if (corner >= 0 && !taken.Contains(corner)) { run.Add(corner); continue; }
                if (corner >= 0) run.Add(corner);
                bool anchor = run.Count > 0 && (taken.Contains(run[^1]) || Wet(corners, land, run[^1]));
                if (anchor && run.Count > anchored.Count) anchored = run;
                if (!anchor && run.Count > loose.Count) loose = run;
                run = [];
            }
            var best = anchored.Count > MinEdges ? new RiverChannel(anchored, true)
                : loose.Count > MinEdges ? new RiverChannel(loose, false) : null;
            if (best is null) continue;
            channels.Add(best);
            taken.UnionWith(best.Corners);
        }
        return channels;
    }

    /// <summary>The corners a famous river runs through, source first: from an end of the edge its first two tiles
    /// share, around each later tile of its course the shorter way between two land tiles to an end of the edge it shares
    /// with the next, and around the last to the nearest corner at the water, its mouth; it ends at the first corner
    /// that touches water. Short of the mouth, it stops where the course breaks: a step to a tile that is not a
    /// neighbour, or no way around a tile. Where it comes back to a corner it passed, the loop is cut out.</summary>
    private static List<int> Channel(HexGrid grid, HexCorners corners, bool[] land, IReadOnlyList<TileId> course)
    {
        var chain = new List<int>();
        for (int i = 1; i < course.Count; i++)
        {
            var tile = course[i];
            Func<int, bool> stop;
            if (i + 1 < course.Count)
            {
                if (Shared(grid, corners, tile, course[i + 1]) is not var (p, q)) break;
                stop = c => c == p.Value || c == q.Value;
            }
            else stop = c => Wet(corners, land, c);
            List<int>? way;
            if (i == 1)
            {
                // The source: whichever end of the first shared edge gives the shorter way around the second tile.
                if (Shared(grid, corners, course[0], tile) is not var (a, b)) break;
                var (fromA, fromB) = (Around(grid, corners, land, tile, a.Value, stop), Around(grid, corners, land, tile, b.Value, stop));
                bool useA = fromB is null || (fromA is not null && fromA.Count <= fromB.Count);
                way = useA ? fromA : fromB;
                if (way is null) break;
                chain.Add(useA ? a.Value : b.Value);
            }
            else way = Around(grid, corners, land, tile, chain[^1], stop);
            if (way is null) break;
            foreach (int corner in way)
            {
                int seen = chain.IndexOf(corner);
                if (seen >= 0) chain.RemoveRange(seen + 1, chain.Count - seen - 1);
                else chain.Add(corner);
                if (Wet(corners, land, corner)) return chain;
            }
        }
        return chain;
    }

    /// <summary>The ends of the edge two tiles share, or null when they are not neighbours.</summary>
    private static (CornerId, CornerId)? Shared(HexGrid grid, HexCorners corners, TileId a, TileId b) =>
        grid.DirectionTo(a, b) is { } d ? corners.Ends(a, d) : null;

    /// <summary>The corners passed going around a tile from its corner <paramref name="from"/>, the shorter way along edges
    /// with land on both sides, to the first that <paramref name="stop"/> accepts (none when <paramref name="from"/> is
    /// one), or null when neither way gets there.</summary>
    private static List<int>? Around(HexGrid grid, HexCorners corners, bool[] land, TileId tile, int from, Func<int, bool> stop)
    {
        int start = Enumerable.Range(0, 6).FirstOrDefault(k => corners.Of(tile, k).Value == from, -1);
        if (start < 0) return null;
        List<int>? best = null;
        foreach (int step in new[] { 1, 5 })
        {
            var way = new List<int>();
            int k = start;
            bool open = true;
            while (!stop(corners.Of(tile, k).Value) && way.Count < 6)
            {
                // Corner k starts edge k and ends edge k - 1.
                int edge = step == 1 ? k : (k + 5) % 6;
                if (grid.Neighbor(tile, edge) is not { } other || !land[other.Value]) { open = false; break; }
                k = (k + step) % 6;
                way.Add(corners.Of(tile, k).Value);
            }
            if (open && stop(corners.Of(tile, k).Value) && (best is null || way.Count < best.Count)) best = way;
        }
        return best;
    }

    /// <summary>The drainage, as a priority flood from the water. A famous river's channel is climbed only from its own
    /// next corner downstream, so every corner on it drains down it; it stands below everything else, falling to its
    /// mouth, so the land around drains into it first.</summary>
    private static Flow Drain(HexGrid grid, HexCorners corners, Plot[] plots, bool[] land, int[] elevation,
        IReadOnlyList<RiverChannel> channels)
    {
        var channelLevel = new Dictionary<int, int>();
        var channelDown = new Dictionary<int, int>();
        foreach (var (channel, anchored) in channels)
            for (int i = 0; i < channel.Count; i++)
            {
                channelLevel.TryAdd(channel[i], int.MinValue / 2 + channel.Count - 1 - i);
                if (anchored && i + 1 < channel.Count) channelDown.TryAdd(channel[i], channel[i + 1]);
            }
        int Level(int corner) => channelLevel.TryGetValue(corner, out int level) ? level : Height(corners, plots, land, elevation, corner);
        var down = Enumerable.Repeat(-1, corners.Count).ToArray();
        var edge = Enumerable.Repeat(-1, corners.Count).ToArray();
        var reach = Enumerable.Repeat(-1, corners.Count).ToArray();
        var queue = new PriorityQueue<int, (int Level, int Corner)>();
        Span<CornerEdge> edges = stackalloc CornerEdge[3];
        for (int corner = 0; corner < corners.Count; corner++)
        {
            if (!corners.IsCorner(new CornerId(corner)) || !Wet(corners, land, corner) || !Drains(corners, grid, land, corner)) continue;
            reach[corner] = 0;
            queue.Enqueue(corner, (Level(corner), corner));
        }
        while (queue.TryDequeue(out int corner, out var priority))
        {
            int count = corners.Edges(new CornerId(corner), edges);
            for (int i = 0; i < count; i++)
            {
                var e = edges[i];
                int other = e.Other.Value;
                if (reach[other] >= 0 || !Dry(grid, land, e)) continue;
                if (channelDown.TryGetValue(other, out int below) && below != corner) continue;
                reach[other] = reach[corner] + 1;
                down[other] = corner;
                edge[other] = e.Tile.Value * 6 + e.Direction;
                queue.Enqueue(other, (Math.Max(priority.Level, Level(other)), other));
            }
        }
        return new(down, edge, reach);
    }

    /// <summary>Whether water stands at a corner.</summary>
    private static bool Wet(HexCorners corners, bool[] land, int corner)
    {
        Span<TileId> tiles = stackalloc TileId[3];
        int count = corners.Tiles(new CornerId(corner), tiles);
        for (int i = 0; i < count; i++)
            if (!land[tiles[i].Value]) return true;
        return false;
    }

    /// <summary>Whether a river may reach a corner along an edge between two land tiles.</summary>
    private static bool Drains(HexCorners corners, HexGrid grid, bool[] land, int corner)
    {
        Span<CornerEdge> edges = stackalloc CornerEdge[3];
        int count = corners.Edges(new CornerId(corner), edges);
        for (int i = 0; i < count; i++)
            if (Dry(grid, land, edges[i])) return true;
        return false;
    }

    /// <summary>Whether land lies on both sides of an edge, so a river may run along it.</summary>
    private static bool Dry(HexGrid grid, bool[] land, CornerEdge edge) =>
        land[edge.Tile.Value] && grid.Neighbor(edge.Tile, edge.Direction) is { } other && land[other.Value];

    /// <summary>A corner's height: the mean elevation of the land at it, raised by its hills and peaks.</summary>
    private static int Height(HexCorners corners, Plot[] plots, bool[] land, int[] elevation, int corner)
    {
        Span<TileId> tiles = stackalloc TileId[3];
        int count = corners.Tiles(new CornerId(corner), tiles), sum = 0, dry = 0;
        for (int i = 0; i < count; i++)
        {
            int tile = tiles[i].Value;
            if (!land[tile]) continue;
            sum += elevation[tile] + plots[tile].Kind switch { PlotKind.Peak => PeakRise, PlotKind.Hills => HillRise, _ => 0 };
            dry++;
        }
        return dry == 0 ? 0 : sum / dry;
    }

    /// <summary>The corner of a tile farthest upstream from its mouth, or -1 when water drains none of them.</summary>
    private static int Source(HexCorners corners, Flow flow, TileId tile)
    {
        int best = -1;
        for (int k = 0; k < 6; k++)
        {
            int corner = corners.Of(tile, k).Value;
            if (flow.Reach[corner] > 0 && (best < 0 || flow.Reach[corner] > flow.Reach[best]
                || (flow.Reach[corner] == flow.Reach[best] && corner < best)))
                best = corner;
        }
        return best;
    }

    /// <summary>Draw the course from a source down to its mouth or to the river it joins, starting as far up it as the
    /// rules allow. Every corner on a drawn river has its whole course below it drawn, so a later river stops there. It
    /// may join another at that river's source, which only lengthens it, or where at least <see cref="MinEdges"/> of it
    /// run above the join, so the joining does not turn that river's head into a stub.</summary>
    private static void Draw(GameState state, Flow flow, int source, int[] upstream, List<int> course, Dictionary<int, int> masks)
    {
        course.Clear();
        int end = source;
        for (; end >= 0 && flow.Reach[end] > 0 && upstream[end] < 0; end = flow.Down[end])
            course.Add(end);
        if (end >= 0 && upstream[end] is > 0 and < MinEdges) return;
        for (int start = 0; course.Count - start >= MinEdges; start++)
        {
            if (!Fits(state, flow, course, start, masks)) continue;
            for (int i = start; i < course.Count; i++)
            {
                int edge = flow.Edge[course[i]];
                state.SetRiver(new TileId(edge / 6), edge % 6, true);
                upstream[course[i]] = i - start;
            }
            // The river below the join is now longer above each of its corners.
            for (int length = course.Count - start, corner = end; corner >= 0 && upstream[corner] < length;
                 corner = flow.Down[corner], length++)
                upstream[corner] = length;
            return;
        }
    }

    /// <summary>Whether drawing the course from <paramref name="start"/> leaves every tile it touches with one unbroken
    /// run of at most <see cref="MaxTileEdges"/> river edges.</summary>
    private static bool Fits(GameState state, Flow flow, List<int> course, int start, Dictionary<int, int> masks)
    {
        masks.Clear();
        for (int i = start; i < course.Count; i++)
        {
            int edge = flow.Edge[course[i]], tile = edge / 6, direction = edge % 6;
            var other = state.Grid.Neighbor(new TileId(tile), direction)!.Value.Value;
            masks[tile] = masks.GetValueOrDefault(tile, state.Plots[tile].RiverEdges) | (1 << direction);
            masks[other] = masks.GetValueOrDefault(other, state.Plots[other].RiverEdges) | (1 << HexGrid.OppositeDirection(direction));
        }
        foreach (int mask in masks.Values)
            if (System.Numerics.BitOperations.PopCount((uint)mask) > MaxTileEdges || Runs(mask) > 1) return false;
        return true;
    }

    /// <summary>Separate runs of set bits around a six-bit edge mask.</summary>
    internal static int Runs(int mask)
    {
        int runs = 0;
        for (int d = 0; d < 6; d++)
            if ((mask & (1 << d)) != 0 && (mask & (1 << ((d + 5) % 6))) == 0) runs++;
        return runs;
    }
}
