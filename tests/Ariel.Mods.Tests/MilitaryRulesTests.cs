using Ariel.Game;
using Ariel.Mods.AirCombat;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class MilitaryRulesTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    // xunit builds a new test class instance per test, so the probe content must be static to be built once.
    private static readonly Lazy<Ariel.Content.ContentDb> InterceptableMissileContent = new(() =>
    {
        var loaded = new LoadedMods();
        var probe = new Ariel.Modding.ModSource { Manifest = new() { Id = "missile_probe", Version = "1", Dependencies = ["air_combat"], References = ["military"] },
            Root = loaded.Root, Instance = new InterceptableMissile() };
        return Ariel.Modding.ModLoader.Build(loaded.Sources.Append(probe));
    });
    private sealed class InterceptableMissile : Ariel.Modding.IMod
    {
        public void Register(Ariel.Modding.IModContext context) => context.Content<UnitAirCombatDef>().Override(new()
        {
            Id = "air_combat:v1", Target = "military:v1", AirCombatLimit = 100, AirRange = 4, EvasionPercent = 65,
        });
    }
    private static T Service<T>(Simulation sim) where T : class => sim.Content.Services.Get<T>().Single();
    private static Unit Add(Simulation sim, int owner, int tile, string type = "military:warrior")
    {
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = owner, Type = type, Position = sim.State.Grid.HexOf(new(tile)) };
        sim.State.AddUnit(unit); Service<IUnitService>(sim).Initialize(sim, unit.Id);
        Service<IVisibilityService>(sim).Recompute(sim); return unit;
    }
    // Owner: the bare promotion answer. The military planner weighs every promotion of its combat type by it, so it must
    // allow exactly what validating the promotion action allows: for every unit of a played game, with and without the
    // experience, moves and earlier promotions, by its owner and by another player, and every promotion.
    [Fact]
    public void A_promotion_is_open_bare_exactly_when_its_action_validates()
    {
        var sim = GameFactory.CreateAi(mods.Content, seed: 5, players: 4, era: "foundation:era_industrial");
        for (int i = 0; i < 12; i++) sim.AdvanceTurn();
        var service = Service<IUnitService>(sim);
        var promotions = mods.Content.Get<Ariel.Content.Schema.PromotionDef>().All.Select(p => p.Id).Append("military:no_such_promotion").ToArray();
        var units = sim.State.Units.ToArray();
        for (int i = 0; i < units.Length; i++)
        {
            // Every other unit has the experience, every third a promotion that later ones require, and some no moves.
            if (i % 2 == 0) units[i].Experience = 1000;
            if (i % 3 == 0) units[i].Promotions.UnionWith(["military:combat1", "military:drill1"]);
            if (i % 5 == 0) units[i].MovesLeft = 0;
        }
        int open = 0, closed = 0;
        foreach (var unit in units)
            foreach (int player in new[] { unit.Owner, (unit.Owner + 1) % sim.State.Players.Count })
                foreach (var promotion in promotions)
                {
                    bool valid = service.Validate(sim, player, unit.Id, UnitAction.Promote, promotion) is null;
                    Assert.True(valid == service.CanPromote(sim, player, unit.Id, promotion), $"{promotion} for unit {unit.Id} by player {player}");
                    if (valid) open++; else closed++;
                }
        Assert.True(open > 0 && closed > 0);
    }

    [Fact]
    public void Pillaging_an_owned_improvement_dismantles_it_for_free_and_publishes_its_step_down()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var def = mods.Content.Get<Ariel.Content.Schema.UnitDef>().All.First(u => u.Pillage && u.Domain == "military:domain_land");
        var unit = Add(sim, 0, 39, def.Id);
        var improvement = mods.Content.Get<Ariel.Content.Schema.ImprovementDef>().All
            .First(i => !i.Permanent && !i.Goody && i.ImprovementPillage is not null && i.PillageGold > 0);
        var plot = sim.State.PlotAt(unit.Position);
        plot.Owner = unit.Owner;
        plot.Improvement = improvement.Id;
        plot.BuildProgress["world:build_build_farm"] = 9;
        long treasury = sim.State.PlayerById(unit.Owner).Treasury;
        int movesBefore = unit.MovesLeft;
        int moveDenominator = mods.Content.Get<Ariel.Content.Schema.RuleConstantsDef>().All.Single().Values.MoveDenominator;

        Assert.True(sim.TryApply(new PillageCommand { Player = unit.Owner, Unit = unit.Id }, out var error), error);

        Assert.Equal(improvement.ImprovementPillage, plot.Improvement);
        Assert.Equal(0, plot.ImprovementTurns);
        Assert.Empty(plot.BuildProgress);
        Assert.Equal(treasury, sim.State.PlayerById(unit.Owner).Treasury);
        Assert.Empty(sim.Events.Published.OfType<PlotPillaged>());
        var message = Assert.Single(sim.Events.Published.OfType<PlotDismantled>());
        Assert.Equal(improvement.Id, message.Improvement);
        Assert.Equal(improvement.ImprovementPillage, message.ReplacementImprovement);
        Assert.Equal(movesBefore - moveDenominator, unit.MovesLeft);
    }

    [Fact]
    public void Pillaging_rejects_loaded_units_permanent_improvements_and_routes_at_peace()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var units = Service<IUnitService>(sim);
        var land = mods.Content.Get<Ariel.Content.Schema.UnitDef>().All.First(u => u.Pillage && u.Domain == "military:domain_land");
        var unit = Add(sim, 0, 39, land.Id);
        var plot = sim.State.PlotAt(unit.Position);
        plot.Owner = 1;
        plot.Route = "world:route_route_road";
        Assert.Equal("Cannot pillage at peace", units.Validate(sim, unit.Owner, unit.Id, UnitAction.Pillage, ""));

        plot.Route = null;
        plot.Improvement = mods.Content.Get<Ariel.Content.Schema.ImprovementDef>().All.First(i => i.Permanent && !i.Goody).Id;
        unit.MovesLeft = units.MaximumMoves(sim, unit.Id);
        Assert.Equal("Cannot remove a permanent improvement", units.Validate(sim, unit.Owner, unit.Id, UnitAction.Pillage, ""));

        plot.Improvement = null;
        sim.State.Plots[40].Terrain = "world:coast";
        var ship = Add(sim, 0, 40, "military:cog");
        var cargo = Add(sim, 0, 40, land.Id);
        Assert.True(sim.TryApply(new LoadUnitCommand { Player = 0, Unit = cargo.Id, Transport = ship.Id }, out var error), error);
        Assert.Equal("Loaded cargo cannot pillage", units.Validate(sim, cargo.Owner, cargo.Id, UnitAction.Pillage, ""));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void Disbanding_a_transport_puts_its_cargo_ashore_or_loses_it_with_the_ship(bool landNearby)
    {
        var sim = GameFactory.Scenario(mods.Content);
        foreach (var plot in sim.State.Plots) plot.Terrain = "world:coast";
        if (landNearby) sim.State.Plots[41].Terrain = "world:grass";
        var ship = Add(sim, 0, 40, "military:cog");
        var cargo = Add(sim, 0, 40, "military:warrior");
        Assert.True(sim.TryApply(new LoadUnitCommand { Player = 0, Unit = cargo.Id, Transport = ship.Id }, out var error), error);

        var removed = Service<IUnitService>(sim).Disband(sim, ship.Id);

        Assert.Null(sim.State.FindUnit(ship.Id));
        if (landNearby)
        {
            Assert.Equal([ship.Id], removed);
            var ashore = sim.State.UnitById(cargo.Id);
            Assert.Equal(sim.State.Grid.HexOf(new(41)), ashore.Position);
            Assert.Null(ashore.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId);
        }
        else
        {
            Assert.Equal([cargo.Id, ship.Id], removed);
            Assert.Null(sim.State.FindUnit(cargo.Id));
        }
        Assert.DoesNotContain(sim.State.Units, u => u.Extensions.Get<MilitaryUnitState>(sim.Content)?.TransportId == ship.Id);
    }

    [Fact]
    public void Pillaging_a_foreign_improvement_awards_gold_but_route_only_pillage_does_not()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var land = mods.Content.Get<Ariel.Content.Schema.UnitDef>().All.First(u => u.Pillage && u.Domain == "military:domain_land");
        var unit = Add(sim, 0, 39, land.Id);
        var plot = sim.State.PlotAt(unit.Position);
        plot.Owner = 1;
        var improvement = mods.Content.Get<Ariel.Content.Schema.ImprovementDef>().All
            .Where(i => !i.Permanent && !i.Goody && i.PillageGold > 0).MaxBy(i => i.PillageGold)!;
        plot.Improvement = improvement.Id;
        sim.State.SetWar(0, 1, true);
        long treasuryBefore = sim.State.PlayerById(0).Treasury;

        Assert.True(sim.TryApply(new PillageCommand { Player = 0, Unit = unit.Id }, out var error), error);
        var award = Assert.Single(sim.Events.Published.OfType<PlotPillaged>());
        Assert.Equal(improvement.Id, award.Improvement);
        Assert.True(award.Gold > 0);
        Assert.Equal(award.Gold, sim.State.PlayerById(0).Treasury - treasuryBefore);

        var routeSim = GameFactory.Scenario(mods.Content);
        var routeUnit = Add(routeSim, 0, 39, land.Id);
        var routePlot = routeSim.State.PlotAt(routeUnit.Position);
        routePlot.Owner = 1; routePlot.Route = "world:route_route_road";
        routeSim.State.SetWar(0, 1, true);
        Assert.True(routeSim.TryApply(new PillageCommand { Player = 0, Unit = routeUnit.Id }, out error), error);
        var routeEvent = Assert.Single(routeSim.Events.Published.OfType<PlotPillaged>());
        Assert.Null(routeEvent.Improvement);
        Assert.Equal("world:route_route_road", routeEvent.Route);
        Assert.Equal(0, routeEvent.Gold);
        Assert.Null(routePlot.Route);
    }

    [Fact]
    public void A_path_step_that_reveals_a_defender_stops_the_move_instead_of_throwing()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var scout = Add(sim, 0, 39, "military:scout");
        var start = scout.Position;
        var middle = start.Neighbor(0);
        var unseen = middle.Neighbor(0);
        var defender = Add(sim, 1, sim.State.Grid.TileAt(unseen).Value);
        sim.State.SetWar(0, 1, true);
        scout.MovesLeft = 300;
        // The route is planned while the defender is still in fog, so it validates and runs straight through it.
        // Walking the first step reveals the defender, and the scout cannot fight: only defensive, strength 1.
        sim.State.PlotAt(unseen).Visible.Clear();
        int step = Service<IMovementService>(sim).StepCost(sim, scout.Id, sim.State.Grid.TileAt(start), sim.State.Grid.TileAt(middle));
        var command = new MoveUnitPathCommand { Player = 0, Unit = scout.Id, Path = [sim.State.Grid.TileAt(middle), sim.State.Grid.TileAt(unseen)] };

        Assert.True(sim.TryApply(command, out var error), error);

        Assert.Equal(middle, scout.Position);
        Assert.Equal(300 - step, scout.MovesLeft); // the forbidden step costs nothing
        Assert.Equal(100, defender.Health);
        Assert.Empty(sim.Events.Published.OfType<CombatResolved>());
        Assert.Contains(sim.TeamOf(0).Id, sim.State.PlotAt(unseen).Visible); // the reveal is what stopped the move
    }

    [Fact]
    public void Equal_strength_odds_and_combat_save_replay_match()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var a = Add(sim, 0, 39); var d = Add(sim, 1, 40);
        sim.State.SetWar(0, 1, true);
        var combat = Service<ICombatService>(sim);
        var hash = sim.ComputeHash();
        var preview = combat.Preview(sim, a.Id, d.Id);
        Assert.Equal(500000, preview.SuccessOdds);
        Assert.Equal(20, preview.DamageToAttacker);
        Assert.Equal(200, preview.AttackStrength.Maximum);
        Assert.Equal(hash, sim.ComputeHash());
        var loaded = SaveGame.Load(mods.Content, SaveGame.Save(sim));
        var command = new MoveUnitPathCommand { Player = 0, Unit = a.Id, Path = [sim.State.Grid.TileAt(d.Position)] };
        Assert.True(sim.TryApply(command, out var error), error);
        Assert.True(loaded.TryApply(command, out error), error);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        Assert.Single(combat.History(sim));
        var midTurn = SaveGame.Load(mods.Content, SaveGame.Save(sim));
        Assert.Equal(sim.ComputeHash(), midTurn.ComputeHash());
    }
    [Fact]
    public void Movement_checks_borders_and_uses_fractional_routes()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var unit = Add(sim, 0, 39, "military:worker");
        var movement = Service<IMovementService>(sim);
        sim.State.Plots[40].Kind = PlotKind.Hills;
        Assert.Equal(240, movement.StepCost(sim, unit.Id, new(39), new(40)));
        sim.State.Plots[39].Route = "world:route_route_road"; sim.State.Plots[40].Route = "world:route_route_road";
        Assert.True(movement.StepCost(sim, unit.Id, new(39), new(40)) < 120);
        sim.State.SetRiver(new(39), 0, true);
        Assert.Equal(240, movement.StepCost(sim, unit.Id, new(39), new(40)));
        sim.State.Plots[40].Owner = 1;
        var hash = sim.ComputeHash();
        Assert.False(sim.TryApply(new MoveUnitPathCommand { Player = 0, Unit = unit.Id, Path = [new(40)] }, out _));
        Assert.Equal(hash, sim.ComputeHash());
        sim.State.Plots[40].Owner = 0;
        Assert.NotNull(Service<IPathfindingService>(sim).FindPath(sim, unit.Id, sim.State.Grid.HexOf(new(42))));
    }
    [Fact]
    public void A_route_in_disrepair_moves_like_no_route_until_it_is_sound_again()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var unit = Add(sim, 0, 39, "military:worker");
        var movement = Service<IMovementService>(sim);
        sim.State.Plots[40].Kind = PlotKind.Hills;
        sim.State.Plots[39].Route = "world:route_route_road"; sim.State.Plots[40].Route = "world:route_route_road";
        int sound = movement.StepCost(sim, unit.Id, new(39), new(40));
        Assert.True(sound < 120);
        sim.State.Plots[40].Disrepair = PlotDisrepair.Route;
        Assert.Equal(240, movement.StepCost(sim, unit.Id, new(39), new(40)));
        sim.State.Plots[40].Disrepair = PlotDisrepair.None;
        Assert.Equal(sound, movement.StepCost(sim, unit.Id, new(39), new(40)));
    }
    [Theory]
    [InlineData(0, 2, 2, 2)]
    [InlineData(1, 1, 2, 2)]
    [InlineData(6, 1, 2, 2)]
    [InlineData(7, 1, 1, 2)]
    [InlineData(120, 1, 1, 1)]
    public void Pathfinding_prefers_a_cheaper_route_detour_and_reports_arrival_turns(int movesLeft, int first, int second, int third)
    {
        var sim = GameFactory.Scenario(mods.Content);
        var start = sim.State.Grid.HexOf(sim.State.Grid.TileAt(3, 3));
        var goal = start.Neighbor(0).Neighbor(0);
        var unit = Add(sim, 0, sim.State.Grid.TileAt(start).Value);
        var detour = new[] { start.Neighbor(1), start.Neighbor(1).Neighbor(0), goal };
        foreach (var hex in detour.Prepend(start)) sim.State.PlotAt(hex).Route = "world:route_route_gravtube";
        unit.MovesLeft = movesLeft;
        var hash = sim.ComputeHash();
        var path = Service<IPathfindingService>(sim).FindPath(sim, unit.Id, goal);
        Assert.NotNull(path);
        Assert.Equal(hash, sim.ComputeHash());
        Assert.Equal(new[] { first, second, third }, path.StepTurns);
        Assert.Equal(third, path.Turns);
        Assert.Equal(18, path.Cost); // Three route edges at six sub-moves each, not two ordinary edges at 120.
        Assert.Equal(detour, path.Steps);
    }

    [Fact]
    public void An_attack_path_fails_at_once_when_the_goal_refuses_the_attack_and_is_found_otherwise()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var paths = Service<IPathfindingService>(sim);
        var start = sim.State.Grid.HexOf(sim.State.Grid.TileAt(3, 3));
        var target = start.Neighbor(0).Neighbor(0).Neighbor(0);
        sim.State.PlotAt(target).Owner = 1;
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 1, Name = "Target", Position = target, Population = 1 });
        sim.State.SetWar(0, 1, true);
        var warrior = Add(sim, 0, sim.State.Grid.TileAt(start).Value);
        var worker = Add(sim, 0, sim.State.Grid.TileAt(start).Value, "military:worker");
        var hash = sim.ComputeHash();

        // A warrior's attack path ends in the city.
        var path = paths.FindPath(sim, warrior.Id, target, attack: true);
        Assert.NotNull(path);
        Assert.Equal(target, path.Steps[^1]);
        // A worker cannot attack, so no step can enter the city: no path, without searching the map for one.
        Assert.Null(paths.FindPath(sim, worker.Id, target, attack: true));
        // Nor can a warrior that has attacked this turn and has no blitz.
        warrior.Extensions.Get<MilitaryUnitState>(sim.Content)!.Attacked = true;
        Assert.Null(paths.FindPath(sim, warrior.Id, target, attack: true));
        warrior.Extensions.Get<MilitaryUnitState>(sim.Content)!.Attacked = false;
        Assert.Equal(hash, sim.ComputeHash());
        // A move that does not attack still searches: the city is never a step, but the plot next to it is.
        Assert.NotNull(paths.FindPath(sim, worker.Id, start.Neighbor(0).Neighbor(0)));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Enterable_neighbours_are_those_each_entry_check_admits(bool attack)
    {
        var sim = GameFactory.Scenario(mods.Content);
        var movement = Service<IMovementService>(sim);
        var start = sim.State.Grid.HexOf(sim.State.Grid.TileAt(3, 3));
        var unit = Add(sim, 0, sim.State.Grid.TileAt(start).Value);
        // An enemy, a peak, water, an enemy city and two open plots around the unit.
        Add(sim, 1, sim.State.Grid.TileAt(start.Neighbor(0)).Value);
        sim.State.PlotAt(start.Neighbor(1)).Kind = PlotKind.Peak;
        sim.State.PlotAt(start.Neighbor(2)).Terrain = "world:coast";
        sim.State.PlotAt(start.Neighbor(3)).Owner = 1;
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 1, Name = "Target", Position = start.Neighbor(3), Population = 1 });
        sim.State.SetWar(0, 1, true);
        var from = sim.State.Grid.TileAt(start);

        var expected = sim.State.Grid.Neighbors(from).Where(t => movement.CanEnter(sim, unit.Id, from, t, attack) is null).ToArray();

        Assert.Equal(expected, movement.EnterableNeighbors(sim, unit.Id, from, attack));
        Assert.Equal(attack ? 4 : 2, expected.Length);
    }

    // Owner: the bounded path search. The military planner bounds every reinforcement's search by the cost that could
    // still win, so within its bound it must find exactly the whole search's path (steps, cost and turns), and beyond it
    // nothing: for the soldiers of a played game, to every city, at, just under and well below each path's cost.
    [Fact]
    public void A_bounded_search_finds_the_whole_search_path_within_its_bound_and_nothing_beyond_it()
    {
        var sim = GameFactory.CreateAi(mods.Content, seed: 5, players: 4, era: "foundation:era_industrial");
        for (int i = 0; i < 12; i++) sim.AdvanceTurn();
        var paths = Service<IPathfindingService>(sim);
        var units = sim.State.Units.Where(u => sim.Content.Get<Ariel.Content.Schema.UnitDef>(u.Type).Domain == "military:domain_land")
            .OrderBy(u => u.Id).Where((_, i) => i % 3 == 0).Take(16).ToArray();
        var goals = sim.State.Cities.OrderBy(c => c.Id).Select(c => c.Position).ToArray();
        int found = 0, none = 0;
        foreach (var unit in units)
            foreach (var goal in goals)
            {
                var whole = paths.FindPath(sim, unit.Id, goal);
                if (whole is null) { none++; Assert.Null(paths.FindPathWithin(sim, unit.Id, goal, long.MaxValue - 1)); continue; }
                found++;
                foreach (long bound in new[] { whole.Cost, whole.Cost + 1, whole.Cost - 1, whole.Cost / 2, 0L, -1L })
                {
                    var bounded = paths.FindPathWithin(sim, unit.Id, goal, bound);
                    if (whole.Cost > bound) { Assert.Null(bounded); continue; }
                    Assert.NotNull(bounded);
                    Assert.Equal(whole.Steps, bounded.Steps);
                    Assert.Equal(whole.Cost, bounded.Cost);
                    Assert.Equal(whole.StepTurns, bounded.StepTurns);
                }
            }
        Assert.True(found > 0 && none > 0, $"{found} paths, {none} without");
    }

    // Owner: the bounded search's other premise. Its estimate is the minimum step times the distance to the goal, which
    // stays a bound through the search only if one step changes that distance by at most one, across a wrapped map's
    // seam and along a bounded map's edges too.
    [Theory]
    [InlineData(12, 9, false)]
    [InlineData(12, 9, true)]
    [InlineData(7, 5, true)]
    public void One_step_changes_the_distance_to_any_goal_by_at_most_one(int width, int height, bool wrap)
    {
        var grid = new HexGrid(new MapSpec(width, height, wrap));
        foreach (var goal in grid.Tiles)
            foreach (var tile in grid.Tiles)
                foreach (var next in grid.Neighbors(tile))
                    Assert.True(Math.Abs(grid.Distance(tile, goal) - grid.Distance(next, goal)) <= 1, $"{tile} to {next}, goal {goal}");
    }

    [Fact]
    public void Pathfinding_reuses_its_buffers_without_carrying_one_search_into_the_next()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var paths = Service<IPathfindingService>(sim);
        var start = sim.State.Grid.HexOf(sim.State.Grid.TileAt(3, 3));
        var unit = Add(sim, 0, sim.State.Grid.TileAt(start).Value);
        var near = start.Neighbor(0).Neighbor(0);
        var first = paths.FindPath(sim, unit.Id, near);
        Assert.NotNull(first);
        // Grassland walled in by peaks the unit cannot enter: the search floods everything it can reach and reports it.
        var walled = start.Neighbor(3).Neighbor(3).Neighbor(3);
        foreach (var tile in sim.State.Grid.Neighbors(sim.State.Grid.TileAt(walled))) sim.State.Plots[tile.Value].Kind = PlotKind.Peak;
        Assert.Null(paths.FindPath(sim, unit.Id, walled, false, out var reach));
        Assert.NotNull(reach);
        Assert.DoesNotContain(sim.State.Grid.TileAt(walled), reach);
        Assert.Contains(sim.State.Grid.TileAt(start), reach);
        Assert.Contains(sim.State.Grid.TileAt(near), reach);
        // A search finds a path to exactly the tiles it reports, and the first search repeats exactly.
        for (int tile = 0; tile < sim.State.Grid.Count; tile++)
            Assert.Equal(reach.Contains(new TileId(tile)), paths.FindPath(sim, unit.Id, sim.State.Grid.HexOf(new TileId(tile))) is not null);
        var again = paths.FindPath(sim, unit.Id, near);
        Assert.NotNull(again);
        Assert.Equal(first.Steps, again.Steps);
        Assert.Equal(first.Cost, again.Cost);
        Assert.Equal(first.StepTurns, again.StepTurns);
    }

    /// <summary>A goal the unit may not stand on (a peak, an enemy's plot for a move that does not attack) is refused
    /// without a search, so it reports no reach.</summary>
    [Fact]
    public void Pathfinding_refuses_a_goal_the_unit_cannot_enter_without_flooding()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var paths = Service<IPathfindingService>(sim);
        var start = sim.State.Grid.HexOf(sim.State.Grid.TileAt(3, 3));
        var unit = Add(sim, 0, sim.State.Grid.TileAt(start).Value);
        var peak = start.Neighbor(3).Neighbor(3);
        sim.State.PlotAt(peak).Kind = PlotKind.Peak;
        var enemy = Add(sim, 1, sim.State.Grid.TileAt(start.Neighbor(0)).Value);
        sim.State.SetWar(0, 1, true);
        Assert.Null(paths.FindPath(sim, unit.Id, peak, false, out var reach));
        Assert.Null(reach);
        // The enemy's plot refuses a move that does not attack, though an attack may reach it.
        Assert.Null(paths.FindPath(sim, unit.Id, enemy.Position, false, out reach));
        Assert.Null(reach);
        Assert.NotNull(paths.FindPath(sim, unit.Id, enemy.Position, true));
        // Standing on its own plot, the unit has its empty path whatever that plot would answer.
        sim.State.PlotAt(start).Kind = PlotKind.Peak;
        Assert.Empty(paths.FindPath(sim, unit.Id, start)!.Steps);
    }

    [Fact]
    public void First_strikes_and_lethal_withdrawal_use_the_same_round_model_as_preview()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var a = Add(sim, 0, 39); var d = Add(sim, 1, 40);
        sim.State.SetWar(0, 1, true);
        a.Health = 1; d.Health = 1; a.Promotions.Add("military:drill2");
        var combat = Service<ICombatService>(sim);
        Assert.Equal(750000, combat.Preview(sim, a.Id, d.Id).SuccessOdds);
        d.Health = 100; a.Promotions.Clear();
        a.Promotions.UnionWith(["military:escape1", "military:escape2", "military:tactics"]);
        var preview = combat.Preview(sim, a.Id, d.Id);
        Assert.Equal(100, preview.WithdrawalPercent);
        // Advance the real stream until its next round draw is a lethal defender hit.
        while (true)
        {
            var (w, x, y, z) = sim.Rng.State;
            if (DeterministicRng.Restore(w, x, y, z).Next(1000) < preview.DefenderRoundOdds) break;
            sim.Rng.NextUInt64();
        }
        var report = combat.Resolve(sim, a.Id, d.Id);
        Assert.Equal(CombatOutcome.Withdrawn, report.Outcome);
        Assert.Equal(1, a.Health); Assert.Equal(100, d.Health);
        Assert.Equal(3, a.Experience);
    }
    [Fact]
    public void Collateral_damages_secondary_targets_but_not_immune_siege()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var a = Add(sim, 0, 39, "military:catapult");
        var d = Add(sim, 1, 40, "military:catapult");
        var secondary = Add(sim, 1, 40); var immune = Add(sim, 1, 40, "military:catapult");
        sim.State.SetWar(0, 1, true);
        Service<ICombatService>(sim).Resolve(sim, a.Id, d.Id);
        // Collateral strength 6 versus 2, factor 4: 10 * 10 / 6 = 16.
        Assert.Equal(84, secondary.Health); Assert.Equal(100, immune.Health);
    }
    [Fact]
    public void Capture_transfers_city_and_worker_and_resets_the_foreign_queue()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var a = Add(sim, 0, 39); var worker = Add(sim, 1, 40, "military:worker");
        var position = worker.Position;
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 1, Name = "Target", Position = position, Population = 3,
            ProductionQueue = [new("cities:unit", "military:warrior", 4)] });
        sim.State.SetWar(0, 1, true);
        Assert.True(sim.TryApply(new MoveUnitPathCommand { Player = 0, Unit = a.Id, Path = [sim.State.Grid.TileAt(position)] }, out var error), error);
        var city = sim.State.CityById(1);
        Assert.Equal(0, city.Owner); Assert.Equal(2, city.Population); Assert.Empty(city.ProductionQueue);
        Assert.Equal(0, sim.State.PlotAt(position).Owner);
        Assert.Contains(sim.State.UnitsAt(position), u => u.Type == "military:worker" && u.Owner == 0 && u.MovesLeft == 0);
        Assert.Null(sim.State.FindUnit(worker.Id));
        Assert.True(sim.TryApply(new RazeCityCommand { Player = 0, City = city.Id }, out error), error);
        Assert.Null(sim.State.CityAt(position));
    }
    [Theory]
    [InlineData(1, 1, 0, true)]
    [InlineData(2, 1, 0, false)]
    [InlineData(1, 2, 0, false)]
    [InlineData(1, 1, 40, false)]
    public void Military_capture_auto_razes_only_size_one_cities_without_growth_or_cultural_expansion(int population, int highest, long culture, bool autoRazed)
    {
        var sim = GameFactory.Scenario(mods.Content);
        var attacker = Add(sim, 0, 39);
        var city = new City { Id = sim.State.NextCityId++, Owner = 1, Position = sim.State.Grid.HexOf(new(40)), Population = population, Culture = culture };
        city.Extensions.Set(sim.Content, new CityRuleState { HighestPopulation = highest });
        city.Buildings.Add("cities:palace"); sim.State.AddCity(city);
        var remaining = new City { Id = sim.State.NextCityId++, Owner = 1, Position = sim.State.Grid.HexOf(new(80)) };
        sim.State.AddCity(remaining); sim.State.SetWar(0, 1, true); sim.State.Turn = 50;
        long treasury = sim.State.PlayerById(0).Treasury;
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        var command = new MoveUnitPathCommand { Player = 0, Unit = attacker.Id, Path = [sim.State.Grid.TileAt(city.Position)] };
        Assert.True(sim.TryApply(command, out var error), error);
        Assert.True(loaded.TryApply(command, out error), error);
        var message = Assert.Single(sim.Events.Published.OfType<CityCaptured>());
        Assert.Equal(autoRazed, message.AutoRazed);
        Assert.Equal(1, message.PreviousOwner); Assert.Equal(0, message.Player);
        Assert.True(message.CaptureGold > 0);
        Assert.Equal(message.CaptureGold, sim.State.PlayerById(0).Treasury - treasury);
        Assert.Equal(autoRazed, sim.State.FindCity(city.Id) is null);
        Assert.Equal(city.Position, attacker.Position);
        Assert.Contains("cities:palace", remaining.Buildings);
        if (autoRazed)
        {
            var razed = Assert.Single(sim.Events.Published.OfType<CityRazed>());
            Assert.Equal(0, razed.Player); Assert.Equal(city.Position, razed.Position);
            var events = sim.Events.Published.Where(e => e is CityCaptured or CityRazed).ToArray();
            Assert.IsType<CityCaptured>(events[0]); Assert.IsType<CityRazed>(events[1]);
        }
        else
        {
            var captured = sim.State.CityById(city.Id);
            Assert.Equal(0, captured.Owner);
            Assert.Equal(Math.Max(highest, population), captured.Extensions.Get<CityRuleState>(sim.Content)!.HighestPopulation);
            Assert.True(captured.Extensions.Get<CityRuleState>(sim.Content)!.PendingConquestChoice);
        }
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Fact]
    public void Ai_capture_resolves_immediately_without_a_pending_human_choice()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var old = sim.State.PlayerById(0);
        sim.State.Turn = 9;
        sim.State.Players[0] = new Player { Id = 0, TeamId = old.TeamId, Civilization = old.Civilization, Ai = "ai:standard" };
        sim.State.RebuildIndexes();
        var attacker = Add(sim, 0, 39);
        var city = new City { Id = sim.State.NextCityId++, Owner = 1, Position = sim.State.Grid.HexOf(new(40)), Population = 3 };
        sim.State.AddCity(city); sim.State.SetWar(0, 1, true);
        Assert.True(sim.TryApply(new MoveUnitPathCommand { Player = 0, Unit = attacker.Id, Path = [sim.State.Grid.TileAt(city.Position)] }, out var error), error);
        var captured = sim.State.CityById(city.Id);
        var state = captured.Extensions.Get<CityRuleState>(sim.Content)!;
        Assert.False(state.PendingConquestChoice); Assert.False(state.IsPuppet);
        Assert.Equal(9, state.TurnAcquired);
        Assert.True(sim.TryApply(new SetCityProductionCommand { Player = 0, CityId = city.Id, Kind = "cities:unit", ContentId = "military:warrior" }, out error), error);
    }

    [Fact]
    public void Healing_and_upgrade_price_follow_location_and_production_formulas()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var unit = Add(sim, 0, 39);
        var units = Service<IUnitService>(sim);
        Assert.Equal(15, units.HealRate(sim, unit.Id));
        sim.State.Plots[39].Owner = null; Assert.Equal(10, units.HealRate(sim, unit.Id));
        sim.State.SetWar(0, 1, true); sim.State.Plots[39].Owner = 1;
        Assert.Equal(5, units.HealRate(sim, unit.Id));
        sim.State.Plots[39].Owner = 0;
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Position = unit.Position });
        Assert.Equal(20, units.HealRate(sim, unit.Id));
        // Sequential scaling gives costs 72 and 26. Price: 20 + (72-26)*50/100 = 43.
        Assert.Equal(43, units.UpgradePrice(sim, unit.Id, "military:archer"));
    }
    [Fact]
    public void Best_defender_is_the_strongest_previewed_defence_and_the_lowest_id_on_ties()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.SetWar(0, 1, true);
        var attacker = Add(sim, 0, 39);
        var tile = sim.State.Grid.Neighbors(new TileId(39)).First();
        var defenders = new[] { Add(sim, 1, tile.Value), Add(sim, 1, tile.Value, "military:archer"), Add(sim, 1, tile.Value),
            Add(sim, 1, tile.Value, "military:archer") };
        defenders[3].Health = 60;
        var combat = Service<ICombatService>(sim);
        Assert.All(defenders, d => Assert.True(combat.CanDefend(sim, attacker.Id, d.Id)));
        var strengths = defenders.Select(d => (d.Id, Strength: combat.Preview(sim, attacker.Id, d.Id).DefenseStrength.Current)).ToArray();
        Assert.Contains(strengths, x => x.Id != strengths[0].Id && x.Strength == strengths[0].Strength); // A tie exists.
        var expected = strengths.OrderByDescending(x => x.Strength).ThenBy(x => x.Id).First().Id;
        Assert.Equal(expected, combat.BestDefender(sim, attacker.Id, sim.State.Grid.HexOf(tile)));
    }
    [Fact]
    public void Unit_refresh_heals_a_damaged_unit_and_keeps_a_full_one_at_maximum()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var damaged = Add(sim, 0, 39); var full = Add(sim, 0, 39);
        sim.State.Turn++; // Units created this turn do not heal.
        int max = full.Health;
        damaged.Health = max - 40;
        int rate = Service<IUnitService>(sim).HealRate(sim, damaged.Id);
        Assert.True(rate > 0);
        sim.Content.TurnSystems.Get("military:units").Run(sim);
        Assert.Equal(max - 40 + rate, damaged.Health);
        Assert.Equal(max, full.Health);
    }
    [Fact]
    public void Barbarian_spawning_and_next_turn_behavior_survive_save_replay()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Turn = 100;
        foreach (var plot in sim.State.Plots) { plot.Owner = null; plot.Visible.Clear(); }
        foreach (int tile in new[] { 0, 5, 11 }) sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(new(tile)) });
        var loaded = SaveGame.Load(mods.Content, SaveGame.Save(sim));
        sim.AdvanceTurn(); loaded.AdvanceTurn();
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        Assert.NotNull(GameFactory.BarbarianPlayer(sim));
        Assert.NotEmpty(sim.State.Units);
        sim.AdvanceTurn(); loaded.AdvanceTurn(); Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }
    [Fact]
    public void Earned_promotions_use_levels_and_heal_half_damage()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var unit = Add(sim, 0, 39); unit.Experience = 2; unit.Health = 40;
        Assert.True(sim.TryApply(new PromoteMilitaryUnitCommand { Player = 0, Unit = unit.Id, Promotion = "military:combat1" }, out var error), error);
        Assert.Equal(70, unit.Health);
        Assert.Equal(5, Service<IUnitService>(sim).ExperienceNeeded(sim, unit.Id));
        Assert.False(sim.TryApply(new PromoteMilitaryUnitCommand { Player = 0, Unit = unit.Id, Promotion = "military:combat1" }, out var duplicateError));
        Assert.Contains("Promotion already held", duplicateError, StringComparison.OrdinalIgnoreCase);
    }
    [Fact]
    public void First_strikes_cancel_so_equal_first_strikes_do_not_burn_dummy_rounds()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var a = Add(sim, 0, 39); var d = Add(sim, 1, 40);
        sim.State.SetWar(0, 1, true);
        a.Promotions.Add("military:drill2"); d.Promotions.Add("military:drill2");
        var combat = Service<ICombatService>(sim);
        var preview = combat.Preview(sim, a.Id, d.Id);
        var report = combat.Resolve(sim, a.Id, d.Id);
        Assert.Equal(preview.AttackerFirstStrikes, preview.DefenderFirstStrikes);
        Assert.DoesNotContain(report.Rounds, r => r.FirstStrike);
    }
    [Fact]
    public void Siege_cannot_walk_onto_a_defended_city_when_defenders_are_at_the_combat_limit()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var a = Add(sim, 0, 39, "military:catapult"); var d = Add(sim, 1, 40);
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 1, Name = "Target", Position = d.Position, Population = 3 });
        sim.State.SetWar(0, 1, true);
        d.Health = 100 - MilitaryDataLimit(sim, a);
        sim.State.PlotAt(d.Position).Owner = 1;
        Assert.False(sim.TryApply(new MoveUnitPathCommand { Player = 0, Unit = a.Id, Path = [sim.State.Grid.TileAt(d.Position)] }, out var limitError));
        Assert.Contains("combat limit", limitError, StringComparison.OrdinalIgnoreCase);
        Assert.Equal(1, sim.State.CityAt(d.Position)!.Owner);
        Assert.NotNull(sim.State.FindUnit(d.Id));
        Assert.NotEqual(d.Position, sim.State.UnitById(a.Id).Position);
    }
    [Fact]
    public void Lethal_defender_withdrawal_keeps_both_units_and_allows_attacker_to_advance()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var a = Add(sim, 0, 39, "military:javelineer"); var d = Add(sim, 1, 40);
        sim.State.SetWar(0, 1, true);
        d.Promotions.UnionWith(["military:escape1", "military:escape2", "military:tactics"]);
        var target = d.Position;
        var preview = Service<ICombatService>(sim).Preview(sim, a.Id, d.Id);
        while (true)
        {
            var (w, x, y, z) = sim.Rng.State;
            var probe = DeterministicRng.Restore(w, x, y, z);
            if (Enumerable.Range(0, 8).All(_ => probe.Next(preview.DieSides) >= preview.DefenderRoundOdds)) break;
            sim.Rng.NextUInt64();
        }
        Assert.True(sim.TryApply(new MoveUnitPathCommand { Player = 0, Unit = a.Id, Path = [sim.State.Grid.TileAt(target)] }, out var error), error);
        var report = Assert.Single(Service<ICombatService>(sim).History(sim));
        Assert.Equal(CombatOutcome.DefenderWithdrawn, report.Outcome);
        Assert.Equal(1, d.Health); Assert.NotEqual(target, d.Position); Assert.Equal(target, a.Position);
        Assert.True(report.Rounds.Count > 1); Assert.Equal(1, sim.State.Grid.Distance(target, d.Position));
        Assert.True(sim.State.Grid.Distance(a.Position, d.Position) > 0);
        Assert.DoesNotContain(sim.State.Grid.Range(sim.State.Grid.TileAt(d.Position), 1).SelectMany(t => sim.State.UnitsAt(sim.State.Grid.HexOf(t))),
            u => u.Owner == 0 && u.Id != a.Id);
        Assert.True(a.Experience > 0); Assert.True(d.Experience > 0); Assert.False(report.LoserDied);
        Assert.Equal(sim.ComputeHash(), SaveGame.Load(sim.Content, SaveGame.Save(sim)).ComputeHash());
    }

    [Fact]
    public void Bombardment_reduces_defense_and_recovery_skips_the_bombarded_turn()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var siege = Add(sim, 0, 39, "military:catapult");
        var defender = Add(sim, 1, 40);
        var city = new City { Id = sim.State.NextCityId++, Owner = 1, Position = defender.Position, Population = 3 };
        city.Buildings.Add("cities:walls"); sim.State.AddCity(city);
        sim.State.SetWar(0, 1, true);
        var combat = Service<ICombatService>(sim);
        long before = combat.Preview(sim, siege.Id, defender.Id).DefenseStrength.Ledger.Total("military:combat_percent");
        Assert.True(sim.TryApply(Artillery.Bombard(sim, siege, city.Position), out var error), error);
        var state = city.Extensions.Get<CityRuleState>(sim.Content)!;
        Assert.Equal(20, state.DefenseDamage); // 8 * 80 / 100 = 6 defense points; 100 * 6 / 30 = 20 damage.
        Assert.True(state.BombardedThisTurn);
        Assert.Equal(6, Assert.Single(sim.Events.Published.OfType<CityBombarded>()).DefenseReduction);
        Assert.True(combat.Preview(sim, siege.Id, defender.Id).DefenseStrength.Ledger.Total("military:combat_percent") < before);
        Assert.NotNull(Artillery.Bombard(sim, siege, city.Position).Validate(sim));
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        sim.AdvanceTurn(); loaded.AdvanceTurn();
        Assert.Equal(20, state.DefenseDamage); Assert.False(state.BombardedThisTurn);
        sim.AdvanceTurn(); loaded.AdvanceTurn();
        Assert.Equal(15, state.DefenseDamage);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void Ranged_fire_spends_the_attack_without_melee_retaliation_and_replays(bool hit)
    {
        var sim = GameFactory.Scenario(mods.Content);
        var siege = Add(sim, 0, 39, "military:catapult");
        var defender = Add(sim, 1, 40); var secondary = Add(sim, 1, 40);
        sim.State.SetWar(0, 1, true);
        while (true)
        {
            var (w, x, y, z) = sim.Rng.State;
            if ((DeterministicRng.Restore(w, x, y, z).Next(100) < 70) == hit) break;
            sim.Rng.NextUInt64();
        }
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        var command = Artillery.Strike(sim, siege, defender.Position);
        Assert.True(sim.TryApply(command, out var error), error);
        Assert.True(loaded.TryApply(command, out error), error);
        Assert.Equal(100, siege.Health); Assert.Equal(0, siege.MovesLeft);
        Assert.Equal(hit, defender.Health < 100); Assert.Equal(hit, secondary.Health < 100);
        Assert.NotNull(command.Validate(sim));
        Assert.Single(Service<ICombatService>(sim).History(sim));
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Fact]
    public void Cargo_boards_on_move_travels_hidden_and_unloads_after_save()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Plots[40].Terrain = "world:coast"; sim.State.Plots[41].Terrain = "world:coast";
        sim.State.Plots[40].Height = Levels.ShallowWater; sim.State.Plots[41].Height = Levels.ShallowWater;
        var ship = Add(sim, 0, 40, "military:cog"); var cargo = Add(sim, 0, 39);
        Add(sim, 1, 42);
        var units = Service<IUnitService>(sim);
        var hash = sim.ComputeHash();
        Assert.Null(Service<IMovementService>(sim).CanEnter(sim, cargo.Id, new(39), new(40)));
        Assert.Equal(hash, sim.ComputeHash());
        Assert.True(sim.TryApply(new MoveUnitPathCommand { Player = 0, Unit = cargo.Id, Path = [sim.State.Grid.TileAt(ship.Position)] }, out var error), error);
        Assert.Equal(ship.Id, cargo.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId);
        Assert.Equal(0, cargo.MovesLeft);
        Assert.False(Service<IVisibilityService>(sim).IsUnitVisible(sim, cargo.Id, 1));
        Assert.True(Service<IVisibilityService>(sim).IsUnitVisible(sim, cargo.Id, 0));
        Assert.True(sim.TryApply(new MoveUnitPathCommand { Player = 0, Unit = ship.Id, Path = [new(41)] }, out error), error);
        Assert.Equal(ship.Position, cargo.Position);
        cargo.MovesLeft = units.MaximumMoves(sim, cargo.Id);
        Assert.NotNull(units.ValidateUnload(sim, 0, cargo.Id));
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        var unload = new UnloadUnitCommand { Player = 0, Unit = cargo.Id, Destination = new(42) };
        Assert.True(sim.TryApply(unload, out error), error);
        Assert.True(loaded.TryApply(unload, out error), error);
        Assert.Null(cargo.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId);
        Assert.Equal(0, cargo.MovesLeft); Assert.Empty(units.CargoUnits(sim, ship.Id));
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Removing_a_transport_removes_its_cargo(bool combatLoss)
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Plots[39].Terrain = "world:coast"; sim.State.Plots[40].Terrain = "world:coast";
        var ship = Add(sim, 0, 40, "military:cog"); var cargo = Add(sim, 0, 40);
        Assert.True(sim.TryApply(new LoadUnitCommand { Player = 0, Unit = cargo.Id, Transport = ship.Id }, out var error), error);
        Assert.NotNull(Service<IUnitService>(sim).ValidateLoad(sim, 0, cargo.Id, ship.Id));
        if (combatLoss)
        {
            var attacker = Add(sim, 1, 39, "military:battleship");
            sim.State.SetWar(0, 1, true); ship.Health = 1;
            Assert.Equal(ship.Id, Service<ICombatService>(sim).BestDefender(sim, attacker.Id, ship.Position));
            Assert.True(sim.TryApply(new MoveUnitPathCommand { Player = 1, Unit = attacker.Id, Path = [sim.State.Grid.TileAt(ship.Position)] }, out error), error);
        }
        else Assert.True(sim.TryApply(new DisbandUnitCommand { Player = 0, Unit = ship.Id }, out error), error);
        Assert.Null(sim.State.FindUnit(ship.Id)); Assert.Null(sim.State.FindUnit(cargo.Id));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Amphibious_landings_detach_cargo_and_only_trained_units_keep_moves(bool amphibious)
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Plots[40].Terrain = "world:coast";
        var ship = Add(sim, 0, 40, "military:cog"); var cargo = Add(sim, 0, 40, "military:worker");
        if (amphibious) cargo.Promotions.Add("military:amphibious");
        Assert.True(sim.TryApply(new LoadUnitCommand { Player = 0, Unit = cargo.Id, Transport = ship.Id }, out var error), error);
        Assert.True(sim.TryApply(new MoveUnitPathCommand { Player = 0, Unit = cargo.Id, Path = [new(41)] }, out error), error);
        Assert.Null(cargo.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId);
        Assert.Equal(amphibious, cargo.MovesLeft > 0);
    }

    [Fact]
    public void Cargo_capacity_promotions_allow_one_more_passenger_without_relaxing_domain_rules()
    {
        var sim = GameFactory.Scenario(mods.Content); sim.State.Plots[40].Terrain = "world:coast";
        var ship = Add(sim, 0, 40, "military:cog"); var units = Service<IUnitService>(sim);
        int capacity = units.CargoCapacity(sim, ship.Id); Assert.True(capacity > 0);
        for (int i = 0; i < capacity; i++)
        {
            var passenger = Add(sim, 0, 40);
            Assert.True(sim.TryApply(new LoadUnitCommand { Player = 0, Unit = passenger.Id, Transport = ship.Id }, out var error), error);
        }
        var extra = Add(sim, 0, 40); var load = new LoadUnitCommand { Player = 0, Unit = extra.Id, Transport = ship.Id };
        Assert.False(sim.TryApply(load, out var fullError));
        Assert.Contains("Transport is full", fullError, StringComparison.OrdinalIgnoreCase);
        ship.Promotions.Add("military:transport1");
        Assert.Equal(capacity + 1, units.CargoCapacity(sim, ship.Id));
        Assert.True(sim.TryApply(load, out var loadError), loadError); Assert.Equal(capacity + 1, units.CargoUnits(sim, ship.Id).Count);
        ship.Promotions.Add("military:transport2");
        var aircraft = Add(sim, 0, 40, "military:fighter");
        Assert.NotNull(units.ValidateLoad(sim, 0, aircraft.Id, ship.Id));
    }

    // A step onto a plot boards the first unit there that would accept the load, in the owner's units first and then id
    // order. The step tests the candidates cheapest check first; it must pick exactly the first one whose load command
    // would validate, asked of a twin of the mover standing on the plot: past a battleship that carries only aircraft, a
    // trireme with no room of its own, a cog filled to capacity and another team's cog, to a trireme whose only room
    // comes from a promotion's cargo effect; and once that is full, to the next cog.
    [Fact]
    public void A_step_boards_exactly_the_first_unit_whose_load_would_validate()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Plots[40].Terrain = "world:coast"; sim.State.Plots[40].Height = Levels.ShallowWater;
        var ally = Add(sim, 1, 40, "military:cog");
        Add(sim, 0, 40, "military:battleship");
        var bare = Add(sim, 0, 40, "military:trireme");
        var full = Add(sim, 0, 40, "military:cog");
        var units = Service<IUnitService>(sim);
        while (units.CargoUnits(sim, full.Id).Count < units.CargoCapacity(sim, full.Id))
        {
            var passenger = Add(sim, 0, 40);
            Assert.True(sim.TryApply(new LoadUnitCommand { Player = 0, Unit = passenger.Id, Transport = full.Id }, out var error), error);
        }
        var promoted = Add(sim, 0, 40, "military:trireme");
        promoted.Promotions.Add("military:transport1");
        var cog = Add(sim, 0, 40, "military:cog");
        var twin = Add(sim, 0, 40);
        Assert.Equal(0, units.CargoCapacity(sim, bare.Id));
        Assert.Equal(1, units.CargoCapacity(sim, promoted.Id));
        Assert.Null(units.ValidateLoad(sim, 1, Add(sim, 1, 40).Id, ally.Id));

        int Expected() => sim.State.UnitsAt(sim.State.Grid.HexOf(new(40))).OrderByDescending(u => u.Owner == 0).ThenBy(u => u.Id)
            .First(u => units.ValidateLoad(sim, 0, twin.Id, u.Id) is null).Id;
        foreach (int boards in new[] { promoted.Id, cog.Id })
        {
            Assert.Equal(boards, Expected());
            var mover = Add(sim, 0, 39);
            Assert.True(sim.TryApply(new MoveUnitPathCommand { Player = 0, Unit = mover.Id, Path = [new(40)] }, out var error), error);
            Assert.Equal(boards, mover.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId);
        }
    }

    [Fact]
    public void Recon_sight_survives_recompute_and_save_but_expires_next_turn()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var plane = Add(sim, 0, 39, "military:bomber");
        var target = sim.State.Grid.Tiles.Select(sim.State.Grid.HexOf)
            .First(h => sim.State.Grid.Distance(plane.Position, h) == 5);
        var sight = Service<IVisibilityService>(sim);
        Assert.DoesNotContain(0, sim.State.PlotAt(target).Visible);
        var command = new AirMissionCommand { Player = 0, Unit = plane.Id, Kind = AirMissionKind.Recon, Target = sim.State.Grid.TileAt(target) };
        var hash = sim.ComputeHash();
        Assert.Null(command.Validate(sim)); Assert.Equal(hash, sim.ComputeHash());
        Assert.True(sim.TryApply(command, out var error), error);
        Assert.Equal(0, plane.MovesLeft);
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        sight.Recompute(sim); sight.Recompute(loaded);
        Assert.Contains(0, sim.State.PlotAt(target).Visible);
        Assert.Contains(0, loaded.State.PlotAt(target).Visible);
        sim.AdvanceTurn(); loaded.AdvanceTurn();
        Assert.DoesNotContain(0, sim.State.PlotAt(target).Visible);
        Assert.Contains(0, sim.State.PlotAt(target).Revealed);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Fact]
    public void Recon_sight_deduplicates_overlapping_missions_for_same_team_and_target()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var plane1 = Add(sim, 0, 39, "military:bomber");
        var plane2 = Add(sim, 0, 39, "military:fighter");
        var target = sim.State.Grid.Tiles.Select(sim.State.Grid.HexOf)
            .First(h => sim.State.Grid.Distance(plane1.Position, h) == 5);
        var airService = Service<IAirMissionService>(sim);

        var targetTile = sim.State.Grid.TileAt(target);
        var cmd1 = new AirMissionCommand { Player = 0, Unit = plane1.Id, Kind = AirMissionKind.Recon, Target = targetTile };
        var cmd2 = new AirMissionCommand { Player = 0, Unit = plane2.Id, Kind = AirMissionKind.Recon, Target = targetTile };

        Assert.True(sim.TryApply(cmd1, out _));
        Assert.Single(airService.ActiveRecon(sim));
        Assert.Single(airService.ActiveRecon(sim, 0));
        Assert.Empty(airService.ActiveRecon(sim, 1));

        Assert.True(sim.TryApply(cmd2, out _));
        // Both aircraft executed and spent moves, but active recon sights are deduplicated on the same center
        Assert.Equal(0, plane1.MovesLeft);
        Assert.Equal(0, plane2.MovesLeft);
        var sights = airService.ActiveRecon(sim);
        Assert.Single(sights);
        Assert.Equal(targetTile, sights[0].Center);

        // Verify radius upgrade behavior on MilitaryGameState
        var military = sim.State.Extensions.Get<MilitaryGameState>(sim.Content)!;
        Assert.False(military.AddReconSight(0, targetTile, sights[0].Radius - 1)); // smaller radius ignored
        Assert.Single(military.ReconSights);
        Assert.True(military.AddReconSight(0, targetTile, sights[0].Radius + 2)); // larger radius upgrades
        Assert.Single(military.ReconSights);
        Assert.Equal(sights[0].Radius + 2, military.ReconSights[new ReconKey(0, targetTile)]);
    }

    [Fact]
    public void Rebase_obeys_base_capacity_and_loads_onto_a_carrier()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var plane = Add(sim, 0, 39, "military:fighter");
        var target = sim.State.Grid.HexOf(new(41));
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Position = target, Population = 3 });
        var residents = Enumerable.Range(0, 8).Select(_ => Add(sim, 0, 41, "military:fighter")).ToArray();
        var command = new AirMissionCommand { Player = 0, Unit = plane.Id, Kind = AirMissionKind.Rebase, Target = new(41) };
        var hash = sim.ComputeHash();
        Assert.NotNull(command.Validate(sim)); Assert.Equal(hash, sim.ComputeHash());
        sim.State.RemoveUnit(residents[0].Id);
        Assert.True(sim.TryApply(command, out var error), error);
        Assert.Equal(target, plane.Position); Assert.Equal(0, plane.MovesLeft);
        Assert.NotNull(new SetUnitActivityCommand { Player = 0, Unit = plane.Id, Activity = UnitActivity.Intercept }.Validate(sim));
        Assert.Null(plane.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId);
        sim.AdvanceTurn();
        sim.State.Plots[42].Terrain = "world:coast"; sim.State.Plots[42].Height = Levels.ShallowWater;
        var carrier = Add(sim, 0, 42, "military:carrier");
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        command = new AirMissionCommand { Player = 0, Unit = plane.Id, Kind = AirMissionKind.Rebase, Target = sim.State.Grid.TileAt(carrier.Position) };
        Assert.True(sim.TryApply(command, out error), error);
        Assert.True(loaded.TryApply(command, out error), error);
        Assert.Equal(carrier.Id, plane.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId);
        Assert.Contains(plane.Id, Service<IUnitService>(sim).CargoUnits(sim, carrier.Id));
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        var units = Service<IUnitService>(sim);
        while (units.CargoUnits(sim, carrier.Id).Count < units.CargoCapacity(sim, carrier.Id))
        {
            var resident = Add(sim, 0, 42, "military:fighter");
            Assert.True(sim.TryApply(new LoadUnitCommand { Player = 0, Unit = resident.Id, Transport = carrier.Id }, out error), error);
        }
        var extra = Add(sim, 0, 41, "military:fighter");
        var full = new AirMissionCommand { Player = 0, Unit = extra.Id, Kind = AirMissionKind.Rebase, Target = sim.State.Grid.TileAt(carrier.Position) };
        ulong before = sim.ComputeHash(); Assert.False(sim.TryApply(full, out var carrierFullError)); Assert.Equal(before, sim.ComputeHash());
        Assert.Contains("friendly base", carrierFullError, StringComparison.OrdinalIgnoreCase);
    }

    [Fact]
    public void Aircraft_can_rebase_at_twice_their_range_but_not_one_hex_farther()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Map = new(40, 8, false);
        sim.State.Plots = Enumerable.Range(0, 320).Select(_ => new Plot { Terrain = "world:grass", Owner = 0 }).ToArray();
        sim.State.RebuildIndexes();
        var aircraft = Add(sim, 0, 0, "military:fighter");
        int range = Service<IAirMissionService>(sim).AirRange(sim, aircraft.Id);
        var boundary = sim.State.Grid.Tiles.Select(sim.State.Grid.HexOf).First(h => sim.State.Grid.Distance(aircraft.Position, h) == range * 2);
        var tooFar = sim.State.Grid.Tiles.Select(sim.State.Grid.HexOf).First(h => sim.State.Grid.Distance(aircraft.Position, h) == range * 2 + 1);
        foreach (var hex in new[] { boundary, tooFar }) sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Position = hex });
        var rejected = new AirMissionCommand { Player = 0, Unit = aircraft.Id, Kind = AirMissionKind.Rebase, Target = sim.State.Grid.TileAt(tooFar) };
        ulong hash = sim.ComputeHash(); Assert.False(sim.TryApply(rejected, out var rangeError)); Assert.Equal(hash, sim.ComputeHash());
        Assert.Contains("air mission range", rangeError, StringComparison.OrdinalIgnoreCase);
        Assert.True(sim.TryApply(new AirMissionCommand { Player = 0, Unit = aircraft.Id, Kind = AirMissionKind.Rebase, Target = sim.State.Grid.TileAt(boundary) }, out var error), error);
        Assert.Equal(boundary, aircraft.Position);
    }

    [Fact]
    public void Air_strike_stops_at_the_air_damage_limit_without_melee_retaliation()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var bomber = Add(sim, 0, 39, "military:bomber");
        var defender = Add(sim, 1, 40); defender.Health = 51;
        sim.State.SetWar(0, 1, true);
        var command = new AirMissionCommand { Player = 0, Unit = bomber.Id, Kind = AirMissionKind.AirStrike, Target = sim.State.Grid.TileAt(defender.Position) };
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        Assert.True(sim.TryApply(command, out var error), error);
        Assert.True(loaded.TryApply(command, out error), error);
        Assert.Equal(50, defender.Health); Assert.Equal(100, bomber.Health);
        Assert.Equal(0, bomber.MovesLeft); Assert.NotNull(command.Validate(sim));
        var report = Assert.Single(sim.Events.Published.OfType<AirMissionResolved>()).Report;
        Assert.Equal(defender.Id, report.TargetUnit); Assert.Equal(1, report.TargetDamage); Assert.Null(report.Interceptor);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        sim.AdvanceTurn();
        Assert.NotNull(command.Validate(sim)); // The target remains at the air damage limit.
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Air_bomb_reduces_city_defense_or_pillages_an_improvement(bool cityTarget)
    {
        var sim = GameFactory.Scenario(mods.Content);
        var bomber = Add(sim, 0, 39, "military:bomber");
        var target = sim.State.Grid.HexOf(new(40)); var plot = sim.State.PlotAt(target); plot.Owner = 1;
        var city = new City { Id = sim.State.NextCityId++, Owner = 1, Position = target, Population = 3 };
        if (cityTarget) { city.Buildings.Add("cities:walls"); sim.State.AddCity(city); }
        else plot.Improvement = "world:improvement_improvement_woodcutter";
        sim.State.SetWar(0, 1, true);
        var command = new AirMissionCommand { Player = 0, Unit = bomber.Id, Kind = AirMissionKind.AirBomb, Target = new(40) };
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        Assert.True(sim.TryApply(command, out var error), error);
        Assert.True(loaded.TryApply(command, out error), error);
        var report = Assert.Single(sim.Events.Published.OfType<AirMissionResolved>()).Report;
        if (cityTarget)
        {
            Assert.Equal(12, report.CityDefenseReduction); // 15 rate, reduced by the wall's 20% resistance.
            Assert.Equal(40, city.Extensions.Get<CityRuleState>(sim.Content)!.DefenseDamage);
            Assert.True(city.Extensions.Get<CityRuleState>(sim.Content)!.BombardedThisTurn);
        }
        else
        {
            Assert.Equal("world:improvement_improvement_woodcutter", report.DestroyedImprovement);
            Assert.Null(plot.Improvement); Assert.Equal(0, plot.ImprovementTurns);
        }
        Assert.Equal(0, bomber.MovesLeft); Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Theory]
    [InlineData(false, false)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    [InlineData(true, true)]
    public void Interception_aborts_the_mission_and_only_ground_defense_is_used_up(bool airPatrol, bool airBomb)
    {
        var sim = GameFactory.Scenario(mods.Content);
        var bomber = Add(sim, 0, 39, "military:bomber");
        var defender = Add(sim, 1, 40);
        var interceptor = Add(sim, 1, 40, airPatrol ? "military:fighter" : "military:sam_infantry");
        var plot = sim.State.PlotAt(defender.Position); plot.Owner = 1; plot.Improvement = "world:improvement_improvement_woodcutter";
        sim.State.SetWar(0, 1, true);
        if (airPatrol)
        {
            interceptor.Health = 50;
            interceptor.Promotions.UnionWith(["military:interception1", "military:interception2"]);
            Add(sim, 1, 40, "military:sam_infantry"); // The patrol has better odds than this ground defense.
            Assert.True(sim.TryApply(new SetUnitActivityCommand { Player = 1, Unit = interceptor.Id, Activity = UnitActivity.Intercept }, out var activityError), activityError);
        }
        // Pick a stream where the interception check succeeds; round outcomes remain unconstrained.
        int probability = airPatrol ? 42 : 30;
        Assert.Equal(probability, Service<IAirMissionService>(sim).InterceptionProbability(sim, interceptor.Id));
        while (true)
        {
            var (w, x, y, z) = sim.Rng.State;
            var rng = DeterministicRng.Restore(w, x, y, z); rng.Next(100);
            if (rng.Next(100) < probability) break;
            sim.Rng.NextUInt64();
        }
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        var command = new AirMissionCommand { Player = 0, Unit = bomber.Id, Kind = airBomb ? AirMissionKind.AirBomb : AirMissionKind.AirStrike, Target = sim.State.Grid.TileAt(defender.Position) };
        Assert.True(sim.TryApply(command, out var error), error);
        Assert.True(loaded.TryApply(command, out error), error);
        var report = Assert.Single(sim.Events.Published.OfType<AirMissionResolved>()).Report;
        Assert.Equal(interceptor.Id, report.Interceptor); Assert.Equal(0, report.TargetDamage);
        Assert.Equal(100, defender.Health);
        Assert.Equal("world:improvement_improvement_woodcutter", plot.Improvement);
        Assert.Equal(!airPatrol, interceptor.Extensions.Get<MilitaryUnitState>(sim.Content)!.InterceptedThisTurn);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        sim.AdvanceTurn();
        Assert.False(interceptor.Extensions.Get<MilitaryUnitState>(sim.Content)!.InterceptedThisTurn);
    }

    [Fact]
    public void Missile_evasion_bypasses_interception_and_a_successful_strike_consumes_the_missile()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var missile = Add(sim, 0, 39, "military:guided_missile");
        var defender = Add(sim, 1, 40);
        Add(sim, 1, 40, "military:sam_infantry");
        sim.State.SetWar(0, 1, true);
        var command = new AirMissionCommand { Player = 0, Unit = missile.Id, Kind = AirMissionKind.AirStrike, Target = sim.State.Grid.TileAt(defender.Position) };
        Assert.NotNull(new AirMissionCommand { Player = 0, Unit = missile.Id, Kind = AirMissionKind.Recon, Target = sim.State.Grid.TileAt(defender.Position) }.Validate(sim));
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        Assert.True(sim.TryApply(command, out var error), error);
        Assert.True(loaded.TryApply(command, out error), error);
        var report = Assert.Single(sim.Events.Published.OfType<AirMissionResolved>()).Report;
        Assert.Null(report.Interceptor); Assert.True(report.TargetDamage > 0);
        Assert.Null(sim.State.FindUnit(missile.Id));
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Fact]
    public void Submarines_do_not_block_or_wake_enemies_until_a_detector_is_in_range()
    {
        var sim = GameFactory.Scenario(mods.Content);
        foreach (var plot in sim.State.Plots) plot.Terrain = "world:coast";
        var hunter = Add(sim, 0, 39, "military:battleship"); var submarine = Add(sim, 1, 40, "military:submarine");
        sim.State.SetWar(0, 1, true);
        var sight = Service<IVisibilityService>(sim); var combat = Service<ICombatService>(sim);
        var session = new Ariel.Client.GameSession(sim);
        Assert.Contains(0, sim.State.PlotAt(submarine.Position).Visible);
        Assert.False(sight.IsUnitVisible(sim, submarine.Id, 0)); Assert.True(sight.IsUnitVisible(sim, submarine.Id, 1));
        Assert.Null(combat.BestDefender(sim, hunter.Id, submarine.Position));
        Assert.DoesNotContain(session.VisibleUnits(), u => u.Id == submarine.Id);
        Assert.True(sim.TryApply(new SetUnitActivityCommand { Player = 0, Unit = hunter.Id, Activity = UnitActivity.Sentry }, out var error), error);
        sim.AdvanceTurn();
        Assert.Equal(UnitActivity.Sentry, hunter.Extensions.Get<MilitaryUnitState>(sim.Content)!.Activity);
        var detector = Add(sim, 0, 80, "military:destroyer");
        Assert.False(sight.IsUnitVisible(sim, submarine.Id, 0));
        sim.State.MoveUnit(detector.Id, sim.State.Grid.HexOf(new(41))); sight.Recompute(sim);
        Assert.True(sight.IsUnitVisible(sim, submarine.Id, 0)); Assert.Equal(submarine.Id, combat.BestDefender(sim, hunter.Id, submarine.Position));
        Assert.Contains(session.VisibleUnits(), u => u.Id == submarine.Id);
        Assert.NotNull(Service<IMovementService>(sim).CanEnter(sim, hunter.Id, new(39), new(40)));
        sim.AdvanceTurn(); Assert.Equal(UnitActivity.Awake, hunter.Extensions.Get<MilitaryUnitState>(sim.Content)!.Activity);
        sim.State.RemoveUnit(detector.Id); sight.Recompute(sim);
        var target = submarine.Position;
        Assert.True(sim.TryApply(new MoveUnitPathCommand { Player = 0, Unit = hunter.Id, Path = [sim.State.Grid.TileAt(target)] }, out error), error);
        Assert.Equal(target, hunter.Position); Assert.NotNull(sim.State.FindUnit(submarine.Id)); Assert.Empty(combat.History(sim));
    }

    [Theory]
    [InlineData(false, false)]
    [InlineData(true, false)]
    [InlineData(false, true)]
    public void Cavalry_flanks_siege_after_winning_or_withdrawing_but_not_inside_cities(bool withdraw, bool inCity)
    {
        var sim = GameFactory.Scenario(mods.Content);
        var cavalry = Add(sim, 0, 39, "military:cavalry"); var primary = Add(sim, 1, 40);
        var siege = Add(sim, 1, 40, "military:catapult"); var untouched = Add(sim, 1, 40);
        siege.Health = 1; sim.State.SetWar(0, 1, true);
        if (inCity) sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 1, Position = primary.Position });
        if (withdraw)
        {
            cavalry.Health = 1; cavalry.Promotions.UnionWith(["military:escape1", "military:escape2", "military:tactics"]);
        }
        else primary.Health = 1;
        var combat = Service<ICombatService>(sim); var preview = combat.Preview(sim, cavalry.Id, primary.Id);
        // Select the first lethal round and a successful flank; no combat outcome is mocked.
        while (true)
        {
            var (w, x, y, z) = sim.Rng.State; var rng = DeterministicRng.Restore(w, x, y, z);
            bool defenderHits = rng.Next(preview.DieSides) < preview.DefenderRoundOdds;
            if (withdraw) rng.Next(100);
            if (defenderHits == withdraw && rng.Next(preview.DieSides) >= preview.DefenderRoundOdds * (100 - preview.WithdrawalPercent) / 100) break;
            sim.Rng.NextUInt64();
        }
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        var report = combat.Resolve(sim, cavalry.Id, primary.Id); combat.Resolve(loaded, cavalry.Id, primary.Id);
        Assert.Equal(withdraw ? CombatOutcome.Withdrawn : CombatOutcome.AttackerWon, report.Outcome);
        if (inCity) { Assert.Empty(report.Flanking!); Assert.NotNull(sim.State.FindUnit(siege.Id)); }
        else { Assert.Contains(report.Flanking!, h => h.Unit == siege.Id && h.Damage > 0); Assert.Null(sim.State.FindUnit(siege.Id)); }
        Assert.Equal(100, untouched.Health); Assert.NotNull(sim.State.FindUnit(cavalry.Id));
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Amphibious_assault_penalty_is_removed_only_by_amphibious_training(bool trained)
    {
        var sim = GameFactory.Scenario(mods.Content); sim.State.Plots[39].Terrain = "world:coast";
        var ship = Add(sim, 0, 39, "military:cog"); var attacker = Add(sim, 0, 39); var defender = Add(sim, 1, 40);
        sim.State.SetWar(0, 1, true);
        Assert.True(sim.TryApply(new LoadUnitCommand { Player = 0, Unit = attacker.Id, Transport = ship.Id }, out var error), error);
        if (trained) attacker.Promotions.Add("military:amphibious");
        var preview = Service<ICombatService>(sim).Preview(sim, attacker.Id, defender.Id);
        Assert.Equal(trained ? 200 : 300, preview.DefenseStrength.Maximum);
        Assert.Null(Service<IMovementService>(sim).CanEnter(sim, attacker.Id, new(39), new(40), attack: true));
    }

    [Fact]
    public void Ranged_damage_stops_at_the_combat_limit()
    {
        var sim = GameFactory.Scenario(mods.Content); var siege = Add(sim, 0, 39, "military:catapult"); var defender = Add(sim, 1, 40);
        sim.State.SetWar(0, 1, true); defender.Health = 100 - MilitaryDataLimit(sim, siege) + 1;
        while (true)
        {
            var (w, x, y, z) = sim.Rng.State;
            if (DeterministicRng.Restore(w, x, y, z).Next(100) < 70) break;
            sim.Rng.NextUInt64();
        }
        Assert.True(sim.TryApply(Artillery.Strike(sim, siege, defender.Position), out var error), error);
        Assert.Equal(100 - MilitaryDataLimit(sim, siege), defender.Health); Assert.Equal(100, siege.Health);
    }

    [Fact]
    public void Surviving_suicide_missile_is_not_consumed_when_interception_aborts_its_strike()
    {
        // Every shipped missile evades interceptors outright, so the probe makes the Missile one that may be caught.
        var sim = GameFactory.Scenario(InterceptableMissileContent.Value);
        var missile = Add(sim, 0, 39, "military:v1");
        var defender = Add(sim, 1, 40); var secondary = Add(sim, 1, 40);
        var interceptor = Add(sim, 1, 40, "military:sam_infantry");
        sim.State.SetWar(0, 1, true);
        // Choose interception without lethal duel damage. Even five ground hits deal only 75 HP.
        while (true)
        {
            var (w, x, y, z) = sim.Rng.State; var rng = DeterministicRng.Restore(w, x, y, z);
            if (rng.Next(100) >= 65 && rng.Next(100) < 30) break;
            sim.Rng.NextUInt64();
        }
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        var command = new AirMissionCommand { Player = 0, Unit = missile.Id, Kind = AirMissionKind.AirStrike, Target = sim.State.Grid.TileAt(defender.Position) };
        Assert.True(sim.TryApply(command, out var error), error); Assert.True(loaded.TryApply(command, out error), error);
        var report = Assert.Single(sim.Events.Published.OfType<AirMissionResolved>()).Report;
        Assert.Equal(interceptor.Id, report.Interceptor); Assert.Equal(0, report.TargetDamage);
        Assert.InRange(missile.Health, 25, 100); Assert.NotNull(sim.State.FindUnit(missile.Id));
        Assert.Equal(100, defender.Health); Assert.Equal(100, secondary.Health);
        Assert.True(missile.Extensions.Get<MilitaryUnitState>(sim.Content)!.Attacked);
        Assert.True(interceptor.Extensions.Get<MilitaryUnitState>(sim.Content)!.InterceptedThisTurn);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    [Theory]
    [InlineData("cities:bunker", 80, false)]
    [InlineData("cities:flak_tower", 0, false)]
    [InlineData("cities:bunker", 80, true)]
    public void City_air_defenses_reduce_direct_and_collateral_damage_before_limits(string building, int percent, bool nearCollateralLimit)
    {
        var sim = GameFactory.Scenario(mods.Content);
        var bomber = Add(sim, 0, 39, "military:bomber");
        var defender = Add(sim, 1, 40, "military:infantry"); var secondary = Add(sim, 1, 40, "military:infantry");
        var city = new City { Id = sim.State.NextCityId++, Owner = 1, Position = defender.Position };
        sim.State.AddCity(city); sim.State.SetWar(0, 1, true);
        var protectedSim = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        protectedSim.State.CityById(city.Id).Buildings.Add(building);
        if (nearCollateralLimit) protectedSim.State.UnitById(secondary.Id).Health = 51;
        var replay = SaveGame.Load(sim.Content, SaveGame.Save(protectedSim));
        var command = new AirMissionCommand { Player = 0, Unit = bomber.Id, Kind = AirMissionKind.AirStrike, Target = sim.State.Grid.TileAt(defender.Position) };
        Assert.True(sim.TryApply(command, out var error), error);
        Assert.True(protectedSim.TryApply(command, out error), error); Assert.True(replay.TryApply(command, out error), error);
        int direct = 100 - defender.Health, collateral = 100 - secondary.Health;
        Assert.True(direct > 0); Assert.True(collateral > 0);
        Assert.Equal(100 - direct * percent / 100, protectedSim.State.UnitById(defender.Id).Health);
        int initialHealth = nearCollateralLimit ? 51 : 100;
        int expectedCollateral = Math.Min(collateral * percent / 100, initialHealth - 50);
        Assert.Equal(initialHealth - expectedCollateral, protectedSim.State.UnitById(secondary.Id).Health);
        Assert.Equal(protectedSim.ComputeHash(), replay.ComputeHash());
    }

    private static int MilitaryDataLimit(Simulation sim, Unit unit) => sim.Content.Get<Ariel.Content.Schema.UnitDef>(unit.Type).CombatLimit;
    [Fact]
    public void Defender_winning_on_its_own_plot_gets_domestic_experience_even_if_attacker_is_outside()
    {
        // The defender's owner holds Nationalism, which adds 100 % experience to wins inside its borders, so the win on
        // its own plot earns twice what the same win earns on unowned ground. The attacker stands outside both times.
        int Gain(int? defenderPlotOwner)
        {
            var sim = GameFactory.Scenario(mods.Content);
            sim.State.PlayerById(1).Civics["government:civicoption_society"] = "government:nationalist";
            var a = Add(sim, 0, 39); var d = Add(sim, 1, 40);
            sim.State.SetWar(0, 1, true);
            sim.State.PlotAt(a.Position).Owner = null; sim.State.PlotAt(d.Position).Owner = defenderPlotOwner;
            a.Health = 1;
            var baseline = d.Experience;
            var report = Service<ICombatService>(sim).Resolve(sim, a.Id, d.Id);
            Assert.Equal(CombatOutcome.DefenderWon, report.Outcome);
            return d.Experience - baseline;
        }
        int abroad = Gain(null);
        Assert.True(abroad > 0);
        Assert.Equal(2 * abroad, Gain(1));
    }
    [Fact]
    public void Fortify_turns_only_accumulate_while_fortified()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var idle = Add(sim, 0, 39); var fortified = Add(sim, 0, 40);
        var enemy = Add(sim, 1, 41);
        sim.State.SetWar(0, 1, true);
        sim.AdvanceTurn();

        // Turn zero fortification grants 0 defense bonus; bonus begins after resting a turn boundary.
        Assert.True(sim.TryApply(new SetUnitActivityCommand { Player = 0, Unit = fortified.Id, Activity = UnitActivity.Fortify }, out var error), error);
        var combat = Service<ICombatService>(sim);
        int idleDefenseTurn0 = combat.Preview(sim, enemy.Id, idle.Id).DefenseStrength.Current;
        int fortifiedDefenseTurn0 = combat.Preview(sim, enemy.Id, fortified.Id).DefenseStrength.Current;
        Assert.Equal(idleDefenseTurn0, fortifiedDefenseTurn0);
        Assert.Equal(0, fortified.Extensions.Get<MilitaryUnitState>(sim.Content)!.FortifyTurns);

        sim.AdvanceTurn();
        Assert.Equal(1, fortified.Extensions.Get<MilitaryUnitState>(sim.Content)!.FortifyTurns);
        int fortifiedDefenseTurn1 = combat.Preview(sim, enemy.Id, fortified.Id).DefenseStrength.Current;
        Assert.True(fortifiedDefenseTurn1 > idleDefenseTurn0);

        sim.AdvanceTurn();
        Assert.Equal(2, fortified.Extensions.Get<MilitaryUnitState>(sim.Content)!.FortifyTurns);
        int idleDefense = combat.Preview(sim, enemy.Id, idle.Id).DefenseStrength.Current;
        int fortifiedDefense = combat.Preview(sim, enemy.Id, fortified.Id).DefenseStrength.Current;
        Assert.True(idleDefense > 0);
        Assert.True(fortifiedDefense > fortifiedDefenseTurn1);
    }

    [Fact]
    public void Pillaging_wakes_unit_and_clears_fortification()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var def = mods.Content.Get<Ariel.Content.Schema.UnitDef>().All.First(u => u.Pillage && u.Domain == "military:domain_land");
        var unit = Add(sim, 0, 39, def.Id);
        var improvement = mods.Content.Get<Ariel.Content.Schema.ImprovementDef>().All
            .First(i => !i.Permanent && !i.Goody && i.ImprovementPillage is not null);
        var plot = sim.State.PlotAt(unit.Position);
        plot.Owner = unit.Owner;
        plot.Improvement = improvement.Id;

        sim.AdvanceTurn();
        Assert.True(sim.TryApply(new SetUnitActivityCommand { Player = 0, Unit = unit.Id, Activity = UnitActivity.Fortify }, out var error), error);
        sim.AdvanceTurn();
        var state = unit.Extensions.Get<MilitaryUnitState>(sim.Content)!;
        Assert.Equal(UnitActivity.Fortify, state.Activity);
        Assert.Equal(1, state.FortifyTurns);

        Assert.True(sim.TryApply(new PillageCommand { Player = unit.Owner, Unit = unit.Id }, out error), error);
        Assert.Equal(UnitActivity.Awake, state.Activity);
        Assert.Equal(0, state.FortifyTurns);
    }

    [Fact]
    public void Cargo_units_cannot_change_activity_and_do_not_accumulate_fortify_turns()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var units = Service<IUnitService>(sim);
        sim.State.Plots[40].Terrain = "world:coast";
        var ship = Add(sim, 0, 40, "military:cog");
        var cargo = Add(sim, 0, 40, "military:warrior");
        Assert.True(sim.TryApply(new LoadUnitCommand { Player = 0, Unit = cargo.Id, Transport = ship.Id }, out var error), error);

        Assert.Equal("Cargo units cannot change activity", units.Validate(sim, cargo.Owner, cargo.Id, UnitAction.Activity, "Fortify"));
        var cargoState = cargo.Extensions.Get<MilitaryUnitState>(sim.Content)!;
        Assert.Equal(UnitActivity.Sleep, cargoState.Activity);
        Assert.Equal(0, cargoState.FortifyTurns);

        sim.AdvanceTurn();
        Assert.Equal(0, cargoState.FortifyTurns);
    }
    /// <summary>The planner skips an upgrade the rules say they may refuse before pricing it, so a refusal must be one the
    /// upgrade's validation makes: for every unit and each of its upgrades, in a city, without technologies and with all.</summary>
    [Fact]
    public void An_upgrade_that_may_be_refused_is_refused_by_its_validation()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Name = "Fort", Position = sim.State.Grid.HexOf(new(39)), Population = 3 });
        sim.State.PlayerById(0).Treasury = 1_000_000;
        var units = Service<IUnitService>(sim);
        var types = mods.Content.Get<Ariel.Content.Schema.UnitDef>().All.Where(u => u.Upgrades.Count > 0).ToArray();
        Assert.NotEmpty(types);
        int refused = 0, offered = 0;
        foreach (bool allTechs in new[] { false, true })
        {
            if (allTechs) sim.TeamOf(0).Techs.UnionWith(mods.Content.Get<Ariel.Content.Schema.TechDef>().All.Select(t => t.Id));
            foreach (var type in types)
            {
                var unit = Add(sim, 0, 39, type.Id);
                foreach (var target in type.Upgrades.Keys)
                {
                    if (units.MayUpgrade(sim, unit.Id, target)) { offered++; continue; }
                    refused++;
                    Assert.NotNull(units.Validate(sim, 0, unit.Id, UnitAction.Upgrade, target));
                }
                sim.State.RemoveUnit(unit.Id);
            }
        }
        Assert.True(refused > 0 && offered > 0);
        // Without archery no city trains an archer; with it, the test leaves the answer to validation, and here passes.
        sim.TeamOf(0).Techs.Clear();
        var warrior = Add(sim, 0, 39);
        Assert.False(units.MayUpgrade(sim, warrior.Id, "military:archer"));
        Assert.Equal("No eligible nearby training city", units.Validate(sim, 0, warrior.Id, UnitAction.Upgrade, "military:archer"));
        sim.TeamOf(0).Techs.Add("research:archery");
        Assert.True(units.MayUpgrade(sim, warrior.Id, "military:archer"));
        Assert.Null(units.Validate(sim, 0, warrior.Id, UnitAction.Upgrade, "military:archer"));
        warrior.MovesLeft = 0;
        Assert.False(units.MayUpgrade(sim, warrior.Id, "military:archer"));
    }
    [Fact]
    public void Naval_unit_on_water_upgrades_from_an_adjacent_coastal_city()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Plots[40].Terrain = "world:coast"; sim.State.Plots[41].Terrain = "world:coast";
        sim.State.Plots[40].AreaId = 5; sim.State.Plots[41].AreaId = 5;
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Name = "Port", Position = sim.State.Grid.HexOf(new(39)), Population = 3 });
        var ship = Add(sim, 0, 41, "military:wargalley");
        sim.TeamOf(0).Techs.UnionWith(["research:rudder", "research:seafaring"]);
        sim.State.PlayerById(0).Treasury = 1000;
        long treasury = sim.State.PlayerById(0).Treasury;

        // The city is on land next to the water area the ship floats in, which is what SameArea's water clause allows.
        Assert.Null(Service<IUnitService>(sim).Validate(sim, 0, ship.Id, UnitAction.Upgrade, "military:cog"));
        Assert.True(sim.TryApply(new UpgradeUnitCommand { Player = 0, Unit = ship.Id, Target = "military:cog" }, out var error), error);
        var upgraded = Assert.Single(sim.State.Units);
        Assert.Equal("military:cog", upgraded.Type);
        Assert.Equal(ship.Position, upgraded.Position);
        Assert.Equal(0, upgraded.MovesLeft);
        Assert.True(sim.State.PlayerById(0).Treasury < treasury);
    }

    [Fact]
    public void Combat_reports_assign_monotonic_ids_across_turns_and_saves()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var a1 = Add(sim, 0, 39); var d1 = Add(sim, 1, 40);
        sim.State.SetWar(0, 1, true);
        var combat = Service<ICombatService>(sim);
        var first = combat.Resolve(sim, a1.Id, d1.Id);
        Assert.Equal(1, first.Id);

        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        sim.AdvanceTurn();
        loaded.AdvanceTurn();
        Assert.Empty(combat.History(sim));

        var a2 = Add(sim, 0, 39); var d2 = Add(sim, 1, 40);
        var second = combat.Resolve(sim, a2.Id, d2.Id);
        Assert.Equal(2, second.Id);
        Assert.Equal(3, sim.State.Extensions.Get<MilitaryGameState>(sim.Content)!.NextCombatId);
    }

    [Fact]
    public void Spatial_commands_reject_out_of_range_tile_ids()
    {
        var sim = GameFactory.Scenario(mods.Content);
        var warrior = Add(sim, 0, 39);
        var plane = Add(sim, 0, 39, "military:bomber");
        var offMap = new TileId(sim.State.Grid.Count + 5);
        var negative = new TileId(-1);

        Assert.Equal("Off map", new MoveUnitPathCommand { Player = 0, Unit = warrior.Id, Path = [offMap] }.Validate(sim));
        Assert.Equal("Off map", new MoveUnitPathCommand { Player = 0, Unit = warrior.Id, Path = [negative] }.Validate(sim));
        Assert.Equal("Off map", new UnloadUnitCommand { Player = 0, Unit = warrior.Id, Destination = offMap }.Validate(sim));
        Assert.Equal("Target is outside the map", new AirMissionCommand { Player = 0, Unit = plane.Id, Kind = AirMissionKind.Recon, Target = offMap }.Validate(sim));
        Assert.Equal("Target is outside the map", new AirMissionCommand { Player = 0, Unit = plane.Id, Kind = AirMissionKind.Recon, Target = negative }.Validate(sim));
    }

    [Fact]
    public void UnitService_load_guards_invalid_pairings_and_validates_cargo_invariants()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Plots[40].Terrain = "world:coast";
        var ship = Add(sim, 0, 40, "military:cog");
        var enemyShip = Add(sim, 1, 40, "military:cog");
        var cargo = Add(sim, 0, 39);
        var units = Service<IUnitService>(sim);

        Assert.Throws<InvalidOperationException>(() => units.Load(sim, cargo.Id, cargo.Id));
        Assert.Throws<InvalidOperationException>(() => units.Load(sim, cargo.Id, ship.Id)); // off-plot
        Assert.Throws<InvalidOperationException>(() => units.Load(sim, cargo.Id, enemyShip.Id));
        Assert.Empty(units.ValidateCargoInvariants(sim));

        // Corrupt state: dangling transport, self-reference, and position mismatch are all reported.
        var state = cargo.Extensions.Get<MilitaryUnitState>(sim.Content)!;
        state.TransportId = 99999;
        Assert.Contains(units.ValidateCargoInvariants(sim), v => v.Contains("missing or dead transport"));

        state.TransportId = cargo.Id;
        Assert.Contains(units.ValidateCargoInvariants(sim), v => v.Contains("references itself"));

        state.TransportId = ship.Id;
        Assert.Contains(units.ValidateCargoInvariants(sim), v => v.Contains("not co-located"));
    }

    [Fact]
    public void Worker_order_is_cleared_on_activity_change_and_boarding_and_rebase_syncs_posture()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.State.Plots[39].Owner = 0;
        sim.State.Plots[40].Terrain = "world:coast";
        sim.State.Plots[40].Height = Levels.ShallowWater;
        sim.State.PlayerById(0).Treasury = 1000;
        foreach (var tech in mods.Content.Get<Ariel.Content.Schema.TechDef>().All) sim.TeamOf(0).Techs.Add(tech.Id);
        var worker = Add(sim, 0, 39, "military:worker");
        var builds = Service<IWorkerBuildService>(sim);
        var build = mods.Content.Get<Ariel.Content.Schema.BuildDef>().All
            .First(b => builds.Validate(sim, 0, worker.Id, b.Id) is null);

        Assert.True(sim.TryApply(new StartBuildCommand { Player = 0, Unit = worker.Id, Build = build.Id }, out var error), error);
        Assert.True(builds.IsWorking(sim, worker.Id));

        Assert.True(sim.TryApply(new SetUnitActivityCommand { Player = 0, Unit = worker.Id, Activity = UnitActivity.Sleep }, out error), error);
        Assert.False(builds.IsWorking(sim, worker.Id));
        Assert.Null(worker.Extensions.Get<Ariel.Rules.World.WorkerOrder>(sim.Content)?.Build);

        // Rebase onto a carrier puts aircraft to Sleep with TransportId; rebase to land wakes it with null TransportId.
        var plane = Add(sim, 0, 39, "military:fighter");
        var carrier = Add(sim, 0, 40, "military:carrier");
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(new(39)), Population = 3 });
        Assert.True(sim.TryApply(new AirMissionCommand { Player = 0, Unit = plane.Id, Kind = AirMissionKind.Rebase, Target = new(40) }, out error), error);
        var planeState = plane.Extensions.Get<MilitaryUnitState>(sim.Content)!;
        Assert.Equal(carrier.Id, planeState.TransportId);
        Assert.Equal(UnitActivity.Sleep, planeState.Activity);

        sim.AdvanceTurn();
        Assert.True(sim.TryApply(new AirMissionCommand { Player = 0, Unit = plane.Id, Kind = AirMissionKind.Rebase, Target = new(39) }, out error), error);
        Assert.Null(planeState.TransportId);
        Assert.Equal(UnitActivity.Awake, planeState.Activity);
    }

    [Fact]
    public void MilitaryUnitState_json_deserialization_is_property_order_independent()
    {
        var a = System.Text.Json.JsonSerializer.Deserialize<MilitaryUnitState>("{\"Activity\":0,\"FortifyTurns\":3}")!;
        var b = System.Text.Json.JsonSerializer.Deserialize<MilitaryUnitState>("{\"FortifyTurns\":3,\"Activity\":0}")!;
        Assert.Equal(a.Activity, b.Activity);
        Assert.Equal(a.FortifyTurns, b.FortifyTurns);
        Assert.Equal(UnitActivity.Awake, a.Activity);
        Assert.Equal(3, a.FortifyTurns);

        a.EnterPosture(UnitActivity.Sleep);
        Assert.Equal(UnitActivity.Sleep, a.Activity);
        Assert.Equal(0, a.FortifyTurns);
    }
}
