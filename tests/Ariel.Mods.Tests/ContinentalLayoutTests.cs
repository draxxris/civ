using Ariel;
using Ariel.Content.Schema;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The Continental layout's promises to the player: the chosen number of continents, each big enough to start
/// on, and at least the chosen number of water tiles between any two of them, so no chain of water next to land joins
/// them. (The coast band itself runs one or two tiles wide, so coast-bound ships need a gap of five to be kept
/// apart.)</summary>
public sealed class ContinentalLayoutTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    [Theory]
    [InlineData("standard", 2, 3, 1UL)]
    [InlineData("standard", 3, 4, 2UL)]
    [InlineData("standard", 3, 4, 42UL)]
    [InlineData("standard", 5, 3, 3UL)]
    [InlineData("standard", 7, 6, 4UL)]
    [InlineData("small", 3, 4, 5UL)]
    [InlineData("large", 4, 5, 6UL)]
    [Trait("Category", "WorldGen")]
    public void Continents_are_separate_and_out_of_reach_of_coastal_ships(string size, int continents, int distance, ulong seed)
    {
        var catalog = mods.Catalog;
        var settings = (catalog.DefaultOptions() with
        {
            MapGenerator = "world:continents", Seed = seed, Opponents = 1, WorldSize = "foundation:worldsize_" + size,
            MapOptions = new Dictionary<string, string>
            {
                ["continents"] = continents.ToString(), ["continent_distance"] = distance.ToString(),
            },
        }).ToSettings(catalog) with { PlayerAis = [] };
        var sim = new Simulation(catalog.Content, settings);
        var grid = sim.State.Grid;
        var land = sim.State.Plots.Select(p => !sim.Content.Get<TerrainDef>(p.Terrain).IsWater).ToArray();

        // What a coast-bound ship can reach: land joined through land and the water next to it.
        var group = Groups(grid, tile => land[tile] || grid.Neighbors(new TileId(tile)).Any(n => land[n.Value]));
        var largest = Enumerable.Range(0, grid.Count).Where(t => land[t]).GroupBy(t => group[t])
            .OrderByDescending(g => g.Count()).Take(continents).ToArray();
        Assert.Equal(continents, largest.Length);
        int minArea = sim.Content.Get<HexOverridesDef>("foundation:hex_overrides").StartMinArea;
        foreach (var continent in largest)
        {
            Assert.True(continent.Count() >= minArea, $"a continent of {continent.Count()} tiles is too small to start on");
            var steps = Steps(grid, continent);
            foreach (var other in largest.Where(o => o.Key != continent.Key))
            {
                int closest = other.Min(t => steps[t]);
                Assert.True(closest > distance, $"continents {closest} steps apart, {closest - 1} water tiles, want {distance}");
            }
        }
    }

    /// <summary>Rivers fork: Continental worlds of the default setup carry corners where three river edges meet, a
    /// tributary joining a river, about nine to a standard map. One map can fall short where its rivers leave no room
    /// for a join, so the count is over six worlds.</summary>
    [Fact]
    [Trait("Category", "WorldGen")]
    public void Continental_rivers_fork()
    {
        int forks = 0;
        for (ulong seed = 1; seed <= 6; seed++)
        {
            var settings = (mods.Catalog.DefaultOptions() with { MapGenerator = "world:continents", Seed = seed })
                .ToSettings(mods.Catalog) with { PlayerAis = [] };
            var state = new Simulation(mods.Catalog.Content, settings).State;
            var corners = new HexCorners(state.Grid);
            var riverEdges = new int[corners.Count];
            foreach (var tile in state.Grid.Tiles)
                for (int d = 0; d < 6; d++)
                    if ((state.Plots[tile.Value].RiverEdges & (1 << d)) != 0)
                    {
                        // Each river edge is listed on both of its tiles, so each end counts it twice.
                        var (from, to) = corners.Ends(tile, d);
                        riverEdges[from.Value]++;
                        riverEdges[to.Value]++;
                    }
            forks += riverEdges.Count(n => n / 2 >= 3);
        }
        Assert.True(forks >= 30, $"{forks} river forks over six worlds");
    }

    /// <summary>Connected groups of the tiles <paramref name="member"/> accepts, as a group number per tile (-1 outside).</summary>
    private static int[] Groups(HexGrid grid, Func<int, bool> member)
    {
        var group = Enumerable.Repeat(-1, grid.Count).ToArray();
        int next = 0;
        for (int start = 0; start < grid.Count; start++)
        {
            if (group[start] >= 0 || !member(start)) continue;
            var stack = new Stack<int>([start]);
            group[start] = next;
            while (stack.TryPop(out int tile))
                foreach (var n in grid.Neighbors(new TileId(tile)))
                    if (group[n.Value] < 0 && member(n.Value)) { group[n.Value] = next; stack.Push(n.Value); }
            next++;
        }
        return group;
    }

    /// <summary>Steps from the nearest of <paramref name="sources"/> to every tile.</summary>
    private static int[] Steps(HexGrid grid, IEnumerable<int> sources)
    {
        var steps = Enumerable.Repeat(int.MaxValue, grid.Count).ToArray();
        var queue = new Queue<int>();
        foreach (int s in sources) { steps[s] = 0; queue.Enqueue(s); }
        while (queue.TryDequeue(out int tile))
            foreach (var n in grid.Neighbors(new TileId(tile)))
                if (steps[n.Value] == int.MaxValue) { steps[n.Value] = steps[tile] + 1; queue.Enqueue(n.Value); }
        return steps;
    }
}
