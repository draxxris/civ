using Ariel.Game;
using Xunit;

namespace Ariel.Tests;

public class StateInvariantsTests
{
    private static GameState MinimalState(int width = 4, int height = 3, bool wrap = false)
    {
        var state = new GameState
        {
            Map = new(width, height, wrap),
            Plots = Enumerable.Range(0, width * height).Select(_ => new Plot { Terrain = "base:grass" }).ToArray(),
        };
        state.AddTeam(new Team { Id = 0 });
        state.AddTeam(new Team { Id = 1 });
        state.AddPlayer(new Player { Id = 0, TeamId = 0 });
        state.AddPlayer(new Player { Id = 1, TeamId = 1 });
        return state;
    }

    // CA8: Canonical HexEdgeId and CornerId
    [Theory]
    [InlineData(4, 3, false)]
    [InlineData(4, 3, true)]
    [InlineData(2, 3, true)]
    public void HexEdgeId_is_canonical_symmetric_and_null_off_map(int width, int height, bool wrap)
    {
        var grid = new HexGrid(new(width, height, wrap));
        foreach (var tile in grid.Tiles)
        {
            for (int d = 0; d < 6; d++)
            {
                var neighbor = grid.Neighbor(tile, d);
                var edge = grid.CanonicalEdge(tile, d);
                if (neighbor is null)
                {
                    Assert.Null(edge);
                    continue;
                }
                Assert.NotNull(edge);
                int opp = HexGrid.OppositeDirection(d);
                var mirror = grid.CanonicalEdge(neighbor.Value, opp);
                Assert.Equal(edge, mirror);
                Assert.True(edge.Value.Tile.Value <= Math.Max(tile.Value, neighbor.Value.Value));
                Assert.Equal(Math.Min(tile.Value, neighbor.Value.Value), edge.Value.Tile.Value);
                Assert.True(grid.TryEdge(tile, neighbor.Value, out var fromPair));
                Assert.True(grid.TryEdge(neighbor.Value, tile, out var fromReverse));
                Assert.Equal(fromPair, fromReverse);
            }
        }
        Assert.False(grid.TryEdge(new TileId(0), new TileId(grid.Count - 1), out _));
        Assert.Throws<ArgumentOutOfRangeException>(() => HexGrid.OppositeDirection(-1));
        Assert.Throws<ArgumentOutOfRangeException>(() => HexGrid.OppositeDirection(6));
    }

    [Fact]
    public void HexCorners_rejects_out_of_range_CornerId()
    {
        var corners = new HexCorners(new HexGrid(new(4, 3, false)));
        Assert.False(corners.IsCorner(new CornerId(-1)));
        Assert.False(corners.IsCorner(new CornerId(corners.Count)));
    }

    // CA9: Entity, Plot, and Visibility foreign-key integrity
    [Fact]
    public void AddCity_and_AddUnit_reject_unknown_owner_without_mutating_state()
    {
        var state = MinimalState();
        Assert.Throws<ArgumentException>(() => state.AddCity(new City { Owner = 99, Position = new Hex(0, 0) }));
        Assert.Throws<ArgumentException>(() => state.AddUnit(new Unit { Owner = 99, Position = new Hex(0, 0), Type = "base:warrior" }));
        Assert.Empty(state.Cities);
        Assert.Empty(state.Units);
        Assert.Equal(1, state.NextCityId);
        Assert.Equal(1, state.NextUnitId);
    }

    [Fact]
    public void RebuildIndexes_validates_entity_plot_starting_plot_and_visibility_foreign_keys()
    {
        var badCityOwner = MinimalState();
        badCityOwner.Cities.Add(new City { Id = 1, Owner = 99, Position = new Hex(0, 0) });
        Assert.Throws<InvalidDataException>(() => badCityOwner.RebuildIndexes());

        var badUnitOwner = MinimalState();
        badUnitOwner.Units.Add(new Unit { Id = 1, Owner = 99, Position = new Hex(0, 0), Type = "base:warrior" });
        Assert.Throws<InvalidDataException>(() => badUnitOwner.RebuildIndexes());

        var badPlotOwner = MinimalState();
        badPlotOwner.Plots[0].Owner = 99;
        Assert.Throws<InvalidDataException>(() => badPlotOwner.RebuildIndexes());

        var badPlotCulture = MinimalState();
        badPlotCulture.Plots[0].Culture[99] = 10;
        Assert.Throws<InvalidDataException>(() => badPlotCulture.RebuildIndexes());

        var badStartingPlot = MinimalState();
        badStartingPlot.Players[0].StartingPlot = new TileId(badStartingPlot.Plots.Length);
        Assert.Throws<InvalidDataException>(() => badStartingPlot.RebuildIndexes());

        var badVisible = MinimalState();
        badVisible.Plots[0].Visible.Add(99);
        Assert.Throws<InvalidDataException>(() => badVisible.RebuildIndexes());

        var badRevealed = MinimalState();
        badRevealed.Plots[0].Revealed.Add(99);
        Assert.Throws<InvalidDataException>(() => badRevealed.RebuildIndexes());

        var badSnapshot = MinimalState();
        badSnapshot.Plots[0].RevealedSnapshots[99] = new RevealedPlotSnapshot("base:grass", PlotKind.Flat, false, 0, null, null, null, null, null);
        Assert.Throws<InvalidDataException>(() => badSnapshot.RebuildIndexes());
    }

    // CA10: Team.Wars symmetry and referential integrity
    [Fact]
    public void RebuildIndexes_rejects_self_war_unknown_war_and_asymmetric_war()
    {
        var selfWar = MinimalState();
        selfWar.Teams[0].Wars.Add(0);
        Assert.Throws<InvalidDataException>(() => selfWar.RebuildIndexes());

        var unknownWar = MinimalState();
        unknownWar.Teams[0].Wars.Add(99);
        Assert.Throws<InvalidDataException>(() => unknownWar.RebuildIndexes());

        var asymmetric = MinimalState();
        asymmetric.Teams[0].Wars.Add(1);
        Assert.Throws<InvalidDataException>(() => asymmetric.RebuildIndexes());

        asymmetric.Teams[1].Wars.Add(0);
        asymmetric.RebuildIndexes();
        Assert.Contains(1, asymmetric.TeamById(0).Wars);
        Assert.Contains(0, asymmetric.TeamById(1).Wars);
    }

    // CA13: Canonical axial coordinates in RebuildIndexes
    [Fact]
    public void RebuildIndexes_canonicalizes_wrap_image_city_and_unit_positions()
    {
        var state = MinimalState(width: 4, height: 3, wrap: true);
        var wrappedHex = HexGrid.FromOffset(-1, 1); // wraps to (3, 1)
        Assert.False(state.Grid.Contains(wrappedHex));
        var canonical = state.Grid.Normalize(wrappedHex);

        var city = new City { Id = 1, Owner = 0, Position = wrappedHex };
        var unit = new Unit { Id = 1, Owner = 0, Position = wrappedHex, Type = "base:warrior" };
        state.Cities.Add(city);
        state.Units.Add(unit);
        state.RebuildIndexes();

        Assert.Equal(canonical, city.Position);
        Assert.Equal(canonical, unit.Position);
        Assert.True(state.Grid.Contains(city.Position));
        Assert.True(state.Grid.Contains(unit.Position));
    }

    // CA14: River and cliff edge mirroring & off-map absence
    [Fact]
    public void RebuildIndexes_rejects_unmirrored_and_off_map_river_or_cliff_edges()
    {
        var unmirroredRiver = MinimalState();
        unmirroredRiver.Plots[0].RiverEdges = 1 << 0; // East edge to tile 1, not mirrored
        Assert.Throws<InvalidDataException>(() => unmirroredRiver.RebuildIndexes());

        var offMapRiver = MinimalState();
        offMapRiver.Plots[0].RiverEdges = 1 << 3; // West edge of (0,0) on non-wrapping map is off-map
        Assert.Throws<InvalidDataException>(() => offMapRiver.RebuildIndexes());

        var unmirroredCliff = MinimalState();
        unmirroredCliff.Plots[0].CliffEdges = 1 << 0;
        Assert.Throws<InvalidDataException>(() => unmirroredCliff.RebuildIndexes());

        var offMapCliff = MinimalState();
        offMapCliff.Plots[0].CliffEdges = 1 << 3;
        Assert.Throws<InvalidDataException>(() => offMapCliff.RebuildIndexes());

        // Mirrored edges across wrap seam succeed
        var valid = MinimalState(width: 4, height: 3, wrap: true);
        valid.SetRiver(valid.Grid.TileAt(0, 1), 3, true);
        valid.SetCliff(valid.Grid.TileAt(0, 1), 0, true);
        valid.RebuildIndexes();
        Assert.True(valid.HasRiver(valid.Grid.TileAt(0, 1), valid.Grid.TileAt(3, 1)));
        Assert.True(valid.HasCliff(valid.Grid.TileAt(0, 1), valid.Grid.TileAt(1, 1)));
    }

    // CA16: Nonnegative and bounded Team.Id / Player.Id
    [Fact]
    public void Team_and_Player_ids_must_be_nonnegative_and_bounded()
    {
        var state = MinimalState();
        Assert.Throws<ArgumentOutOfRangeException>(() => state.AddTeam(new Team { Id = -1 }));
        Assert.Throws<ArgumentOutOfRangeException>(() => state.AddTeam(new Team { Id = GameState.MaxTeamId + 1 }));
        Assert.Throws<ArgumentOutOfRangeException>(() => state.AddPlayer(new Player { Id = -1, TeamId = 0 }));
        Assert.Throws<ArgumentOutOfRangeException>(() => state.AddPlayer(new Player { Id = GameState.MaxPlayerId + 1, TeamId = 0 }));

        var negTeam = MinimalState();
        negTeam.Teams.Add(new Team { Id = -2 });
        Assert.Throws<InvalidDataException>(() => negTeam.RebuildIndexes());

        var hugeTeam = MinimalState();
        hugeTeam.Teams.Add(new Team { Id = GameState.MaxTeamId + 1 });
        Assert.Throws<InvalidDataException>(() => hugeTeam.RebuildIndexes());

        var negPlayer = MinimalState();
        negPlayer.Players.Add(new Player { Id = -1, TeamId = 0 });
        Assert.Throws<InvalidDataException>(() => negPlayer.RebuildIndexes());

        var hugePlayer = MinimalState();
        hugePlayer.Players.Add(new Player { Id = GameState.MaxPlayerId + 1, TeamId = 0 });
        Assert.Throws<InvalidDataException>(() => hugePlayer.RebuildIndexes());
    }

    // CA17: Two-pass monotonic ID watermarks & order ID normalization
    [Fact]
    public void RebuildIndexes_and_NormalizeOrderIds_use_two_pass_watermarks_without_collision()
    {
        var state = MinimalState();
        state.NextCityId = 0;
        state.NextUnitId = -5;
        state.Cities.Add(new City
        {
            Id = 0, Owner = 0, Position = new Hex(0, 0), NextOrderId = 0,
            ProductionQueue = [new ProductionOrder(0, "base:unit", "base:warrior"), new ProductionOrder(1, "base:unit", "base:warrior")],
        });
        state.Cities.Add(new City { Id = 1, Owner = 0, Position = new Hex(1, 0) });
        state.Units.Add(new Unit { Id = 0, Owner = 0, Position = new Hex(0, 0), Type = "base:warrior" });
        state.Units.Add(new Unit { Id = 1, Owner = 0, Position = new Hex(1, 0), Type = "base:warrior" });

        state.RebuildIndexes();

        Assert.Equal([2, 1], state.Cities.Select(c => c.Id));
        Assert.Equal(3, state.NextCityId);
        Assert.Equal([2, 1], state.Units.Select(u => u.Id));
        Assert.Equal(3, state.NextUnitId);
        Assert.Equal([2, 1], state.Cities[0].ProductionQueue.Select(o => o.Id));
        Assert.Equal(3, state.Cities[0].NextOrderId);

        // Duplicate positive order IDs throw
        var dupOrderCity = new City
        {
            Id = 5, Owner = 0, Position = new Hex(2, 0),
            ProductionQueue = [new ProductionOrder(4, "base:unit", "base:warrior"), new ProductionOrder(4, "base:unit", "base:warrior")],
        };
        Assert.Throws<InvalidDataException>(() => dupOrderCity.NormalizeOrderIds());
    }

    // CA43: FindOrder and IndexOfOrder are pure reads
    [Fact]
    public void City_FindOrder_and_IndexOfOrder_do_not_mutate_unnormalized_queue()
    {
        var city = new City
        {
            Id = 1, Owner = 0, Position = new Hex(0, 0), NextOrderId = 1,
            ProductionQueue = [new ProductionOrder(0, "base:unit", "base:warrior")],
        };
        Assert.Null(city.FindOrder(1));
        Assert.Equal(-1, city.IndexOfOrder(1));
        Assert.Equal(0, city.ProductionQueue[0].Id);
        Assert.Equal(1, city.NextOrderId);
    }
}
