using Ariel.Client;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Xunit;
using Xunit.Abstractions;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>The base content with the optional Embarkation mod, built once.</summary>
public sealed class EmbarkationMods
{
    internal static string Directory => Path.Combine(AppContext.BaseDirectory, "optional-mods", "Embarkation");
    private static readonly Lazy<ContentDb> Shared = new(() => ModLoader.Build(new LoadedMods().Sources.Append(ModLoader.FromDirectory(Directory))));
    public ContentDb Content => Shared.Value;
}

/// <summary>The Embarkation mod: once a team knows Ship Building its land units step onto water on their own, one plot a
/// turn, without combat strength and unable to attack, drawn as boats; transports still come first. The map is two landmasses, columns 0-3
/// and 6-9, between two straits two plots wide (the map wraps).</summary>
public sealed class EmbarkationTests(LoadedMods mods, EmbarkationMods embarkation, ITestOutputHelper output)
    : IClassFixture<LoadedMods>, IClassFixture<EmbarkationMods>
{
    private const string Tech = "research:ship_building";

    private Simulation Straits(bool tech = true)
    {
        var sim = GameFactory.Scenario(embarkation.Content);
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
        foreach (var team in sim.State.Teams)
            if (tech) team.Techs.Add(Tech);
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
    private static bool Step(Simulation sim, Unit unit, int col, out string? error) => sim.TryApply(
        new MoveUnitPathCommand { Player = unit.Owner, Unit = unit.Id, Path = [sim.State.Grid.HexOf(At(sim, col))] }, out error);
    private static void Walk(Simulation sim, Unit unit, int col)
    {
        unit.MovesLeft = Full(sim, unit);
        Assert.True(Step(sim, unit, col, out var error), error);
    }
    private static UnitCarriage Carriage(Simulation sim, Unit unit) => sim.Rules().Units.Carriage(sim, unit.Id);
    private static int Full(Simulation sim, Unit unit) => sim.Rules().Units.MaximumMoves(sim, unit.Id);
    private static int? TransportOf(Simulation sim, Unit unit) => unit.Extensions.Get<MilitaryUnitState>(sim.Content)!.TransportId;

    [Fact]
    public void The_mod_registers_one_embark_rule_and_the_base_game_without_it_has_none()
    {
        Assert.Single(Straits().Rules().EmbarkRules);
        Assert.Empty(GameFactory.Scenario(mods.Content).Rules().EmbarkRules);
    }

    [Fact]
    public void Without_ship_building_a_land_unit_stays_off_water_and_finds_no_path_overseas()
    {
        var sim = Straits(tech: false);
        Assert.False(sim.KnowsTech(0, Tech));
        var scout = Add(sim, 3, "military:scout");
        Assert.False(sim.Rules().EmbarkRules.Single().CanEmbark(sim, scout));
        Assert.Equal("Wrong domain", sim.Rules().Movement.CanEnter(sim, scout.Id, At(sim, 3), At(sim, 4)));
        Assert.Null(sim.Rules().Paths.FindPath(sim, scout.Id, sim.State.Grid.HexOf(At(sim, 7))));
        Assert.False(Step(sim, scout, 4, out _));
        Assert.Equal(UnitCarriage.Native, Carriage(sim, scout));
    }

    [Fact]
    public void With_ship_building_a_land_unit_embarks_and_each_water_plot_costs_its_whole_turn()
    {
        var sim = Straits();
        Assert.True(sim.KnowsTech(0, Tech));
        var scout = Add(sim, 3, "military:scout");
        int full = Full(sim, scout);
        Assert.Null(sim.Rules().Movement.CanEnter(sim, scout.Id, At(sim, 3), At(sim, 4)));
        Assert.Equal(full, sim.Rules().Movement.StepCost(sim, scout.Id, At(sim, 3), At(sim, 4)));
        Assert.True(Step(sim, scout, 4, out var error), error);
        Assert.Equal(0, scout.MovesLeft);
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, scout));
        Walk(sim, scout, 5);
        Assert.Equal(0, scout.MovesLeft);
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, scout));
    }

    [Fact]
    public void A_land_unit_embarks_onto_the_coast_but_never_onto_the_open_ocean()
    {
        var sim = Straits();
        // The second plot of the strait is open ocean: only ships go there.
        sim.State.Plots[At(sim, 5).Value].Terrain = "world:ocean";
        var scout = Add(sim, 3, "military:scout");
        Assert.Null(sim.Rules().Movement.CanEnter(sim, scout.Id, At(sim, 3), At(sim, 4)));
        Walk(sim, scout, 4);
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, scout));
        scout.MovesLeft = Full(sim, scout);
        Assert.Equal("Wrong domain", sim.Rules().Movement.CanEnter(sim, scout.Id, At(sim, 4), At(sim, 5)));
        Assert.False(Step(sim, scout, 5, out _));
    }

    [Fact]
    public void Units_that_go_everywhere_ships_and_animals_never_embark()
    {
        var sim = Straits();
        var rule = sim.Rules().EmbarkRules.Single();
        var allTerrain = sim.Content.Get<S.UnitDef>().All.FirstOrDefault(d => d.Domain == "military:domain_land" && d.CanMoveAllTerrain);
        var animal = sim.Content.Get<S.UnitDef>().All.First(d => d.Domain == "military:domain_land" && d.Animal && !d.CanMoveAllTerrain);
        Assert.False(rule.CanEmbark(sim, Add(sim, 3, animal.Id)));
        Assert.False(rule.CanEmbark(sim, Add(sim, 4, "military:galley")));
        if (allTerrain is not null) Assert.False(rule.CanEmbark(sim, Add(sim, 3, allTerrain.Id)));
        Assert.True(rule.CanEmbark(sim, Add(sim, 3, "military:worker")));
    }

    [Theory]
    [InlineData(false, new[] { 1, 1, 2, 3, 4 })]
    [InlineData(true, new[] { 1, 1, 2, 3, 3 })]
    public void A_path_crosses_the_strait_a_plot_a_turn_and_landing_ends_the_turn_unless_amphibious(bool amphibious, int[] turns)
    {
        var sim = Straits();
        var scout = Add(sim, 2, "military:scout");
        if (amphibious) scout.Promotions.Add("military:amphibious");
        Assert.Equal(amphibious, sim.Rules().Units.Effect(sim, scout.Id, "amphibious") > 0);
        var path = sim.Rules().Paths.FindPath(sim, scout.Id, sim.State.Grid.HexOf(At(sim, 7)));
        Assert.NotNull(path);
        Assert.Equal(turns, path.StepTurns);

        int full = Full(sim, scout);
        Walk(sim, scout, 3);
        Assert.True(Step(sim, scout, 4, out var error), error);
        Walk(sim, scout, 5);
        Walk(sim, scout, 6);
        Assert.Equal(UnitCarriage.Native, Carriage(sim, scout));
        Assert.Equal(amphibious ? full / 2 : 0, scout.MovesLeft);
    }

    [Fact]
    public void A_friendly_transport_on_the_water_plot_is_boarded_instead()
    {
        var sim = Straits();
        var ship = Add(sim, 4, "military:galley");
        var warrior = Add(sim, 3);
        Walk(sim, warrior, 4);
        Assert.Equal(ship.Id, TransportOf(sim, warrior));
        Assert.Equal(UnitCarriage.Cargo, Carriage(sim, warrior));
    }

    [Fact]
    public void An_embarked_unit_cannot_attack_and_a_land_unit_cannot_attack_onto_water()
    {
        var sim = Straits();
        sim.State.SetWar(0, 1, true);
        var movement = sim.Rules().Movement;
        var afloat = Add(sim, 4);
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, afloat));
        Add(sim, 3, owner: 1);
        var enemyAfloat = Add(sim, 5, owner: 1);
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, enemyAfloat));
        Assert.Equal("Embarked units cannot attack", movement.CanEnter(sim, afloat.Id, At(sim, 4), At(sim, 3), attack: true));
        Assert.Equal("Embarked units cannot attack", movement.CanEnter(sim, afloat.Id, At(sim, 4), At(sim, 5), attack: true));
        var ashore = Add(sim, 6);
        Assert.Equal("Embarked units cannot attack", movement.CanEnter(sim, ashore.Id, At(sim, 6), At(sim, 5), attack: true));
        Assert.False(Step(sim, ashore, 5, out _));
        Assert.Equal(sim.State.Grid.HexOf(At(sim, 6)), ashore.Position);

        // A unit left afloat without the technology cannot attack either.
        sim.TeamOf(0).Techs.Remove(Tech);
        Assert.Equal("Embarked units cannot attack", movement.CanEnter(sim, afloat.Id, At(sim, 4), At(sim, 3), attack: true));
    }

    private static void War(Simulation sim)
    {
        sim.State.SetWar(0, 1, true);
        sim.Content.Services.Get<IVisibilityService>().Single().Recompute(sim);
    }

    [Fact]
    public void An_embarked_unit_has_no_strength_to_defend_and_defends_again_once_ashore()
    {
        var sim = Straits();
        var warrior = Add(sim, 3);
        Walk(sim, warrior, 4);
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, warrior));
        var ship = Add(sim, 5, "military:trireme", owner: 1);
        War(sim);
        var combat = sim.Rules().Combat;
        Assert.False(combat.CanDefend(sim, ship.Id, warrior.Id));
        Assert.Null(combat.BestDefender(sim, ship.Id, warrior.Position));
        // Still an enemy the ship may move onto.
        Assert.Null(sim.Rules().Movement.CanEnter(sim, ship.Id, At(sim, 5), At(sim, 4), attack: true));

        Walk(sim, warrior, 3);
        Assert.Equal(UnitCarriage.Native, Carriage(sim, warrior));
        var landing = Add(sim, 2, owner: 1);
        Assert.True(combat.CanDefend(sim, landing.Id, warrior.Id));
    }

    [Fact]
    public void A_warship_entering_the_plot_sinks_every_embarked_unit_without_a_fight_and_takes_the_plot()
    {
        var sim = Straits();
        var warrior = Add(sim, 4);
        var archer = Add(sim, 4, "military:archer");
        var ship = Add(sim, 5, "military:trireme", owner: 1);
        War(sim);
        Walk(sim, ship, 4);
        Assert.Null(sim.State.FindUnit(warrior.Id));
        Assert.Null(sim.State.FindUnit(archer.Id));
        Assert.Empty(sim.Rules().Combat.History(sim));
        Assert.Equal(sim.State.Grid.HexOf(At(sim, 4)), ship.Position);
        Assert.Equal([ship.Id], sim.State.UnitsAt(ship.Position).Select(u => u.Id));
    }

    [Fact]
    public void A_route_planned_in_the_fog_stops_short_of_an_embarked_enemy_it_may_not_attack()
    {
        var sim = Straits();
        var scout = Add(sim, 2, "military:scout");
        var enemy = Add(sim, 4, owner: 1);
        War(sim);
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, enemy));
        // A route that walks onto the enemy's plot, as one planned before the enemy was seen would.
        sim.Rules().Movement.Move(sim, scout.Id, [sim.State.Grid.HexOf(At(sim, 3)), sim.State.Grid.HexOf(At(sim, 4))]);
        Assert.Equal(sim.State.Grid.HexOf(At(sim, 3)), scout.Position);
        Assert.NotNull(sim.State.FindUnit(enemy.Id));
    }

    [Fact]
    public void An_embarked_siege_unit_cannot_fire_but_fires_again_ashore()
    {
        var sim = Straits();
        var afloat = Add(sim, 4, "military:catapult");
        var ashore = Add(sim, 2, "military:catapult");
        Add(sim, 3, owner: 1);
        War(sim);
        Assert.Equal(UnitCarriage.Embarked, Carriage(sim, afloat));
        var target = sim.State.Grid.HexOf(At(sim, 3));
        Assert.Null(Artillery.Strike(sim, ashore, target).Validate(sim));
        Assert.Equal("Embarked units cannot fire", Artillery.Strike(sim, afloat, target).Validate(sim));
    }

    [Fact]
    public void A_player_can_send_a_warship_onto_an_embarked_enemy_it_has_no_one_to_fight()
    {
        var sim = Straits();
        var ship = Add(sim, 5, "military:trireme");
        var enemy = Add(sim, 4, owner: 1);
        War(sim);
        var session = new GameSession(sim);
        session.SelectAt(ship.Position);
        Assert.Equal(ship.Id, session.SelectedUnitId);
        var preview = session.PreviewAt(enemy.Position);
        Assert.NotNull(preview);
        Assert.Null(preview.Attack);
        Assert.Equal([enemy.Position], preview.Path);
    }

    [Fact]
    public void An_embarked_settler_is_sunk_not_captured()
    {
        var sim = Straits();
        var settler = Add(sim, 4, "military:settler");
        Assert.NotNull(sim.Content.Get<S.UnitDef>("military:settler").Capture);
        var ship = Add(sim, 5, "military:trireme", owner: 1);
        War(sim);
        int units = sim.State.Units.Count();
        Walk(sim, ship, 4);
        Assert.Null(sim.State.FindUnit(settler.Id));
        Assert.Equal(units - 1, sim.State.Units.Count());
        Assert.DoesNotContain(sim.State.Units, u => u.Owner == 1 && u.Type == "military:worker");

        // Ashore the same settler would be captured, as before.
        var ashore = Add(sim, 6, "military:settler");
        var raider = Add(sim, 7, owner: 1);
        War(sim);
        Walk(sim, raider, 6);
        Assert.Null(sim.State.FindUnit(ashore.Id));
        Assert.Contains(sim.State.Units, u => u.Owner == 1 && u.Type == "military:worker");
    }

    [Fact]
    public void The_computer_player_counts_no_threat_from_an_embarked_enemy()
    {
        var sim = Straits();
        var afloat = Add(sim, 5, owner: 1);
        var ashore = Add(sim, 7, owner: 1);
        War(sim);
        var ctx = (Ariel.Ai.AiContext)AiBindings.NewAi(sim, "AiContext", sim, 0);
        Assert.True(ctx.Defenceless(afloat));
        Assert.False(ctx.Defenceless(ashore));
        var threat = AiBindings.Method<Func<Hex, int, int>>(ctx, "ThreatAround");
        Assert.Equal(0, threat(afloat.Position, 0));
        Assert.True(threat(ashore.Position, 0) > 0);
    }

    [Fact]
    public void An_embarked_unit_is_drawn_as_a_galley_only_while_embarked()
    {
        var sim = Straits();
        var session = new GameSession(sim);
        var warrior = Add(sim, 3);
        Assert.Equal("military:warrior", session.ArtOf(warrior));
        Walk(sim, warrior, 4);
        Assert.Equal("military:galley", session.ArtOf(warrior));
        Walk(sim, warrior, 3);
        Assert.Equal("military:warrior", session.ArtOf(warrior));

        // Cargo is drawn as itself: the transport is what shows.
        var ship = Add(sim, 4, "military:galley");
        Walk(sim, warrior, 4);
        Assert.Equal(ship.Id, TransportOf(sim, warrior));
        Assert.Equal("military:warrior", session.ArtOf(warrior));
        Assert.NotNull(mods.Catalog.ModelPath("military:galley"));
    }

    /// <summary>Each row replaces one shipped field with a broken value and names a part of the error the load must give.</summary>
    public static TheoryData<string, string, string, string> BrokenRows() => new()
    {
        { "no technology", "\"tech\": \"research:ship_building\"", "\"tech\": \"\"", "name no technology" },
        { "unknown technology", "\"tech\": \"research:ship_building\"", "\"tech\": \"research:rowing_boats\"", "'research:rowing_boats' does not resolve" },
        { "unknown category", "\"categories\": []", "\"categories\": [\"military:specialunit_rowers\"]", "'military:specialunit_rowers' does not resolve" },
        { "admitted and excluded", "\"categories\": [],\n  \"excludedCategories\": []",
            "\"categories\": [\"military:specialunit_troop\"],\n  \"excludedCategories\": [\"military:specialunit_troop\"]", "both admit and exclude" },
        { "no terrain", "\"terrains\": [\"world:coast\", \"world:slimy_coast\"]", "\"terrains\": []", "name no terrain" },
        { "unknown terrain", "\"terrains\": [\"world:coast\", \"world:slimy_coast\"]", "\"terrains\": [\"world:shallows\"]", "'world:shallows' does not resolve" },
        { "unknown boat art", "\"boatArt\": \"military:galley\"", "\"boatArt\": \"military:rowing_boat\"", "'military:rowing_boat' does not resolve" },
        { "wrong id", "\"id\": \"embarkation:rules\"", "\"id\": \"embarkation:other\"", "not 'embarkation:other'" },
    };

    [Theory]
    [MemberData(nameof(BrokenRows))]
    public void A_broken_rules_row_fails_the_load(string name, string shipped, string broken, string expected)
    {
        var shippedSource = ModLoader.FromDirectory(EmbarkationMods.Directory);
        string root = Path.Combine("/var/tmp/ariel", "embarkation-test-" + Guid.NewGuid().ToString("N"));
        System.IO.Directory.CreateDirectory(Path.Combine(root, "data"));
        try
        {
            string json = File.ReadAllText(Path.Combine(EmbarkationMods.Directory, "data", "embarkation.json"));
            Assert.Contains(shipped, json);
            File.WriteAllText(Path.Combine(root, "data", "embarkation.json"), json.Replace(shipped, broken));
            var source = new ModSource { Manifest = shippedSource.Manifest, Instance = shippedSource.Instance, Root = root };
            var error = Assert.Throws<InvalidDataException>(() => ModLoader.Build(new LoadedMods().Sources.Append(source)));
            Assert.Contains(expected, error.Message);
            output.WriteLine($"{name}: {error.Message}");
        }
        finally { System.IO.Directory.Delete(root, recursive: true); }
    }

    /// <summary>Four computer players who know Ship Building from the start play a few dozen turns with the mod loaded:
    /// the game runs, every turn hash repeats on a second run, and the count of land units afloat is reported.</summary>
    [Fact]
    public void A_short_computer_game_with_embarkation_runs_and_repeats()
    {
        var first = Play(out int embarked);
        var second = Play(out _);
        Assert.Equal(first, second);
        output.WriteLine($"Land unit turns spent embarked: {embarked}");
    }

    /// <summary>The same game with the read-epoch and write checkers on: embarking, landing and sinking embarked units
    /// must write only what their commands declare, and no kept answer may go stale. The checkers throw on either; the
    /// hashes must match a game played without them.</summary>
    [Fact]
    [Trait("Category", "Verify")]
    public void A_computer_game_with_embarkation_passes_the_read_epoch_and_write_checks()
    {
        var plain = Play(out _, turns: 12);
        var verified = Play(out int embarked, turns: 12, verify: true);
        Assert.Equal(plain, verified);
        output.WriteLine($"Land unit turns spent embarked: {embarked}");
    }

    private List<ulong> Play(out int embarked, int turns = 30, bool verify = false)
    {
        var sim = GameFactory.CreateAi(embarkation.Content, seed: 5);
        sim.VerifyReadEpochs = verify;
        sim.VerifyWrites = verify;
        foreach (var team in sim.State.Teams) team.Techs.Add(Tech);
        var hashes = new List<ulong>();
        embarked = 0;
        for (int turn = 0; turn < turns; turn++)
        {
            sim.AdvanceTurn();
            hashes.Add(sim.ComputeHash());
            embarked += sim.State.Units.Count(u => sim.Content.Get<S.UnitDef>(u.Type).Domain == "military:domain_land"
                && sim.Rules().Units.Carriage(sim, u.Id) == UnitCarriage.Embarked);
        }
        return hashes;
    }
}
