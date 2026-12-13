using Ariel.Content;
using Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>The Continental layout: a whole globe of a chosen number of continents (<see cref="ContinentalLand"/>).</summary>
internal sealed class ContinentalShape : IWorldShape
{
    /// <summary>How many large landmasses the world is built from.</summary>
    internal static readonly IntegerMapOption ContinentCount = new("continents", "Continents", min: 2, max: 7, @default: 3,
        help: "How many large landmasses the world is built from.");
    /// <summary>The fewest water tiles across the narrowest strait between two continents.</summary>
    internal static readonly IntegerMapOption ContinentDistance = new("continent_distance", "Continent spacing",
        min: 1, max: 10, @default: 4,
        help: "Minimum distance between continents: the fewest water tiles between any two. The coast reaches one or "
            + "two tiles from land, so at 5 or more early ships that must keep to the coast cannot sail from one "
            + "continent to another; below that some straits may let them across.");

    public IReadOnlyList<MapOptionDef> Options => [ContinentCount, ContinentDistance];
    public PolarCaps Poles => PolarCaps.Globe;

    public (int[] Elevation, bool[] Land) BuildLand(HexGrid grid, DeterministicRng rng, HexOverridesDef tuning,
        MapOptionValues options) =>
        ContinentalLand.Build(grid, rng, tuning, Poles, options.Integer(ContinentCount.Id), options.Integer(ContinentDistance.Id));
}

/// <summary>The Continental layout's land: a chosen number of continents, with at least a chosen number of water tiles
/// between any two of them however little water the world has.
///
/// <list type="number">
/// <item>Continent centres are spread over the temperate and tropical bands, each the best of several random candidates
/// (the one farthest from the centres already placed).</item>
/// <item>The continents grow outward from their centres at once, tile by tile, each at its own pace and faster through
/// some ground than other as slow noise decides, until they share the whole map. Each region is one piece, its
/// borders curve, and the continents differ in size.</item>
/// <item>A tile's depth is its distance in tiles to the nearest tile of another region or to the north or south edge.
/// Depth places the coast parallel to the borders, gradient noise pushes it in and out along them, and latitude
/// lowers the polar seas further.</item>
/// <item>Tiles too shallow to keep the chosen distance stay water; of the rest, the highest become land up to the
/// configured share.</item>
/// </list>
/// All arithmetic is on integers, so every machine draws the same world from a seed.</summary>
internal static class ContinentalLand
{
    /// <summary>Random candidates weighed for each continent centre.</summary>
    private const int Candidates = 16;
    /// <summary>Growth cost of the fastest ground; the slowest costs <see cref="HexOverridesDef.ContinentBorderNoise"/>
    /// percent more.</summary>
    private const int BaseCost = 100;

    internal static (int[] Elevation, bool[] Land) Build(HexGrid grid, DeterministicRng rng, HexOverridesDef tuning,
        PolarCaps poles, int continents, int minimumWater)
    {
        long area = (long)grid.Spec.Width * GradientNoise.One * grid.Spec.Height * GradientNoise.RowHeight;
        // The distance between neighbouring centres if the continents shared the map evenly, in fixed-point units.
        long spacing = Sqrt(area / continents);
        var shape = GradientNoise.Generate(grid, rng, spacing * tuning.ContinentNoiseScale / 100, tuning.ContinentNoiseOctaves);
        var ground = GradientNoise.Generate(grid, rng, spacing * tuning.ContinentBorderScale / 100, 3);
        var centres = Centres(grid, rng, continents, tuning.ContinentMaxLatitude);
        var pace = centres.Select(_ => 100 - tuning.ContinentSizeVariation + rng.Next(2 * tuning.ContinentSizeVariation + 1)).ToArray();
        var region = Grow(grid, centres, pace, ground, tuning.ContinentBorderNoise);
        var depth = Depth(grid, region, poles);

        // Land at depth k or more lies at least 2k - 1 steps from any other continent's land, so 2k - 2 water tiles
        // separate them (any path between the two leaves one region at k steps and enters the other k steps before its end).
        int shallowest = (minimumWater + 1) / 2 + 1;
        int core = (int)Math.Max(1, spacing * tuning.ContinentCorePercent / 100 / GradientNoise.One);
        var heights = new int[grid.Count];
        foreach (var tile in grid.Tiles)
        {
            int i = tile.Value;
            int lift = Math.Min(depth[i], core) * 999 / core;
            // Depth places the coast along the borders; the noise pushes it in and out, opening bays and capes, and only
            // where it runs very low inside a continent does it leave an inland sea.
            heights[i] = lift + (shape[i] - 500) * tuning.ContinentNoisePercent / 50
                - Polar(poles.Polarity(grid, tile), tuning.ContinentPolarPenalty);
        }

        // Ordered on the unclamped heights, so the cut never falls back on tile order between tiles of equal height.
        var land = new bool[grid.Count];
        foreach (var tile in grid.Tiles.Where(t => depth[t.Value] >= shallowest)
                     .OrderByDescending(t => heights[t.Value]).ThenBy(t => t.Value)
                     .Take(grid.Count * (100 - tuning.WaterPercent) / 100))
            land[tile.Value] = true;
        return (Rescale(heights), land);
    }

    /// <summary>Continent centres within <paramref name="maxLatitude"/> of the equator, each the candidate farthest from
    /// those already placed.</summary>
    private static List<TileId> Centres(HexGrid grid, DeterministicRng rng, int continents, int maxLatitude)
    {
        var band = grid.Tiles.Where(t => grid.Latitude(t) <= maxLatitude).ToArray();
        var centres = new List<TileId>(continents);
        for (int n = 0; n < continents; n++)
        {
            TileId best = default;
            int bestDistance = -1;
            for (int c = 0; c < Candidates; c++)
            {
                var candidate = band[rng.Next(band.Length)];
                int distance = int.MaxValue;
                foreach (var placed in centres) distance = Math.Min(distance, grid.Distance(candidate, placed));
                if (distance > bestDistance) (best, bestDistance) = (candidate, distance);
            }
            centres.Add(best);
        }
        return centres;
    }

    /// <summary>Which continent each tile belongs to: all grow at once from their centres, a step costing more through
    /// slow ground and scaled by each continent's own pace (percent; lower grows faster, so continents differ in size),
    /// and each tile joins the continent that reaches it first.</summary>
    private static int[] Grow(HexGrid grid, List<TileId> centres, int[] pace, int[] ground, int slowdown)
    {
        var region = Enumerable.Repeat(-1, grid.Count).ToArray();
        var queue = new PriorityQueue<(int Tile, int Region), (long Cost, int Tile)>();
        for (int n = 0; n < centres.Count; n++) queue.Enqueue((centres[n].Value, n), (0, centres[n].Value));
        while (queue.TryDequeue(out var entry, out var priority))
        {
            if (region[entry.Tile] >= 0) continue;
            region[entry.Tile] = entry.Region;
            foreach (var next in grid.Neighbors(new TileId(entry.Tile)))
                if (region[next.Value] < 0)
                {
                    long step = (BaseCost + (long)ground[next.Value] * BaseCost * slowdown / (100 * 999)) * pace[entry.Region] / 100;
                    queue.Enqueue((next.Value, entry.Region), (priority.Cost + step, next.Value));
                }
        }
        return region;
    }

    /// <summary>Each tile's distance in tiles to the nearest tile of another continent's region or to a pole, which
    /// counts as one: the polar seas round off each continent's ends and join the channels between continents into one
    /// ocean, so no continent runs from pole to pole.</summary>
    private static int[] Depth(HexGrid grid, int[] region, PolarCaps poles)
    {
        var depth = Enumerable.Repeat(-1, grid.Count).ToArray();
        var frontier = new Queue<int>();
        foreach (var tile in grid.Tiles)
        {
            bool edge = poles.AtPole(grid, tile);
            if (!edge)
                foreach (var next in grid.Neighbors(tile))
                    if (region[next.Value] != region[tile.Value]) { edge = true; break; }
            if (edge) { depth[tile.Value] = 1; frontier.Enqueue(tile.Value); }
        }
        while (frontier.TryDequeue(out int tile))
            foreach (var next in grid.Neighbors(new TileId(tile)))
                if (depth[next.Value] < 0) { depth[next.Value] = depth[tile] + 1; frontier.Enqueue(next.Value); }
        return depth;
    }

    /// <summary>Height lost to latitude: the square of the latitude's share of the way to the pole, so the tropics and
    /// temperate bands lose little and the polar seas open up.</summary>
    private static int Polar(int latitude, int penalty) => latitude * latitude * penalty / (90 * 90);

    /// <summary>The heights stretched onto 0..999, the elevation scale rivers drain over.</summary>
    private static int[] Rescale(int[] heights)
    {
        int low = heights.Min(), span = Math.Max(1, heights.Max() - low);
        return heights.Select(h => (int)((long)(h - low) * 999 / span)).ToArray();
    }

    private static long Sqrt(long value)
    {
        long root = (long)Math.Sqrt(value);
        while (root * root > value) root--;
        while ((root + 1) * (root + 1) <= value) root++;
        return root;
    }
}
