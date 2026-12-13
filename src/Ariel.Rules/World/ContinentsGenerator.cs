using Ariel.Content;
using Ariel.Game;

namespace Ariel.Rules.World;

/// <summary>Shared world pipeline with selectable land silhouettes and separate relief and moisture fields.
/// The default Continental layout grows a chosen number of separate continents. Each registration
/// declares its own setup options (<see cref="WorldModule"/>), so the class never looks at its id; every registration
/// declares <see cref="Moisture.Option"/>.</summary>
internal sealed class ContinentsGenerator(string id = "world:continents", string name = "Continental",
    WorldLayout layout = WorldLayout.Continental, IReadOnlyList<MapOptionDef>? options = null) : IMapGenerator
{
    public string Id => id;
    public string Name => name;
    public IReadOnlyList<MapOptionDef> Options { get; } = options ?? [];
    public void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content) => Generate(spec, plots, rng, content, 2);
    public void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content, int players) =>
        Generate(spec, plots, rng, content, players, new MapOptionValues(MapOptions.Defaults(Options)));
    public void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content, int players, MapOptionValues options)
    {
        using var trace = Ariel.Modding.StartupTrace.Phase("world generation");
        var grid = new HexGrid(spec);
        if (plots.Length != grid.Count) throw new ArgumentException("Plot count does not match the grid");
        var tuning = Geography.Tuning(content);
        int wetness = Moisture.Level(options);
        using (Ariel.Modding.StartupTrace.Phase("world terrain and rivers"))
        {
            var (elevation, land) = BuildLand(grid, rng, tuning, layout, options);
            var moisture = FractalNoise.Generate(grid, rng, tuning.NoiseScale / 2, tuning.NoiseOctaves);
            var relief = FractalNoise.Generate(grid, rng, tuning.NoiseScale / 4, tuning.NoiseOctaves);
            int hills = Percentile(relief, layout == WorldLayout.GreatPlains ? 94 : 100 - tuning.HillsPercent);
            int peaks = layout == WorldLayout.GreatPlains ? int.MaxValue : Percentile(relief, 100 - tuning.PeaksPercent);
            var climate = ClimateShifts(grid, rng, tuning);
            foreach (var tile in grid.Tiles)
                SetTerrain(grid, plots[tile.Value], tile, land[tile.Value], moisture[tile.Value], relief[tile.Value],
                    climate[tile.Value], hills, peaks, wetness * tuning.MoistureStep, tuning);
            AddCoasts(grid, plots, content, moisture, tuning.CoastWidePercent);
            Geography.AssignAreas(grid, plots, content);
            Geography.AssignHeights(content, plots);
            RiverGenerator.Generate(grid, plots, elevation, rng, content);
            CliffGenerator.Generate(grid, plots, rng, content);
        }
        using (Ariel.Modding.StartupTrace.Phase("world features"))
            Placement.AddFeatures(grid, plots, rng, content, wetness);
        using (Ariel.Modding.StartupTrace.Phase("world bonuses"))
            Placement.AddBonuses(grid, plots, rng, content, players);
        using (Ariel.Modding.StartupTrace.Phase("world goodies"))
            Placement.AddGoodies(grid, plots, rng, content);
    }
    public bool[] PreviewLand(MapSpec spec, ulong seed, ContentDb content) =>
        PreviewLand(spec, seed, content, new MapOptionValues(MapOptions.Defaults(Options)));
    public bool[] PreviewLand(MapSpec spec, ulong seed, ContentDb content, MapOptionValues options) =>
        BuildLand(new HexGrid(spec), new DeterministicRng(seed), Geography.Tuning(content), layout, options).Land;
    /// <summary>The land step of generation: the elevation field and the land it leaves. Continental grows its chosen
    /// number of continents (<see cref="ContinentalLand"/>); the other layouts cut a fixed silhouette from fractal
    /// elevation with a high-latitude penalty. It draws exactly what <see cref="Generate"/> draws first, so a preview of
    /// a seed is that seed's coastline.</summary>
    private static (int[] Elevation, bool[] Land) BuildLand(HexGrid grid, DeterministicRng rng,
        Ariel.Content.Schema.HexOverridesDef tuning, WorldLayout layout, MapOptionValues options)
    {
        if (layout == WorldLayout.Continental)
            return ContinentalLand.Build(grid, rng, tuning, options.Integer(WorldModule.ContinentCount.Id),
                options.Integer(WorldModule.ContinentDistance.Id));
        var elevation = FractalNoise.Generate(grid, rng, tuning.NoiseScale, tuning.NoiseOctaves);
        foreach (var tile in grid.Tiles) elevation[tile.Value] -= Geography.Latitude(grid, tile) * tuning.PolarPenalty / 90;
        return (elevation, LandLayouts.Create(grid, elevation, layout));
    }
    private static int Percentile(int[] values, int percent) => values.Order().ElementAt(Math.Min(values.Length - 1, values.Length * percent / 100));
    /// <summary>Degrees of latitude to add to each tile's climate, from smooth noise: up to
    /// <see cref="Ariel.Content.Schema.HexOverridesDef.ClimateShift"/> either way, so the snow, tundra and desert lines
    /// wander around their latitudes instead of running straight across the map. The noise's own 5th and 95th
    /// percentiles span the full swing, centred on their midpoint, so every map uses the whole range and the lines keep
    /// their average latitude.</summary>
    private static int[] ClimateShifts(HexGrid grid, DeterministicRng rng, Ariel.Content.Schema.HexOverridesDef tuning)
    {
        var noise = FractalNoise.Generate(grid, rng, tuning.ClimateNoiseScale, tuning.NoiseOctaves);
        var sorted = (int[])noise.Clone();
        Array.Sort(sorted);
        int low = sorted[sorted.Length * 5 / 100], high = sorted[Math.Min(sorted.Length - 1, sorted.Length * 95 / 100)];
        int middle = (low + high) / 2, half = Math.Max(1, (high - low) / 2), swing = tuning.ClimateShift;
        for (int i = 0; i < noise.Length; i++)
            noise[i] = Math.Clamp((noise[i] - middle) * swing / half, -swing, swing);
        return noise;
    }
    private static void SetTerrain(HexGrid grid, Plot plot, TileId tile, bool land, int moisture, int relief,
        int climateShift, int hills, int peaks, int wetter, Ariel.Content.Schema.HexOverridesDef tuning)
    {
        plot.Kind = PlotKind.Flat;
        if (!land)
        {
            plot.Terrain = "world:ocean";
            return;
        }
        if (relief >= peaks)
        {
            // Keep peak relief for capability/yield rules, but mountains have no underlying biome.
            plot.Kind = PlotKind.Peak;
            plot.Terrain = "world:peak";
            return;
        }
        if (relief >= hills)
        {
            plot.Kind = PlotKind.Hills;
            climateShift += tuning.HillsClimateShift;
        }
        int latitude = Math.Clamp(Geography.Latitude(grid, tile) + climateShift, 0, 90);
        plot.Terrain = Climate(latitude, moisture, wetter, tuning);
    }
    /// <summary>A land tile's terrain from its latitude and moisture. <paramref name="wetter"/> lowers the desert and
    /// plains lines (the moisture setting), never the marsh line, so a wetter world trades dry ground for grassland.</summary>
    private static string Climate(int latitude, int moisture, int wetter, Ariel.Content.Schema.HexOverridesDef tuning)
    {
        if (latitude >= tuning.SnowLatitude) return "world:snow";
        if (latitude >= tuning.TundraLatitude) return "world:tundra";
        if (latitude >= tuning.DesertMinLatitude && latitude <= tuning.DesertMaxLatitude
            && moisture < tuning.DesertMoisture - wetter) return "world:desert";
        if (moisture < tuning.PlainsMoisture - wetter) return "world:plains";
        return moisture >= tuning.MarshMoisture ? "world:marsh" : "world:grass";
    }
    /// <summary>Turn the sea near land into coast: every water tile next to land, and, where the noise is high, the water
    /// one tile further out, so the band runs one or two tiles wide along the shore. <paramref name="noise"/> is the
    /// moisture field, which nothing reads at sea: the coast takes no random draws of its own, so a seed's rivers,
    /// features and resources come out as they did before the band widened.</summary>
    private static void AddCoasts(HexGrid grid, Plot[] plots, ContentDb content, int[] noise, int widePercent)
    {
        var shore = new List<TileId>();
        foreach (var tile in grid.Tiles)
            if (Geography.Water(content, plots[tile.Value]) && grid.Neighbors(tile).Any(n => !Geography.Water(content, plots[n.Value])))
                shore.Add(tile);
        int threshold = Percentile(noise, 100 - widePercent);
        foreach (var tile in shore)
            foreach (var next in grid.Neighbors(tile))
                if (plots[next.Value].Terrain == "world:ocean" && noise[next.Value] >= threshold)
                    plots[next.Value].Terrain = "world:coast";
        foreach (var tile in shore) plots[tile.Value].Terrain = "world:coast";
    }
}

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

    internal static void Generate(HexGrid grid, Plot[] plots, int[] elevation, DeterministicRng rng, ContentDb content)
    {
        var corners = new HexCorners(grid);
        var land = plots.Select(p => !Geography.Water(content, p)).ToArray();
        var flow = Drain(grid, corners, plots, land, elevation);
        var state = new GameState { Map = grid.Spec, Plots = plots };
        // Edges of drawn river above each corner along its longest branch, or -1 off the rivers.
        var upstream = Enumerable.Repeat(-1, corners.Count).ToArray();
        var course = new List<int>();
        var masks = new Dictionary<int, int>();
        var tuning = Geography.Tuning(content);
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

    private static Flow Drain(HexGrid grid, HexCorners corners, Plot[] plots, bool[] land, int[] elevation)
    {
        var down = Enumerable.Repeat(-1, corners.Count).ToArray();
        var edge = Enumerable.Repeat(-1, corners.Count).ToArray();
        var reach = Enumerable.Repeat(-1, corners.Count).ToArray();
        var queue = new PriorityQueue<int, (int Level, int Corner)>();
        Span<CornerEdge> edges = stackalloc CornerEdge[3];
        for (int corner = 0; corner < corners.Count; corner++)
        {
            if (!corners.IsCorner(corner) || !Wet(corners, land, corner) || !Drains(corners, grid, land, corner)) continue;
            reach[corner] = 0;
            queue.Enqueue(corner, (Height(corners, plots, land, elevation, corner), corner));
        }
        while (queue.TryDequeue(out int corner, out var priority))
        {
            int count = corners.Edges(corner, edges);
            for (int i = 0; i < count; i++)
            {
                var e = edges[i];
                if (reach[e.Other] >= 0 || !Dry(grid, land, e)) continue;
                reach[e.Other] = reach[corner] + 1;
                down[e.Other] = corner;
                edge[e.Other] = e.Tile.Value * 6 + e.Direction;
                queue.Enqueue(e.Other, (Math.Max(priority.Level, Height(corners, plots, land, elevation, e.Other)), e.Other));
            }
        }
        return new(down, edge, reach);
    }

    /// <summary>Whether water stands at a corner.</summary>
    private static bool Wet(HexCorners corners, bool[] land, int corner)
    {
        Span<TileId> tiles = stackalloc TileId[3];
        int count = corners.Tiles(corner, tiles);
        for (int i = 0; i < count; i++)
            if (!land[tiles[i].Value]) return true;
        return false;
    }

    /// <summary>Whether a river may reach a corner along an edge between two land tiles.</summary>
    private static bool Drains(HexCorners corners, HexGrid grid, bool[] land, int corner)
    {
        Span<CornerEdge> edges = stackalloc CornerEdge[3];
        int count = corners.Edges(corner, edges);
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
        int count = corners.Tiles(corner, tiles), sum = 0, dry = 0;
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
            int corner = corners.Of(tile, k);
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
            masks[other] = masks.GetValueOrDefault(other, state.Plots[other].RiverEdges) | (1 << ((direction + 3) % 6));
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
