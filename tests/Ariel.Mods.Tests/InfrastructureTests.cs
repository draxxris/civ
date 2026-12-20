using Ariel.Client;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>The Infrastructure mod, loaded from the copy staged beside this test assembly. A 20 by 10 grass map wholly
/// player 0's: city A at (2,2) and city B at (12,2) joined by a road along row 2, and whatever each test adds.</summary>
public sealed class InfrastructureTests
{
    private static readonly Lazy<ContentDb> Content = new(() => ModLoader.Build(new LoadedMods().Sources
        .Append(ModLoader.FromDirectory(Path.Combine(AppContext.BaseDirectory, "optional-mods", "Infrastructure")))));
    private const string Road = "world:route_route_road", Railroad = "world:route_route_railroad", Fort = "world:improvement_improvement_fort";

    private static Simulation Map()
    {
        var sim = Simulation.CreateScenario(Content.Value, GameFactory.Settings(71), new(20, 10, true),
            Enumerable.Range(0, 200).Select(_ => new Plot { Terrain = "world:grass" }).ToArray(), game =>
            {
                GameFactory.NeutralPolitics(game);
                foreach (var plot in game.State.Plots) { plot.Owner = 0; plot.Revealed.Add(game.TeamOf(0).Id); }
            });
        foreach (var (column, row) in new[] { (2, 2), (12, 2) })
        {
            var city = new City { Id = sim.State.NextCityId++, Owner = 0, Position = HexGrid.FromOffset(column, row), Name = "City" };
            sim.State.AddCity(city);
            city.Extensions.Set(sim.Content, new CityRuleState { ManualWork = true });
            At(sim, column, row).Route = Road;
            // Worked towns around each city give it an income to run a surplus on.
            city.Population = 4;
            city.FoodStored = 30; // Enough that the towns' thin food does not starve the city within a test.
            foreach (var tile in sim.State.Grid.Range(Tile(sim, column, row), 1).Where(t => t != Tile(sim, column, row)).Take(4))
            {
                sim.State.Plots[tile.Value].Improvement = "world:improvement_improvement_town";
                city.Worked.Add(tile);
            }
        }
        for (int column = 3; column < 12; column++) At(sim, column, 2).Route = Road;
        sim.State.PlayerById(0).Treasury = 0;
        // All gold already, so settling cannot move the slider to cover a deficit the test sets up.
        sim.Rules().Economy.SetRates(sim, 0, TestCommerce.Vector(100, 0, 0, 0));
        return sim;
    }

    private static Plot At(Simulation sim, int column, int row) => sim.State.PlotAt(HexGrid.FromOffset(column, row));
    private static TileId Tile(Simulation sim, int column, int row) => sim.State.Grid.TileAt(HexGrid.FromOffset(column, row));
    private static int Scale(Simulation sim) => sim.Content.Get<S.GameSpeedDef>(sim.Settings.GameSpeed).GoldModifier;
    private static long NetGold(Simulation sim) => sim.Rules().Economy.Calculate(sim, 0).NetGold;
    private static bool Decayed(Plot plot) => plot.Disrepair != PlotDisrepair.None;

    /// <summary>Warriors until net gold first turns negative, so the deficit is at most one unit's upkeep.</summary>
    private static void JustShort(Simulation sim, int extra = 0)
    {
        for (int i = 0; i < 400 && NetGold(sim) >= 0; i++) AddWarrior(sim);
        for (int i = 0; i < extra; i++) AddWarrior(sim);
        Assert.True(NetGold(sim) < 0);
    }

    private static void AddWarrior(Simulation sim) => sim.State.AddUnit(new Unit
        { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:warrior", Position = HexGrid.FromOffset(2, 2) });

    private static bool Relieve(Simulation sim) => sim.Rules().DeficitReliefs.Single().Relieve(sim, 0, 1);

    [Fact]
    public void Upkeep_charges_sound_routes_and_forts_on_own_plots_but_not_city_plots()
    {
        var sim = Map();
        At(sim, 5, 5).Improvement = Fort;
        At(sim, 6, 5).Route = Road; At(sim, 6, 5).Disrepair = PlotDisrepair.Route;
        At(sim, 7, 5).Route = Road; At(sim, 7, 5).Owner = 1;
        var ledger = sim.Rules().Economy.Calculate(sim, 0).Ledger;
        // Nine road plots between the cities at 10 hundredths, the fort at 50; the city plots, the decayed road and the
        // foreign one pay nothing.
        Assert.Equal(90, ledger.Total("infrastructure:route_hundredths"));
        Assert.Equal(50, ledger.Total("infrastructure:improvement_hundredths"));
        Assert.Equal(140L * Scale(sim) / 100 / 100, ledger.Total("infrastructure:upkeep"));
    }

    [Fact]
    public void A_build_is_priced_by_what_it_changes_on_the_plot()
    {
        var sim = Map();
        var upkeep = sim.Rules().BuildUpkeep.Single();
        int scale = Scale(sim);
        Assert.Equal(10L * scale / 100, upkeep.PerTurnHundredths(sim, 0, Tile(sim, 5, 5), "world:build_build_road"));
        Assert.Equal(10L * scale / 100, upkeep.PerTurnHundredths(sim, 0, Tile(sim, 5, 2), "world:build_build_railroad"));
        Assert.Equal(-10L * scale / 100, upkeep.PerTurnHundredths(sim, 0, Tile(sim, 5, 2), "world:dismantle_route"));
        Assert.Equal(0, upkeep.PerTurnHundredths(sim, 0, Tile(sim, 2, 2), "world:build_build_railroad"));
        At(sim, 5, 2).Disrepair = PlotDisrepair.Route;
        Assert.Equal(10L * scale / 100, upkeep.PerTurnHundredths(sim, 0, Tile(sim, 5, 2), "world:repair_route"));
        Assert.Equal(20L * scale / 100, upkeep.PerTurnHundredths(sim, 0, Tile(sim, 5, 2), "world:build_build_railroad"));
        At(sim, 5, 5).Owner = 1;
        Assert.Equal(0, upkeep.PerTurnHundredths(sim, 0, Tile(sim, 5, 5), "world:build_build_road"));
    }

    [Fact]
    public void A_small_deficit_decays_stray_roads_farthest_first_and_spares_the_network_and_forts()
    {
        var sim = Map();
        for (int column = 0; column < 20; column++) { At(sim, column, 7).Route = Road; At(sim, column, 8).Route = Road; }
        At(sim, 16, 5).Improvement = Fort;
        JustShort(sim);

        Assert.True(Relieve(sim));

        Assert.True(NetGold(sim) >= 0);
        for (int column = 3; column < 12; column++) Assert.False(Decayed(At(sim, column, 2)));
        Assert.False(Decayed(At(sim, 16, 5)));
        var strays = Enumerable.Range(0, 20).SelectMany(c => new[] { At(sim, c, 7), At(sim, c, 8) }).ToList();
        Assert.Contains(strays, Decayed);
        Assert.Contains(strays, p => !Decayed(p));
        var decayed = Assert.Single(sim.Events.Published, e => e.GetType().Name == "InfrastructureDecayed");
        Assert.NotNull(decayed);
    }

    [Fact]
    public void A_resource_spur_decays_whole_before_the_road_between_cities()
    {
        var sim = Map();
        At(sim, 2, 9).Bonus = "world:pig";
        for (int row = 3; row < 10; row++) At(sim, 2, row).Route = Railroad;
        JustShort(sim);

        Assert.True(Relieve(sim));

        for (int row = 3; row < 10; row++) Assert.Equal(PlotDisrepair.Route, At(sim, 2, row).Disrepair);
        for (int column = 3; column < 12; column++) Assert.False(Decayed(At(sim, column, 2)));
        Assert.True(NetGold(sim) >= 0);
    }

    [Fact]
    public void A_deficit_upkeep_cannot_cover_decays_everything_and_still_reports_the_debt()
    {
        var sim = Map();
        At(sim, 16, 5).Improvement = Fort;
        JustShort(sim, extra: 60);

        Assert.True(Relieve(sim));

        for (int column = 3; column < 12; column++) Assert.True(Decayed(At(sim, column, 2)));
        Assert.True(Decayed(At(sim, 16, 5)));
        Assert.False(Decayed(At(sim, 2, 2))); // A city's own plot is free and never decays.
        Assert.True(NetGold(sim) < 0);
        Assert.False(Relieve(sim));
    }

    [Fact]
    public void A_turn_in_debt_decays_roads_before_any_unit_is_disbanded()
    {
        var sim = Map();
        for (int column = 0; column < 20; column++) { At(sim, column, 7).Route = Road; At(sim, column, 8).Route = Road; }
        JustShort(sim);
        int units = sim.State.Units.Count;
        sim.AdvanceTurn();
        Assert.Contains(sim.Events.PreviousTurn, e => e.GetType().Name == "InfrastructureDecayed");
        Assert.Empty(sim.Events.PreviousTurn.OfType<UnitDisbandedForDeficit>());
        sim.AdvanceTurn();
        Assert.Empty(sim.Events.PreviousTurn.OfType<UnitDisbandedForDeficit>());
        Assert.Equal(units, sim.State.Units.Count);
        Assert.Contains(Enumerable.Range(0, 20).Select(c => At(sim, c, 8)), Decayed);
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Fact]
    public void A_worker_road_button_names_its_upkeep()
    {
        var sim = Map();
        sim.TeamOf(0).Techs.Add("research:the_wheel");
        sim.State.PlayerById(0).Treasury = 100;
        var worker = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:worker", Position = HexGrid.FromOffset(5, 5) };
        sim.State.AddUnit(worker); sim.Rules().Units.Initialize(sim, worker.Id);
        var session = new GameSession(sim);
        session.SelectUnit(worker.Id);
        var road = Assert.Single(session.DescribeUnit(worker)!.Actions, a => a.Id == "build:world:build_build_road");
        Assert.EndsWith(FormattableString.Invariant($", +{10 * Scale(sim) / 100 / 100m:0.00} dinars per turn"), road.Tooltip);
    }
}
