using Ariel.Content;
using Ariel.Game;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

// Behavioral owners: generation/setup, yield queries, worker commands, network queries and sight.
// Cases use independent equations or invariants, not production predicates as expected-value helpers.
public sealed partial class WorldRulesTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private ContentDb Content => mods.Content;
    private static T Service<T>(Simulation sim) where T : class => sim.Content.Services.Get<T>().Single();

    // Owner: the split worker legality. A planner holding a plot's answer asks only the worker's part, so the two parts
    // together must allow exactly what the whole check allows, for every worker, nearby plot and build of a played game.
    [Fact]
    public void A_build_is_legal_exactly_when_its_plot_and_worker_parts_are()
    {
        var sim = GameFactory.CreateAi(Content, seed: 5, players: 4, era: "foundation:era_industrial");
        for (int i = 0; i < 12; i++) sim.AdvanceTurn();
        // Mid-turn, as the planners ask: every player still to move.
        foreach (var player in sim.State.Players) player.EndedTurn = false;
        var workers = Service<IWorkerBuildService>(sim);
        var builds = sim.Content.Get<S.BuildDef>().All.ToArray();
        int legal = 0, illegal = 0;
        foreach (var unit in sim.State.Units.Where(u => sim.Content.Get<S.UnitDef>(u.Type).WorkRate > 0).ToArray())
            foreach (var tile in sim.State.Grid.Range(sim.State.Grid.TileAt(unit.Position), 2))
                foreach (var build in builds)
                {
                    bool whole = workers.ValidateAt(sim, unit.Owner, unit.Id, tile, build.Id) is null;
                    bool parts = workers.ValidatePlot(sim, unit.Owner, tile, build.Id) is null
                        && workers.ValidateWorker(sim, unit.Owner, unit.Id, tile, build.Id) is null;
                    Assert.True(whole == parts, $"{build.Id} by unit {unit.Id} at {tile.Value}");
                    if (whole) legal++; else illegal++;
                }
        Assert.True(legal > 0 && illegal > 0);
    }

    // Owner: the preview of an allowed build. A planner that already holds the legality answer asks only the yields and
    // work, which must be exactly the whole preview's, for every worker, nearby plot and allowed build of a played game.
    [Fact]
    public void An_allowed_build_previews_the_same_without_asking_its_legality()
    {
        var sim = GameFactory.CreateAi(Content, seed: 5, players: 4, era: "foundation:era_industrial");
        for (int i = 0; i < 12; i++) sim.AdvanceTurn();
        foreach (var player in sim.State.Players) player.EndedTurn = false;
        var workers = Service<IWorkerBuildService>(sim);
        var builds = sim.Content.Get<S.BuildDef>().All.ToArray();
        int allowed = 0;
        foreach (var unit in sim.State.Units.Where(u => sim.Content.Get<S.UnitDef>(u.Type).WorkRate > 0).ToArray())
            foreach (var tile in sim.State.Grid.Range(sim.State.Grid.TileAt(unit.Position), 2))
                foreach (var build in builds)
                {
                    if (workers.ValidateAt(sim, unit.Owner, unit.Id, tile, build.Id) is not null) continue;
                    Assert.Equal(workers.Preview(sim, unit.Owner, unit.Id, tile, build.Id), workers.PreviewAllowed(sim, unit.Owner, tile, build.Id));
                    allowed++;
                }
        Assert.True(allowed > 0);
    }

    // Owner: fresh water and irrigation reach. A land plot that is no peak has fresh water from a river edge, or from a
    // lake or water-giving feature on it or next to it. A plot is irrigated when it has fresh water, or when the team knows an irrigation
    // technology and a chain of the player's carriers (cities, carrying improvements) links it to a plot with fresh
    // water. Checked against a plain breadth-first search for every plot and player of a played game, many floods in a
    // row on one thread.
    [Fact]
    public void Irrigation_reaches_a_plot_exactly_through_the_players_carriers()
    {
        var sim = GameFactory.CreateAi(Content, seed: 6, players: 4, era: "foundation:era_industrial");
        for (int i = 0; i < 12; i++) sim.AdvanceTurn();
        // Every team but one knows how to carry irrigation.
        foreach (var team in sim.State.Teams.Where(t => t.Id != sim.TeamOf(1).Id)) team.Techs.Add("research:waterworks");
        var water = Service<IWaterService>(sim);
        int carried = 0, dry = 0;
        foreach (var player in sim.State.Players)
            foreach (var tile in sim.State.Grid.Tiles)
            {
                Assert.True(ReferenceFresh(sim, tile) == water.IsFreshWater(sim, tile), $"fresh water at {tile.Value}");
                bool expected = ReferenceIrrigated(sim, player.Id, tile);
                Assert.True(expected == water.IsIrrigated(sim, player.Id, tile), $"player {player.Id} at {tile.Value}");
                if (!ReferenceFresh(sim, tile)) { if (expected) carried++; else dry++; }
            }
        Assert.True(carried > 0 && dry > 0, $"carried {carried}, dry {dry}");
    }

    private static bool ReferenceFresh(Simulation sim, TileId tile)
    {
        var plot = sim.State.Plots[tile.Value];
        if (sim.Content.Get<S.TerrainDef>(plot.Terrain).IsWater || plot.Kind == PlotKind.Peak) return false;
        return plot.RiverEdges != 0 || sim.State.Grid.Range(tile, 1).Any(t => sim.State.Plots[t.Value] is var near
            && (near.IsLake || near.Feature is { } feature && sim.Content.Get<S.FeatureDef>(feature).AddsFreshWater));
    }

    private static bool ReferenceIrrigated(Simulation sim, int player, TileId tile)
    {
        if (ReferenceFresh(sim, tile)) return true;
        if (!sim.TeamOf(player).Techs.Any(t => sim.Content.Get<S.TechDef>(t).Irrigation)) return false;
        bool Carrier(TileId t)
        {
            var plot = sim.State.Plots[t.Value];
            return plot.Owner == player && (sim.State.CityAt(sim.State.Grid.HexOf(t)) is not null
                || plot.Improvement is { } id && sim.Content.Get<S.ImprovementDef>(id).CarriesIrrigation);
        }
        var seen = new HashSet<TileId> { tile };
        var queue = new Queue<TileId>([tile]);
        while (queue.TryDequeue(out var current))
            foreach (var next in sim.State.Grid.Neighbors(current))
            {
                if (!Carrier(next) || !seen.Add(next)) continue;
                if (ReferenceFresh(sim, next)) return true;
                queue.Enqueue(next);
            }
        return false;
    }

    [Theory]
    [InlineData(1UL, "world:continents")]
    [InlineData(42UL, "world:continents")]
    [InlineData(987654UL, "world:continents")]
    [InlineData(1UL, "world:inland_sea")]
    [InlineData(42UL, "world:inland_sea")]
    [InlineData(987654UL, "world:inland_sea")]
    [InlineData(1UL, "world:king_of_the_hill")]
    [InlineData(42UL, "world:king_of_the_hill")]
    [InlineData(987654UL, "world:king_of_the_hill")]
    [InlineData(1UL, "world:new_world")]
    [InlineData(42UL, "world:new_world")]
    [InlineData(987654UL, "world:new_world")]
    [InlineData(1UL, "world:twin_continents")]
    [InlineData(42UL, "world:twin_continents")]
    [InlineData(987654UL, "world:twin_continents")]
    [InlineData(1UL, "world:great_plains")]
    [InlineData(42UL, "world:great_plains")]
    [InlineData(987654UL, "world:great_plains")]
    [Trait("Category", "WorldGen")]
    public void Generators_are_deterministic_habitable_and_have_valid_layers(ulong seed, string generator)
    {
        var settings = GameFactory.Settings(seed) with { MapGenerator = generator };
        var sim = new Simulation(Content, settings);
        var again = new Simulation(Content, settings);
        Assert.Equal(sim.ComputeHash(), again.ComputeHash());
        var loaded = SaveGame.Load(Content, SaveGame.Save(sim));
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        sim.AdvanceTurn(); loaded.AdvanceTurn();
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        int land = sim.State.Plots.Count(p => !Content.Get<S.TerrainDef>(p.Terrain).IsWater);
        var bounds = generator switch
        {
            "world:inland_sea" => (60, 75),
            "world:king_of_the_hill" => (35, 65),
            "world:new_world" => (30, 50),
            "world:twin_continents" => (35, 55),
            "world:great_plains" => (90, 99),
            _ => (74, 76),
        };
        Assert.InRange(land * 100 / sim.State.Grid.Count, bounds.Item1, bounds.Item2);
        Assert.Contains(sim.State.Plots, p => p.RiverEdges != 0);
        Assert.Contains(sim.State.Plots, p => p.Bonus is not null);
        Assert.Contains(sim.State.Plots, p => p.Kind == PlotKind.Hills);
        if (generator != "world:great_plains") Assert.Contains(sim.State.Plots, p => p.Kind == PlotKind.Peak);
        if (generator == "world:continents" && seed == 42)
            Assert.Contains(sim.State.Plots, p => p.Feature == "world:volcano");
        Assert.Contains(sim.State.Plots, p => p.Feature == "world:forest");
        Assert.Contains(sim.State.Plots, p => p.Improvement == "world:goody_hut");
        foreach (var tile in sim.State.Grid.Tiles)
        {
            var plot = sim.State.Plots[tile.Value];
            Assert.Equal(plot.Kind == PlotKind.Peak, plot.Terrain == "world:peak");
            if (plot.Kind == PlotKind.Peak)
            {
                Assert.False(Content.Get<S.TerrainDef>(plot.Terrain).IsWater);
                Assert.False(plot.IsLake);
                if (plot.Feature is not null) Assert.Equal("world:volcano", plot.Feature);
            }
            if (plot.Feature == "world:volcano") Assert.Equal(PlotKind.Peak, plot.Kind);
            for (int d = 0; d < 6; d++)
                if (sim.State.Grid.Neighbor(tile, d) is { } neighbor)
                    Assert.Equal((plot.RiverEdges >> d) & 1, (sim.State.Plots[neighbor.Value].RiverEdges >> ((d + 3) % 6)) & 1);
            foreach (var neighbor in sim.State.Grid.Neighbors(tile))
            {
                var other = sim.State.Plots[neighbor.Value];
                bool sameType = Content.Get<S.TerrainDef>(plot.Terrain).IsWater == Content.Get<S.TerrainDef>(other.Terrain).IsWater;
                Assert.Equal(sameType, plot.AreaId == other.AreaId);
            }
            if (plot.Bonus is { } bonusId) AssertBonusValid(sim, tile, Content.Get<S.BonusDef>(bonusId));
        }
        var starts = sim.State.Players.Select(p => p.StartingPlot!.Value).ToArray();
        Assert.True(sim.State.Grid.Distance(starts[0], starts[1]) >= 10);
        foreach (var start in starts)
        {
            Assert.NotEqual(PlotKind.Peak, sim.State.Plots[start.Value].Kind);
            long food = sim.State.Grid.Range(start, 2).Sum(t => Content.Get<S.TerrainDef>(sim.State.Plots[t.Value].Terrain).Yields.Food);
            Assert.True(food >= 20, $"Start {start} has only {food} nearby food");
        }
    }

    private void AssertBonusValid(Simulation sim, TileId tile, S.BonusDef bonus)
    {
        var plot = sim.State.Plots[tile.Value];
        if (plot.Feature is { } feature)
        {
            Assert.True(bonus.Features.GetValueOrDefault(feature));
            Assert.True(bonus.FeatureTerrains.GetValueOrDefault(plot.Terrain));
        }
        else Assert.True(bonus.Terrains.GetValueOrDefault(plot.Terrain));
        // Relief applies to land only; sea resources allow neither flatlands nor hills.
        if (!Content.Get<S.TerrainDef>(plot.Terrain).IsWater)
            Assert.True(plot.Kind switch { PlotKind.Hills => bonus.Hills, PlotKind.Peak => bonus.Peaks, _ => bonus.Flatlands });
        int latitude = Math.Abs(2 * (tile.Value / sim.State.Map.Width) - (sim.State.Map.Height - 1)) * 90 / (sim.State.Map.Height - 1);
        Assert.InRange(latitude, bonus.MinLatitude, bonus.MaxLatitude);
        if (bonus.NoRiverSide) Assert.Equal(0, plot.RiverEdges);
    }

    [Theory]
    [InlineData(null)]
    [InlineData("world:volcano")]
    public void Mountain_is_land_with_peak_capability_gates_and_survives_a_save(string? feature)
    {
        var sim = GameFactory.Scenario(Content);
        var from = sim.State.Grid.TileAt(2, 3);
        var tile = sim.State.Grid.TileAt(3, 3);
        var plot = sim.State.Plots[tile.Value];
        plot.Terrain = "world:peak";
        plot.Kind = PlotKind.Peak; plot.Height = Levels.Peak;
        plot.Feature = feature;
        var worker = AddWorker(sim, from);
        var ship = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:galley", Position = worker.Position };
        sim.State.AddUnit(ship);
        var movement = Service<IMovementService>(sim);
        var yields = Service<IPlotYieldService>(sim);
        Assert.Equal("Cannot enter peaks", movement.CanEnter(sim, worker.Id, from, tile));
        Assert.Equal(default(YieldVector), yields.CalculateNature(sim, 0, tile).Yields);
        sim.TeamOf(0).Techs.Add("research:mountaineering");
        Assert.Null(movement.CanEnter(sim, worker.Id, from, tile));
        Assert.Equal("Wrong domain", movement.CanEnter(sim, ship.Id, from, tile));
        Assert.Equal(new YieldVector(0, 3, 0), yields.CalculateNature(sim, 0, tile).Yields);
        var loaded = SaveGame.Load(Content, SaveGame.Save(sim));
        Assert.Equal("world:peak", loaded.State.Plots[tile.Value].Terrain);
        Assert.Equal(PlotKind.Peak, loaded.State.Plots[tile.Value].Kind);
        Assert.Equal(feature, loaded.State.Plots[tile.Value].Feature);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Fact]
    public void Three_civilizations_receive_their_own_techs_settlers_and_role_units()
    {
        var sim = GameFactory.Create(Content, 42, "peoples:leader_gjergj_kastrioti", "peoples:leader_julius_caesar", "peoples:leader_hatshepsut");
        Assert.Equal(new[] { "peoples:albania", "peoples:rome", "peoples:egypt" }, sim.State.Players.Select(p => p.Civilization));
        Assert.Equal(new[] { "research:agriculture", "research:ritualism" }, sim.TeamOf(0).Techs);
        Assert.Equal(new[] { "research:fishing", "research:stone_tools" }, sim.TeamOf(1).Techs);
        Assert.Equal(new[] { "research:agriculture", "research:ritualism" }, sim.TeamOf(2).Techs);
        foreach (var player in sim.State.Players)
        {
            var units = sim.State.Units.Where(u => u.Owner == player.Id).ToArray();
            Assert.Equal(new[] { "military:settler", "military:warrior" }, units.Select(u => u.Type).Order(StringComparer.Ordinal));
            Assert.All(units, u => Assert.Equal(player.StartingPlot, sim.State.Grid.TileAt(u.Position)));
        }
    }

    [Fact]
    public void Plot_yields_are_kept_across_writes_no_part_of_them_reads_and_follow_the_plot()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        var plot = sim.State.Plots[tile.Value];
        var yields = Service<IPlotYieldService>(sim);
        var bare = yields.Calculate(sim, 0, tile).Yields;
        plot.Feature = "world:forest";
        var wooded = yields.Calculate(sim, 0, tile).Yields;
        plot.Feature = null;
        Assert.NotEqual(bare, wooded);
        sim.VerifyWrites = true; // Every reused answer is computed again and compared, and every window checked.
        using (sim.EnterKernel())
        {
            var kept = yields.Calculate(sim, 0, tile);
            Assert.Equal(bare, kept.Yields);
            Assert.Same(kept, yields.Calculate(sim, 0, tile));
            // Moves, first reveals, assignments, queues and the treasury: no source, finalizer or irrigation reads them.
            using (sim.OpenWriteWindow(UnitStateDomains.MoveWrites, "test:move")) { }
            using (sim.OpenWriteWindow(UnitStateDomains.RevealedOnly, "test:reveal")) { }
            using (sim.OpenWriteWindow(CityStateDomains.ProductionWrites, "test:production")) { }
            using (sim.OpenWriteWindow(CityStateDomains.GrowthAndWork, "test:growth")) { }
            Assert.Same(kept, yields.Calculate(sim, 0, tile));
            // Each player's yields are their own.
            Assert.NotSame(kept, yields.Calculate(sim, 1, tile));
            // A feature changes the plot itself, which only an undeclared write may do.
            using (sim.OpenWriteWindow(null, "test:feature")) plot.Feature = "world:forest";
            var after = yields.Calculate(sim, 0, tile);
            Assert.NotSame(kept, after);
            Assert.Equal(wooded, after.Yields);
        }
        // A host edit between kernel calls is seen: kept yields are forgotten with the span.
        plot.Feature = null;
        using (sim.EnterKernel()) Assert.Equal(bare, yields.Calculate(sim, 0, tile).Yields);
    }

    [Fact]
    public void Plot_ledger_accounts_for_feature_river_irrigation_bonus_route_and_technology()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        var plot = sim.State.Plots[tile.Value];
        sim.State.SetRiver(tile, 0, true);
        var yields = Service<IPlotYieldService>(sim);
        Assert.Equal(new YieldVector(2, 0, 1), yields.Calculate(sim, 0, tile).Yields);
        plot.Feature = "world:forest";
        Assert.Equal(new YieldVector(2, 1, 0), yields.Calculate(sim, 0, tile).Yields); // Feature replaces the terrain river change.
        plot.Feature = null;
        plot.Improvement = "world:improvement_improvement_farm";
        Assert.Equal(new YieldVector(3, 0, 1), yields.Calculate(sim, 0, tile).Yields);
        sim.TeamOf(0).Techs.Add("research:crop_rotation");
        var ledger = yields.Calculate(sim, 0, tile);
        Assert.Equal(new YieldVector(4, 0, 1), ledger.Yields);
        Assert.Contains(ledger.Ledger.Lines, l => l.Source == "research:crop_rotation" && l.Key == "yield.flat.food" && l.Amount == 1);
        Assert.Equal(1, ledger.Ledger.Lines.Single(l => l.Source == "world:river").Amount);
        plot.Kind = PlotKind.Hills;
        plot.Bonus = "world:copper";
        plot.Improvement = "world:improvement_improvement_mine";
        Assert.Equal(new YieldVector(1, 2, 1), yields.Calculate(sim, 0, tile).Yields);
        sim.TeamOf(0).Techs.Add("research:bronze_working");
        Assert.Equal(new YieldVector(1, 4, 1), yields.Calculate(sim, 0, tile).Yields);
        sim.TeamOf(0).Techs.Add("research:iron_working");
        plot.Route = "world:route_route_road";
        Assert.Equal(new YieldVector(1, 6, 1), yields.Calculate(sim, 0, tile).Yields);
        Assert.Equal(6, yields.Calculate(sim, 0, tile).Ledger.Total("world:production"));
    }

    [Fact]
    public void A_trait_threshold_adds_its_extra_yield_from_the_threshold_on()
    {
        var sim = GameFactory.Scenario(Content);
        // Darius is financial: one more commerce from 4 on.
        sim.State.Players = sim.State.Players.Select(p => p.Id != 0 ? p : new Player
        {
            Id = p.Id, TeamId = p.TeamId, Civilization = p.Civilization, Leader = "peoples:leader_darius", Name = p.Name, Treasury = p.Treasury,
        }).ToList();
        sim.State.RebuildIndexes();
        var tile = sim.State.Grid.TileAt(3, 3);
        var plot = sim.State.Plots[tile.Value];
        plot.Improvement = "world:improvement_improvement_hamlet";
        var yields = Service<IPlotYieldService>(sim);
        var below = yields.Calculate(sim, 0, tile);
        Assert.Equal(3, below.Yields.Commerce);
        Assert.DoesNotContain(below.Ledger.Lines, l => l.Source == "peoples:yield_threshold");
        sim.State.SetRiver(tile, 0, true);
        var at = yields.Calculate(sim, 0, tile);
        Assert.Equal(5, at.Yields.Commerce); // 3 + 1 river, and 1 more for reaching the threshold.
        Assert.Contains(at.Ledger.Lines, l => l.Source == "peoples:trait_financial" && l.Key == "world:extra_commerce_threshold" && l.Amount == 4);
        Assert.Equal(1, at.Ledger.Lines.Single(l => l.Source == "peoples:yield_threshold").Amount);
        Assert.Equal(5, at.Ledger.Total("world:commerce"));
    }

    [Fact]
    public void Worker_command_validates_then_accumulates_shared_progress_and_survives_a_save()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        sim.State.SetRiver(tile, 0, true);
        var worker = AddWorker(sim, tile);
        var command = new StartBuildCommand { Player = 0, Unit = worker.Id, Build = "world:build_build_farm" };
        var codec = new CommandCodec(Content);
        var hash = sim.ComputeHash();
        Assert.False(sim.TryApply(codec.Decode(codec.Encode(command)), out _));
        Assert.Equal(hash, sim.ComputeHash());
        sim.TeamOf(0).Techs.Add("research:agriculture");
        Assert.True(sim.TryApply(command, out var error), error);
        sim.AdvanceTurn();
        Assert.Equal(100, sim.State.Plots[tile.Value].BuildProgress[command.Build]);
        var loaded = SaveGame.Load(Content, SaveGame.Save(sim));
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        for (int i = 0; i < 7; i++) { sim.AdvanceTurn(); loaded.AdvanceTurn(); }
        Assert.Equal("world:improvement_improvement_farm", sim.State.Plots[tile.Value].Improvement);
        Assert.Empty(sim.State.Plots[tile.Value].BuildProgress);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Fact]
    public void Worker_build_time_applies_peak_penalty_and_only_discounts_higher_route_upgrades()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        var plot = sim.State.Plots[tile.Value];
        plot.Terrain = "world:grass";
        plot.Feature = null;
        plot.Kind = PlotKind.Flat;
        var builds = Service<IWorkerBuildService>(sim);
        const string farm = "world:build_build_farm";
        Assert.Equal(800, builds.RequiredWork(sim, tile, farm));
        plot.Kind = PlotKind.Peak;
        Assert.Equal(1600, builds.RequiredWork(sim, tile, farm));

        plot.Kind = PlotKind.Flat;
        plot.Route = "world:route_route_track";
        const string road = "world:build_build_road";
        Assert.Equal(80, builds.RequiredWork(sim, tile, road));
        var worker = AddWorker(sim, tile);
        sim.TeamOf(0).Techs.Add("research:the_wheel");
        sim.State.PlayerById(0).Treasury = 1000;
        Assert.Null(builds.Validate(sim, 0, worker.Id, road));

        plot.Route = "world:route_route_railroad";
        Assert.Equal("An equal or better route already exists", builds.Validate(sim, 0, worker.Id, road));
    }

    [Fact]
    public void Remote_build_preview_is_read_only_and_matches_completed_yields()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        sim.State.SetRiver(tile, 0, true);
        var worker = AddWorker(sim, sim.State.Grid.TileAt(2, 3));
        var builds = Service<IWorkerBuildService>(sim);
        const string farm = "world:build_build_farm";
        var hash = sim.ComputeHash();
        Assert.NotNull(builds.Preview(sim, 0, worker.Id, tile, farm).Error);
        Assert.Equal(hash, sim.ComputeHash());
        sim.TeamOf(0).Techs.Add("research:agriculture");
        hash = sim.ComputeHash();
        var preview = builds.Preview(sim, 0, worker.Id, tile, farm);
        Assert.Null(preview.Error);
        Assert.Equal(new YieldVector(3, 0, 1), preview.Yields);
        Assert.Equal(hash, sim.ComputeHash());
        sim.State.MoveUnit(worker.Id, sim.State.Grid.HexOf(tile));
        Assert.True(sim.TryApply(new StartBuildCommand { Player = 0, Unit = worker.Id, Build = farm }, out var error), error);
        for (int i = 0; i < 8; i++) sim.AdvanceTurn();
        Assert.Equal(preview.Yields, Service<IPlotYieldService>(sim).Calculate(sim, 0, tile).Yields);
        Assert.NotNull(builds.Preview(sim, 0, worker.Id, tile, farm).Error);
    }

    [Fact]
    public void Chopping_publishes_city_production_and_cottages_upgrade_only_when_worked()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        var city = AddCity(sim, sim.State.Grid.TileAt(4, 3));
        sim.State.Plots[tile.Value].Feature = "world:forest";
        sim.TeamOf(0).Techs.Add("research:bronze_working");
        var worker = AddWorker(sim, tile);
        Assert.True(sim.TryApply(new StartBuildCommand { Player = 0, Unit = worker.Id, Build = "world:remove_forest" }, out var error), error);
        for (int i = 0; i < 5; i++) sim.AdvanceTurn(); // 300 * 160% = 480, 100 work per turn.
        Assert.Null(sim.State.Plots[tile.Value].Feature);
        var grant = Assert.Single(sim.Events.PreviousTurn.OfType<FeatureProduction>());
        Assert.Equal(city.Id, grant.City);
        Assert.Equal(52, grant.Production); // 30 * 176 / 100.
        sim.State.Plots[tile.Value].Improvement = "world:improvement_improvement_cottage";
        for (int i = 0; i < 20; i++) sim.AdvanceTurn();
        Assert.Equal("world:improvement_improvement_cottage", sim.State.Plots[tile.Value].Improvement);
        city.Worked.Add(tile);
        for (int i = 0; i < 16; i++) sim.AdvanceTurn();
        Assert.Equal("world:improvement_improvement_cottage", sim.State.Plots[tile.Value].Improvement);
        sim.TeamOf(0).Techs.Add("research:city_planning");
        for (int i = 0; i < 16; i++) sim.AdvanceTurn();
        Assert.Equal("world:improvement_improvement_hamlet", sim.State.Plots[tile.Value].Improvement);
    }

    [Fact]
    public void Road_network_requires_reveal_and_connection_and_invalidates_after_pillage()
    {
        var sim = GameFactory.Scenario(Content);
        var city = AddCity(sim, sim.State.Grid.TileAt(2, 3));
        var tile = sim.State.Grid.TileAt(5, 3);
        var bonus = sim.State.Plots[tile.Value];
        bonus.Bonus = "world:copper";
        bonus.Improvement = "world:improvement_improvement_mine";
        foreach (int x in new[] { 3, 4, 5 }) sim.State.Plots[sim.State.Grid.TileAt(x, 3).Value].Route = "world:route_route_road";
        var network = Service<IResourceNetwork>(sim);
        Assert.Equal(0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        sim.TeamOf(0).Techs.Add("research:bronze_working");
        Assert.Equal(0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        sim.TeamOf(0).Techs.Add("research:mining");
        Assert.Equal(1, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        Assert.True(Content.Requirements.Evaluate(new Requirement.Leaf("bonus", "world:copper"), new(sim, 0, city)).Success);
        sim.State.Plots[sim.State.Grid.TileAt(4, 3).Value].Route = null;
        Assert.Equal(0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        Assert.False(Content.Requirements.Evaluate(new Requirement.Leaf("bonus", "world:copper"), new(sim, 0, city)).Success);
    }

    [Fact]
    public void Building_can_clear_a_feature_without_chop_technology_but_grants_no_production()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        sim.State.SetRiver(tile, 0, true);
        sim.State.Plots[tile.Value].Feature = "world:forest";
        var worker = AddWorker(sim, tile);
        sim.TeamOf(0).Techs.Add("research:agriculture");
        Assert.False(sim.TryApply(new StartBuildCommand { Player = 0, Unit = worker.Id, Build = "world:remove_forest" }, out _));
        Assert.True(sim.TryApply(new StartBuildCommand { Player = 0, Unit = worker.Id, Build = "world:build_build_farm" }, out var error), error);
        var grants = new List<FeatureProduction>();
        for (int i = 0; i < 13; i++) { sim.AdvanceTurn(); grants.AddRange(sim.Events.PreviousTurn.OfType<FeatureProduction>()); }
        Assert.Null(sim.State.Plots[tile.Value].Feature);
        Assert.Equal("world:improvement_improvement_farm", sim.State.Plots[tile.Value].Improvement);
        Assert.Empty(grants);
    }

    [Fact]
    public void Irrigation_propagates_only_with_technology_and_through_carriers()
    {
        var sim = GameFactory.Scenario(Content);
        var source = sim.State.Grid.TileAt(2, 3);
        var carrier = sim.State.Grid.TileAt(3, 3);
        var target = sim.State.Grid.TileAt(4, 3);
        sim.State.SetRiver(source, 3, true);
        sim.State.Plots[source.Value].Improvement = "world:improvement_improvement_farm";
        sim.State.Plots[carrier.Value].Improvement = "world:improvement_improvement_farm";
        var water = Service<IWaterService>(sim);
        Assert.True(water.IsFreshWater(sim, source));
        Assert.False(water.IsFreshWater(sim, target));
        Assert.False(water.IsIrrigated(sim, 0, target));
        var tech = Content.Get<S.TechDef>().All.First(t => t.Irrigation);
        sim.TeamOf(0).Techs.Add(tech.Id);
        Assert.True(water.IsIrrigated(sim, 0, target));
        sim.State.Plots[carrier.Value].Improvement = null;
        Assert.False(water.IsIrrigated(sim, 0, target));
    }

    [Fact]
    public void Exploration_survives_movement_and_reload_without_leaking_to_other_teams()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(0, 3);
        var worker = AddWorker(sim, tile);
        var sight = Service<IVisibilityService>(sim);
        sight.Recompute(sim);
        Assert.True(sim.State.Plots[sim.State.Grid.TileAt(11, 3).Value].Visible.Contains(0));
        sim.State.MoveUnit(worker.Id, sim.State.Grid.HexOf(sim.State.Grid.TileAt(5, 3)));
        sight.Recompute(sim);
        Assert.False(sim.State.Plots[tile.Value].Visible.Contains(0));
        Assert.True(sim.State.Plots[tile.Value].Revealed.Contains(0));
        var loaded = SaveGame.Load(Content, SaveGame.Save(sim));
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        Assert.False(loaded.State.Plots[tile.Value].Visible.Contains(1));
    }

    [Fact]
    public void River_and_sea_trade_require_capabilities_and_use_distinct_connected_edges()
    {
        var sim = GameFactory.Scenario(Content);
        var city = AddCity(sim, sim.State.Grid.TileAt(2, 3));
        var target = sim.State.Grid.TileAt(5, 3);
        var plot = sim.State.Plots[target.Value];
        plot.Bonus = "world:copper";
        plot.Improvement = "world:improvement_improvement_mine";
        sim.TeamOf(0).Techs.UnionWith(["research:mining", "research:bronze_working"]);
        foreach (int x in new[] { 2, 3, 4 }) sim.State.SetRiver(sim.State.Grid.TileAt(x, 3), 0, true);
        var network = Service<IResourceNetwork>(sim);
        Assert.Equal(0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        var riverTech = Content.Get<S.TechDef>().All.First(t => t.RiverTrade);
        sim.TeamOf(0).Techs.Add(riverTech.Id);
        Assert.Equal(1, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        sim.State.SetRiver(sim.State.Grid.TileAt(4, 3), 0, false);
        Assert.Equal(0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        foreach (var p in sim.State.Plots) p.RiverEdges = 0;
        sim.State.Plots[sim.State.Grid.TileAt(3, 3).Value].Terrain = "world:coast";
        sim.State.Plots[sim.State.Grid.TileAt(4, 3).Value].Terrain = "world:ocean";
        // Unowned water is gated by trade techs; it must stay revealed to the team.
        foreach (int x in new[] { 3, 4 })
        {
            var water = sim.State.Plots[sim.State.Grid.TileAt(x, 3).Value];
            water.Owner = null; water.Revealed.Add(sim.State.PlayerById(0).TeamId);
        }
        var port = AddCity(sim, target);
        Assert.Equal(0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        var coastTech = Content.Get<S.TechDef>().All.First(t => t.TradeTerrains.GetValueOrDefault("world:coast"));
        sim.TeamOf(0).Techs.Add(coastTech.Id);
        Assert.Equal(0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        var oceanTech = Content.Get<S.TechDef>().All.First(t => t.TradeTerrains.GetValueOrDefault("world:ocean"));
        sim.TeamOf(0).Techs.Add(oceanTech.Id);
        Assert.Equal(1, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        sim.State.Plots[target.Value].Owner = 1;
        Assert.Equal(0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
    }

    [Fact]
    public void Same_bank_river_and_owned_coast_connect_resources()
    {
        var sim = GameFactory.Scenario(Content);
        var city = AddCity(sim, sim.State.Grid.TileAt(2, 3));
        var target = sim.State.Grid.TileAt(5, 3);
        var plot = sim.State.Plots[target.Value];
        plot.Bonus = "world:copper";
        plot.Improvement = "world:improvement_improvement_mine";
        sim.TeamOf(0).Techs.UnionWith(["research:mining", "research:bronze_working"]);
        var riverTech = Content.Get<S.TechDef>().All.First(t => t.RiverTrade);
        sim.TeamOf(0).Techs.Add(riverTech.Id);
        // Edge 1 is not the shared edge between east neighbors, but runs along the same corridor.
        foreach (int x in new[] { 2, 3, 4, 5 }) sim.State.SetRiver(sim.State.Grid.TileAt(x, 3), 1, true);
        var network = Service<IResourceNetwork>(sim);
        Assert.Equal(1, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        foreach (var p in sim.State.Plots) p.RiverEdges = 0;
        Assert.Equal(0, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
        // Own-border water connects before any sailing tech.
        foreach (int x in new[] { 3, 4 }) sim.State.Plots[sim.State.Grid.TileAt(x, 3).Value].Terrain = "world:coast";
        AddCity(sim, target);
        Assert.Equal(1, network.ConnectedCount(sim, 0, city.Id, "world:copper"));
    }

    [Fact]
    public void Foreign_trade_connections_cannot_path_through_unrevealed_tiles()
    {
        var sim = GameFactory.Scenario(Content);
        var home = AddCity(sim, sim.State.Grid.TileAt(2, 3));
        var foreignTile = sim.State.Grid.TileAt(6, 3);
        var foreign = new City { Id = sim.State.NextCityId++, Owner = 1, Position = sim.State.Grid.HexOf(foreignTile), Name = "Foreign city" };
        sim.State.AddCity(foreign);
        sim.State.Plots[foreignTile.Value].Revealed.Add(0);
        var road = new[] { 3, 4, 5 }.Select(x => sim.State.Grid.TileAt(x, 3)).ToArray();
        foreach (var tile in road)
        {
            sim.State.Plots[tile.Value].Owner = 1;
            sim.State.Plots[tile.Value].Route = "world:route_route_road";
        }
        var connections = Service<ICityConnectionService>(sim);
        Assert.False(connections.Connected(sim, home.Id, foreign.Id));
        Assert.Equal([true, false], connections.ConnectedFrom(sim, home.Id, [home.Id, foreign.Id]));
        foreach (var tile in road) sim.State.Plots[tile.Value].Revealed.Add(0);
        Assert.True(connections.Connected(sim, home.Id, foreign.Id));
        Assert.Equal([true, true], connections.ConnectedFrom(sim, home.Id, [home.Id, foreign.Id]));
        sim.State.SetWar(0, 1, true);
        Assert.False(connections.Connected(sim, home.Id, foreign.Id));
        Assert.Equal([true, false], connections.ConnectedFrom(sim, home.Id, [home.Id, foreign.Id]));
    }

    [Fact]
    public void Plot_improvement_and_turns_enforce_synchronization_invariant()
    {
        var plot = new Plot { Terrain = "world:grass" };
        plot.ImprovementTurns = 10;
        Assert.Equal(0, plot.ImprovementTurns);

        plot.Improvement = "world:improvement_improvement_cottage";
        plot.ImprovementTurns = 5;
        Assert.Equal("world:improvement_improvement_cottage", plot.Improvement);
        Assert.Equal(5, plot.ImprovementTurns);

        // Setting same improvement retains turns
        plot.Improvement = "world:improvement_improvement_cottage";
        Assert.Equal(5, plot.ImprovementTurns);

        // Changing improvement resets turns to 0
        plot.Improvement = "world:improvement_improvement_farm";
        Assert.Equal("world:improvement_improvement_farm", plot.Improvement);
        Assert.Equal(0, plot.ImprovementTurns);

        plot.ImprovementTurns = 7;
        Assert.Equal(7, plot.ImprovementTurns);

        // Clearing improvement resets turns to 0
        plot.Improvement = null;
        Assert.Null(plot.Improvement);
        Assert.Equal(0, plot.ImprovementTurns);

        // Clone preserves state correctly
        plot.Improvement = "world:improvement_improvement_cottage";
        plot.ImprovementTurns = 8;
        var clone = plot.Clone();
        Assert.Equal("world:improvement_improvement_cottage", clone.Improvement);
        Assert.Equal(8, clone.ImprovementTurns);
    }

    [Fact]
    public void Worker_cancel_build_command_validates_and_cancels_active_order()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        sim.State.SetRiver(tile, 0, true);
        var worker = AddWorker(sim, tile);
        var builds = Service<IWorkerBuildService>(sim);

        var cancel = new CancelBuildCommand { Player = 0, Unit = worker.Id };
        // Worker not working -> rejects cancel
        Assert.NotNull(cancel.Validate(sim));

        // Start build
        sim.TeamOf(0).Techs.Add("research:agriculture");
        var start = new StartBuildCommand { Player = 0, Unit = worker.Id, Build = "world:build_build_farm" };
        Assert.True(sim.TryApply(start, out var error), error);
        Assert.True(builds.IsWorking(sim, worker.Id));

        // Foreign player cannot cancel
        Assert.NotNull(new CancelBuildCommand { Player = 1, Unit = worker.Id }.Validate(sim));

        // Cancel command validates and applies successfully
        Assert.Null(cancel.Validate(sim));
        var codec = new CommandCodec(Content);
        var decoded = codec.Decode(codec.Encode(cancel));
        Assert.True(sim.TryApply(decoded, out error), error);

        Assert.False(builds.IsWorking(sim, worker.Id));
        // Cancelling again rejects because no longer working
        Assert.NotNull(cancel.Validate(sim));
    }

    [Fact]
    public void Worker_build_order_cancels_on_movement_or_invalidating_conditions()
    {
        var sim = GameFactory.Scenario(Content);
        var tile = sim.State.Grid.TileAt(3, 3);
        sim.State.SetRiver(tile, 0, true);
        var worker = AddWorker(sim, tile);
        worker.MovesLeft = 120;
        var builds = Service<IWorkerBuildService>(sim);

        sim.TeamOf(0).Techs.Add("research:agriculture");
        var start = new StartBuildCommand { Player = 0, Unit = worker.Id, Build = "world:build_build_farm" };
        Assert.True(sim.TryApply(start, out var error), error);
        Assert.True(builds.IsWorking(sim, worker.Id));

        // Movement cancels active build
        var movement = Service<IMovementService>(sim);
        var nextTile = sim.State.Grid.TileAt(4, 3);
        movement.Move(sim, worker.Id, [sim.State.Grid.HexOf(nextTile)]);
        Assert.False(builds.IsWorking(sim, worker.Id));

        // Move back and restart build
        worker.MovesLeft = 120;
        movement.Move(sim, worker.Id, [sim.State.Grid.HexOf(tile)]);
        worker.MovesLeft = 120;
        Assert.True(sim.TryApply(start, out error), error);
        Assert.True(builds.IsWorking(sim, worker.Id));

        // Sleep/Fortify invalidates build order
        var military = worker.Extensions.TryGet<MilitaryUnitState>(sim.Content);
        if (military is not null)
        {
            military.Activity = UnitActivity.Sleep;
            Assert.False(builds.IsWorking(sim, worker.Id));
            Assert.Equal("Unit is not awake", builds.Validate(sim, 0, worker.Id, "world:build_build_farm"));

            // Cargo check
            military.Activity = UnitActivity.Awake;
            military.TransportId = 999;
            Assert.False(builds.IsWorking(sim, worker.Id));
            Assert.Equal("Cargo units cannot perform builds", builds.Validate(sim, 0, worker.Id, "world:build_build_farm"));
        }
    }

    private static Unit AddWorker(Simulation sim, TileId tile)
    {
        var worker = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:worker", Position = sim.State.Grid.HexOf(tile), MovesLeft = 1 };
        sim.State.AddUnit(worker);
        return worker;
    }
    private static City AddCity(Simulation sim, TileId tile)
    {
        var city = new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(tile), Name = "Test city" };
        sim.State.AddCity(city);
        return city;
    }
}
