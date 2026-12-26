using System.Collections.Immutable;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Mods.GlobalWarming;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>The GlobalWarming mod: pollution rolls, one-step degradation and floods, played through the base game's
/// <see cref="ITerrainChanges"/>; and the base game without the mod, which never warms.</summary>
public sealed class GlobalWarmingTests
{
    private const string ModId = "global_warming";
    private const string Warming = "warming_probe:";
    private static readonly Lazy<ContentDb> WarmingContentDb = new(() => WarmingContent());
    private static readonly Lazy<ContentDb> SlowWarmingContentDb = new(() => WarmingContent(slow: true));

    [Theory]
    [InlineData("world:snow", null, "world:tundra", null)]
    [InlineData("world:tundra", null, "world:grass", null)]
    [InlineData("world:marsh", null, "world:grass", null)]
    [InlineData("world:grass", null, "world:plains", null)]
    [InlineData("world:plains", null, "world:desert", null)]
    [InlineData("world:grass", "world:forest", "world:grass", "world:jungle")]
    [InlineData("world:plains", "world:forest", "world:plains", null)]
    [InlineData("world:tundra", "world:forest", "world:grass", "world:forest")]
    [InlineData("world:snow", "world:forest", "world:tundra", "world:forest")]
    [InlineData("world:marsh", "world:jungle", "world:grass", "world:jungle")]
    [InlineData("world:grass", "world:jungle", "world:grass", null)]
    [InlineData("world:coast", "world:ice", "world:coast", null)]
    [InlineData("world:snow", "warming_probe:cold_only", "world:tundra", null)]
    public void Warming_degrades_one_step_clears_improvements_and_emits_the_actual_change(
        string terrain, string? feature, string nextTerrain, string? nextFeature)
    {
        var (sim, tile, city) = WarmingScenario();
        city.Buildings.Add(Warming + "factory");
        var plot = sim.State.Plots[tile.Value];
        plot.Terrain = terrain; plot.Feature = feature;
        plot.Improvement = "world:improvement_improvement_farm"; plot.ImprovementTurns = 9;
        plot.Route = "world:route_route_road";
        plot.BuildProgress["world:build_build_farm"] = 17;
        var cities = sim.State.Cities.Select(c => sim.State.PlotAt(c.Position).Terrain).ToArray();
        WarmingTurn(sim);
        Assert.Equal(nextTerrain, plot.Terrain); Assert.Equal(nextFeature, plot.Feature);
        Assert.Null(plot.Improvement); Assert.Equal(0, plot.ImprovementTurns); Assert.Empty(plot.BuildProgress);
        Assert.Equal("world:route_route_road", plot.Route);
        Assert.Equal(new TerrainChanged(tile, terrain, nextTerrain, feature, nextFeature), Assert.Single(sim.Events.Published.OfType<TerrainChanged>()));
        Assert.Equal(cities, sim.State.Cities.Select(c => sim.State.PlotAt(c.Position).Terrain));
    }

    [Theory]
    [InlineData("world:grass", "world:fallout", PlotKind.Flat)]
    [InlineData("world:coast", null, PlotKind.Flat)]
    [InlineData("world:desert", null, PlotKind.Flat)]
    [InlineData("world:desert", null, PlotKind.Hills)]
    public void Warming_leaves_fallout_water_and_inland_desert_intact(string terrain, string? feature, PlotKind kind)
    {
        var (sim, tile, city) = WarmingScenario(); city.Buildings.Add(Warming + "factory");
        var plot = sim.State.Plots[tile.Value]; plot.Terrain = terrain; plot.Feature = feature; plot.Kind = kind;
        plot.Improvement = Warming + "marker"; plot.ImprovementTurns = 7;
        WarmingTurn(sim);
        Assert.Equal(terrain, plot.Terrain); Assert.Equal(feature, plot.Feature);
        Assert.Equal(Warming + "marker", plot.Improvement); Assert.Equal(7, plot.ImprovementTurns);
        Assert.Empty(sim.Events.Published.OfType<TerrainChanged>());
    }

    [Theory]
    [InlineData(PlotKind.Flat, true)]
    [InlineData(PlotKind.Hills, false)]
    [InlineData(PlotKind.Peak, false)]
    public void Warming_floods_only_flat_coastal_desert_and_rebuilds_water_areas(PlotKind kind, bool floods)
    {
        var (sim, tile, city) = WarmingScenario(); city.Buildings.Add(Warming + "factory");
        var plot = sim.State.Plots[tile.Value]; plot.Terrain = "world:desert"; plot.Kind = kind;
        plot.Route = "world:route_route_road";
        var sea = sim.State.Grid.Neighbors(tile).First(); sim.State.Plots[sea.Value].Terrain = "world:coast";
        int direction = Enumerable.Range(0, 6).Single(d => sim.State.Grid.Neighbor(tile, d) == sea);
        sim.State.SetCliff(tile, direction, true);
        WarmingTurn(sim);
        Assert.Equal(floods ? "world:coast" : "world:desert", plot.Terrain);
        Assert.Equal(floods ? null : "world:route_route_road", plot.Route);
        if (floods)
        {
            Assert.Equal(plot.AreaId, sim.State.Plots[sea.Value].AreaId);
            Assert.Equal(0, plot.CliffEdges);
            Assert.Equal(0, sim.State.Plots[sea.Value].CliffEdges);
        }
        else Assert.NotEqual(0, plot.CliffEdges);
        Assert.Equal(floods ? 1 : 0, sim.Events.Published.OfType<TerrainChanged>().Count());
    }

    [Fact]
    public void Warming_flood_keeps_the_ids_of_areas_it_does_not_touch()
    {
        // 5x2, row-major. A lone desert island at tile 2 sits in one sea; land A is column 0 and land C column 4. A
        // counter numbered C after the island, so drowning the island used to renumber C. Smallest-tile ids leave it.
        //   L W D W L
        //   L W W W L
        var (sim, target) = FloodScenario(5, 2, 2, t => t switch
        {
            0 or 5 or 4 or 9 => "world:grass", 2 => "world:desert", _ => "world:coast",
        });
        Assert.Equal([0, 1, 2, 1, 4, 0, 1, 1, 1, 4], sim.State.Plots.Select(p => p.AreaId));
        Assert.Equal(1, sim.State.AreaSize(2));
        WarmingTurn(sim);
        Assert.Equal("world:coast", sim.State.Plots[target.Value].Terrain);
        Assert.Equal([0, 1, 1, 1, 4, 0, 1, 1, 1, 4], sim.State.Plots.Select(p => p.AreaId));
        Assert.Equal(6, sim.State.AreaSize(1));
        Assert.Equal(0, sim.State.AreaSize(2));
        Assert.Equal(2, sim.State.AreaSize(4));
    }

    [Fact]
    public void Warming_flood_that_opens_a_lake_to_the_sea_clears_the_lake()
    {
        // 5x3, row-major. Tile 6 is an enclosed lake; columns 3 and 4 are sea. Drowning tile 7 joins them.
        var (sim, target) = FloodScenario(5, 3, 7, t => t switch
        {
            6 => "world:coast", 7 => "world:desert", _ when t % 5 >= 3 => "world:coast", _ => "world:grass",
        });
        var lake = sim.State.Plots[6];
        Assert.True(lake.IsLake);
        Assert.Equal(6, lake.AreaId);
        WarmingTurn(sim);
        Assert.Equal("world:coast", sim.State.Plots[target.Value].Terrain);
        Assert.False(lake.IsLake);
        Assert.False(sim.State.Plots[target.Value].IsLake);
        Assert.Equal(3, lake.AreaId);
        Assert.Equal(3, sim.State.Plots[target.Value].AreaId);
        Assert.Equal(8, sim.State.AreaSize(3));
    }

    [Theory]
    [InlineData(new[] { 1 })]
    [InlineData(new[] { 1, 3 })]
    [InlineData(new int[0])]
    public void Warming_flood_moves_the_stranded_stack_together_to_an_adjacent_refuge(int[] land)
    {
        // 5x2, row-major. Tile 2 is coastal desert carrying two land units; only the listed tiles stay land. With no
        // land beside it, the stack has nowhere to go and drowns.
        var (sim, target) = FloodScenario(5, 2, 2, t => t == 2 ? "world:desert" : land.Contains(t) ? "world:grass" : "world:coast");
        var units = Service<IUnitService>(sim);
        var stack = Enumerable.Range(0, 2).Select(_ =>
        {
            var unit = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:warrior", Position = sim.State.Grid.HexOf(target) };
            sim.State.AddUnit(unit); units.Initialize(sim, unit.Id);
            return unit.Id;
        }).ToArray();
        WarmingTurn(sim);
        Assert.Equal("world:coast", sim.State.Plots[target.Value].Terrain);
        if (land.Length == 0)
        {
            Assert.All(stack, id => Assert.Null(sim.State.FindUnit(id)));
            return;
        }
        var positions = stack.Select(id => sim.State.Grid.TileAt(sim.State.UnitById(id).Position).Value).Distinct().ToArray();
        Assert.Contains(Assert.Single(positions), land);
    }

    [Fact]
    public void The_base_game_alone_plays_polluting_turns_without_warming()
    {
        // The base modules and the probe's polluters, no mod: nothing runs in the environment slot and real turns pass
        // without a plot changing, though the same map floods on the first warming turn with the mod (below).
        var content = WarmingContent(withMod: false);
        Assert.All(content.LoadedMods, id => Assert.True(Ariel.Composition.BaseGame.IsBase(id) || id == "warming_probe", id));
        Assert.DoesNotContain(content.TurnSystems.All, s => s.Order == TurnPhase.Environment);
        // Whole turns run the city rules, which need a speed every culture level knows.
        var (sim, target) = FloodScenario(5, 2, 2, FloodTerrain, content, speed: "foundation:gamespeed_normal");
        int start = sim.State.Turn;
        for (int turn = 0; turn < 3; turn++)
            foreach (var player in sim.State.Players.Where(p => !p.EndedTurn).ToArray())
                Assert.True(sim.TrySubmit(new EndTurnCommand { Player = player.Id }, out var error), error);
        Assert.Equal(start + 3, sim.State.Turn);
        Assert.Equal("world:desert", sim.State.Plots[target.Value].Terrain);
        Assert.Empty(sim.Events.Published.OfType<TerrainChanged>());
    }

    [Fact]
    public void With_the_mod_the_same_map_floods_and_the_stranded_unit_is_evacuated()
    {
        var content = WarmingContent();
        Assert.Single(content.TurnSystems.All, s => s.Order == TurnPhase.Environment && s.Id == "global_warming:warming");
        var (sim, target) = FloodScenario(5, 2, 2, FloodTerrain, content);
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:warrior", Position = sim.State.Grid.HexOf(target) };
        sim.State.AddUnit(unit); Service<IUnitService>(sim).Initialize(sim, unit.Id);
        WarmingTurn(sim);
        Assert.Equal("world:coast", sim.State.Plots[target.Value].Terrain);
        Assert.Equal(1, sim.State.Grid.TileAt(sim.State.UnitById(unit.Id).Position).Value);
        Assert.Single(sim.Events.Published.OfType<TerrainChanged>());
    }

    /// <summary>5x2, row-major. Tile 2 is coastal desert with grass at tile 1, the only land beside it.</summary>
    private static string FloodTerrain(int tile) => tile == 2 ? "world:desert" : tile == 1 ? "world:grass" : "world:coast";

    [Fact]
    public void A_terrain_change_pass_settles_the_plot_announces_it_and_rebuilds_areas_once_it_ends()
    {
        // The base contract on its own: no mod changes the plot, so this is what any reshaping rule gets from World.
        var (sim, target) = FloodScenario(5, 2, 2, FloodTerrain, WarmingContent(withMod: false));
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:warrior", Position = sim.State.Grid.HexOf(target) };
        sim.State.AddUnit(unit); Service<IUnitService>(sim).Initialize(sim, unit.Id);
        var changes = sim.Rules().TerrainChanges;
        Assert.False(changes.FeatureFits(sim, target, Warming + "shield")); // The shield grows on grass only.
        int area = sim.State.Plots[target.Value].AreaId;
        using (var pass = changes.Begin(sim))
        {
            Assert.False(pass.Change(target, "world:desert", null));
            Assert.True(pass.Change(target, "world:coast", "world:forest"));
            Assert.Null(sim.State.Plots[target.Value].Feature); // Forest cannot stand on coast.
            Assert.Equal(1, sim.State.Grid.TileAt(sim.State.UnitById(unit.Id).Position).Value);
            Assert.Equal(area, sim.State.Plots[target.Value].AreaId); // Areas wait for the pass to end.
        }
        Assert.Equal(sim.State.Plots[3].AreaId, sim.State.Plots[target.Value].AreaId);
        Assert.Equal(new TerrainChanged(target, "world:desert", "world:coast", null, null), Assert.Single(sim.Events.Published.OfType<TerrainChanged>()));
    }

    /// <summary>A polluting map whose only plot without a city is <paramref name="target"/>, with areas assigned as a
    /// generator would leave them.</summary>
    private static (Simulation Sim, TileId Target) FloodScenario(int width, int height, int target, Func<int, string> terrain, ContentDb? content = null,
        string speed = Warming + "speed")
    {
        var tileId = new TileId(target);
        var plots = Enumerable.Range(0, width * height)
            .Select(_ => new Plot { Terrain = "world:grass", Owner = 0 })
            .ToArray();
        var sim = Simulation.CreateScenario(content ?? WarmingContentDb.Value, new SimulationSettings
        {
            WorldSize = "foundation:worldsize_duel", GameSpeed = speed,
            Leaders = ["peoples:leader_gjergj_kastrioti", "peoples:leader_julius_caesar"],
        }, new(width, height, false), plots, s =>
        {
            GameFactory.NeutralPolitics(s);
            using (var pass = s.Rules().TerrainChanges.Begin(s))
                foreach (var tile in s.State.Grid.Tiles)
                    pass.Change(tile, terrain(tile.Value), null);
            foreach (var tile in s.State.Grid.Tiles)
                if (tile != tileId) AddCity(s, tile);
        });
        // Pollution is spread over the whole map, so every city pollutes to guarantee an attempt on a larger map.
        foreach (var city in sim.State.Cities) city.Buildings.Add(Warming + "factory");
        return (SaveGame.Load(sim.Content, SaveGame.Save(sim)), tileId);
    }

    [Theory]
    [InlineData("factory", 1, 0, 0, 1)]
    [InlineData("bonus_factory", 0, 2, 0, 4)]
    [InlineData("dirty", 0, 0, 2, 6)]
    [InlineData("immune_dirty", 0, 0, 2, 6)]
    [InlineData("bonus_dirty", 0, 1, 2, 8)]
    [InlineData("unfuelled", 0, 0, 0, 0)]
    [InlineData("clean", 0, 0, 0, 0)]
    [InlineData("obsolete", 0, 0, 0, 0)]
    [InlineData("inactive", 0, 0, 0, 0)]
    [InlineData("population", 1, 0, 0, 1)]
    [InlineData("regional", 3, 0, 0, 11)] // Area/global health in five cities, plus local health.
    [InlineData("healthy_factory", 0, 0, 0, 0)]
    [InlineData("healthy_bonus", 0, 2, 0, 4)] // Building-only health does not suppress bonus pollution.
    [InlineData("dirty+clean", 0, 0, 0, 0)] // Local clean power cancels the same city's dirty plant.
    [InlineData("dirty+area:area_clean", 0, 0, 0, 0)] // Team-area clean power cancels it from another city.
    public void Warming_weights_authoritative_health_sources_not_net_health_or_population(
        string source, long buildings, long bonuses, long power, int attempts)
    {
        var (sim, tile, city) = WarmingScenario();
        // A '+' joins buildings, and an 'area:' part is built in a different city of the same area.
        foreach (var part in source.Split('+'))
        {
            if (part.StartsWith("area:")) sim.State.Cities[1].Buildings.Add(Warming + part[5..]);
            else city.Buildings.Add(Warming + part);
        }
        city.Population = 1;
        sim.TeamOf(0).Techs.Add("research:agriculture");
        sim.State.Plots[tile.Value].Feature = "world:fallout";
        var health = Service<ICityWellbeingService>(sim).EnvironmentalUnhealth(sim, city.Id);
        Assert.Equal(new CityEnvironmentalUnhealth(buildings, bonuses, power), health);
        var expected = CopyRng(sim);
        for (int i = 0; i < attempts; i++) { expected.Next(100); expected.Next(1); }
        WarmingTurn(sim);
        Assert.Equal(expected.State, sim.Rng.State); // Fallout is immune but still receives the attempts.
        Assert.Empty(sim.Events.Published.OfType<TerrainChanged>());
    }

    [Theory]
    [InlineData(null, 0, 3)]
    [InlineData("green", 0, 6)]
    [InlineData("negative_green", 0, 6)]
    [InlineData("green", 1, 3)] // Dead owner: no city or unit, so no civic multiplier.
    [InlineData("green", -1, 3)] // Unowned features still defend the world.
    public void Warming_defense_counts_features_and_living_owner_civics_and_scales_probability_by_speed(string? civic, int owner, int defense)
    {
        var (sim, tile, city) = WarmingScenario(SlowWarmingContentDb.Value);
        city.Buildings.Add(Warming + "factory");
        sim.State.Plots[tile.Value].Feature = Warming + "shield";
        sim.State.Plots[tile.Value].Owner = owner < 0 ? null : owner;
        if (civic is not null) sim.State.PlayerById(owner < 0 ? 0 : owner).Civics["government:civicoption_healthcare"] = Warming + civic;
        int changes = 0;
        for (int i = 0; i < 64; i++)
        {
            var plot = sim.State.Plots[tile.Value]; plot.Terrain = "world:grass"; plot.Feature = Warming + "shield";
            var expected = CopyRng(sim);
            bool changesNow = expected.Next(100) < (100 - defense) * 100 / 200;
            if (changesNow) expected.Next(1);
            int before = sim.Events.Published.Count;
            WarmingTurn(sim);
            Assert.Equal(expected.State, sim.Rng.State);
            Assert.Equal(changesNow ? null : Warming + "shield", plot.Feature);
            Assert.Equal(changesNow ? 1 : 0, sim.Events.Published.Skip(before).OfType<TerrainChanged>().Count());
            if (changesNow) changes++;
        }
        Assert.InRange(changes, 1, 63);
    }

    [Fact]
    public void Warming_without_pollution_is_rng_free_and_reload_continues_identically()
    {
        var (sim, _, city) = WarmingScenario();
        var rng = sim.Rng.State; WarmingTurn(sim); Assert.Equal(rng, sim.Rng.State);
        city.Buildings.Add(Warming + "factory");
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        WarmingTurn(sim); WarmingTurn(loaded);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        Assert.Equal(sim.Events.Published.OfType<TerrainChanged>(), loaded.Events.Published.OfType<TerrainChanged>());
    }

    [Fact]
    public void Warming_extreme_feature_and_civic_defense_does_not_overflow_or_skip_the_probability_roll()
    {
        var (sim, tile, city) = WarmingScenario(WarmingContent(extremeDefense: true));
        city.Buildings.Add(Warming + "factory");
        sim.State.Plots[tile.Value].Feature = Warming + "shield";
        sim.State.PlayerById(0).Civics["government:civicoption_healthcare"] = Warming + "green";
        var expected = CopyRng(sim); expected.Next(100);
        WarmingTurn(sim);
        Assert.Equal(expected.State, sim.Rng.State);
        Assert.Equal(Warming + "shield", sim.State.Plots[tile.Value].Feature);
        Assert.Empty(sim.Events.Published.OfType<TerrainChanged>());
    }

    [Fact]
    public void Warming_does_not_flood_when_disabled_and_never_selects_city_tiles()
    {
        var (sim, tile, city) = WarmingScenario(WarmingContent(flood: false));
        city.Buildings.Add(Warming + "factory");
        sim.State.Plots[tile.Value].Terrain = "world:desert";
        sim.State.Plots[sim.State.Grid.Neighbors(tile).First().Value].Terrain = "world:coast";
        WarmingTurn(sim);
        Assert.Equal("world:desert", sim.State.Plots[tile.Value].Terrain);
        Assert.Empty(sim.Events.Published.OfType<TerrainChanged>());
        AddCity(sim, tile);
        var expected = CopyRng(sim); expected.Next(100);
        WarmingTurn(sim);
        Assert.Equal(expected.State, sim.Rng.State);
        Assert.Empty(sim.Events.Published.OfType<TerrainChanged>());
    }

    [Fact]
    public void Forest_warming_uses_team_neutral_natural_food_not_revealed_resources()
    {
        var (sim, tile, city) = WarmingScenario(); city.Buildings.Add(Warming + "factory");
        var plot = sim.State.Plots[tile.Value]; plot.Terrain = "world:plains"; plot.Feature = "world:forest";
        plot.Bonus = "world:corn"; // Revealed bonus food must not make this a jungle candidate.
        WarmingTurn(sim);
        Assert.Null(plot.Feature);
        Assert.Equal("world:plains", plot.Terrain);
        Assert.Equal("world:corn", plot.Bonus);
        Assert.Single(sim.Events.Published.OfType<TerrainChanged>());
    }

    [Fact]
    public void Civic_building_health_is_pollution_but_ordinary_civic_unhealth_is_not()
    {
        var (sim, _, city) = WarmingScenario(); city.Buildings.Add(Warming + "clean");
        sim.State.PlayerById(0).Civics["government:civicoption_healthcare"] = Warming + "class_unhealth";
        Assert.Equal(new CityEnvironmentalUnhealth(1, 0, 0), Service<ICityWellbeingService>(sim).EnvironmentalUnhealth(sim, city.Id));
        WarmingTurn(sim);
        Assert.Single(sim.Events.Published.OfType<TerrainChanged>());
    }

    [Fact]
    public void A_building_only_healthy_city_and_pollution_agree_on_which_penalties_come_from_buildings()
    {
        var (sim, _, city) = WarmingScenario();
        city.Buildings.AddRange([Warming + "healthy_bonus", Warming + "clean"]); // both are granaries
        sim.State.PlayerById(0).Civics["government:civicoption_healthcare"] = Warming + "class_unhealth";
        var wellbeing = Service<ICityWellbeingService>(sim);

        var lines = wellbeing.Calculate(sim, city.Id).Ledger.Lines.Where(l => l.Key == "cities:health_bad").ToArray();

        // The civic's change to each granary is building unhealth, so both readers drop it. The building's
        // change for having the toxic bonus is bonus unhealth, like the bonus's own -1, so both keep it.
        // The civic's own -10 is neither and stays.
        Assert.Equal(new CityEnvironmentalUnhealth(0, 2, 0), wellbeing.EnvironmentalUnhealth(sim, city.Id));
        Assert.Equal(10, lines.Where(l => l.Source == Warming + "class_unhealth").Sum(l => l.Amount));
        // The building's resource line names the resource too, so the city screen lists it under the resource.
        Assert.Equal(1, lines.Where(l => l.Source == Warming + "healthy_bonus:" + Warming + "toxic").Sum(l => l.Amount));
    }

    [Fact]
    public void Warming_pollution_below_one_map_wide_attempt_does_not_round_up()
    {
        var (sim, _, city) = WarmingScenario(width: 4);
        city.Buildings.Add(Warming + "factory"); // Six points / eight plots truncates to zero.
        var rng = sim.Rng.State;
        WarmingTurn(sim);
        Assert.Equal(rng, sim.Rng.State);
        Assert.Empty(sim.Events.Published.OfType<TerrainChanged>());
    }

    [Fact]
    public void Population_scaled_building_pollution_uses_wide_intermediates_before_division()
    {
        var (sim, _, city) = WarmingScenario();
        city.Population = int.MaxValue;
        city.Buildings.AddRange(new[] { "population_extreme_a", "population_extreme_b", "population_extreme_c" }.Select(id => Warming + id));
        // Three independent -2^31 percent effects, summed before scaling by population.
        const long expected = 138350580488397127;
        Assert.Equal(expected, Service<ICityWellbeingService>(sim).EnvironmentalUnhealth(sim, city.Id).Buildings);
    }

    private static T Service<T>(Simulation sim) where T : class => sim.Content.Services.Get<T>().Single();

    private static City AddCity(Simulation sim, TileId tile)
    {
        var city = new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(tile), Name = "Test city" };
        sim.State.AddCity(city);
        return city;
    }

    private static DeterministicRng CopyRng(Simulation sim)
    {
        var (a, b, c, d) = sim.Rng.State;
        return DeterministicRng.Restore(a, b, c, d);
    }

    private static void WarmingTurn(Simulation sim)
    {
        foreach (var system in sim.Content.TurnSystems.All.Where(s => s.Order == TurnPhase.Environment)) system.Run(sim);
    }

    private static (Simulation Sim, TileId Target, City Polluter) WarmingScenario(ContentDb? content = null, int width = 3, int height = 2,
        string speed = Warming + "speed")
    {
var sim = new Simulation(content ?? WarmingContentDb.Value, new SimulationSettings
        {
            WorldSize = "foundation:worldsize_duel", GameSpeed = speed,
            Leaders = ["peoples:leader_gjergj_kastrioti", "peoples:leader_julius_caesar"],
        });
        GameFactory.NeutralPolitics(sim);
        sim.State.Units.Clear();
        sim.State.Map = new(width, height, false);
        sim.State.Plots = Enumerable.Range(0, width * height).Select(_ => new Plot { Terrain = "world:grass", Owner = 0 }).ToArray();
        foreach (var player in sim.State.Players) player.StartingPlot = null;
        sim.State.RebuildIndexes();
        // Only the last tile is not a city. Damage selection remains a real system boundary, not an injected predicate.
        foreach (var tile in sim.State.Grid.Tiles.Take(width * height - 1)) AddCity(sim, tile);
        return (sim, sim.State.Grid.Tiles.Last(), sim.State.Cities[0]);
    }

    private static ContentDb WarmingContent(bool slow = false, bool extremeDefense = false, bool flood = true, bool withMod = true)
    {
        var mods = new LoadedMods();
        Assert.Contains(mods.Sources, s => s.Manifest.Id == ModId);
        // Without the mod, the base game alone: no other mod may stand in for what it does.
        return ModLoader.Build(mods.Sources.Where(s => withMod || Ariel.Composition.BaseGame.IsBase(s.Manifest.Id)).Append(new ModSource
        {
            Manifest = new() { Id = "warming_probe", Version = "1", Dependencies = ["cities", "government", "world", "foundation", "research"] },
            Root = mods.Root, Instance = new WarmingProbe(slow, extremeDefense, flood),
        }));
    }

    private sealed class WarmingProbe(bool slow, bool extremeDefense, bool flood) : IMod
    {
        public void Register(IModContext context)
        {
            var original = context.Content<S.RuleConstantsDef>().Get("foundation:rule_constants");
            context.Content<S.RuleConstantsDef>().Override(new()
            {
                Id = original.Id, Values = original.Values with { PowerHealthChange = 0, DirtyPowerHealthChange = -2 },
                Raw = original.Raw.SetItem("GLOBAL_WARMING_UNHEALTH_WEIGHT", "6").SetItem("GLOBAL_WARMING_BONUS_WEIGHT", "12")
                    .SetItem("GLOBAL_WARMING_POWER_WEIGHT", "18").SetItem("GLOBAL_WARMING_PROB", slow ? "100" : "1000")
                    .SetItem("GLOBAL_WARMING_FOREST", extremeDefense ? int.MaxValue.ToString() : "6")
                    .SetItem("TREEHUGGER_DEFENSE_BONUS", extremeDefense ? int.MaxValue.ToString() : "2")
                    .SetItem("GW_MOD_ENABLED", flood ? "1" : "0"),
            });
            context.Content<S.GameSpeedDef>().Register(new() { Id = Warming + "speed", VictoryDelayPercent = slow ? 200 : 100 });
            context.Content<S.FeatureDef>().Register(new() { Id = Warming + "shield",
                Terrains = ImmutableDictionary<string, bool>.Empty.Add("world:grass", true) });
            // Global warming keeps a feature's defence in its own row.
            context.Content<FeatureGlobalWarmingDef>().Register(new() { Id = Warming + "shield_warming", Target = Warming + "shield",
                WarmingDefense = extremeDefense ? int.MaxValue : 3 });
            context.Content<S.FeatureDef>().Register(new() { Id = Warming + "cold_only",
                Terrains = ImmutableDictionary<string, bool>.Empty.Add("world:snow", true) });
            static ImmutableArray<ModifierEffect> Health(int amount) => [new() { Scope = ModifierScope.City, Key = "cities:health", Amount = amount }];
            context.Content<S.CivicDef>().Register(new() { Id = Warming + "green", Effects = Health(1) });
            context.Content<S.CivicDef>().Register(new() { Id = Warming + "negative_green", Effects = Health(-1) });
            context.Content<S.CivicDef>().Register(new() { Id = Warming + "class_unhealth", Effects = Health(-10),
                BuildingHealthChanges = ImmutableDictionary<string, int>.Empty.Add("cities:granary", -1) });
            var buildings = context.Content<S.BuildingDef>();
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "factory", Health = -1 });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "healthy_factory", Health = -1, BuildingOnlyHealthy = true });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "bonus_factory", FreeBonus = Warming + "toxic", FreeBonusCount = 1, BonusHealthChanges = ImmutableDictionary<string, int>.Empty.Add(Warming + "toxic", -1) });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "healthy_bonus", BuildingOnlyHealthy = true, FreeBonus = Warming + "toxic", FreeBonusCount = 1, BonusHealthChanges = ImmutableDictionary<string, int>.Empty.Add(Warming + "toxic", -1) });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "dirty", ProducesPower = true, DirtyPower = true });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "immune_dirty", ProducesPower = true, DirtyPower = true, NoUnhealthyPopulation = true });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "bonus_dirty", PowerBonus = Warming + "toxic", FreeBonus = Warming + "toxic", FreeBonusCount = 1, DirtyPower = true });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "unfuelled", PowerBonus = Warming + "toxic", DirtyPower = true });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "clean", ProducesPower = true });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "area_clean", AreaCleanPower = true });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "obsolete", Health = -99, ObsoleteTech = "research:agriculture" });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "inactive", Health = -99, RequiresActiveCivics = true,
                Requirements = new Requirement.Leaf("civic", Warming + "green") });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "population", HealthPercentPerPopulation = -100 });
            buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + "regional", Health = -1, AreaHealth = -1, GlobalHealth = -1 });
            foreach (string id in new[] { "population_extreme_a", "population_extreme_b", "population_extreme_c" })
                buildings.Register(new() { DefaultBuilding = "cities:granary", Id = Warming + id, HealthPercentPerPopulation = int.MinValue });
            context.Content<S.BonusDef>().Register(new() { Id = Warming + "toxic", Health = -1 });
            context.Content<S.ImprovementDef>().Register(new() { Id = Warming + "marker" });
        }
    }
}
