using Ariel.Content.Schema;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class CliffRulesTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private static T Service<T>(Simulation sim) where T : class => sim.Content.Services.Get<T>().Single();
    private static bool Water(Simulation sim, TileId tile) => sim.Content.Get<TerrainDef>(sim.State.Plots[tile.Value].Terrain).IsWater;
    private static bool Sea(Simulation sim, TileId tile) => Water(sim, tile) && !sim.State.Plots[tile.Value].IsLake;
    private static byte CliffMask(Simulation sim, TileId tile) => sim.State.Plots[tile.Value].CliffEdges;
    private static byte LiftMask(Simulation sim, TileId tile) => sim.State.CliffLifts(tile);
    private static void SetCliff(Simulation sim, TileId tile, int direction, bool present) => sim.State.SetCliff(tile, direction, present);
    private static bool Cliff(Simulation sim, TileId tile, int direction) => (CliffMask(sim, tile) & (1 << direction)) != 0;
    private static int[] SeaEdges(Simulation sim, TileId tile) => Enumerable.Range(0, 6)
        .Where(d => sim.State.Grid.Neighbor(tile, d) is { } next && Sea(sim, next)).ToArray();
    private static Unit Add(Simulation sim, int tile, string type, int owner = 0)
    {
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = owner, Type = type, Position = sim.State.Grid.HexOf(new(tile)) };
        sim.State.AddUnit(unit);
        Service<IUnitService>(sim).Initialize(sim, unit.Id);
        Service<IVisibilityService>(sim).Recompute(sim);
        return unit;
    }
    private static MoveUnitPathCommand Move(Unit unit, Hex destination) => new() { Player = unit.Owner, Unit = unit.Id, Path = [destination] };

    [Theory]
    [InlineData("world:continents")]
    [InlineData("world:inland_sea")]
    [InlineData("world:king_of_the_hill")]
    [InlineData("world:new_world")]
    [InlineData("world:twin_continents")]
    [InlineData("world:great_plains")]
    [Trait("Category", "WorldGen")]
    public void Generated_cliffs_have_beaches_and_open_river_mouths(string generator)
    {
        foreach (ulong seed in new ulong[] { 1, 42 })
        {
            var settings = GameFactory.Settings(seed) with { MapGenerator = generator };
            var sim = new Simulation(mods.Content, settings);
            // Generation builds a legal map by itself; nothing repairs it afterwards.
            Assert.Empty(Service<IMapGeometry>(sim).Report(sim));
            var coast = sim.State.Grid.Tiles.Where(t => !Water(sim, t))
                .Select(t => (Tile: t, Edges: SeaEdges(sim, t))).Where(c => c.Edges.Length > 0).ToArray();
            // The generator fills a share of the sea edges instead of rolling per edge: some but not most sea edges
            // become cliffs. Cliffs are mirrored onto the sea plot, so they are counted from the land side only. The
            // exact share is a tuning knob, so it is deliberately not restated here.
            int cliffs = coast.Sum(c => c.Edges.Count(d => Cliff(sim, c.Tile, d)));
            Assert.InRange(cliffs, 1, coast.Sum(c => c.Edges.Length) / 2);
            var terraces = new List<(TileId High, int Direction)>();
            foreach (var tile in sim.State.Grid.Tiles)
                foreach (int direction in Enumerable.Range(0, 6).Where(d => Cliff(sim, tile, d)))
                {
                    var next = sim.State.Grid.Neighbor(tile, direction);
                    Assert.NotNull(next);
                    Assert.True(Cliff(sim, next.Value, (direction + 3) % 6));
                    int mirror = (direction + 3) % 6;
                    bool lifted = (LiftMask(sim, tile) & (1 << direction)) != 0;
                    bool mirrored = (LiftMask(sim, next.Value) & (1 << mirror)) != 0;
                    Assert.NotEqual(lifted, mirrored);
                    bool water = Water(sim, tile), otherWater = Water(sim, next.Value);
                    if (water || otherWater)
                    {
                        Assert.True(water != otherWater, "A cliff needs land on exactly one side, or land on both.");
                        Assert.False(sim.State.Plots[water ? tile.Value : next.Value.Value].IsLake);
                        bool landHigh = (LiftMask(sim, water ? next.Value : tile) & (1 << (water ? mirror : direction))) != 0;
                        Assert.True(landHigh, "Water never stands above land.");
                        continue;
                    }
                    // A terrace joins two tiles of one walkable area and lifts exactly the higher side.
                    Assert.Equal(sim.State.Plots[tile.Value].AreaId, sim.State.Plots[next.Value.Value].AreaId);
                    int step = Math.Abs(sim.State.Plots[tile.Value].Height - sim.State.Plots[next.Value.Value].Height);
                    var highPlot = sim.State.Plots[(lifted ? tile : next.Value).Value];
                    Assert.True(highPlot.Kind == PlotKind.Peak ? step <= 2 : step == 1,
                        "A terrace steps one tier, or two below a peak, and a peak is never the low side.");
                    // The tier rule states the peak side twice, so assert it directly: a two-tier step only exists below
                    // a peak, and the low side of any generated cliff is never a peak.
                    Assert.NotEqual(PlotKind.Peak, sim.State.Plots[(lifted ? next.Value : tile).Value].Kind);
                    if (step == 2) Assert.Equal(PlotKind.Peak, highPlot.Kind);
                    if (lifted) terraces.Add((tile, direction));
                }
            // Every land area stays connected without crossing a cliff, so the area id still means walkable.
            foreach (var area in sim.State.Grid.Tiles.Where(t => !Water(sim, t)).GroupBy(t => sim.State.Plots[t.Value].AreaId))
            {
                var members = area.Select(t => t.Value).ToHashSet();
                var reached = new HashSet<int> { area.First().Value };
                var queue = new Queue<int>(reached);
                while (queue.Count > 0)
                {
                    var tile = new TileId(queue.Dequeue());
                    for (int d = 0; d < 6; d++)
                    {
                        if (Cliff(sim, tile, d)) continue;
                        if (sim.State.Grid.Neighbor(tile, d) is not { } next || reached.Contains(next.Value)) continue;
                        if (Water(sim, next)) continue;
                        reached.Add(next.Value);
                        queue.Enqueue(next.Value);
                    }
                }
                Assert.Equal(members.Count, reached.Count);
            }
            // Separate terraces leave two tiles of raised ground between them. Neighbouring raised tiles are one raised
            // mass, so a plateau or a long bluff is allowed: a pair of cliffs counts as separate only when their raised
            // sides are not joined through raised tiles.
            var raisedTiles = sim.State.Grid.Tiles.Where(t => LiftMask(sim, t) != 0).Select(t => t.Value).ToHashSet();
            bool SameMass(TileId a, TileId b)
            {
                var seen = new HashSet<int> { a.Value };
                var queue = new Queue<int>(seen);
                while (queue.Count > 0)
                {
                    var tile = new TileId(queue.Dequeue());
                    if (tile == b) return true;
                    foreach (var neighbor in sim.State.Grid.Neighbors(tile))
                        if (raisedTiles.Contains(neighbor.Value) && seen.Add(neighbor.Value)) queue.Enqueue(neighbor.Value);
                }
                return false;
            }
            for (int i = 0; i < terraces.Count; i++)
                for (int j = i + 1; j < terraces.Count; j++)
                {
                    if (SameMass(terraces[i].High, terraces[j].High)) continue;
                    int high = sim.State.Grid.Distance(terraces[i].High, terraces[j].High);
                    if (high <= 1) continue;
                    Assert.True(high >= 3, "Separate terraces need two tiles of raised ground between them.");
                }
            foreach (var area in coast.GroupBy(c => sim.State.Plots[c.Tile.Value].AreaId))
            {
                int seaEdges = area.Sum(c => c.Edges.Length);
                int beaches = area.Sum(c => c.Edges.Count(d => !Cliff(sim, c.Tile, d)));
                int size = sim.State.Plots.Count(p => p.AreaId == area.Key);
                Assert.True(beaches >= (size <= 4 ? (seaEdges + 1) / 2 : 1));
            }
            foreach (var start in sim.State.Players.Select(p => p.StartingPlot!.Value))
            {
                var seaEdges = SeaEdges(sim, start);
                if (seaEdges.Length > 0) Assert.Contains(seaEdges, d => !Cliff(sim, start, d));
            }
            foreach (var c in coast)
            {
                byte rivers = sim.State.Plots[c.Tile.Value].RiverEdges;
                // A river reaches the sea at a corner of a sea edge, between the two edges next to it; that plot stays a
                // beach on every sea edge, so the mouth is open water.
                int mouthEdges = c.Edges.Aggregate(0, (mask, d) => mask | (1 << ((d + 5) % 6)) | (1 << ((d + 1) % 6)));
                if ((rivers & mouthEdges) != 0)
                    Assert.Equal(0, CliffMask(sim, c.Tile) & c.Edges.Aggregate(0, (mask, d) => mask | (1 << d)));
                foreach (int d in c.Edges.Where(d => Cliff(sim, c.Tile, d)))
                    Assert.Equal(0, rivers & ((1 << d) | (1 << ((d + 5) % 6)) | (1 << ((d + 1) % 6))));
            }
        }
    }

    /// <summary>A river beside a cliff runs at its foot: no generated river ends on the brink, where its last edge runs
    /// beside the raised tile up to a corner of the face with no river going on past it.</summary>
    [Theory]
    [InlineData("world:continents")]
    [InlineData("world:inland_sea")]
    [InlineData("world:king_of_the_hill")]
    [InlineData("world:new_world")]
    [InlineData("world:twin_continents")]
    [InlineData("world:great_plains")]
    [Trait("Category", "WorldGen")]
    public void Generated_rivers_never_end_on_a_cliff_brink(string generator)
    {
        foreach (ulong seed in new ulong[] { 1, 2, 3, 42 })
        {
            var sim = new Simulation(mods.Content, GameFactory.Settings(seed) with { MapGenerator = generator });
            var grid = sim.State.Grid;
            var corners = new HexCorners(grid);
            Span<CornerEdge> edges = stackalloc CornerEdge[3];
            bool River(TileId tile, int direction) => (sim.State.Plots[tile.Value].RiverEdges & (1 << direction)) != 0;
            foreach (var high in grid.Tiles)
                for (int direction = 0; direction < 6; direction++)
                {
                    if ((LiftMask(sim, high) & (1 << direction)) == 0 || Water(sim, grid.Neighbor(high, direction)!.Value)) continue;
                    var (from, to) = corners.Ends(high, direction);
                    foreach (int corner in new[] { from, to })
                    {
                        int count = corners.Edges(corner, edges);
                        var rivers = new List<CornerEdge>();
                        for (int i = 0; i < count; i++) if (River(edges[i].Tile, edges[i].Direction)) rivers.Add(edges[i]);
                        if (rivers.Count != 1) continue;
                        var only = rivers[0];
                        var across = grid.Neighbor(only.Tile, only.Direction);
                        bool face = only.Tile == high && only.Direction == direction
                            || across == high && (only.Direction + 3) % 6 == direction;
                        Assert.False(!face && (only.Tile == high || across == high),
                            $"{generator} seed {seed}: a river ends on the brink of the cliff on tile {high.Value} edge {direction}");
                    }
                }
        }
    }

    /// <summary>A river keeps at least an edge away from the high side of a cliff's end: at a corner where a terrace's
    /// face stops, the raised tile's other edge carries no river. A river there would run on the raised ground right up to
    /// where the face starts, with the foot below it, and climb or fall at the very end of the wall.</summary>
    [Theory]
    [InlineData("world:continents")]
    [InlineData("world:inland_sea")]
    [InlineData("world:king_of_the_hill")]
    [InlineData("world:new_world")]
    [InlineData("world:twin_continents")]
    [InlineData("world:great_plains")]
    [Trait("Category", "WorldGen")]
    public void Generated_rivers_keep_off_the_high_side_of_a_cliffs_end(string generator)
    {
        foreach (ulong seed in new ulong[] { 1, 2, 3, 42 })
        {
            var sim = new Simulation(mods.Content, GameFactory.Settings(seed) with { MapGenerator = generator });
            var grid = sim.State.Grid;
            var corners = new HexCorners(grid);
            Span<CornerEdge> edges = stackalloc CornerEdge[3];
            foreach (var high in grid.Tiles)
                for (int direction = 0; direction < 6; direction++)
                {
                    if ((LiftMask(sim, high) & (1 << direction)) == 0 || Water(sim, grid.Neighbor(high, direction)!.Value)) continue;
                    var (from, to) = corners.Ends(high, direction);
                    foreach (int corner in new[] { from, to })
                    {
                        int count = corners.Edges(corner, edges), cliffs = 0;
                        bool river = false;
                        for (int i = 0; i < count; i++)
                        {
                            var edge = edges[i];
                            var across = grid.Neighbor(edge.Tile, edge.Direction);
                            if (Cliff(sim, edge.Tile, edge.Direction)) { cliffs++; continue; }
                            if ((edge.Tile == high || across == high)
                                && (sim.State.Plots[edge.Tile.Value].RiverEdges & (1 << edge.Direction)) != 0) river = true;
                        }
                        var at = grid.OffsetOf(high);
                        Assert.False(cliffs == 1 && river,
                            $"{generator} seed {seed}: a river runs on the high side of the end of the cliff on tile ({at.Col}, {at.Row}) edge {direction}");
                    }
                }
        }
    }

    /// <summary>A terrace never lifts a river: no river edge beside a cliff's raised tile stands above the river edges at
    /// both of its ends, where the water would climb onto the raise and fall straight back off it. An edge stands at the
    /// lower of its two tiles' heights.</summary>
    [Theory]
    [InlineData("world:continents")]
    [InlineData("world:inland_sea")]
    [InlineData("world:king_of_the_hill")]
    [InlineData("world:new_world")]
    [InlineData("world:twin_continents")]
    [InlineData("world:great_plains")]
    [Trait("Category", "WorldGen")]
    public void Generated_terraces_never_lift_a_river_over_its_neighbours(string generator)
    {
        foreach (ulong seed in new ulong[] { 1, 2, 3, 42 })
        {
            var sim = new Simulation(mods.Content, GameFactory.Settings(seed) with { MapGenerator = generator });
            var grid = sim.State.Grid;
            var plots = sim.State.Plots;
            var corners = new HexCorners(grid);
            Span<CornerEdge> edges = stackalloc CornerEdge[3];
            int? Level(TileId tile, int direction) =>
                (plots[tile.Value].RiverEdges & (1 << direction)) != 0 && grid.Neighbor(tile, direction) is { } other
                    ? Math.Min(plots[tile.Value].Height, plots[other.Value].Height) : null;
            foreach (var high in grid.Tiles)
            {
                // Only terraces: a sea cliff stands on ground the land already had.
                if (!Enumerable.Range(0, 6).Any(d => (LiftMask(sim, high) & (1 << d)) != 0 && !Water(sim, grid.Neighbor(high, d)!.Value)))
                    continue;
                for (int direction = 0; direction < 6; direction++)
                {
                    if (Level(high, direction) is not { } level) continue;
                    var (from, to) = corners.Ends(high, direction);
                    bool lowerAtBoth = true;
                    foreach (int corner in new[] { from, to })
                    {
                        int count = corners.Edges(corner, edges);
                        bool lower = false;
                        for (int i = 0; i < count; i++)
                            if (Level(edges[i].Tile, edges[i].Direction) is { } other && other < level) lower = true;
                        lowerAtBoth &= lower;
                    }
                    Assert.False(lowerAtBoth, $"{generator} seed {seed}: the river on tile {high.Value} edge {direction} climbs onto a terrace");
                }
            }
        }
    }

    /// <summary>A river never runs on the slope at a cliff's end: where a terrace raised a tile, every edge of it that
    /// carries a river and steps down to land is a cliff, so the river runs at the foot of the face rather than cutting a
    /// channel into the slope. A tile counts as raised when it stands above the height its relief gives it.</summary>
    [Theory]
    [InlineData("world:continents")]
    [InlineData("world:inland_sea")]
    [InlineData("world:king_of_the_hill")]
    [InlineData("world:new_world")]
    [InlineData("world:twin_continents")]
    [InlineData("world:great_plains")]
    [Trait("Category", "WorldGen")]
    public void Generated_rivers_never_run_on_the_slope_at_a_cliffs_end(string generator)
    {
        foreach (ulong seed in new ulong[] { 1, 2, 3, 42 })
        {
            var sim = new Simulation(mods.Content, GameFactory.Settings(seed) with { MapGenerator = generator });
            var grid = sim.State.Grid;
            var plots = sim.State.Plots;
            foreach (var tile in grid.Tiles)
            {
                var plot = plots[tile.Value];
                if (Water(sim, tile)) continue;
                sbyte natural = plot.Kind switch { PlotKind.Peak => Levels.Peak, PlotKind.Hills => Levels.Hills, _ => Levels.Flat };
                if (plot.Height <= natural) continue;
                for (int direction = 0; direction < 6; direction++)
                {
                    if ((plot.RiverEdges & (1 << direction)) == 0 || Cliff(sim, tile, direction)) continue;
                    if (grid.Neighbor(tile, direction) is not { } next || Water(sim, next)) continue;
                    Assert.False(plots[next.Value].Height < plot.Height,
                        $"{generator} seed {seed}: the river on tile {tile.Value} edge {direction} runs on the slope at a cliff's end");
                }
            }
        }
    }

    /// <summary>Generated cliffs read as ridges, not lumps or walls: a cliff, its edges joined end to end over the same
    /// kind of ground below (sea or land), raises from two to five tiles. The areas and slope passes can still wear one
    /// down to a single tile, so a few may be shorter, never longer. Inland cliffs mostly run past a tile rather than
    /// curl round it: few of the tiles they touch have cliffs to other land on three or more sides.</summary>
    [Theory]
    [InlineData("world:continents")]
    [InlineData("world:inland_sea")]
    [InlineData("world:great_plains")]
    [Trait("Category", "WorldGen")]
    public void Generated_cliffs_run_two_to_five_tiles(string generator)
    {
        var lengths = new List<int>();
        int touched = 0, curled = 0;
        foreach (ulong seed in new ulong[] { 1, 2, 42 })
        {
            var sim = new Simulation(mods.Content, GameFactory.Settings(seed) with { MapGenerator = generator });
            var grid = sim.State.Grid;
            var corners = new HexCorners(grid);
            foreach (var tile in grid.Tiles.Where(t => !Water(sim, t)))
            {
                int sides = Enumerable.Range(0, 6).Count(d => Cliff(sim, tile, d) && !Water(sim, grid.Neighbor(tile, d)!.Value));
                if (sides > 0) touched++;
                if (sides >= 3) curled++;
            }
            foreach (bool sea in new[] { true, false })
            {
                // Each cliff edge once, from its high side, grouped where edges share a corner.
                var edges = new List<(TileId High, int Direction)>();
                foreach (var tile in grid.Tiles)
                    for (int d = 0; d < 6; d++)
                        if ((LiftMask(sim, tile) & (1 << d)) != 0 && Water(sim, grid.Neighbor(tile, d)!.Value) == sea)
                            edges.Add((tile, d));
                var at = new Dictionary<int, List<int>>();
                for (int i = 0; i < edges.Count; i++)
                {
                    var (from, to) = corners.Ends(edges[i].High, edges[i].Direction);
                    foreach (int corner in new[] { from, to })
                        (at.TryGetValue(corner, out var list) ? list : at[corner] = []).Add(i);
                }
                var seen = new bool[edges.Count];
                for (int start = 0; start < edges.Count; start++)
                {
                    if (seen[start]) continue;
                    seen[start] = true;
                    var stack = new Stack<int>([start]);
                    var high = new HashSet<int>();
                    while (stack.TryPop(out int i))
                    {
                        high.Add(edges[i].High.Value);
                        var (from, to) = corners.Ends(edges[i].High, edges[i].Direction);
                        foreach (int corner in new[] { from, to })
                            foreach (int j in at[corner])
                                if (!seen[j]) { seen[j] = true; stack.Push(j); }
                    }
                    lengths.Add(high.Count);
                }
            }
        }
        Assert.NotEmpty(lengths);
        Assert.True(lengths.Max() <= 5, $"a cliff of {lengths.Max()} tiles");
        int short_ = lengths.Count(n => n < 2);
        Assert.True(short_ * 10 <= lengths.Count, $"{short_} of {lengths.Count} cliffs raise a single tile");
        Assert.True(curled * 10 <= touched, $"{curled} of the {touched} tiles beside inland cliffs are ringed by them");
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Cargo_uses_beaches_for_boarding_and_landing_even_with_amphibious_training(bool amphibious)
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Plots[40].Terrain = "world:coast";
        var ship = Add(sim, 40, "military:cog");
        var cargo = Add(sim, 39, "military:warrior");
        if (amphibious) cargo.Promotions.Add("military:amphibious");
        SetCliff(sim, new(39), 0, true);
        var boarding = Move(cargo, ship.Position);
        var hash = sim.ComputeHash();
        Assert.False(sim.TryApply(boarding, out var error)); Assert.Equal("Cliff", error);
        Assert.Equal(hash, sim.ComputeHash());
        var path = Service<IPathfindingService>(sim).FindPath(sim, cargo.Id, ship.Position);
        Assert.NotNull(path);
        Assert.NotEqual(ship.Position, path.Steps[0]);
        // The next coast edge is a beach: walk around, then board the same transport.
        var beach = sim.State.Grid.Neighbors(new TileId(40)).First(t => t != new TileId(39) && !Water(sim, t)
            && sim.State.Grid.Neighbors(new TileId(39)).Contains(t));
        Assert.True(sim.TryApply(Move(cargo, sim.State.Grid.HexOf(beach)), out error), error);
        cargo.MovesLeft = 120;
        Assert.True(sim.TryApply(boarding, out error), error);
        Assert.Equal(ship.Id, cargo.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId);
        cargo.MovesLeft = 120;
        var cliffLand = sim.State.Grid.HexOf(new(39));
        Assert.Equal("Cliff", Service<IUnitService>(sim).ValidateUnload(sim, 0, cargo.Id, cliffLand));
        Assert.False(sim.TryApply(Move(cargo, cliffLand), out error)); Assert.Equal("Cliff", error);
        Assert.True(sim.TryApply(new UnloadUnitCommand { Player = 0, Unit = cargo.Id, Destination = sim.State.Grid.HexOf(beach) }, out error), error);
        Assert.Null(cargo.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId);
    }

    [Fact]
    public void Amphibious_assault_is_blocked_but_all_terrain_movement_ignores_cliffs()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Plots[40].Terrain = "world:coast";
        var ship = Add(sim, 40, "military:cog");
        var cargo = Add(sim, 40, "military:warrior");
        cargo.Promotions.Add("military:amphibious");
        Assert.True(sim.TryApply(new LoadUnitCommand { Player = 0, Unit = cargo.Id, Transport = ship.Id }, out var error), error);
        var enemy = Add(sim, 39, "military:warrior", 1);
        sim.State.SetWar(0, 1, true);
        SetCliff(sim, new(39), 0, true);
        Assert.False(sim.TryApply(Move(cargo, enemy.Position), out error)); Assert.Equal("Cliff", error);
        SetCliff(sim, new(39), 0, false);
        Assert.Null(Move(cargo, enemy.Position).Validate(sim)); // Same assault is legal via a beach.
        SetCliff(sim, new(39), 0, true);
        var gunship = Add(sim, 41, "military:gunship");
        SetCliff(sim, new(40), 0, true);
        Assert.True(sim.TryApply(Move(gunship, ship.Position), out error), error);
        Assert.True(sim.TryApply(Move(gunship, sim.State.Grid.HexOf(new(41))), out error), error);
    }

    [Fact]
    public void Ships_enter_and_leave_cities_only_across_beach_edges()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Plots[39].Terrain = "world:coast";
        sim.State.Plots[41].Terrain = "world:coast";
        var city = new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(new(40)) };
        sim.State.AddCity(city);
        SetCliff(sim, new(39), 0, true);
        var ship = Add(sim, 39, "military:cog");
        Assert.False(sim.TryApply(Move(ship, city.Position), out var error)); Assert.Equal("Cliff", error);
        var beachShip = Add(sim, 41, "military:cog");
        Assert.True(sim.TryApply(Move(beachShip, city.Position), out error), error);
        Assert.False(sim.TryApply(Move(beachShip, ship.Position), out error)); Assert.Equal("Cliff", error);
        beachShip.MovesLeft = 240;
        Assert.True(sim.TryApply(Move(beachShip, sim.State.Grid.HexOf(new(41))), out error), error);
    }

    [Fact]
    public void Founding_a_city_opens_one_beach_without_changing_other_cliffs()
    {
        var sim = GameFactory.Scenario(mods.Content);
        foreach (var next in sim.State.Grid.Neighbors(new TileId(39))) sim.State.Plots[next.Value].Terrain = "world:coast";
        for (int d = 0; d < 6; d++) SetCliff(sim, new(39), d, true);
        var settler = Add(sim, 39, "military:settler");
        Assert.True(sim.TryApply(new FoundCityWithSettlerCommand { Player = 0, Settler = settler.Id }, out var error), error);
        Assert.Single(SeaEdges(sim, new(39)), d => !Cliff(sim, new(39), d));
        Assert.Equal(62, CliffMask(sim, new(39))); // First direction is the deterministic beach.
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Scenario_and_load_keep_the_cliffs_authors_wrote_and_only_report_them(bool load)
    {
        var plots = Enumerable.Range(0, 96).Select(_ => new Plot { Terrain = "world:grass" }).ToArray();
        void Author(Simulation sim)
        {
            sim.State.Plots[40].Terrain = "world:coast";
            sim.State.Plots[42].Terrain = "world:coast"; sim.State.Plots[42].IsLake = true;
            SetCliff(sim, new(39), 0, true); // Land to the water plot 40 becomes.
            SetCliff(sim, new(40), 0, true); // Both sides turn to water afterwards.
            sim.State.Plots[41].Terrain = "world:coast";
            SetCliff(sim, new(41), 0, true); // Both sides are water.
            SetCliff(sim, new(50), 0, true); // A valid terrace, lifted on the named tile.
            SetCliff(sim, new(0), 1, true); // Off-map north edge, which SetCliff never writes.
        }
        var sim = Simulation.CreateScenario(mods.Content, GameFactory.Settings(), new(12, 8, true), plots, Author);
        if (load)
        {
            var rng = sim.Rng.State;
            sim = SaveGame.Load(mods.Content, SaveGame.Save(sim));
            Assert.Equal(rng, sim.Rng.State);
            Assert.Empty(sim.Events.Published);
        }
        // Nothing canonicalizes a map any more: every bit the author wrote survives the scenario and the save.
        Assert.Equal(1, CliffMask(sim, new(39)));
        Assert.Equal(1 | 8, CliffMask(sim, new(40))); // Its own east edge, and the mirror of 39's.
        Assert.Equal(1 | 8, CliffMask(sim, new(41))); // Its own east edge, and the mirror of 40's.
        Assert.Equal(1, CliffMask(sim, new(50)));
        Assert.Equal(8, CliffMask(sim, new(51)));
        Assert.Equal(1, LiftMask(sim, new(50)));
        Assert.Equal(0, LiftMask(sim, new(51)));
        Assert.Equal(0, CliffMask(sim, new(0)));
        // The two water-to-water edges and the heights left over the changed terrain are what the tool names.
        var problems = Service<IMapGeometry>(sim).Report(sim);
        var at = sim.State.Grid.OffsetOf(new TileId(40));
        Assert.Contains(problems, p => p.Contains($"tile ({at.Col}, {at.Row})") && p.Contains("two water plots"));
        Assert.Contains(problems, p => p.Contains($"tile ({at.Col}, {at.Row})") && p.Contains("height"));
    }

    [Fact]
    public void Land_terrace_blocks_land_movement_but_not_all_terrain_or_air()
    {
        var sim = GameFactory.Scenario(mods.Content);
        SetCliff(sim, new(39), 0, true); // Grass on both sides: a terrace whose lifted tile is 39.
        Assert.Equal(1, LiftMask(sim, new(39)));
        Assert.Equal(0, LiftMask(sim, new(40)));
        var warrior = Add(sim, 39, "military:warrior");
        Assert.False(sim.TryApply(Move(warrior, sim.State.Grid.HexOf(new(40))), out var error));
        Assert.Equal("Cliff", error);
        var gunship = Add(sim, 39, "military:gunship");
        Assert.True(sim.TryApply(Move(gunship, sim.State.Grid.HexOf(new(40))), out error), error);
    }

    [Fact]
    public void Report_names_a_terrace_that_would_cut_a_land_area_in_two()
    {
        // A land bridge through a band of ocean is the only way between the north and south halves of the map.
        var plots = Enumerable.Range(0, 25).Select(_ => new Plot { Terrain = "world:grass" }).ToArray();
        for (int col = 0; col < 5; col++)
            if (col != 2) plots[5 + col] = new Plot { Terrain = "world:ocean", Height = Levels.DeepWater };
        var sim = Simulation.CreateScenario(mods.Content, GameFactory.Settings(), new(5, 5, false), plots);
        var geometry = Service<IMapGeometry>(sim);
        var bridge = sim.State.Grid.TileAt(2, 1);
        var landEdges = Enumerable.Range(0, 6)
            .Where(d => sim.State.Grid.Neighbor(bridge, d) is { } next && !Water(sim, next)).ToArray();
        Assert.NotEmpty(landEdges);
        foreach (int d in landEdges) SetCliff(sim, bridge, d, true);
        var problems = geometry.Report(sim);
        Assert.Contains(problems, p => p.Contains("cut") && p.Contains("in two"));
        // The tool reports the sealed area; the map itself is left exactly as written.
        Assert.Equal(landEdges.Aggregate(0, (mask, d) => mask | (1 << d)), CliffMask(sim, bridge));
        // The bridge needs a way out on each side of the ocean band, so opening one north edge and one south edge reconnects.
        int Row(int d) => sim.State.Grid.OffsetOf(sim.State.Grid.Neighbor(bridge, d)!.Value).Row;
        SetCliff(sim, bridge, landEdges.First(d => Row(d) == 0), false);
        SetCliff(sim, bridge, landEdges.First(d => Row(d) == 2), false);
        Assert.DoesNotContain(geometry.Report(sim), p => p.Contains("cut"));
    }

    [Fact]
    public void Report_collects_every_violation_without_touching_the_map()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var geometry = Service<IMapGeometry>(sim);
        Assert.Empty(geometry.Report(sim));
        sim.State.Plots[5].Height = Levels.Peak; // Grass under it asks for flat ground.
        sim.State.Plots[6].CliffEdges |= 1;      // East edge with no mirror on plot 7.
        var problems = geometry.Report(sim);
        Assert.Contains(problems, p => p.Contains("tile (5, 0)") && p.Contains($"height {Levels.Peak}"));
        Assert.Contains(problems, p => p.Contains("tile (6, 0) direction E") && p.Contains("not mirrored"));
        // Reporting is the whole job: nothing was raised, lowered or cleared.
        Assert.Equal(Levels.Peak, sim.State.Plots[5].Height);
        Assert.Equal(1, CliffMask(sim, new(6)));
    }

    /// <summary>Author both presence bits of one edge without letting <see cref="GameState.SetCliff"/> repair the heights,
    /// so a test can stand a cliff on a step the contract forbids.</summary>
    private static void RawCliff(Simulation sim, TileId tile, int direction)
    {
        sim.State.Plots[tile.Value].CliffEdges |= (byte)(1 << direction);
        var next = sim.State.Grid.Neighbor(tile, direction)!.Value;
        sim.State.Plots[next.Value].CliffEdges |= (byte)(1 << ((direction + 3) % 6));
    }

    private static void OffsetOfTile(Simulation sim, TileId tile, out int col, out int row)
    {
        var at = sim.State.Grid.OffsetOf(tile);
        col = at.Col;
        row = at.Row;
    }

    [Fact]
    public void Report_names_a_peak_standing_on_the_low_side_of_a_cliff()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var peak = new TileId(39);
        var hill = new TileId(40);
        sim.State.Plots[peak.Value].Kind = PlotKind.Peak;
        sim.State.Plots[peak.Value].Height = Levels.Flat; // A peak authored at sea level is a data error by itself.
        sim.State.Plots[hill.Value].Kind = PlotKind.Hills;
        sim.State.Plots[hill.Value].Height = Levels.Hills;
        SetCliff(sim, hill, 3, true);
        OffsetOfTile(sim, peak, out int col, out int row);
        var problems = Service<IMapGeometry>(sim).Report(sim);
        Assert.Contains(problems, p => p == $"tile ({col}, {row}) direction E: peak is the low side of a cliff");
    }

    [Fact]
    public void Report_names_a_two_tier_step_between_land_that_is_not_a_peak()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var flat = new TileId(39);
        var hills = new TileId(40);
        sim.State.Plots[hills.Value].Kind = PlotKind.Hills;
        sim.State.Plots[hills.Value].Height = Levels.Peak; // Two tiers above flat ground, but not below a peak.
        RawCliff(sim, flat, 0);
        OffsetOfTile(sim, flat, out int col, out int row);
        var problems = Service<IMapGeometry>(sim).Report(sim);
        Assert.Contains(problems, p => p == $"tile ({col}, {row}) direction E: land cliff steps 2 tiers below a Hills");
    }

    [Fact]
    public void Report_names_a_step_with_no_height_difference_and_a_raised_flat_with_no_cliff()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var a = new TileId(39);
        var b = new TileId(40);
        RawCliff(sim, a, 0); // Both sides stay at flat, so the parity of heights says there is no step.
        OffsetOfTile(sim, a, out int col, out int row);
        var problems = Service<IMapGeometry>(sim).Report(sim);
        Assert.Contains(problems, p => p == $"tile ({col}, {row}) direction E: land cliff with no height step");

        var raised = new TileId(50);
        sim.State.Plots[raised.Value].Kind = PlotKind.Flat;
        sim.State.Plots[raised.Value].Height = Levels.Hills;
        OffsetOfTile(sim, raised, out col, out row);
        problems = Service<IMapGeometry>(sim).Report(sim);
        Assert.Contains(problems, p => p == $"tile ({col}, {row}): height {Levels.Hills} where the ground implies {Levels.Flat}");
    }

    [Fact]
    public void Report_names_a_cliff_between_two_water_plots_and_water_on_the_high_side()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var a = new TileId(39);
        var b = new TileId(40);
        sim.State.Plots[a.Value].Terrain = "world:ocean";
        sim.State.Plots[a.Value].Height = Levels.DeepWater;
        sim.State.Plots[b.Value].Terrain = "world:ocean";
        sim.State.Plots[b.Value].Height = Levels.DeepWater;
        RawCliff(sim, a, 0);
        OffsetOfTile(sim, a, out int col, out int row);
        var problems = Service<IMapGeometry>(sim).Report(sim);
        Assert.Contains(problems, p => p == $"tile ({col}, {row}) direction E: cliff between two water plots");

        // Land beside water that stands one tier higher than it: the land side is the low side, which water may never be.
        var land = new TileId(50);
        var sea = new TileId(51);
        sim.State.Plots[sea.Value].Terrain = "world:ocean";
        sim.State.Plots[sea.Value].Height = Levels.Hills; // Water standing above the land beside it.
        RawCliff(sim, land, 0);
        OffsetOfTile(sim, land, out col, out row);
        problems = Service<IMapGeometry>(sim).Report(sim);
        Assert.Contains(problems, p => p == $"tile ({col}, {row}) direction E: water on the high side");
    }

    [Fact]
    public void A_ridge_of_three_raised_tiles_is_one_cliff_and_stands_without_a_finding()
    {
        var sim = GameFactory.Scenario(mods.Content);
        // Three lifted flats in a row, each walled on its four diagonal faces and at both ends. The outer two are a
        // distance-2 pair on to different low tiles, but raised ground joins them, so they are faces of one bluff.
        foreach (int col in new[] { 3, 4, 5 })
        {
            var tile = sim.State.Grid.TileAt(col, 3);
            SetCliff(sim, tile, 1, true);
            SetCliff(sim, tile, 2, true);
            SetCliff(sim, tile, 4, true);
            SetCliff(sim, tile, 5, true);
        }
        // The west end is left open so the area is not sealed, exactly as the shipped cliffs-land scene does.
        SetCliff(sim, sim.State.Grid.TileAt(5, 3), 0, true);
        Assert.Equal(Levels.Hills, sim.State.Plots[sim.State.Grid.TileAt(4, 3).Value].Height);
        Assert.Empty(Service<IMapGeometry>(sim).Report(sim));
    }

    [Fact]
    public void Report_names_a_coastal_city_closed_off_from_its_sea_and_terraces_that_stand_too_close()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var city = new TileId(39);
        var sea = new TileId(40);
        sim.State.Plots[sea.Value].Terrain = "world:ocean";
        sim.State.Plots[sea.Value].Height = Levels.DeepWater;
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(city),
            Name = "Harbour", Population = 2 });
        RawCliff(sim, city, 0); // Its only sea edge carries a wall, so no boat may land.
        OffsetOfTile(sim, city, out int col, out int row);
        var problems = Service<IMapGeometry>(sim).Report(sim);
        Assert.Contains(problems, p => p == $"tile ({col}, {row}): coastal city has no open sea edge");

        // Two separate terraces two tiles apart have only one tile of raised ground between them, whether or not their
        // low sides are the same tile.
        var first = sim.State.Grid.TileAt(7, 5);
        var second = sim.State.Grid.TileAt(9, 5);
        SetCliff(sim, first, 3, true);
        SetCliff(sim, second, 3, true);
        Assert.Equal(Levels.Hills, sim.State.Plots[first.Value].Height);
        Assert.Equal(Levels.Hills, sim.State.Plots[second.Value].Height);
        problems = Service<IMapGeometry>(sim).Report(sim);
        Assert.Contains(problems, p => p.Contains("direction W") && p.Contains("terrace stands too close to another one"));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Cliff_edges_mirror_across_neighbors_and_clear_stale_off_map_bits(bool wrap)
    {
        var plots = Enumerable.Range(0, 12).Select(_ => new Plot { Terrain = "world:grass" }).ToArray();
        var sim = Simulation.CreateScenario(mods.Content, GameFactory.Settings(), new(4, 3, wrap), plots);
        foreach (var tile in sim.State.Grid.Tiles)
            for (int direction = 0; direction < 6; direction++)
            {
                SetCliff(sim, tile, direction, true);
                if (sim.State.Grid.Neighbor(tile, direction) is { } next)
                {
                    Assert.NotEqual(0, CliffMask(sim, tile) & (1 << direction));
                    Assert.NotEqual(0, CliffMask(sim, next) & (1 << ((direction + 3) % 6)));
                    SetCliff(sim, tile, direction, false);
                    Assert.Equal(0, CliffMask(sim, tile) & (1 << direction));
                    Assert.Equal(0, CliffMask(sim, next) & (1 << ((direction + 3) % 6)));
                }
                else
                {
                    Assert.Equal(0, CliffMask(sim, tile) & (1 << direction));
                    SetCliff(sim, tile, direction, true);
                    Assert.Equal(0, CliffMask(sim, tile) & (1 << direction));
                }
            }
        Assert.All(sim.State.Grid.Tiles, t => Assert.Equal(0, CliffMask(sim, t)));
    }
}
