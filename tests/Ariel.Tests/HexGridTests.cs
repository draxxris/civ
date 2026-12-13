using Ariel.Game;
using Xunit;

namespace Ariel.Tests;

public class HexGridTests
{
    // A whole globe reads latitude as the rules always did: |2 row - (H - 1)| * 90 / (H - 1).
    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(13)]
    [InlineData(52)]
    public void A_globe_spans_both_poles(int height)
    {
        var grid = new HexGrid(new(3, height, true));
        foreach (var tile in grid.Tiles)
        {
            int row = grid.OffsetOf(tile).Row;
            Assert.Equal(Math.Abs(2 * row - (height - 1)) * 90 / Math.Max(1, height - 1), grid.Latitude(tile));
        }
    }

    // A regional map spans only its own band: rows run evenly from its north latitude to its south one.
    [Fact]
    public void A_regional_map_spans_its_own_latitudes()
    {
        var grid = new HexGrid(new(4, 25, false, NorthLatitude: 72, SouthLatitude: 24));
        Assert.Equal(72, grid.Latitude(grid.TileAt(0, 0)));
        Assert.Equal(48, grid.Latitude(grid.TileAt(0, 12)));
        Assert.Equal(24, grid.Latitude(grid.TileAt(3, 24)));
        var southern = new HexGrid(new(4, 5, false, NorthLatitude: 10, SouthLatitude: -30));
        Assert.Equal([10, 0, 10, 20, 30], Enumerable.Range(0, 5).Select(r => southern.Latitude(southern.TileAt(0, r))));
        Assert.Throws<ArgumentOutOfRangeException>(() => new HexGrid(new(4, 5, false, NorthLatitude: 10, SouthLatitude: 20)));
    }

    // Saves written before maps carried latitudes read as whole globes.
    [Fact]
    public void A_map_saved_without_latitudes_is_a_globe()
    {
        var map = System.Text.Json.JsonSerializer.Deserialize<MapSpec>("{\"Width\":8,\"Height\":6,\"Wrap\":true}",
            CanonicalJson.Options)!;
        Assert.Equal(new MapSpec(8, 6, true, 90, -90), map);
    }

    [Theory]
    [InlineData(1, 3, true)]
    [InlineData(2, 4, true)]
    [InlineData(3, 3, true)]
    [InlineData(6, 5, true)]
    [InlineData(1, 3, false)]
    [InlineData(2, 4, false)]
    [InlineData(6, 5, false)]
    public void NeighborTilesYieldEachDirectionsFirstDistinctTileExceptSelf(int width, int height, bool wrap)
    {
        var grid = new HexGrid(new(width, height, wrap));
        foreach (var tile in grid.Tiles)
        {
            // The reference: the directions in order, skipping off-map ones, the tile itself and repeats.
            var expected = new List<TileId>();
            for (int direction = 0; direction < 6; direction++)
                if (grid.Neighbor(tile, direction) is { } next && next != tile && !expected.Contains(next)) expected.Add(next);
            var walked = new List<TileId>();
            foreach (var next in grid.Neighbors(tile)) walked.Add(next);
            Assert.Equal(expected, walked);
            // Through the interface (LINQ) and a second enumeration of the same value, the same tiles.
            var neighbors = grid.Neighbors(tile);
            Assert.Equal(expected, neighbors.ToList());
            Assert.Equal(expected, neighbors.ToList());
            using var enumerator = ((IEnumerable<TileId>)neighbors).GetEnumerator();
            while (enumerator.MoveNext()) { }
            enumerator.Reset();
            Assert.Equal(expected.Count > 0, enumerator.MoveNext());
        }
    }

    [Fact]
    public void NeighborTilesAllocateNothingInAForeach()
    {
        var grid = new HexGrid(new(20, 12, true));
        int count = 0;
        Allocations.AssertNone(() =>
        {
            for (int i = 0; i < grid.Count; i++)
                foreach (var tile in grid.Neighbors(new TileId(i))) count += tile.Value;
        });
        Assert.True(count > 0);
    }

    [Fact]
    public void OddRowCoordinatesAndTileIndicesRoundTripWithWrapNormalization()
    {
        var grid = new HexGrid(new(4, 3, true));
        Assert.Equal(new Hex(3, 1), grid.HexOf(new TileId(7)));
        Assert.Equal((3, 1), HexGrid.ToOffset(new Hex(3, 1)));
        Assert.Equal(new TileId(7), grid.TileAt(-1, 1));
        Assert.Equal(new TileId(7), grid.TileAt(7, 1));
        Assert.Equal(new Hex(3, 1), grid.Normalize(new Hex(-1, 1)));
        Assert.Equal(new Hex(2, 3), HexGrid.FromOffset(3, 3));
        foreach (var tile in grid.Tiles)
        {
            var (col, row) = grid.OffsetOf(tile);
            Assert.Equal(tile, grid.TileAt(HexGrid.FromOffset(col, row)));
            Assert.Equal(tile, grid.TileAt(col, row));
        }
        Assert.False(grid.TryTile(0, -1, out _));
        Assert.False(grid.TryTile(0, 3, out _));
        Assert.Throws<ArgumentOutOfRangeException>(() => grid.HexOf(new TileId(12)));
        Assert.Throws<ArgumentOutOfRangeException>(() => new HexGrid(new(0, 3)));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void RangeAndRingClipAtEdgesAndHaveDeterministicDistinctTileOrder(bool wrap)
    {
        var grid = new HexGrid(new(4, 3, wrap));
        var origin = grid.TileAt(0, 0);
        Assert.Equal(wrap ? new[] { 0, 1, 3, 4, 7 } : new[] { 0, 1, 4 }, grid.Range(origin, 1).Select(t => t.Value));
        var center = grid.TileAt(0, 1);
        Assert.Equal(wrap ? new[] { 0, 1, 4, 5, 7, 8, 9 } : new[] { 0, 1, 4, 5, 8, 9 }, grid.Range(center, 1).Select(t => t.Value));
        Assert.Equal(grid.Range(center, 1).Where(t => t != center), grid.Ring(center, 1));
        Assert.Equal(12, grid.Range(center, 20).Count());
        Assert.Empty(grid.Ring(center, 20));
        Assert.Equal(grid.Ring(center, 2).OrderBy(t => t.Value), grid.Ring(center, 2));
        var neighbors = grid.Neighbors(center).ToArray();
        Assert.Equal(wrap ? new[] { 5, 1, 0, 7, 8, 9 } : new[] { 5, 1, 0, 8, 9 }, neighbors.Select(t => t.Value));
        foreach (var tile in grid.Tiles)
            foreach (int direction in Enumerable.Range(0, 6))
                if (grid.Neighbor(tile, direction) is { } next)
                    Assert.Equal(tile, grid.Neighbor(next, (direction + 3) % 6));
    }

    [Theory]
    [InlineData(1, 1, false)]
    [InlineData(1, 5, false)]
    [InlineData(2, 1, false)]
    [InlineData(2, 5, false)]
    [InlineData(3, 4, false)]
    [InlineData(4, 3, false)]
    [InlineData(1, 1, true)]
    [InlineData(1, 5, true)]
    [InlineData(2, 1, true)]
    [InlineData(2, 5, true)]
    [InlineData(3, 4, true)]
    [InlineData(4, 3, true)]
    public void RangeMatchesBreadthFirstMembershipInAscendingDistinctTileOrder(int width, int height, bool wrap)
    {
        var grid = new HexGrid(new(width, height, wrap));
        foreach (var center in grid.Tiles)
        {
            var distances = BreadthFirstDistances(grid, center);
            int maximumRadius = distances.Values.Max() + 1;
            for (int radius = 0; radius <= maximumRadius; radius++)
            {
                var expected = distances
                    .Where(pair => pair.Value <= radius)
                    .Select(pair => pair.Key)
                    .OrderBy(tile => tile.Value)
                    .ToArray();
                Assert.Equal(expected, grid.Range(center, radius));
            }
        }
    }

    [Fact]
    public void RangeRejectsNegativeRadiusAndInvalidCenterImmediately()
    {
        var grid = new HexGrid(new(3, 2, true));
        Assert.Throws<ArgumentOutOfRangeException>(() => grid.Range(new TileId(0), -1));
        Assert.Throws<ArgumentOutOfRangeException>(() => grid.Range(new TileId(-1), 0));
        Assert.Throws<ArgumentOutOfRangeException>(() => grid.Range(new TileId(grid.Count), 0));
    }

    [Theory]
    [InlineData(1, 7, true)]
    [InlineData(2, 8, true)]
    [InlineData(4, 12, true)]
    [InlineData(5, 4, true)]
    [InlineData(5, 4, false)]
    public void WrappedDistanceEqualsShortestNeighborPathEvenOnTallNarrowMaps(int width, int height, bool wrap)
    {
        var grid = new HexGrid(new(width, height, wrap));
        foreach (var source in grid.Tiles)
        {
            var distances = new Dictionary<TileId, int> { [source] = 0 };
            var queue = new Queue<TileId>(); queue.Enqueue(source);
            while (queue.TryDequeue(out var tile))
                foreach (var n in grid.Neighbors(tile))
                    if (distances.TryAdd(n, distances[tile] + 1)) queue.Enqueue(n);
            foreach (var target in grid.Tiles)
                Assert.Equal(distances[target], grid.Distance(source, target));
        }
        Assert.All(grid.Tiles, t => Assert.DoesNotContain(t, grid.Neighbors(t)));
    }

    [Fact]
    public void HexRingWalksCounterClockwiseOnScreenFromTheSouthWestCorner()
    {
        var ring = Hex.Ring(new Hex(0, 0), 2).ToArray();
        Assert.Equal(new Hex(-2, 2), ring[0]);
        Assert.Equal(12, ring.Distinct().Count());
        for (int i = 0; i < ring.Length; i++) Assert.Equal(1, ring[i].DistanceTo(ring[(i + 1) % ring.Length]));
        // Screen y grows downward, so a negative shoelace sum means counter-clockwise as drawn.
        var points = ring.Select(h => h.ToPixel(1)).ToArray();
        double twiceArea = 0;
        for (int i = 0; i < points.Length; i++)
        {
            var (x1, y1) = points[i];
            var (x2, y2) = points[(i + 1) % points.Length];
            twiceArea += x1 * y2 - x2 * y1;
        }
        Assert.True(twiceArea < 0);
    }

    [Fact]
    public void RiverEdgesIgnoreOffMapEdgesOnTopAndBottomRows()
    {
        var state = new GameState { Map = new(4, 3), Plots = Enumerable.Range(0, 12).Select(_ => new Plot()).ToArray() };
        var grid = state.Grid;
        int last = state.Map.Height - 1;
        foreach (int col in Enumerable.Range(0, state.Map.Width))
            foreach (var tile in new[] { grid.TileAt(col, 0), grid.TileAt(col, last) })
                foreach (int direction in Enumerable.Range(0, 6))
                    if (grid.Neighbor(tile, direction) is null) state.SetRiver(tile, direction, true);
        Assert.All(state.Plots, p => Assert.Equal(0, p.RiverEdges));

        var middle = grid.TileAt(1, 1);
        var east = grid.Neighbor(middle, 0)!.Value;
        state.SetRiver(middle, 0, true);
        Assert.Equal(1, state.Plots[middle.Value].RiverEdges);
        Assert.Equal(1 << 3, state.Plots[east.Value].RiverEdges);

        var top = grid.TileAt(0, 0);
        state.Plots[top.Value].RiverEdges = 1 << 1; // stale off-map bit from older data
        state.SetRiver(top, 1, false);
        Assert.Equal(0, state.Plots[top.Value].RiverEdges);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void CliffEdgesMirrorAcrossNeighborsAndOnlyTheHigherSideLifts(bool wrap)
    {
        var state = new GameState { Map = new(4, 3, wrap), Plots = Enumerable.Range(0, 12).Select(_ => new Plot()).ToArray() };
        static int Lift(GameState state, TileId tile, int direction) => state.CliffLifts(tile) & (1 << direction);
        foreach (var tile in state.Grid.Tiles)
            for (int direction = 0; direction < 6; direction++)
            {
                // Each edge is visited on its own heights, so the named side stands one tier above the other.
                state.Plots[tile.Value].Height = Levels.Hills;
                if (state.Grid.Neighbor(tile, direction) is { } low) state.Plots[low.Value].Height = Levels.Flat;
                state.SetCliff(tile, direction, true);
                if (state.Grid.Neighbor(tile, direction) is { } next)
                {
                    int mirror = (direction + 3) % 6;
                    Assert.NotEqual(0, state.Plots[tile.Value].CliffEdges & (1 << direction));
                    Assert.NotEqual(0, state.Plots[next.Value].CliffEdges & (1 << mirror));
                    Assert.NotEqual(0, Lift(state, tile, direction));
                    Assert.Equal(0, Lift(state, next, mirror));
                    var copy = state.Clone();
                    state.SetCliff(tile, direction, false);
                    Assert.NotEqual(0, copy.Plots[tile.Value].CliffEdges & (1 << direction));
                    Assert.NotEqual(0, Lift(copy, tile, direction));
                    Assert.Equal(0, state.Plots[tile.Value].CliffEdges & (1 << direction));
                    Assert.Equal(0, state.Plots[next.Value].CliffEdges & (1 << mirror));
                    Assert.Equal(0, Lift(state, next, mirror));
                }
                else
                {
                    // Off-map edges never carry a cliff, and a stale bit is cleared by either setting or clearing.
                    Assert.Equal(0, state.Plots[tile.Value].CliffEdges & (1 << direction));
                    state.Plots[tile.Value].CliffEdges |= (byte)(1 << direction);
                    state.SetCliff(tile, direction, true);
                    Assert.Equal(0, state.Plots[tile.Value].CliffEdges & (1 << direction));
                }
            }
        Assert.All(state.Plots, p => Assert.Equal(0, p.CliffEdges));
        Assert.All(state.Grid.Tiles, t => Assert.Equal(0, state.CliffLifts(t)));
    }

    [Fact]
    public void SetCliffRaisesTheNamedSideAndNeverLowersIt()
    {
        var state = new GameState { Map = new(8, 4, false), Plots = Enumerable.Range(0, 32).Select(_ => new Plot()).ToArray() };
        var high = new TileId(10);
        var low = state.Grid.Neighbor(high, 0)!.Value;
        state.SetCliff(high, 0, true);
        Assert.Equal(Levels.Hills, state.Plots[high.Value].Height);
        Assert.Equal(Levels.Flat, state.Plots[low.Value].Height);
        state.SetCliff(high, 0, false);
        Assert.Equal(Levels.Hills, state.Plots[high.Value].Height);
        // A peak stays at the top tier rather than climbing above it, even over flat ground.
        state.Plots[high.Value].Height = Levels.Peak;
        state.SetCliff(high, 0, true);
        Assert.Equal(Levels.Peak, state.Plots[high.Value].Height);
        // Heights only ever rise, so re-setting a cliff never flattens a hill.
        state.Plots[high.Value].Height = Levels.Hills;
        state.Plots[low.Value].Height = Levels.Flat;
        state.SetCliff(high, 0, true);
        Assert.Equal(Levels.Hills, state.Plots[high.Value].Height);
    }

    [Fact]
    public void WrappedDistanceMatchesBreadthFirstPathsOnLargerMap()
    {
        var grid = new HexGrid(new(24, 16, true));
        int maximum = 0;
        foreach (var source in grid.Tiles)
        {
            var distances = BreadthFirstDistances(grid, source);
            foreach (var target in grid.Tiles)
            {
                Assert.Equal(distances[target], grid.Distance(source, target));
                maximum = Math.Max(maximum, distances[target]);
            }
        }
        Assert.Equal(maximum, grid.MaximumDistance);
    }

    private static Dictionary<TileId, int> BreadthFirstDistances(HexGrid grid, TileId source)
    {
        var distances = new Dictionary<TileId, int> { [source] = 0 };
        var queue = new Queue<TileId>();
        queue.Enqueue(source);
        while (queue.TryDequeue(out var tile))
            for (int direction = 0; direction < 6; direction++)
                if (grid.Neighbor(tile, direction) is { } next && distances.TryAdd(next, distances[tile] + 1))
                    queue.Enqueue(next);
        return distances;
    }

    [Fact]
    public void GameStateQueriesRiversAndCliffsConsistently()
    {
        var state = new GameState { Map = new(8, 4, false), Plots = Enumerable.Range(0, 32).Select(_ => new Plot()).ToArray() };
        var high = new TileId(10);
        var low = state.Grid.Neighbor(high, 0)!.Value;

        // River queries
        Assert.False(state.HasRiver(high, 0));
        Assert.False(state.HasRiver(high, low));
        state.SetRiver(high, 0, true);
        Assert.True(state.HasRiver(high, 0));
        Assert.True(state.HasRiver(low, 3));
        Assert.True(state.HasRiver(high, low));
        Assert.True(state.HasRiver(low, high));

        // Cliff queries
        Assert.False(state.HasCliff(high, 0));
        Assert.False(state.HasCliff(high, low));

        state.SetCliff(high, 0, true);
        Assert.True(state.HasCliff(high, 0));
        Assert.True(state.HasCliff(low, 3));
        Assert.True(state.HasCliff(high, low));
        Assert.True(state.HasCliff(low, high));
    }

    [Fact]
    public void PixelRoundTrip()
    {
        foreach (var h in Hex.Range(new Hex(0, 0), 6))
        {
            var (x, y) = h.ToPixel(10);
            Assert.Equal(h, Hex.FromPixel(x, y, 10));
        }
    }
}
