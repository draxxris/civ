using Ariel.Ai;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Xunit;
using static Ariel.Mods.Tests.AiBindings;

namespace Ariel.Mods.Tests;

/// <summary>The computer player's reach when units can embark: without an <see cref="IEmbarkRule"/> a landmass is a
/// wall, exactly as before; with one, targets over the water pass the planners' filters and the pathfinder decides.
/// The stub rule lets every land unit embark in principle but onto no plot, so every crossing search fails and the
/// tests see the planners handle a failed path, whatever the movement rules make of embarking.</summary>
public sealed class AiEmbarkTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private static readonly Lazy<ContentDb> EmbarkContent = new(() =>
    {
        var loaded = new LoadedMods();
        var probe = new ModSource
        {
            Root = loaded.Root, Manifest = new() { Id = "embark_probe", Version = "1", Dependencies = ["military"] },
            Instance = new Probe(),
        };
        return ModLoader.Build(loaded.Sources.Append(probe));
    });

    // Columns 0-5 are the home landmass (area 0), 6-9 a strait (area 1), 10-15 the far landmass (area 2).
    private const int HomeArea = 0, StraitArea = 1, FarArea = 2;

    [Fact]
    public void Without_an_embark_rule_a_unit_reaches_only_its_own_landmass()
    {
        var sim = Scenario(mods.Content);
        var warrior = AddUnit(sim, "military:warrior", 3, 4);
        var ctx = Context(sim);
        Assert.Empty(sim.Rules().EmbarkRules);
        var reach = ctx.Reach(warrior);
        Assert.Equal(new UnitReach(HomeArea, false), reach);
        Assert.True(reach.Reaches(sim.State.PlotAt(HexGrid.FromOffset(1, 2))));
        Assert.False(reach.Reaches(sim.State.PlotAt(HexGrid.FromOffset(12, 4))));
        Assert.False(reach.Reaches(StraitArea));
        Assert.False(ctx.CanEmbark(warrior));
        // A land unit standing on water is never counted as embarked while no rule lets units embark.
        var afloat = AddUnit(sim, "military:warrior", 7, 4);
        Assert.False(ctx.Embarked(afloat));
    }

    [Fact]
    public void With_an_embark_rule_a_land_unit_reaches_past_the_water_and_stands_embarked_on_it()
    {
        var sim = Scenario(EmbarkContent.Value);
        Assert.Single(sim.Rules().EmbarkRules);
        var warrior = AddUnit(sim, "military:warrior", 3, 4);
        var afloat = AddUnit(sim, "military:warrior", 7, 4);
        var galley = AddUnit(sim, "military:galley", 7, 3);
        var ctx = Context(sim);
        var reach = ctx.Reach(warrior);
        Assert.Equal(new UnitReach(HomeArea, true), reach);
        Assert.True(reach.Reaches(sim.State.PlotAt(HexGrid.FromOffset(12, 4))));
        Assert.True(reach.Reaches(FarArea));
        Assert.False(ctx.Embarked(warrior));
        Assert.True(ctx.Embarked(afloat));
        // Ships are at home on water, and the stub never lets them embark.
        Assert.False(ctx.Embarked(galley));
        Assert.Equal(new UnitReach(StraitArea, false), ctx.Reach(galley));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void A_scout_looks_across_the_water_only_when_it_can_embark_and_never_at_open_sea(bool embark)
    {
        // The home landmass is fully known. The far shore (column 11) borders the
        // unknown column 12, and the sea plot (9, 4) borders the unknown sea plot (9, 5).
        var sim = Scenario(embark ? EmbarkContent.Value : mods.Content, reveal: (column, row) => column != 12 && (column, row) != (9, 5));
        var scout = AddUnit(sim, "military:warrior", 3, 4);
        var ctx = Context(sim);
        var explorer = NewAi(sim, "ExplorerPlanner", ctx);
        var reach = ctx.Reach(scout);
        var shore = sim.State.Grid.TileAt(HexGrid.FromOffset(11, 4));
        Assert.Equal(embark, (bool)Call(explorer, "Interesting", shore, reach)!);
        var sea = sim.State.Grid.TileAt(HexGrid.FromOffset(9, 4));
        Assert.False((bool)Call(explorer, "Interesting", sea, reach)!);
        if (embark)
        {
            // Afloat on the strait, a scout still looks for land, not at the sea around it.
            var afloat = ctx.Reach(AddUnit(sim, "military:warrior", 8, 4));
            Assert.False((bool)Call(explorer, "Interesting", sea, afloat)!);
            Assert.True((bool)Call(explorer, "Interesting", shore, afloat)!);
        }

        // No path crosses (the stub lets the scout onto no plot), so it stays where it is, as before.
        var before = scout.Position;
        Assert.False((bool)Call(explorer, "Explore", scout)!);
        Assert.Equal(before, scout.Position);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void A_settler_considers_a_site_over_the_water_only_when_it_can_embark(bool embark)
    {
        var sim = Scenario(embark ? EmbarkContent.Value : mods.Content, configure: game => AddCity(game, 2, 4));
        var settler = AddUnit(sim, "military:settler", 3, 4);
        var ctx = Context(sim);
        var planner = NewAi(sim, "SettlerPlanner", ctx, NewAi(sim, "SitePlanner", ctx));
        var far = sim.State.Grid.TileAt(HexGrid.FromOffset(12, 4));
        Assert.Equal(embark, (bool)Call(planner, "Destination", settler, far, ctx.Reach(settler))!);
        // No route reaches it, so the settler takes no mission there.
        var site = Call(planner, "ChooseSite", settler);
        if (site is not null) Assert.NotEqual(FarArea, sim.State.Plots[((TileId)site.GetType().GetProperty("Tile")!.GetValue(site)!).Value].AreaId);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void A_worker_weighs_work_over_the_water_only_when_it_can_embark(bool embark)
    {
        var sim = Scenario(embark ? EmbarkContent.Value : mods.Content, configure: game => AddCity(game, 2, 4));
        var worker = AddUnit(sim, "military:worker", 3, 4);
        var ctx = Context(sim);
        var planner = NewAi(sim, "WorkerPlanner", ctx);
        var far = sim.State.Grid.TileAt(HexGrid.FromOffset(12, 4));
        var home = sim.State.Grid.TileAt(HexGrid.FromOffset(4, 4));
        Assert.Equal(embark, (bool)Call(planner, "Available", far, ctx.Reach(worker))!);
        Assert.True((bool)Call(planner, "Available", home, ctx.Reach(worker))!);
    }

    [Fact]
    public void An_embarked_soldier_joins_no_campaign_and_does_not_fortify_afloat()
    {
        var sim = Scenario(EmbarkContent.Value, players: 2, configure: game =>
        {
            AddCity(game, 2, 4);
            AddCity(game, 13, 4, owner: 1);
        });
        sim.State.SetWar(sim.TeamOf(0).Id, sim.TeamOf(1).Id, true);
        var afloat = AddUnit(sim, "military:warrior", 7, 4);
        var ctx = Context(sim);
        var orders = NewAi(sim, "UnitOrders", ctx);
        var attack = NewAi(sim, "AttackPlanner", ctx, orders);
        var views = Array.CreateInstance(AiType(sim, "CityView"), 0);
        var remaining = (List<Unit>)Call(attack, "Plan", new List<Unit> { afloat }, views)!;
        Assert.Contains(afloat, remaining);
        Assert.False(sim.State.PlayerById(0).Extensions.Get<AiPlayerState>(sim.Content)?.Campaigns.ContainsKey(StraitArea) ?? false);

        Call(orders, "Fortify", afloat);
        Assert.NotEqual(UnitActivity.Fortify, afloat.Extensions.Get<MilitaryUnitState>(sim.Content)?.Activity ?? UnitActivity.Awake);
    }

    private static Simulation Scenario(ContentDb content, Action<Simulation>? configure = null, int players = 1, Func<int, int, bool>? reveal = null)
    {
        var leaders = new[] { "peoples:leader_gjergj_kastrioti", "peoples:leader_julius_caesar" }.Take(players).ToArray();
        // The map does not wrap: the far landmass must not touch the home one across the seam.
        var map = new MapSpec(16, 8, false);
        return Simulation.CreateScenario(content, GameFactory.Settings(71, leaders), map,
            Enumerable.Range(0, map.Width * map.Height).Select(_ => new Plot { Terrain = "world:grass" }).ToArray(), game =>
            {
                GameFactory.NeutralPolitics(game);
                foreach (var tile in game.State.Grid.Tiles)
                {
                    var plot = game.State.Plots[tile.Value];
                    var (column, row) = game.State.Grid.OffsetOf(tile);
                    plot.Terrain = column is >= 6 and < 10 ? "world:coast" : "world:grass";
                    plot.AreaId = column < 6 ? HomeArea : column < 10 ? StraitArea : FarArea;
                    plot.Owner = column < 6 || column >= 10 ? 0 : null;
                    if (reveal?.Invoke(column, row) ?? true) plot.Revealed.Add(game.TeamOf(0).Id);
                }
                configure?.Invoke(game);
            });
    }

    /// <summary>A planning context for player 0, which may issue commands.</summary>
    private static AiContext Context(Simulation sim) => (AiContext)NewAi(sim, "AiContext", sim, 0);

    private static void AddCity(Simulation sim, int column, int row, int owner = 0)
    {
        var city = new City { Id = sim.State.NextCityId++, Owner = owner, Position = HexGrid.FromOffset(column, row), Population = 3 };
        sim.State.AddCity(city);
        sim.State.PlotAt(city.Position).Owner = owner;
    }

    private static Unit AddUnit(Simulation sim, string type, int column, int row)
    {
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = type, Position = HexGrid.FromOffset(column, row) };
        sim.State.AddUnit(unit);
        sim.Rules().Units.Initialize(sim, unit.Id);
        return unit;
    }

    private sealed class Probe : IMod
    {
        public void Register(IModContext context) => context.RegisterService<IEmbarkRule>("stub", new NowhereEmbark());
    }

    /// <summary>Every land unit may embark in principle, onto no plot in practice.</summary>
    private sealed class NowhereEmbark : IEmbarkRule
    {
        public bool CanEmbark(Simulation sim, Unit unit) =>
            sim.Content.Get<Ariel.Content.Schema.UnitDef>(unit.Type).Domain == "military:domain_land";
        public int? EntryCost(Simulation sim, Unit unit, TileId tile, int fullMoves) => null;
        public bool LandingEndsMoves(Simulation sim, Unit unit) => true;
        public bool MayAttack(Simulation sim, Unit attacker, TileId from, TileId to) => false;
        public bool Defenceless(Simulation sim, Unit unit) => false;
    }
}
