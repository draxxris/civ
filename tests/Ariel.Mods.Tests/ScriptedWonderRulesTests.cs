using Ariel.Client;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Mods.ScriptedWonders;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>P7 payloads are built separately, never copied into the shared test mod directory.</summary>
public sealed class P7ModFixture
{
    // Built on first use: each test class reads only the combinations it exercises, and content is frozen, so a
    // class that never touches a combination must not pay for building it.
    private readonly Lazy<ContentDb> _wonders;
    private readonly Lazy<ContentDb> _revolution;
    private readonly Lazy<ContentDb> _combined;
    public ContentDb Wonders => _wonders.Value;
    public ContentDb Revolution => _revolution.Value;
    public ContentDb Combined => _combined.Value;
    public P7ModFixture()
    {
        var sources = new LoadedMods().Sources;
        _wonders = new(() => ModLoader.Build(sources.Append(Output("ScriptedWonders"))));
        _revolution = new(() => ModLoader.Build(sources.Append(Output("Revolution"))));
        _combined = new(() => ModLoader.Build(sources.Append(Output("ScriptedWonders")).Append(Output("Revolution"))));
    }
    private static ModSource Output(string name)
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        string configuration = dir.Parent!.Name;
        while (dir is not null && !File.Exists(Path.Combine(dir.FullName, "Ariel.slnx"))) dir = dir.Parent;
        return ModLoader.FromDirectory(Path.Combine(dir!.FullName, "src", "Mods", name, "bin", configuration, "net10.0"));
    }
    public static Simulation Scenario(ContentDb content)
    {
        var sim = GameFactory.Scenario(content);
        GameFactory.NeutralPolitics(sim);
        return sim;
    }
    public static City City(Simulation sim, int tile = 40, int owner = 0, int population = 3)
    {
        var city = new City { Id = sim.State.NextCityId++, Owner = owner,
            Position = sim.State.Grid.HexOf(new TileId(tile)), Population = population };
        sim.State.AddCity(city);
        return city;
    }
    public static Unit Unit(Simulation sim, City city, string type = "military:warrior", int? owner = null) =>
        sim.Rules().Units.Create(sim, owner ?? city.Owner, type, city.Position);
}

public sealed class ScriptedWonderTests(P7ModFixture mods) : IClassFixture<P7ModFixture>
{
    private static IScriptedWonderService Service(Simulation sim) => sim.Content.Services.Get<IScriptedWonderService>().Single();
    private static void Complete(Simulation sim, City city, string building)
    {
        city.Buildings.Add(building);
        sim.Events.Publish(new BuildingCompleted(city.Id, building));
    }
    private static void Tick(Simulation sim) => sim.Content.TurnSystems.Get("scripted_wonders:city_turns").Run(sim);

    [Theory]
    [InlineData("foundation:gamespeed_normal", 19)]
    [InlineData("foundation:gamespeed_quick", 14)]
    [InlineData("foundation:gamespeed_marathon", 39)]
    public void Crusade_musters_on_completion_then_only_after_full_speed_scaled_intervals(string speed, int interval)
    {
        var original = P7ModFixture.Scenario(mods.Wonders);
        var settings = original.Settings with { GameSpeed = speed };
        // Settings are immutable; create a normal game at the selected speed, then reuse the controlled map.
        var sim = new Simulation(mods.Wonders, settings);
        sim.State.Map = original.State.Map; sim.State.Plots = original.State.Plots;
        foreach (var player in sim.State.Players) player.StartingPlot = null;
        sim.State.Units.Clear(); sim.State.RebuildIndexes();
        var city = P7ModFixture.City(sim);
        Complete(sim, city, "religion:crusade");
        Assert.Single(sim.State.Units);
        Tick(sim); Tick(sim); // Completion turn and duplicate processing cannot advance the timer.
        Assert.Equal(0, Service(sim).DescribeCity(sim, city.Id).Single().ElapsedTurns);
        for (int i = 1; i < interval; i++) { sim.State.Turn++; Tick(sim); }
        Assert.Single(sim.State.Units);
        sim.State.Turn++; Tick(sim);
        Assert.Equal(2, sim.State.Units.Count);
        Assert.All(sim.State.Units, u =>
        {
            Assert.Equal("military:crusader", u.Type);
            Assert.Equal(city.Position, u.Position); Assert.Equal(city.Owner, u.Owner);
            Assert.True(u.MovesLeft > 0);
        });
        Assert.Equal(0, Service(sim).DescribeCity(sim, city.Id).Single().ElapsedTurns);
        sim.TeamOf(0).Techs.Add("research:liberalism");
        for (int i = 0; i < interval * 2; i++) { sim.State.Turn++; Tick(sim); }
        Assert.Equal(2, sim.State.Units.Count);
        Assert.False(Service(sim).IsActive(sim, city.Id, "religion:crusade"));
    }

    [Fact]
    public void Border_wonder_bars_only_barbarians_from_its_owners_plots()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        var city = P7ModFixture.City(sim);
        Complete(sim, city, "cities:great_wall");
        int barbarian = GameFactory.EnsureBarbarian(sim);
        var grid = sim.State.Grid;
        var movement = sim.Rules().Movement;
        var home = grid.TileAt(city.Position);
        // Any pair of neighbouring plots near the city that a barbarian warrior could walk between while unowned.
        var raider = new Unit { Id = sim.State.NextUnitId++, Owner = barbarian, Position = city.Position, Type = "military:warrior" };
        sim.State.AddUnit(raider);
        TileId from = default, to = default;
        bool found = false;
        foreach (var target in grid.Neighbors(home))
        {
            foreach (var start in grid.Neighbors(target).Where(t => t != home && !sim.State.UnitsAt(grid.HexOf(t)).Any()))
            {
                sim.State.MoveUnit(raider.Id, grid.HexOf(start));
                sim.State.Plots[target.Value].Owner = null;
                if (movement.CanEnter(sim, raider.Id, start, target) is not null) continue;
                (from, to, found) = (start, target, true);
                break;
            }
            if (found) break;
        }
        Assert.True(found);

        sim.State.Plots[to.Value].Owner = city.Owner;
        var wall = Assert.Single(sim.Rules().MovementBarriers, b => b is IScriptedWonderService);
        // How base movement consults a barrier (for every unit's move, never for an attack) is MovementBarrierTests'.
        // The wonder itself decides that only barbarians are barred, so a land unit of another civilization walks into
        // the same plot.
        var foreigner = new Unit { Id = sim.State.NextUnitId++, Owner = 1, Position = grid.HexOf(from), Type = "military:warrior" };
        sim.State.AddUnit(foreigner);
        Assert.True(wall.Blocks(sim, raider.Id, grid.HexOf(to)));
        Assert.False(wall.Blocks(sim, foreigner.Id, grid.HexOf(to)));
        Assert.NotEqual("Movement barred", movement.CanEnter(sim, foreigner.Id, from, to));
    }

    [Fact]
    public void Completion_grants_are_exactly_once_and_empire_buildings_skip_existing_and_foreign_cities()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        var city = P7ModFixture.City(sim);
        var owned = P7ModFixture.City(sim, 43); owned.Buildings.Add("cities:granary");
        var foreign = P7ModFixture.City(sim, 70, 1);
        Complete(sim, city, "cities:terracotta");
        Assert.Equal(3, sim.State.Units.Count);
        Assert.Equal(100, city.Culture);
        Complete(sim, city, "cities:pyramid");
        string granary = sim.Content.Get<S.BuildingDef>("cities:granary").Name;
        Assert.DoesNotContain("cities:granary", city.Buildings);
        Assert.Contains(granary, new GameSession(sim).DescribeCity(city)!.Buildings);
        Assert.Single(owned.Buildings, b => b == "cities:granary");
        Assert.Single(new GameSession(sim).DescribeCity(owned)!.Buildings, b => b == granary);
        Assert.DoesNotContain("cities:granary", foreign.Buildings);
        Assert.DoesNotContain(granary, new GameSession(sim).DescribeCity(foreign)!.Buildings);
        var later = P7ModFixture.City(sim, 80);
        Assert.Contains(granary, new GameSession(sim).DescribeCity(later)!.Buildings);
        Assert.DoesNotContain("cities:granary", later.Buildings);
        Assert.Single(sim.Events.Published.OfType<ScriptedWonderEffectApplied>(), e => e.Effect == "free_building");
        var loaded = SaveGame.Load(mods.Wonders, SaveGame.Save(sim));
        var before = loaded.ComputeHash();
        loaded.Events.Publish(new BuildingCompleted(city.Id, "cities:terracotta"));
        loaded.Events.Publish(new BuildingCompleted(city.Id, "cities:pyramid"));
        Assert.Equal(before, loaded.ComputeHash());
        Assert.Equal(before, sim.ComputeHash());
        var loadedCity = loaded.State.CityById(city.Id);
        loadedCity.Buildings.Remove("cities:pyramid");
        Assert.DoesNotContain(granary, new GameSession(loaded).DescribeCity(loadedCity)!.Buildings);
        Assert.DoesNotContain(granary, new GameSession(loaded).DescribeCity(loaded.State.CityById(later.Id))!.Buildings);
        Assert.Contains(granary, new GameSession(loaded).DescribeCity(loaded.State.CityById(owned.Id))!.Buildings);
    }

    [Fact]
    public void Leonardo_reduces_real_upgrade_prices_and_obsolescence_removes_the_discount()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        var city = P7ModFixture.City(sim);
        var unit = P7ModFixture.Unit(sim, city);
        var service = sim.Rules().Units;
        long full = service.UpgradePrice(sim, unit.Id, "military:swordsman");
        Assert.True(full > 0);
        Complete(sim, city, "cities:leonardo");
        Assert.Equal(full - full * 50 / 100, service.UpgradePrice(sim, unit.Id, "military:swordsman"));
        sim.TeamOf(0).Techs.Add("research:particle_physics");
        Assert.Equal(full, service.UpgradePrice(sim, unit.Id, "military:swordsman"));
    }

    [Fact]
    public void Leonardo_discount_kept_inside_kernel_work_matches_a_fresh_answer_and_is_forgotten_after_it()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        var city = P7ModFixture.City(sim);
        var unit = P7ModFixture.Unit(sim, city);
        var service = sim.Rules().Units;
        long full = service.UpgradePrice(sim, unit.Id, "military:swordsman");
        Complete(sim, city, "cities:leonardo");
        sim.VerifyWrites = true; // A kept answer is computed again and compared.
        using (sim.EnterKernel())
        {
            Assert.Equal(full - full * 50 / 100, service.UpgradePrice(sim, unit.Id, "military:swordsman"));
            Assert.Equal(full - full * 50 / 100, service.UpgradePrice(sim, unit.Id, "military:swordsman"));
        }
        // A host edit between kernel calls is seen: the kept wonder city is forgotten with the span.
        sim.TeamOf(0).Techs.Add("research:particle_physics");
        using (sim.EnterKernel()) Assert.Equal(full, service.UpgradePrice(sim, unit.Id, "military:swordsman"));
    }

    [Fact]
    public void Great_wall_changes_real_combat_strength_only_for_barbarian_land_units_inside_protected_borders()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        var city = P7ModFixture.City(sim);
        var attacker = P7ModFixture.Unit(sim, city, owner: 1);
        GameFactory.MakeBarbarian(sim, 1);
        var defender = P7ModFixture.Unit(sim, city);
        sim.State.MoveUnit(attacker.Id, sim.State.Grid.HexOf(new TileId(41)));
        var combat = sim.Rules().Combat;
        var baseline = combat.Preview(sim, attacker.Id, defender.Id).AttackStrength.Maximum;
        Complete(sim, city, "cities:great_wall");
        Assert.True(combat.Preview(sim, attacker.Id, defender.Id).AttackStrength.Maximum < baseline);
        sim.State.PlotAt(attacker.Position).Owner = 1;
        Assert.Equal(baseline, combat.Preview(sim, attacker.Id, defender.Id).AttackStrength.Maximum);
        sim.State.PlotAt(attacker.Position).Owner = 0;
        sim.TeamOf(0).Techs.Add("research:artillery");
        Assert.Equal(baseline, combat.Preview(sim, attacker.Id, defender.Id).AttackStrength.Maximum);
    }

    [Fact]
    public void Art_of_war_awards_experience_through_actual_combat_and_only_to_the_owner()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        var city = P7ModFixture.City(sim);
        var attacker = P7ModFixture.Unit(sim, city, "military:swordsman");
        var defender = P7ModFixture.Unit(sim, city, owner: 1);
        defender.Health = 1;
        sim.State.MoveUnit(attacker.Id, sim.State.Grid.HexOf(new TileId(41)));
        sim.State.SetWar(0, 1, true);
        var baseline = SaveGame.Load(mods.Wonders, SaveGame.Save(sim));
        Complete(sim, city, "cities:art_of_war");
        var outcome = sim.Rules().Combat.Resolve(sim, attacker.Id, defender.Id);
        var plain = baseline.Content.Rules().Combat.Resolve(baseline, attacker.Id, defender.Id);
        Assert.Equal(CombatOutcome.AttackerWon, outcome.Outcome);
        Assert.Equal(plain.Outcome, outcome.Outcome);
        Assert.Equal(baseline.State.UnitById(attacker.Id).Experience + 2, attacker.Experience);
        Assert.Single(sim.Events.Published.OfType<ScriptedWonderEffectApplied>(), e => e.Effect == "victory_experience");
    }

    [Fact]
    public void Art_of_war_grants_no_experience_when_the_loser_survives()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        var city = P7ModFixture.City(sim);
        var attacker = P7ModFixture.Unit(sim, city, "military:catapult");
        var defender = P7ModFixture.Unit(sim, city, owner: 1);
        sim.State.MoveUnit(attacker.Id, sim.State.Grid.HexOf(new TileId(41)));
        sim.State.SetWar(0, 1, true);
        var combat = sim.Rules().Combat;
        // A siege unit stops at its combat limit instead of killing, so the defender survives. Starting the
        // defender one hit short of that limit means the first hit the attacker lands ends the attack in
        // limited damage, so the attacker has to lose a long run of rounds before it dies instead; the
        // outcome assertion below fails loudly if that ever happens.
        var preview = combat.Preview(sim, attacker.Id, defender.Id);
        int maximum = attacker.Health; // units are created at full health
        defender.Health = maximum - preview.CombatLimit + preview.DamageToDefender - 1;
        // The baseline has no wonder, so any experience difference is the wonder's grant, not the attack's own.
        var baseline = SaveGame.Load(mods.Wonders, SaveGame.Save(sim));
        Complete(sim, city, "cities:art_of_war");
        var outcome = combat.Resolve(sim, attacker.Id, defender.Id);
        var plain = baseline.Content.Rules().Combat.Resolve(baseline, attacker.Id, defender.Id);
        Assert.Equal(CombatOutcome.LimitedDamage, outcome.Outcome);
        Assert.Equal(plain.Outcome, outcome.Outcome);
        Assert.NotNull(sim.State.FindUnit(defender.Id));
        Assert.Equal(maximum - preview.CombatLimit, defender.Health);
        Assert.Equal(baseline.State.UnitById(attacker.Id).Experience, attacker.Experience);
        Assert.DoesNotContain(sim.Events.Published.OfType<ScriptedWonderEffectApplied>(), e => e.Effect == "victory_experience");
    }

    [Fact]
    public void Team_wonders_reach_teammates_but_not_other_teams()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        sim.State.Players.Add(new Player { Id = 2, TeamId = 0, Treasury = 0 });
        sim.State.Teams.Single(t => t.Id == 0).Members.Add(2);
        sim.State.RebuildIndexes();
        var wonderCity = P7ModFixture.City(sim, 40, owner: 2);
        Complete(sim, wonderCity, "cities:art_of_war");
        var teammate = P7ModFixture.Unit(sim, wonderCity, "military:swordsman", owner: 0);
        var fallen = P7ModFixture.Unit(sim, wonderCity, owner: 1);
        sim.State.RemoveUnit(fallen.Id);
        sim.Events.Publish(new CombatResolved(teammate.Id, fallen.Id, teammate.Id));
        Assert.Equal(2, teammate.Experience);

        var rival = P7ModFixture.Unit(sim, wonderCity, "military:swordsman", owner: 1);
        var defeated = P7ModFixture.Unit(sim, wonderCity, owner: 0);
        sim.State.RemoveUnit(defeated.Id);
        sim.Events.Publish(new CombatResolved(rival.Id, defeated.Id, rival.Id));
        Assert.Equal(0, rival.Experience);
    }

    [Fact]
    public void Wonder_finished_while_obsolete_grants_its_completion_once_it_turns_active()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        var city = P7ModFixture.City(sim);
        int units = sim.State.Units.Count;
        sim.TeamOf(0).Techs.Add("research:liberalism"); // Obsoletes King Richard's Crusade, so the wonder is inactive.
        Complete(sim, city, "religion:crusade");
        Tick(sim);
        Assert.Equal(units, sim.State.Units.Count);
        sim.TeamOf(0).Techs.Remove("research:liberalism");
        Tick(sim);
        Assert.Equal(units + 1, sim.State.Units.Count);
        Tick(sim);
        Assert.Equal(units + 1, sim.State.Units.Count);
        Assert.Single(sim.Events.Published.OfType<ScriptedWonderEffectApplied>(), e => e.Effect == "units");
    }

    [Fact]
    public void Mid_interval_save_and_full_turn_replay_preserve_hashes_and_queries_are_pure()
    {
        var sim = P7ModFixture.Scenario(mods.Combined);
        var city = P7ModFixture.City(sim);
        Complete(sim, city, "religion:crusade");
        for (int i = 0; i < 9; i++) sim.AdvanceTurn();
        var before = sim.ComputeHash();
        Assert.True(Service(sim).DescribeCity(sim, city.Id).Single().ElapsedTurns > 0);
        Assert.Equal(before, sim.ComputeHash());
        var peer = SaveGame.Load(mods.Combined, SaveGame.Save(sim));
        Assert.Equal(before, peer.ComputeHash());
        for (int i = 0; i < 25; i++)
        {
            sim.AdvanceTurn(); peer.AdvanceTurn();
            Assert.Equal(sim.ComputeHash(), peer.ComputeHash());
        }
        Assert.True(sim.State.Units.Count(u => u.Type == "military:crusader") >= 2);
    }

    [Fact]
    public void Art_of_war_victory_experience_respects_the_barbarian_cap()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        var city = P7ModFixture.City(sim);
        GameFactory.MakeBarbarian(sim, 1);
        Complete(sim, city, "cities:art_of_war");
        var unit = P7ModFixture.Unit(sim, city, "military:swordsman");
        unit.Experience = 40;
        var fallen = P7ModFixture.Unit(sim, city, owner: 1);
        sim.State.RemoveUnit(fallen.Id);
        sim.Events.Publish(new CombatResolved(unit.Id, fallen.Id, unit.Id, 1));
        Assert.Equal(40, unit.Experience);
        unit.Experience = 39;
        sim.Events.Publish(new CombatResolved(unit.Id, fallen.Id, unit.Id, 1));
        Assert.Equal(40, unit.Experience);
    }

    [Fact]
    public void Great_wall_blocks_barbarian_entry_and_weakens_cross_border_attackers()
    {
        var sim = P7ModFixture.Scenario(mods.Wonders);
        var city = P7ModFixture.City(sim);
        sim.State.PlotAt(city.Position).Owner = 0;
        var target = sim.State.Grid.HexOf(new TileId(41));
        sim.State.PlotAt(target).Owner = 0;
        var outside = new TileId(42);
        sim.State.PlotAt(sim.State.Grid.HexOf(outside)).Owner = null;
        var raider = P7ModFixture.Unit(sim, city, owner: 1);
        GameFactory.MakeBarbarian(sim, 1);
        sim.State.MoveUnit(raider.Id, sim.State.Grid.HexOf(outside));
        sim.State.SetWar(0, 1, true);
        var movement = sim.Rules().Movement;
        var from = sim.State.Grid.TileAt(raider.Position);
        Assert.Null(movement.CanEnter(sim, raider.Id, from, new TileId(41)));
        var defender = P7ModFixture.Unit(sim, city);
        sim.State.MoveUnit(defender.Id, target);
        var combat = sim.Rules().Combat;
        long baseline = combat.Preview(sim, raider.Id, defender.Id).AttackStrength.Maximum;
        Complete(sim, city, "cities:great_wall");
        Assert.NotNull(movement.CanEnter(sim, raider.Id, from, new TileId(41)));
        Assert.True(combat.Preview(sim, raider.Id, defender.Id).AttackStrength.Maximum < baseline);
    }
}
