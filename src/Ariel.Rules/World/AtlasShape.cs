using Ariel.Content;
using Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>A world drawn from real geography (<see cref="Atlas"/>). The atlas decides where land is likely; the seed's
/// noise moves each coast in and out, so small islands and narrow necks of land may come and go from seed to seed while
/// the continents stay recognizable. Named mountain ranges lean the relief and famous rivers lean the drainage, but the
/// seed still picks which tiles rise and how each course winds.</summary>
/// <param name="atlas">Geographic atlas guiding land, mountain ranges, and rivers.</param>
/// <param name="poles">Polar cap placement settings.</param>
/// <param name="wrap">Whether the map wraps east to west.</param>
/// <param name="aspectPercent">The map's width over its height, in percent, so the map keeps the world size's number of
/// tiles in the region's proportions (hex rows stand 0.866 of a tile apart). A warped atlas draws its land wider than
/// true, so its aspect is chosen rather than measured (the bake prints the aspect that would keep the land true).</param>
/// <param name="minimumTiles">Fewest tiles on the map for the region's smaller lands and narrow seas to survive.</param>
internal sealed class AtlasShape(Atlas atlas, PolarCaps poles, bool wrap, int aspectPercent, int minimumTiles) : IWorldShape
{
    /// <summary>Relief added at a tile wholly inside a mountain range, on the 0..999 noise scale, before the hills and
    /// peaks cut.</summary>
    private const int RangeLift = 250;
    /// <summary>Highest elevation along a famous river, at its source; it falls evenly to its mouth, well below the land
    /// around it, so water gathers into its valley.</summary>
    private const int ValleyRise = 150;
    /// <summary>How much higher than the floor the valley's sides stand, the tiles next to a famous river's course.</summary>
    private const int ValleySide = 120;
    /// <summary>Elevation gained per tile inland from the coast, before noise.</summary>
    private const int InlandRise = 90;
    /// <summary>How wide, in percent of a tile, a strip of land or sea must be to hold its tile against the noise.</summary>
    private const int SpinePercent = 35;
    /// <summary>Fewest tiles a piece of a split landmass or body of water needs before it is joined back.</summary>
    private const int MinPiece = 2;
    /// <summary>Share of its true size, in percent, a real landmass or body of water keeps however coarse the map.</summary>
    private const int KeepPercent = 60;

    public PolarCaps Poles => poles;

    public BiomeLeans? Biomes(HexGrid grid) => atlas.Biomes(grid);

    public IReadOnlyList<MapOptionDef> Options => atlas.Homelands.Count > 0 ? [HistoricalStarts.Option] : [];

    public IReadOnlyCollection<string> Homelands(MapSpec framed, HexOverridesDef tuning, MapOptionValues options,
        IReadOnlyCollection<string> chosen)
    {
        if (!HistoricalStarts.Chosen(options)) return [];
        var grid = new HexGrid(framed);
        var taken = chosen.Select(c => Homeland(grid, c, options)).OfType<TileId>().ToList();
        int spacing = HistoricalStarts.Spacing(tuning);
        return atlas.Homelands.Keys.Where(c => !chosen.Contains(c)
            && taken.All(t => grid.Distance(t, Homeland(grid, c, options)!.Value) >= spacing)).ToArray();
    }

    public TileId? Homeland(HexGrid grid, string civilization, MapOptionValues options) =>
        HistoricalStarts.Chosen(options) && atlas.Homelands.TryGetValue(civilization, out var point)
            ? atlas.TileAt(grid, point[0], point[1]) : null;

    public MapSpec Frame(MapSpec sized)
    {
        long tiles = (long)sized.Width * sized.Height;
        int height = (int)Math.Max(2, Sqrt(tiles * 100_000 / (aspectPercent * 866L)));
        int width = (int)Math.Max(2, tiles / height);
        return sized with { Width = width, Height = height, Wrap = wrap, NorthLatitude = atlas.North, SouthLatitude = atlas.South };
    }

    public bool Fits(MapSpec framed) => framed.Width * framed.Height >= minimumTiles;

    public (int[] Elevation, bool[] Land) BuildLand(HexGrid grid, DeterministicRng rng, HexOverridesDef tuning,
        MapOptionValues options)
    {
        var noise = FractalNoise.Generate(grid, rng, Math.Max(1, tuning.NoiseScale / 4), tuning.NoiseOctaves);
        var survey = atlas.Survey(grid);
        // A strip of land or sea this many cells from its far side (about 0.7 of a tile across) holds its tile whatever
        // the noise says, so Italy keeps its boot and the Adriatic stays open on a coarse map.
        int solid = Math.Max(1, atlas.CellsAcross(grid) * SpinePercent / 100);
        var land = new bool[grid.Count];
        foreach (var tile in grid.Tiles)
        {
            int i = tile.Value;
            int dry = survey.LandSpine[i], wet = survey.WaterSpine[i];
            land[i] = dry >= solid || wet >= solid
                ? dry >= wet
                : survey.Land[i] + (noise[i] - 500) * tuning.AtlasCoastNoise / 100 >= 500;
        }
        Separate(grid, land, survey);
        var kept = Keep(grid, land, survey);
        var channels = JoinSeas(grid, land, survey);
        for (int i = 0; i < channels.Length; i++) channels[i] |= kept[i];
        JoinLands(grid, land, survey, channels);
        var inland = Inland(grid, land);
        var elevation = new int[grid.Count];
        foreach (var tile in grid.Tiles)
        {
            int i = tile.Value;
            elevation[i] = land[i] ? Math.Min(999, inland[i] * InlandRise + noise[i] * 300 / 999) : 0;
        }
        return (elevation, land);
    }

    public void LeanRelief(HexGrid grid, int[] relief)
    {
        var ranges = atlas.Survey(grid).Ranges;
        for (int i = 0; i < relief.Length; i++) relief[i] += ranges[i] * RangeLift / 1000;
        // The famous rivers run through valleys, even across a range: a quarter of the relief along them, so their tiles
        // rarely rise to hills and never block the course with a peak.
        foreach (var river in atlas.Rivers)
            foreach (var tile in atlas.Course(grid, river))
                relief[tile.Value] /= 4;
    }

    public IReadOnlyList<IReadOnlyList<TileId>> LeanRivers(HexGrid grid, int[] elevation, bool[] land)
    {
        var courses = new List<IReadOnlyList<TileId>>();
        var inland = Inland(grid, land);
        foreach (var river in atlas.Rivers)
        {
            var course = Landward(grid, atlas.Course(grid, river), land, inland, toWater: !river.Tributary);
            if (course.Count < 2) continue;
            for (int k = 0; k < course.Count; k++)
            {
                // k counts from the source; the valley floor falls evenly to the mouth, and its sides stand a little
                // higher, so the corners a river runs along (each shared by three tiles) are low only down the valley.
                int floor = (course.Count - 1 - k) * ValleyRise / (course.Count - 1);
                foreach (var side in grid.Neighbors(course[k]))
                    if (land[side.Value]) elevation[side.Value] = Math.Min(elevation[side.Value], floor + ValleySide);
            }
            for (int k = 0; k < course.Count; k++)
            {
                int i = course[k].Value;
                elevation[i] = Math.Min(elevation[i], (course.Count - 1 - k) * ValleyRise / (course.Count - 1));
            }
            courses.Add(course);
        }
        return courses;
    }

    /// <summary>The run of a course over land: from where it first stands two tiles from water (a source on a lake
    /// shore, such as the Nile's on Lake Victoria, would drain straight into the lake) to the last tile before the water
    /// it ends in, with any loop back to a tile already passed cut out. Unless <paramref name="toWater"/> is false (a
    /// tributary, which ends in another river), a mouth the map draws inland (an estuary the coarse coast fills in, such
    /// as the Amazon's) is led on downhill to the nearest water.</summary>
    private static List<TileId> Landward(HexGrid grid, List<TileId> course, bool[] land, int[] inland, bool toWater)
    {
        var run = new List<TileId>();
        foreach (var tile in course.SkipWhile(t => !land[t.Value] || inland[t.Value] < 2))
        {
            if (!land[tile.Value]) break;
            int seen = run.IndexOf(tile);
            if (seen >= 0) run.RemoveRange(seen + 1, run.Count - seen - 1);
            else run.Add(tile);
        }
        while (toWater && run.Count > 0 && inland[run[^1].Value] > 1 && inland[run[^1].Value] < grid.Count)
        {
            int depth = inland[run[^1].Value];
            var next = grid.Neighbors(run[^1]).First(n => inland[n.Value] < depth);
            if (run.Contains(next)) break;
            run.Add(next);
        }
        return run;
    }

    /// <summary>Keep each real landmass and body of water at least <see cref="KeepPercent"/> of its true size, counted in
    /// tiles (the sum of its share of every tile): a long, narrow island such as Honshu, or a narrow sea such as the Red
    /// Sea, no tile of which is half its own, grows from its best-covered tiles, nearest its other tiles first. Land never
    /// grows onto a tile touching another landmass. Returns the tiles a sea took back, which land may not fill again.</summary>
    private static bool[] Keep(HexGrid grid, bool[] land, AtlasSurvey survey)
    {
        var taken = new bool[grid.Count];
        Grow(grid, land, survey.Mass, survey.Land, wet: false, taken, survey);
        var water = survey.Land.Select(share => 1000 - share).ToArray();
        Grow(grid, land, survey.Sea, water, wet: true, taken, survey);
        return taken;
    }

    private static void Grow(HexGrid grid, bool[] land, int[] body, int[] share, bool wet, bool[] taken, AtlasSurvey survey)
    {
        bool Mine(int t) => land[t] != wet;
        var size = new SortedDictionary<int, (long Area, int Tiles)>();
        foreach (var tile in grid.Tiles)
        {
            int t = tile.Value;
            if (body[t] < 0) continue;
            var (area, tiles) = size.GetValueOrDefault(body[t]);
            size[body[t]] = (area + share[t], tiles + (Mine(t) && body[t] >= 0 ? 1 : 0));
        }
        foreach (var (id, (area, tiles)) in size)
        {
            // Rounded, so an island of most of a tile keeps one (Iceland, the North Island on a standard Earth).
            long target = (area * KeepPercent + 50 * 1000) / (100 * 1000);
            if (tiles >= target) continue;
            var candidates = grid.Tiles.Select(t => t.Value).Where(t => body[t] == id && !Mine(t)).ToList();
            bool Beside(int t) => grid.Neighbors(new TileId(t)).Any(n => Mine(n.Value) && body[n.Value] == id);
            bool Allowed(int t) => wet || (!taken[t] && !grid.Neighbors(new TileId(t))
                .Any(n => land[n.Value] && survey.Mass[n.Value] >= 0 && survey.Mass[n.Value] != id));
            for (int have = tiles; have < target && candidates.Count > 0; have++)
            {
                int best = candidates.Where(Allowed).OrderByDescending(Beside).ThenByDescending(t => share[t])
                    .ThenBy(t => t).DefaultIfEmpty(-1).First();
                if (best < 0) break;
                land[best] = !wet;
                if (wet) taken[best] = true;
                candidates.Remove(best);
            }
        }
    }

    /// <summary>Keep each real body of water in one piece: where the map splits it (the Mediterranean cut off at
    /// Gibraltar), carve the cheapest channel, through the tiles with the least land, from each smaller piece to the
    /// largest. Returns the carved tiles, which land may not fill again.</summary>
    private static bool[] JoinSeas(HexGrid grid, bool[] land, AtlasSurvey survey)
    {
        var fixedWater = new bool[grid.Count];
        foreach (var (pieces, _) in Splits(grid, t => !land[t], survey.Sea))
            foreach (var piece in pieces.Skip(1))
                foreach (int t in Path(grid, piece, pieces[0], t => true, t => land[t] ? 1 + survey.Land[t] / 10 : 0))
                {
                    land[t] = false;
                    fixedWater[t] = true;
                }
        return fixedWater;
    }

    /// <summary>Keep each real landmass in one piece: where the map splits it (Italy's toe, Korea, Florida), fill the
    /// cheapest isthmus, through the tiles with the most land, from each smaller piece to the largest. An isthmus never
    /// fills a carved channel or touches another landmass.</summary>
    private static void JoinLands(HexGrid grid, bool[] land, AtlasSurvey survey, bool[] channels)
    {
        foreach (var (pieces, mass) in Splits(grid, t => land[t], survey.Mass))
        {
            bool Open(int t) => !channels[t] && (survey.Mass[t] < 0 || survey.Mass[t] == mass)
                && !grid.Neighbors(new TileId(t)).Any(n => land[n.Value] && survey.Mass[n.Value] >= 0 && survey.Mass[n.Value] != mass);
            foreach (var piece in pieces.Skip(1))
                foreach (int t in Path(grid, piece, pieces[0], Open, t => land[t] ? 0 : 1 + (1000 - survey.Land[t]) / 10))
                {
                    land[t] = true;
                    survey.Mass[t] = mass;
                }
        }
    }

    /// <summary>For every real body (landmass or water) the map splits, its pieces of at least <see cref="MinPiece"/>
    /// tiles, largest first: the components of <paramref name="member"/> tiles, each counted by its tiles that
    /// <paramref name="body"/> assigns to the real body. Bodies in id order, so every machine joins them alike.</summary>
    private static IEnumerable<(List<HashSet<int>> Pieces, int Body)> Splits(HexGrid grid, Func<int, bool> member, int[] body)
    {
        var component = Enumerable.Repeat(-1, grid.Count).ToArray();
        var members = new List<HashSet<int>>();
        foreach (var tile in grid.Tiles)
        {
            if (!member(tile.Value) || component[tile.Value] >= 0) continue;
            var set = new HashSet<int> { tile.Value };
            var queue = new Queue<int>([tile.Value]);
            component[tile.Value] = members.Count;
            while (queue.TryDequeue(out int t))
                foreach (var next in grid.Neighbors(new TileId(t)))
                    if (member(next.Value) && component[next.Value] < 0)
                    {
                        component[next.Value] = members.Count;
                        set.Add(next.Value);
                        queue.Enqueue(next.Value);
                    }
            members.Add(set);
        }
        var counts = new SortedDictionary<int, Dictionary<int, int>>();
        foreach (var tile in grid.Tiles)
        {
            int t = tile.Value;
            if (component[t] < 0 || body[t] < 0) continue;
            if (!counts.TryGetValue(body[t], out var byPiece)) counts[body[t]] = byPiece = new();
            byPiece[component[t]] = byPiece.GetValueOrDefault(component[t]) + 1;
        }
        foreach (var (id, byPiece) in counts)
        {
            var pieces = byPiece.Where(p => p.Value >= MinPiece).OrderByDescending(p => p.Value).ThenBy(p => p.Key)
                .Select(p => members[p.Key]).ToList();
            if (pieces.Count > 1) yield return (pieces, id);
        }
    }

    /// <summary>The cheapest run of tiles from <paramref name="from"/> to <paramref name="to"/> over tiles
    /// <paramref name="open"/> allows, each costing <paramref name="cost"/> to enter; empty when none reaches.</summary>
    private static List<int> Path(HexGrid grid, HashSet<int> from, HashSet<int> to, Func<int, bool> open, Func<int, int> cost)
    {
        var best = new Dictionary<int, int>();
        var back = new Dictionary<int, int>();
        var queue = new PriorityQueue<int, (int Cost, int Tile)>();
        foreach (int t in from.Order()) { best[t] = 0; queue.Enqueue(t, (0, t)); }
        while (queue.TryDequeue(out int t, out var at))
        {
            if (at.Cost > best[t]) continue;
            if (to.Contains(t))
            {
                var path = new List<int>();
                for (int step = t; back.TryGetValue(step, out int prev); step = prev) path.Add(step);
                return path;
            }
            foreach (var next in grid.Neighbors(new TileId(t)))
            {
                int n = next.Value;
                if (!open(n) && !to.Contains(n)) continue;
                int total = at.Cost + cost(n);
                if (total >= best.GetValueOrDefault(n, int.MaxValue)) continue;
                best[n] = total;
                back[n] = t;
                queue.Enqueue(n, (total, n));
            }
        }
        return [];
    }

    /// <summary>Keep separate landmasses apart: wherever two land tiles that belong to different real landmasses touch,
    /// the one with less land turns to sea (ties: the higher index), so a narrow strait such as Gibraltar or Dover stays
    /// open water on a coarse map. Repeats until no two touch.</summary>
    private static void Separate(HexGrid grid, bool[] land, AtlasSurvey survey)
    {
        for (bool changed = true; changed;)
        {
            changed = false;
            foreach (var tile in grid.Tiles)
            {
                int i = tile.Value;
                if (!land[i]) continue;
                foreach (var next in grid.Neighbors(tile))
                {
                    int j = next.Value;
                    if (!land[j] || survey.Mass[j] == survey.Mass[i] || survey.Mass[i] < 0 || survey.Mass[j] < 0) continue;
                    bool drop = survey.Land[i] < survey.Land[j] || (survey.Land[i] == survey.Land[j] && i > j);
                    land[drop ? i : j] = false;
                    changed = true;
                    if (drop) break;
                }
            }
        }
    }

    /// <summary>Each land tile's distance in tiles from the nearest water, 0 for water.</summary>
    private static int[] Inland(HexGrid grid, bool[] land)
    {
        var depth = Enumerable.Repeat(-1, grid.Count).ToArray();
        var frontier = new Queue<int>();
        foreach (var tile in grid.Tiles)
            if (!land[tile.Value]) { depth[tile.Value] = 0; frontier.Enqueue(tile.Value); }
        while (frontier.TryDequeue(out int tile))
            foreach (var next in grid.Neighbors(new TileId(tile)))
                if (depth[next.Value] < 0) { depth[next.Value] = depth[tile] + 1; frontier.Enqueue(next.Value); }
        for (int i = 0; i < depth.Length; i++) if (depth[i] < 0) depth[i] = grid.Count;
        return depth;
    }

    private static long Sqrt(long value)
    {
        long root = (long)Math.Sqrt(value);
        while (root * root > value) root--;
        while ((root + 1) * (root + 1) <= value) root++;
        return root;
    }
}
