using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Content with a test <see cref="IEmbarkRule"/> registered, built once for <see cref="EmbarkRuleTests"/>. The
/// rule is a switchboard each test sets up afresh.</summary>
public sealed class EmbarkMods
{
    public LoadedMods Mods { get; } = new();
    public SwitchEmbarkRule Rule { get; } = new();
    public ContentDb Content { get; }
    public EmbarkMods()
    {
        var probe = new ModSource
        {
            Root = Mods.Root, Manifest = new() { Id = "embark_probe", Version = "1", Dependencies = ["military"] },
            Instance = new Probe(Rule),
        };
        Content = ModLoader.Build(Mods.Sources.Append(probe));
    }

    private sealed class Probe(SwitchEmbarkRule rule) : IMod
    {
        public void Register(IModContext context) => context.RegisterService<IEmbarkRule>("switch", rule);
    }
}

/// <summary>Lets land units embark onto water, one plot per turn, as its switches allow.</summary>
public sealed class SwitchEmbarkRule : IEmbarkRule
{
    public bool Can { get; set; } = true;
    public bool Opens { get; set; } = true;
    public bool LandingEnds { get; set; } = true;
    public bool Attacks { get; set; } = true;
    public bool NoStrength { get; set; }
    /// <summary>What a water plot costs in sub-moves; null charges the unit's whole allowance.</summary>
    public int? Price { get; set; }
    /// <summary>The floor the rule declares under its prices; null declares none beyond a single sub-move.</summary>
    public int? Floor { get; set; }
    public int Asked { get; set; }
    public void Reset() { Can = Opens = LandingEnds = Attacks = true; NoStrength = false; Price = Floor = null; Asked = 0; }

    public bool CanEmbark(Simulation sim, Unit unit) { Asked++; return Can; }
    public int? EntryCost(Simulation sim, Unit unit, TileId tile, int fullMoves)
    {
        Asked++;
        return Opens && sim.Content.Get<Ariel.Content.Schema.TerrainDef>(sim.State.Plots[tile.Value].Terrain).IsWater ? Price ?? fullMoves : null;
    }
    public int LeastEntryCost(Simulation sim, Unit unit, int fullMoves) => Floor ?? 1;
    public bool LandingEndsMoves(Simulation sim, Unit unit) { Asked++; return LandingEnds; }
    public bool MayAttack(Simulation sim, Unit attacker, TileId from, TileId to) { Asked++; return Attacks; }
    public bool Defenceless(Simulation sim, Unit unit) => NoStrength;
}

/// <summary>The base game's embark wiring: a registered <see cref="IEmbarkRule"/> lets land units onto water on their own
/// (<see cref="UnitCarriage.Embarked"/>), and with none registered nothing changes. The map is two landmasses, columns
/// 0-3 and 6-9, between two straits two plots wide.</summary>
public sealed class EmbarkRuleTests : IClassFixture<LoadedMods>, IClassFixture<EmbarkMods>
{
    private readonly LoadedMods _mods;
    private readonly EmbarkMods _embark;
    public EmbarkRuleTests(LoadedMods mods, EmbarkMods embark)
    {
        _mods = mods; _embark = embark;
        embark.Rule.Reset();
    }
    private SwitchEmbarkRule Rule => _embark.Rule;

    private static Simulation Straits(ContentDb content)
    {
        var sim = GameFactory.Scenario(content);
        GameFactory.NeutralPolitics(sim);
        foreach (var tile in sim.State.Grid.Tiles)
        {
            var plot = sim.State.Plots[tile.Value];
            int x = tile.Value % 12;
            bool water = x is 4 or 5 or 10 or 11;
            plot.Terrain = water ? "world:coast" : "world:grass";
            plot.AreaId = water ? 1 : x < 4 ? 0 : 2;
            plot.Owner = null;
            foreach (var team in sim.State.Teams) { plot.Revealed.Add(team.Id); plot.Visible.Add(team.Id); }
        }
        return sim;
    }
    private static TileId At(Simulation sim, int col) => sim.State.Grid.TileAt(col, 3);
    private static Unit Add(Simulation sim, int col, string type = "military:warrior", int owner = 0)
    {
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = owner, Type = type, Position = sim.State.Grid.HexOf(At(sim, col)) };
        sim.State.AddUnit(unit);
        sim.Rules().Units.Initialize(sim, unit.Id);
        sim.Content.Services.Get<IVisibilityService>().Single().Recompute(sim);
        return unit;
    }
    private static bool Step(Simulation sim, Unit unit, int col, out string? error) => Step(sim, unit, At(sim, col), out error);
    private static bool Step(Simulation sim, Unit unit, TileId to, out string? error) => sim.TryApply(
        new MoveUnitPathCommand { Player = unit.Owner, Unit = unit.Id, Path = [sim.State.Grid.HexOf(to)] }, out error);
    private static void Load(Simulation sim, Unit cargo, Unit ship) =>
        Assert.True(sim.TryApply(new LoadUnitCommand { Player = cargo.Owner, Unit = cargo.Id, Transport = ship.Id }, out var error), error);
    private static int? TransportOf(Simulation sim, Unit unit) => unit.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId;
    private static UnitCarriage Carriage(Simulation sim, Unit unit) => sim.Rules().Units.Carriage(sim, unit.Id);
    private static int Full(Simulation sim, Unit unit) => sim.Rules().Units.MaximumMoves(sim, unit.Id);

    [Fact]
    public void Without_a_rule_a_land_unit_stays_off_water_and_finds_no_path_overseas()
    {
        var sim = Straits(_mods.Content);
        Assert.Empty(sim.Rules().EmbarkRules);
        var scout = Add(sim, 3, "military:scout");
        Assert.Equal("Wrong domain", sim.Rules().Movement.CanEnter(sim, scout.Id, At(sim, 3), At(sim, 4)));
        Assert.Null(sim.Rules().Paths.FindPath(sim, scout.Id, sim.State.Grid.HexOf(At(sim, 7))));
        Assert.False(Step(sim, scout, 4, out _));
        Assert.Equal(UnitCarriage.Native, Carriage(sim, scout));
    }

    [Fact]
    public void A_rule_that_opens_no_plot_or_lets_no_unit_embark_changes_nothing()
    {
        var sim = Straits(_embark.Content);
        Assert.Contains(Rule, sim.Rules().EmbarkRules);
        var scout = Add(sim, 3, "military:scout");
        Rule.Opens = false;
        Assert.Equal("Wrong domain", sim.Rules().Movement.CanEnter(sim, scout.Id, At(sim, 3), At(sim, 4)));

        // The rule would price water, but says the unit may not embark: the pathfinder never searches across it.
        Rule.Opens = true; Rule.Can = false;
        Assert.Null(sim.Rules().Paths.FindPath(sim, scout.Id, sim.State.Grid.HexOf(At(sim, 7))));
    }

    [Fact]
    public void With_a_rule_a_land_unit_embarks_onto_water_for_its_whole_allowance_whatever_the_route()
    {
        var sim = Straits(_embark.Content);
        var scout = Add(sim, 3, "military:scout");
        var movement = sim.Rules().Movement;
        int full = Full(sim, scout);
        Assert.Null(movement.CanEnter(sim, scout.Id, At(sim, 3), At(sim, 4)));
        sim.State.Plots[At(sim, 3).Value].Route = "world:route_route_road";
        sim.State.Plots[At(sim, 4).Value].Route = "world:route_route_road";
        Assert.Equal(full, movement.StepCost(sim, scout.Id, At(sim, 3), At(sim, 4)));

        // Embarking spends what remains; a later water plot costs a whole turn.
        Assert.True(Step(sim, scout, 4, out var error), error);
        Assert.Equal(0, scout.MovesLeft);
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, scout));
        Assert.Null(TransportOf(sim, scout));
        scout.MovesLeft = full;
        Assert.True(Step(sim, scout, 5, out error), error);
        Assert.Equal(0, scout.MovesLeft);
    }

    [Theory]
    [InlineData(true, new[] { 1, 1, 2, 3, 4 })]
    [InlineData(false, new[] { 1, 1, 2, 3, 3 })]
    public void A_path_crosses_the_strait_one_water_plot_a_turn_and_landing_ends_the_turn_when_the_rule_says(bool landingEnds, int[] turns)
    {
        var sim = Straits(_embark.Content);
        Rule.LandingEnds = landingEnds;
        var scout = Add(sim, 2, "military:scout");
        var path = sim.Rules().Paths.FindPath(sim, scout.Id, sim.State.Grid.HexOf(At(sim, 7)));
        Assert.NotNull(path);
        Assert.Equal(turns, path.StepTurns);

        // Walking it: ashore, embark, float, land.
        int full = Full(sim, scout);
        Assert.True(Step(sim, scout, 3, out var error), error);
        Assert.True(Step(sim, scout, 4, out error), error);
        scout.MovesLeft = full;
        Assert.True(Step(sim, scout, 5, out error), error);
        scout.MovesLeft = full;
        Assert.True(Step(sim, scout, 6, out error), error);
        Assert.Equal(UnitCarriage.Native, Carriage(sim, scout));
        Assert.Equal(landingEnds ? 0 : full / 2, scout.MovesLeft);
    }

    // Owner: the bounded search's embark floor. Its bound prunes by the search's estimate of the cost still to go, which
    // is exact only while every step costs at least the minimum the estimate assumes, and a rule may price a water plot
    // below it: then the search runs without its bound, and a rule that charges below the floor it declared throws.
    [Fact]
    public void A_bounded_search_over_water_priced_below_the_minimum_step_still_finds_the_whole_search_path()
    {
        var sim = Straits(_embark.Content);
        Rule.Price = 1;
        Rule.Floor = 1;
        var scout = Add(sim, 2, "military:scout");
        var paths = sim.Rules().Paths;
        foreach (int col in new[] { 4, 5, 7 })
        {
            var goal = sim.State.Grid.HexOf(At(sim, col));
            var whole = paths.FindPath(sim, scout.Id, goal);
            Assert.NotNull(whole);
            var bounded = paths.FindPathWithin(sim, scout.Id, goal, whole.Cost);
            Assert.NotNull(bounded);
            Assert.Equal(whole.Steps, bounded.Steps);
            Assert.Equal(whole.StepTurns, bounded.StepTurns);
            Assert.Null(paths.FindPathWithin(sim, scout.Id, goal, whole.Cost - 1));
        }
        Rule.Floor = 1000;
        Assert.Throws<InvalidOperationException>(() => paths.FindPathWithin(sim, scout.Id, sim.State.Grid.HexOf(At(sim, 7)), long.MaxValue - 1));
        // Priced at its declared floor, a whole allowance, the bound holds.
        Rule.Price = null;
        Rule.Floor = Full(sim, scout);
        var far = sim.State.Grid.HexOf(At(sim, 7));
        var across = paths.FindPath(sim, scout.Id, far);
        Assert.NotNull(across);
        Assert.Equal(across.Steps, paths.FindPathWithin(sim, scout.Id, far, across.Cost)?.Steps);
        Assert.Null(paths.FindPathWithin(sim, scout.Id, far, across.Cost - 1));
    }

    [Fact]
    public void A_transport_on_the_water_plot_is_boarded_rather_than_embarking()
    {
        var sim = Straits(_embark.Content);
        var ship = Add(sim, 4, "military:galley");
        var warrior = Add(sim, 3);
        Assert.True(Step(sim, warrior, 4, out var error), error);
        Assert.Equal(ship.Id, TransportOf(sim, warrior));
        Assert.Equal(UnitCarriage.Cargo, Carriage(sim, warrior));
        Assert.Equal(0, warrior.MovesLeft);

        // Cargo stepping off onto a plot with another transport boards that one, and onto open water embarks.
        var other = Add(sim, 5, "military:galley");
        warrior.MovesLeft = Full(sim, warrior);
        Assert.True(Step(sim, warrior, 5, out error), error);
        Assert.Equal(other.Id, TransportOf(sim, warrior));
        warrior.MovesLeft = Full(sim, warrior);
        Assert.True(Step(sim, warrior, sim.State.Grid.TileAt(5, 4), out error), error);
        Assert.Null(TransportOf(sim, warrior));
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, warrior));
    }

    [Fact]
    public void Cargo_unloads_onto_water_only_with_a_rule_and_then_stands_embarked()
    {
        foreach (bool withRule in new[] { false, true })
        {
            var sim = Straits(withRule ? _embark.Content : _mods.Content);
            var ship = Add(sim, 4, "military:galley");
            var cargo = Add(sim, 4);
            Load(sim, cargo, ship);
            var water = sim.State.Grid.HexOf(At(sim, 5));
            var error = sim.Rules().Units.ValidateUnload(sim, 0, cargo.Id, water);
            if (!withRule) { Assert.Equal("Wrong domain", error); continue; }
            Assert.Null(error);
            Assert.True(sim.TryApply(new UnloadUnitCommand { Player = 0, Unit = cargo.Id, Destination = water }, out error), error);
            Assert.Equal(water, cargo.Position);
            Assert.Null(TransportOf(sim, cargo));
            Assert.Equal(UnitCarriage.Embarked, Carriage(sim, cargo));
        }
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void A_disbanded_transport_puts_cargo_ashore_first_and_otherwise_leaves_it_embarked(bool landNearby)
    {
        var sim = GameFactory.Scenario(_embark.Content);
        foreach (var plot in sim.State.Plots) plot.Terrain = "world:coast";
        if (landNearby) sim.State.Plots[41].Terrain = "world:grass";
        var ship = Add(sim, 4, "military:cog");
        var cargo = Add(sim, 4);
        Load(sim, cargo, ship);

        Assert.Equal([ship.Id], sim.Rules().Units.Disband(sim, ship.Id));
        Assert.Equal(sim.State.Grid.HexOf(new(landNearby ? 41 : 40)), cargo.Position);
        Assert.Null(TransportOf(sim, cargo));
        Assert.Equal(landNearby ? UnitCarriage.Native : UnitCarriage.Embarked, Carriage(sim, cargo));
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void An_embarked_unit_cannot_fortify_and_defends_its_plot_unless_the_rule_leaves_it_defenceless(bool defenceless)
    {
        var sim = Straits(_embark.Content);
        Rule.NoStrength = defenceless;
        var warrior = Add(sim, 3);
        Assert.True(Step(sim, warrior, 4, out var error), error);
        warrior.MovesLeft = Full(sim, warrior);
        var units = sim.Rules().Units;
        Assert.Equal("Embarked units cannot fortify", units.Validate(sim, 0, warrior.Id, UnitAction.Activity, nameof(UnitActivity.Fortify)));
        Assert.Null(units.Validate(sim, 0, warrior.Id, UnitAction.Activity, nameof(UnitActivity.Sleep)));

        var enemy = Add(sim, 5, "military:galley", owner: 1);
        sim.State.SetWar(0, 1, true);
        sim.Content.Services.Get<IVisibilityService>().Single().Recompute(sim);
        Assert.Equal(!defenceless, sim.Rules().Combat.CanDefend(sim, enemy.Id, warrior.Id));
        Assert.Equal(defenceless ? null : warrior.Id, sim.Rules().Combat.BestDefender(sim, enemy.Id, warrior.Position));

        // The galley enters the plot: it fights a unit that defends, and sinks a defenceless one without a fight or a capture.
        enemy.MovesLeft = Full(sim, enemy);
        Assert.True(Step(sim, enemy, 4, out error), error);
        Assert.Equal(defenceless ? 0 : 1, sim.Rules().Combat.History(sim).Count);
        if (!defenceless) return;
        Assert.Null(sim.State.FindUnit(warrior.Id));
        Assert.Equal(sim.State.Grid.HexOf(At(sim, 4)), enemy.Position);
        Assert.Equal([enemy.Id], sim.State.UnitsAt(enemy.Position).Select(u => u.Id));
    }

    [Fact]
    public void Only_an_embarked_unit_is_left_defenceless_not_one_ashore_or_aboard()
    {
        var sim = Straits(_embark.Content);
        Rule.NoStrength = true;
        var ashore = Add(sim, 3);
        var ship = Add(sim, 4, "military:galley");
        var cargo = Add(sim, 4);
        Load(sim, cargo, ship);
        var enemy = Add(sim, 2, owner: 1);
        sim.State.SetWar(0, 1, true);
        sim.Content.Services.Get<IVisibilityService>().Single().Recompute(sim);
        // Only an embarked unit is asked: one ashore defends as before, and cargo is never embarked.
        Assert.True(sim.Rules().Combat.CanDefend(sim, enemy.Id, ashore.Id));
        Assert.Equal(UnitCarriage.Cargo, Carriage(sim, cargo));
    }

    [Fact]
    public void The_rules_decide_attacks_from_an_embarked_plot_and_onto_water_but_not_from_a_transport()
    {
        var sim = Straits(_embark.Content);
        sim.State.SetWar(0, 1, true);
        var movement = sim.Rules().Movement;
        var ashore = Add(sim, 3);
        var afloat = Add(sim, 4, owner: 1);
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, afloat));

        Rule.Attacks = false;
        // Onto a plot the attacker could enter only embarked.
        Assert.Equal("Embarked units cannot attack", movement.CanEnter(sim, ashore.Id, At(sim, 3), At(sim, 4), attack: true));
        // From an embarked plot onto land.
        Assert.Equal("Embarked units cannot attack", movement.CanEnter(sim, afloat.Id, At(sim, 4), At(sim, 3), attack: true));
        // Cargo assaulting the coast from its transport is no embarked attack.
        var ship = Add(sim, 5, "military:galley", owner: 1);
        var marine = Add(sim, 5, owner: 1);
        Load(sim, marine, ship);
        Add(sim, 6);
        Assert.Null(movement.CanEnter(sim, marine.Id, At(sim, 5), At(sim, 6), attack: true));

        Rule.Attacks = true;
        Assert.Null(movement.CanEnter(sim, ashore.Id, At(sim, 3), At(sim, 4), attack: true));
        Assert.Null(movement.CanEnter(sim, afloat.Id, At(sim, 4), At(sim, 3), attack: true));

        // Without a rule a land unit cannot attack onto water at all, as before.
        var plain = Straits(_mods.Content);
        plain.State.SetWar(0, 1, true);
        var attacker = Add(plain, 3);
        Add(plain, 4, "military:galley", owner: 1);
        Assert.Equal("Wrong domain", plain.Rules().Movement.CanEnter(plain, attacker.Id, At(plain, 3), At(plain, 4), attack: true));
    }

    [Fact]
    public void Carriage_tells_native_cargo_and_embarked_apart_and_aircraft_are_native()
    {
        var sim = Straits(_embark.Content);
        var walker = Add(sim, 3);
        var ship = Add(sim, 4, "military:galley");
        var cargo = Add(sim, 4);
        Load(sim, cargo, ship);
        var afloat = Add(sim, 5);
        var airship = Add(sim, 5, "military:airship");
        Assert.Equal(UnitCarriage.Native, Carriage(sim, walker));
        Assert.Equal(UnitCarriage.Native, Carriage(sim, ship));
        Assert.Equal(UnitCarriage.Cargo, Carriage(sim, cargo));
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, afloat));
        Assert.Equal(UnitCarriage.Native, Carriage(sim, airship));
    }

    [Fact]
    public void A_flood_leaves_a_unit_that_may_embark_afloat_without_its_fortification()
    {
        var sim = Straits(_embark.Content);
        var warrior = Add(sim, 3);
        var units = sim.Rules().Units;
        Assert.True(sim.TryApply(new UnitActionCommand(warrior, nameof(UnitActivity.Fortify)) { Player = 0 }, out var error), error);
        var flooded = At(sim, 3);
        sim.State.Plots[flooded.Value].Terrain = "world:coast";
        sim.Events.Publish(new TerrainChanged(flooded, "world:grass", "world:coast", null, null));
        Assert.Equal(sim.State.Grid.HexOf(flooded), warrior.Position);
        Assert.Equal(UnitCarriage.Embarked, units.Carriage(sim, warrior.Id));
        Assert.Equal(UnitActivity.Awake, warrior.Extensions.Get<MilitaryUnitState>(sim.Content)!.Activity);
    }

    [Fact]
    public void An_expelled_stack_goes_ashore_before_it_would_embark()
    {
        var sim = Straits(_embark.Content);
        var grid = sim.State.Grid;
        var home = At(sim, 2);
        var shore = grid.TileAt(1, 3);
        foreach (var next in grid.Neighbors(home))
            if (next != shore) sim.State.Plots[next.Value].Terrain = "world:coast";
        var warrior = Add(sim, 2);
        Assert.True(sim.Rules().Units.Expel(sim, warrior.Position, 0));
        Assert.Equal(grid.HexOf(shore), warrior.Position);
        Assert.Equal(UnitCarriage.Native, Carriage(sim, warrior));
    }

    [Fact]
    public void A_path_search_asks_the_rule_for_each_water_plot_once_not_for_every_edge()
    {
        var sim = Straits(_embark.Content);
        var scout = Add(sim, 2, "military:scout");
        Rule.Asked = 0;
        Assert.NotNull(sim.Rules().Paths.FindPath(sim, scout.Id, sim.State.Grid.HexOf(At(sim, 7))));
        int water = sim.State.Grid.Tiles.Count(t => sim.Content.Get<Ariel.Content.Schema.TerrainDef>(sim.State.Plots[t.Value].Terrain).IsWater);
        // One entry and one cost per water plot at most, plus the guard and the landing question.
        Assert.InRange(Rule.Asked, 1, 2 * water + 4);
    }

    private sealed class UnitActionCommand(Unit unit, string activity) : GameCommand
    {
        public override string? Validate(Simulation sim) => sim.Rules().Units.Validate(sim, unit.Owner, unit.Id, UnitAction.Activity, activity);
        public override void Apply(Simulation sim) => sim.Rules().Units.Execute(sim, unit.Id, UnitAction.Activity, activity);
    }

    /// <summary>Embarking is derived from the plot and the transport, so a move that embarks or lands writes only what
    /// a move declares (<see cref="UnitStateDomains.MoveWrites"/>).</summary>
    [Fact]
    public void Embarking_and_landing_write_only_what_a_move_declares()
    {
        var sim = Straits(_embark.Content);
        sim.VerifyWrites = true;
        var scout = Add(sim, 3, "military:scout");
        ulong moves = sim.Content.StateDomains.Mask(UnitStateDomains.MoveWrites, out bool unknown);
        Assert.False(unknown);
        Assert.True(sim.TryApply(new Script(s =>
        {
            foreach (int col in new[] { 4, 5, 6 })
            {
                long stamp = s.WriteStamp;
                scout.MovesLeft = Full(s, scout);
                Assert.True(Step(s, scout, col, out var error), error);
                Assert.False(s.WrittenSince(moves, stamp));
            }
        }) { Player = 0 }, out var failure), failure);
        Assert.Equal(sim.State.Grid.HexOf(At(sim, 6)), scout.Position);
    }

    private sealed class Script(Action<Simulation> body) : GameCommand
    {
        public override string? Validate(Simulation sim) => null;
        public override void Apply(Simulation sim) => body(sim);
    }
}
