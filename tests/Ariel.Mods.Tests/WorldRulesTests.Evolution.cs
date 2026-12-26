using System.Collections.Immutable;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

public sealed partial class WorldRulesTests
{
    private const string Evolution = "evolution_probe:";
    private static readonly Lazy<ContentDb> EvolutionContentDb = new(() =>
    {
        var mods = new LoadedMods();
        return ModLoader.Build(mods.Sources.Append(new ModSource
        {
            Manifest = new() { Id = "evolution_probe", Version = "1", Dependencies = ["world", "foundation", "research"] },
            Root = mods.Root, Instance = new EvolutionContent(),
        }));
    });

    [Fact]
    public void Feature_disappearance_publishes_change_and_does_not_regrow_in_the_same_turn()
    {
        var sim = EvolutionScenario();
        var tile = EvolutionPlot(sim, "fading_soil");
        sim.State.Plots[tile.Value].Feature = Evolution + "fading";
        MapTurn(sim);
        Assert.Null(sim.State.Plots[tile.Value].Feature);
        Assert.Equal(new FeatureChanged(tile, Evolution + "fading", null), Assert.Single(sim.Events.Published.OfType<FeatureChanged>()));
        MapTurn(sim); // CanGrowAnywhere supplies base growth without an adjacent feature.
        Assert.Equal(Evolution + "fading", sim.State.Plots[tile.Value].Feature);
        Assert.Equal(new FeatureChanged(tile, null, Evolution + "fading"), sim.Events.Published.OfType<FeatureChanged>().Last());
    }

    [Fact]
    public void Feature_growth_scales_preserve_contributions_routes_and_game_speed()
    {
        var sim = EvolutionScenario();
        var tile = EvolutionPlot(sim);
        var plot = sim.State.Plots[tile.Value];
        plot.Route = "world:route_route_road";
        var neighbor = sim.State.Grid.Neighbors(tile).First();
        sim.State.Plots[neighbor.Value].Feature = Evolution + "growth";
        sim.State.Plots[neighbor.Value].Improvement = Evolution + "preserve";
        int successes = 0;
        for (int i = 0; i < 48; i++)
        {
            plot.Feature = null;
            var expected = CopyRng(sim);
            // Preserve replaces the feature's 2000 growth: 8000 * 125% * 75% = 7500.
            bool grows = expected.Next(20000) < 7500; // Victory delay = 200%.
            int events = sim.Events.Published.Count;
            MapTurn(sim);
            Assert.Equal(grows ? Evolution + "growth" : null, plot.Feature);
            Assert.Equal(expected.State, sim.Rng.State);
            Assert.Equal(grows ? 1 : 0, sim.Events.Published.Skip(events).OfType<FeatureChanged>().Count());
            if (grows) successes++;
        }
        Assert.InRange(successes, 1, 47); // Exercise both sides of the threshold.
    }

    [Theory]
    [InlineData("unit", false)]
    [InlineData("bonus", false)]
    [InlineData("improvement", false)]
    [InlineData("city", false)]
    [InlineData("peak", false)]
    [InlineData("spread_over_unit_and_bonus", true)]
    [InlineData("spread_over_unused_improvement", true)]
    [InlineData("spread_over_worked_improvement", false)]
    public void Dynamic_feature_growth_respects_occupation_and_spread_overgrowth_rules(string condition, bool changes)
    {
        var sim = EvolutionScenario();
        bool spread = condition.StartsWith("spread", StringComparison.Ordinal);
        var tile = EvolutionPlot(sim, spread ? "spreading_soil" : "soil");
        var plot = sim.State.Plots[tile.Value];
        string feature = Evolution + (spread ? "spread" : "growth");
        sim.State.Plots[sim.State.Grid.Neighbors(tile).First().Value].Feature = feature;
        if (condition is "unit" or "spread_over_unit_and_bonus") AddWorker(sim, tile);
        if (condition is "bonus" or "spread_over_unit_and_bonus") plot.Bonus = Evolution + "ore";
        if (condition.Contains("improvement", StringComparison.Ordinal)) plot.Improvement = Evolution + "preserve";
        if (condition == "city") AddCity(sim, tile);
        if (condition == "peak") plot.Kind = PlotKind.Peak;
        if (condition == "spread_over_worked_improvement") WorkEvolutionPlot(sim, tile);
        MapTurn(sim);
        Assert.Equal(changes ? feature : null, plot.Feature);
        Assert.Equal(changes ? 1 : 0, sim.Events.Published.OfType<FeatureChanged>().Count());
    }

    [Theory]
    [InlineData(PlotKind.Peak, "soil", true)]
    [InlineData(PlotKind.Flat, "soil", false)]
    [InlineData(PlotKind.Hills, "soil", false)]
    [InlineData(PlotKind.Peak, "spreading_soil", false)]
    public void Peak_only_feature_growth_requires_peak_relief_and_valid_terrain(PlotKind kind, string ground, bool grows)
    {
        var sim = EvolutionScenario();
        var tile = EvolutionPlot(sim, ground);
        var plot = sim.State.Plots[tile.Value];
        plot.Kind = kind;
        sim.State.Plots[sim.State.Grid.Neighbors(tile).First().Value].Feature = Evolution + "peak_growth";
        MapTurn(sim);
        Assert.Equal(grows ? Evolution + "peak_growth" : null, plot.Feature);
        Assert.Equal(grows ? 1 : 0, sim.Events.Published.OfType<FeatureChanged>().Count());
    }

    [Fact]
    public void Forest_spreads_only_into_undeveloped_tiles_within_city_borders_at_mtth_25()
    {
        var sim = GameFactory.Scenario(Content);
        var center = sim.State.Grid.TileAt(3, 3);
        var neighbor = sim.State.Grid.Neighbors(center).First();
        sim.State.Plots[neighbor.Value].Terrain = "world:grass";
        sim.State.Plots[neighbor.Value].Feature = "world:forest";
        var plot = sim.State.Plots[center.Value];
        plot.Terrain = "world:grass";
        plot.Feature = null;

        // Outside city borders (no owner, as the game leaves unclaimed plots): never spreads.
        plot.Owner = null;
        for (int t = 0; t < 100; t++) MapTurn(sim);
        Assert.Null(plot.Feature);

        // Inside city borders with an improvement (farm, hamlet, etc.): never spreads.
        plot.Owner = 0;
        plot.Improvement = "world:improvement_improvement_cottage";
        for (int t = 0; t < 100; t++) MapTurn(sim);
        Assert.Null(plot.Feature);

        // Inside city borders with only a route (no improvement): spreads at MTTH 25 (~10 times in 250 turns).
        plot.Improvement = null;
        plot.Route = "world:road";
        int spreads = 0;
        for (int t = 0; t < 250; t++)
        {
            plot.Feature = null;
            MapTurn(sim);
            if (plot.Feature == "world:forest") spreads++;
        }
        Assert.InRange(spreads, 3, 25);
    }

    [Fact]
    public void Resource_discovery_on_a_worked_improvement_draws_one_number_in_ten_each_turn()
    {
        const int odds = 10;
        var sim = EvolutionScenario();
        var tile = EvolutionPlot(sim);
        var plot = sim.State.Plots[tile.Value];
        plot.Improvement = Evolution + "prospect";
        WorkEvolutionPlot(sim, tile);
        int discoveries = 0;
        for (int i = 0; i < 128; i++)
        {
            plot.Bonus = null;
            var expected = CopyRng(sim);
            bool discovers = expected.Next(odds) == 0;
            MapTurn(sim);
            Assert.Equal(discovers ? Evolution + "ore" : null, plot.Bonus);
            Assert.Equal(expected.State, sim.Rng.State);
            if (discovers) discoveries++;
        }
        Assert.True(discoveries > 0);
        Assert.Equal(discoveries, sim.Events.Published.OfType<BonusDiscovered>().Count());
        Assert.All(sim.Events.Published.OfType<BonusDiscovered>(), e => Assert.Equal(new BonusDiscovered(tile, Evolution + "ore", 0), e));
    }

    [Theory]
    [InlineData("unworked")]
    [InlineData("unowned")]
    [InlineData("hidden")]
    [InlineData("invalid_terrain")]
    [InlineData("existing_bonus")]
    public void Resource_discovery_requires_work_ownership_reveal_valid_ground_and_an_empty_deposit(string condition)
    {
        var sim = EvolutionScenario();
        var tile = EvolutionPlot(sim);
        var plot = sim.State.Plots[tile.Value];
        plot.Improvement = Evolution + "prospect";
        if (condition != "unworked") WorkEvolutionPlot(sim, tile);
        if (condition == "unowned") plot.Owner = null;
        if (condition == "hidden") sim.TeamOf(0).Techs.Clear();
        if (condition == "invalid_terrain") plot.Terrain = "world:grass";
        if (condition == "existing_bonus") plot.Bonus = Evolution + "ore";
        var rng = sim.Rng.State;
        MapTurn(sim);
        Assert.Equal(condition == "existing_bonus" ? Evolution + "ore" : null, plot.Bonus);
        Assert.Equal(rng, sim.Rng.State);
        Assert.Empty(sim.Events.Published.OfType<BonusDiscovered>());
    }

    [Fact]
    public void Very_large_discovery_odds_do_not_overflow_or_accidentally_force_a_discovery()
    {
        var sim = EvolutionScenario("extreme_speed");
        var tile = EvolutionPlot(sim);
        var plot = sim.State.Plots[tile.Value];
        plot.Improvement = Evolution + "extreme_prospect";
        WorkEvolutionPlot(sim, tile);
        var expected = CopyRng(sim);
        Assert.NotEqual(0, expected.Next(int.MaxValue));
        MapTurn(sim);
        Assert.Equal(expected.State, sim.Rng.State);
        Assert.Equal(Evolution + "extreme_prospect", plot.Improvement);
        Assert.Null(plot.Bonus);
    }

    [Theory]
    [InlineData("discovery", false, false)]
    [InlineData("discovery", true, false)]
    [InlineData("upgrade", false, false)]
    [InlineData("upgrade", true, false)]
    [InlineData("discovery", false, true)]
    [InlineData("discovery", true, true)]
    [InlineData("upgrade", false, true)]
    [InlineData("upgrade", true, true)]
    public void Disorder_blocks_productive_plot_work_then_normal_work_resumes(string mechanic, bool center, bool anarchy)
    {
        var sim = EvolutionScenario();
        var tile = EvolutionPlot(sim);
        var plot = sim.State.Plots[tile.Value];
        var city = AddCity(sim, center ? tile : sim.State.Grid.TileAt(5, 3));
        if (!center) city.Worked.Add(tile);
        plot.Improvement = Evolution + (mechanic == "discovery" ? "prospect" : "upgrading");
        plot.ImprovementTurns = 100;
        city.Extensions.Set(sim.Content, new CityRuleState { DisorderSources = anarchy ? [] : ["test"] });
        sim.State.PlayerById(0).Extensions.Set(sim.Content, new GovernmentPlayerState { AnarchyTurns = anarchy ? 2 : 0 });
        Assert.True(GovernmentStatus.IsDisorder(sim, city));
        var rng = sim.Rng.State;
        string original = plot.Improvement;
        MapTurn(sim);
        Assert.Equal(original, plot.Improvement);
        Assert.Null(plot.Bonus);
        Assert.Equal(100, plot.ImprovementTurns);
        Assert.Equal(rng, sim.Rng.State);

        city.Extensions.Set(sim.Content, new CityRuleState());
        sim.State.PlayerById(0).Extensions.Set(sim.Content, new GovernmentPlayerState());
        MapTurn(sim);
        if (mechanic == "discovery")
        {
            // Discovery is a one in ten draw each productive turn, so work resumes until the seeded draws find it.
            for (int turn = 0; turn < 500 && plot.Bonus is null; turn++) MapTurn(sim);
            Assert.Equal(Evolution + "ore", plot.Bonus);
        }
        if (mechanic == "upgrade") Assert.Equal(Evolution + "upgraded", plot.Improvement);
    }

    [Theory]
    [InlineData(false, false, false, 0)]
    [InlineData(false, false, false, 1000)]
    [InlineData(false, false, true, 0)]
    [InlineData(false, false, true, 1000)]
    [InlineData(false, true, false, 0)]
    [InlineData(false, true, false, 1000)]
    [InlineData(false, true, true, 0)]
    [InlineData(false, true, true, 1000)]
    [InlineData(true, false, false, 0)]
    [InlineData(true, false, false, 1000)]
    [InlineData(true, false, true, 0)]
    [InlineData(true, false, true, 1000)]
    [InlineData(true, true, false, 0)]
    [InlineData(true, true, false, 1000)]
    [InlineData(true, true, true, 0)]
    [InlineData(true, true, true, 1000)]
    public void Assigned_upgrade_work_stops_in_disorder_regardless_of_outside_borders(
        bool anarchy, bool center, bool outsideBorders, int initialTurns)
    {
        var sim = EvolutionScenario();
        var tile = EvolutionPlot(sim);
        var plot = sim.State.Plots[tile.Value];
        var city = AddCity(sim, center ? tile : sim.State.Grid.TileAt(5, 3));
        if (!center) city.Worked.Add(tile);
        string source = Evolution + (outsideBorders ? "outside_upgrade" : "inside_upgrade");
        plot.Improvement = source;
        plot.ImprovementTurns = initialTurns;
        city.Extensions.Set(sim.Content, new CityRuleState { DisorderSources = anarchy ? [] : ["test"] });
        sim.State.PlayerById(0).Extensions.Set(sim.Content, new GovernmentPlayerState { AnarchyTurns = anarchy ? 2 : 0 });
        Assert.True(GovernmentStatus.IsDisorder(sim, city));
        var rng = sim.Rng.State;

        MapTurn(sim);
        Assert.Equal(source, plot.Improvement);
        Assert.Equal(initialTurns, plot.ImprovementTurns);
        Assert.Equal(rng, sim.Rng.State);

        // The same eligible improvement must progress once its city becomes productive.
        city.Extensions.Set(sim.Content, new CityRuleState());
        sim.State.PlayerById(0).Extensions.Set(sim.Content, new GovernmentPlayerState());
        MapTurn(sim);
        Assert.Equal(initialTurns == 0 ? source : source + "_target", plot.Improvement);
        Assert.Equal(initialTurns == 0 ? 1 : 0, plot.ImprovementTurns);
        Assert.Equal(rng, sim.Rng.State);
    }

    [Theory]
    [InlineData(false, 0)]
    [InlineData(false, 1000)]
    [InlineData(true, 0)]
    [InlineData(true, 1000)]
    public void Genuinely_unworked_upgrades_retain_only_the_outside_borders_exception(bool outsideBorders, int initialTurns)
    {
        var sim = EvolutionScenario();
        var tile = EvolutionPlot(sim);
        var plot = sim.State.Plots[tile.Value];
        string source = Evolution + (outsideBorders ? "outside_upgrade" : "inside_upgrade");
        plot.Improvement = source;
        plot.ImprovementTurns = initialTurns;
        AddCity(sim, sim.State.Grid.TileAt(5, 3)); // Nearby city does not assign this tile.
        sim.State.PlayerById(0).Extensions.Set(sim.Content, new GovernmentPlayerState { AnarchyTurns = 2 });
        var rng = sim.Rng.State;
        MapTurn(sim);
        bool completes = outsideBorders && initialTurns > 0;
        Assert.Equal(completes ? source + "_target" : source, plot.Improvement);
        Assert.Equal(outsideBorders ? (completes ? 0 : 1) : initialTurns, plot.ImprovementTurns);
        Assert.Equal(rng, sim.Rng.State);
    }

    [Fact]
    public void Disordered_center_does_not_cancel_productive_work_shared_with_a_healthy_city()
    {
        var sim = EvolutionScenario();
        var tile = EvolutionPlot(sim);
        sim.State.Plots[tile.Value].Improvement = Evolution + "prospect";
        var disordered = AddCity(sim, sim.State.Grid.TileAt(5, 3));
        disordered.Worked.Add(tile);
        disordered.Extensions.Set(sim.Content, new CityRuleState { DisorderSources = ["test"] });
        var center = sim.State.Plots[sim.State.Grid.TileAt(disordered.Position).Value];
        center.Owner = 0;
        center.Improvement = Evolution + "prospect";
        var healthy = AddCity(sim, sim.State.Grid.TileAt(4, 4));
        healthy.Worked.Add(tile);
        // Only the shared tile does productive work, so it alone draws, and it draws the discovery odds.
        var expected = CopyRng(sim);
        bool discovers = expected.Next(10) == 0;
        MapTurn(sim);
        Assert.Null(center.Bonus);
        Assert.Equal(discovers ? Evolution + "ore" : null, sim.State.Plots[tile.Value].Bonus);
        Assert.Equal(expected.State, sim.Rng.State);
    }

    [Fact]
    public void Disorder_preserves_worked_overgrowth_protection()
    {
        var sim = EvolutionScenario();
        var tile = EvolutionPlot(sim, "spreading_soil");
        sim.State.Plots[tile.Value].Improvement = Evolution + "preserve";
        sim.State.Plots[sim.State.Grid.TileAt(2, 3).Value].Feature = Evolution + "spread";
        var city = AddCity(sim, sim.State.Grid.TileAt(5, 3));
        city.Worked.Add(tile);
        sim.State.PlayerById(0).Extensions.Set(sim.Content, new GovernmentPlayerState { AnarchyTurns = 2 });
        Assert.True(GovernmentStatus.IsDisorder(sim, city));
        MapTurn(sim);
        Assert.Null(sim.State.Plots[tile.Value].Feature);
    }

    private Simulation EvolutionScenario(string speed = "speed")
    {
        var sim = new Simulation(EvolutionContentDb.Value, new SimulationSettings
        {
            WorldSize = "foundation:worldsize_duel", GameSpeed = Evolution + speed,
            Leaders = ["peoples:leader_gjergj_kastrioti", "peoples:leader_julius_caesar"],
        });
        sim.State.Map = new(12, 8, true);
        sim.State.Plots = Enumerable.Range(0, 96)
            .Select(_ => new Plot { Terrain = "world:peak", Kind = PlotKind.Peak, Height = Levels.Peak }).ToArray();
        sim.State.Units.Clear();
        foreach (var player in sim.State.Players) player.StartingPlot = null;
        foreach (var team in sim.State.Teams) team.Techs.Clear();
        sim.TeamOf(0).Techs.Add("research:bronze_working");
        sim.State.RebuildIndexes();
        return sim;
    }

    private static TileId EvolutionPlot(Simulation sim, string ground = "soil")
    {
        var tile = sim.State.Grid.TileAt(3, 3);
        sim.State.Plots[tile.Value] = new Plot { Terrain = Evolution + ground, Owner = 0 };
        return tile;
    }

    private static void WorkEvolutionPlot(Simulation sim, TileId tile)
    {
        var city = AddCity(sim, sim.State.Grid.TileAt(5, 3));
        city.Worked.Add(tile);
    }

    private static DeterministicRng CopyRng(Simulation sim)
    {
        var (a, b, c, d) = sim.Rng.State;
        return DeterministicRng.Restore(a, b, c, d);
    }

    private static void MapTurn(Simulation sim) => sim.Content.TurnSystems.Get("world:improvements").Run(sim);

    private sealed class EvolutionContent : IMod
    {
        public void Register(IModContext context)
        {
            foreach (string ground in new[] { "soil", "spreading_soil", "fading_soil" })
                context.Content<S.TerrainDef>().Register(new() { Id = Evolution + ground });
            context.Content<S.GameSpeedDef>().Register(Speed("speed", 100));
            context.Content<S.GameSpeedDef>().Register(Speed("extreme_speed", int.MaxValue));
            context.Content<S.BonusDef>().Register(new()
            {
                Id = Evolution + "ore", RevealTech = "research:bronze_working", ObsoleteTech = "research:iron_working",
                Terrains = Valid("soil"), Flatlands = true, Hills = true, MaxLatitude = 90,
            });
            context.Content<S.FeatureDef>().Register(new()
            {
                Id = Evolution + "growth", Terrains = Valid("soil"), Growth = 2000,
            });
            context.Content<S.FeatureDef>().Register(new()
            {
                Id = Evolution + "spread", Terrains = Valid("spreading_soil"), Spread = 20000, CanGrowAnywhere = true,
            });
            context.Content<S.FeatureDef>().Register(new()
            {
                Id = Evolution + "peak_growth", Terrains = Valid("soil"), RequiresPeaks = true, Growth = 20000,
            });
            context.Content<S.FeatureDef>().Register(new()
            {
                Id = Evolution + "fading", Terrains = Valid("fading_soil"), Disappearance = 20000,
                Growth = 20000, CanGrowAnywhere = true,
            });
            context.Content<S.ImprovementDef>().Register(new() { Id = Evolution + "preserve", FeatureGrowth = 8000 });
            context.Content<S.ImprovementDef>().Register(new()
            {
                Id = Evolution + "upgrading", ImprovementUpgrade = Evolution + "upgraded", UpgradeTime = 1,
            });
            context.Content<S.ImprovementDef>().Register(new() { Id = Evolution + "upgraded" });
            foreach (bool outsideBorders in new[] { false, true })
            {
                string id = Evolution + (outsideBorders ? "outside_upgrade" : "inside_upgrade");
                context.Content<S.ImprovementDef>().Register(new()
                {
                    Id = id, ImprovementUpgrade = id + "_target", UpgradeTime = 100,
                });
                context.Content<S.ImprovementDef>().Register(new() { Id = id + "_target", OutsideBorders = outsideBorders });
            }
            foreach (bool extreme in new[] { false, true })
            {
                string prefix = Evolution + (extreme ? "extreme_" : "");
                context.Content<S.ImprovementDef>().Register(new()
                {
                    Id = prefix + "prospect", BonusEffects = Effects(new() { DiscoveryRandomRange = extreme ? int.MaxValue : 10 }),
                });
            }
        }

        private static ImmutableDictionary<string, bool> Valid(string ground) => ImmutableDictionary<string, bool>.Empty.Add(Evolution + ground, true);
        private static ImmutableDictionary<string, S.ImprovementBonus> Effects(S.ImprovementBonus effect) =>
            ImmutableDictionary<string, S.ImprovementBonus>.Empty.Add(Evolution + "ore", effect);
        private static S.GameSpeedDef Speed(string id, int construct) => new()
        {
            Id = Evolution + id, ConstructPercent = construct, VictoryDelayPercent = 200,
            BuildPercent = 100, ImprovementPercent = 100, GrowthPercent = 100, ResearchPercent = 100,
        };
    }
}
