using Ariel.Content;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Sight kept between recomputes (<c>SightLedger</c>) gives exactly what a recompute from scratch gives. A copy
/// of the game made by saving and loading has no kept sight, so its recompute starts over from the state; each check
/// recomputes both after an edit and compares their hashes, which cover visible teams, reveals and plot memories.
/// Verification (<see cref="Simulation.VerifyWrites"/>) also tests every recompute against sight computed from the state
/// itself, and every memory left as it was against a fresh capture.</summary>
public sealed class IncrementalSightTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private static IVisibilityService Sight(Simulation sim) => sim.Rules().Visibility;

    private Simulation Scenario()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.VerifyWrites = true;
        Sight(sim).Recompute(sim);
        return sim;
    }

    private static Unit Add(Simulation sim, int owner, int tile, string type = "military:warrior")
    {
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = owner, Type = type, Position = sim.State.Grid.HexOf(new(tile)) };
        sim.State.AddUnit(unit);
        sim.Content.Services.Get<IUnitService>().Single().Initialize(sim, unit.Id);
        return unit;
    }

    /// <summary>Recompute the game and a loaded copy of it, whose sight starts over, and require the same state.</summary>
    private static void Matches(Simulation sim)
    {
        var scratch = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        Sight(scratch).Recompute(scratch);
        Sight(sim).Recompute(sim);
        Assert.Equal(scratch.ComputeHash(), sim.ComputeHash());
    }

    [Fact]
    public void Kept_sight_follows_units_cities_terrain_techs_and_host_edits_as_a_fresh_recompute_does()
    {
        var sim = Scenario();
        var grid = sim.State.Grid;
        var plots = sim.State.Plots;
        var first = Add(sim, 0, 40);
        var second = Add(sim, 0, 40);
        var other = Add(sim, 1, 46);
        Matches(sim);

        // A move leaves one observer and reaches another; a stacked unit keeps the first one standing.
        foreach (int tile in new[] { 41, 42, 54, 66 })
        {
            sim.State.MoveUnit(first.Id, grid.HexOf(new(tile)));
            Matches(sim);
        }
        sim.State.MoveUnit(second.Id, grid.HexOf(new(66)));
        Matches(sim);

        // Sight from a promotion, from the air, and none from the dead or the removed.
        first.Promotions.Add(sim.Content.Get<Content.Schema.PromotionDef>().All.First(p => p.VisibilityChange == 1).Id);
        Matches(sim);
        var plane = Add(sim, 1, 20, sim.Content.Get<Content.Schema.UnitDef>().All
            .First(u => u.Domain == "military:domain_air" && !u.NoRevealMap).Id);
        Matches(sim);
        other.Health = 0;
        Matches(sim);
        sim.State.RemoveUnit(plane.Id);
        Matches(sim);

        // Terrain, relief and features near an observer change what it sees through.
        plots[67].Feature = "world:forest";
        Matches(sim);
        plots[55].Height = Levels.Peak; plots[55].Kind = PlotKind.Peak;
        Matches(sim);
        plots[67].Feature = null;
        plots[66].Height = Levels.Hills; plots[66].Kind = PlotKind.Hills;
        Matches(sim);

        // Water sight follows the team's technology, both ways.
        foreach (int tile in new[] { 30, 31, 32, 33, 43, 44, 45 }) { plots[tile].Terrain = "world:coast"; plots[tile].Height = Levels.ShallowWater; }
        var galley = Add(sim, 1, 31, "military:galley");
        Matches(sim);
        sim.TeamOf(1).Techs.Add("research:optics");
        Matches(sim);
        sim.TeamOf(1).Techs.Remove("research:optics");
        Matches(sim);

        // Cities found, change hands and fall; reconnaissance comes and goes.
        var city = new City { Id = sim.State.NextCityId++, Owner = 1, Position = grid.HexOf(new(8)), Name = "Harbour", Population = 2 };
        sim.State.AddCity(city);
        Matches(sim);
        sim.State.RemoveCity(city.Id);
        var captured = new City { Id = city.Id, Owner = 0, Position = city.Position, Name = city.Name, Population = 1 };
        sim.State.AddCity(captured);
        Matches(sim);
        sim.State.RemoveCity(captured.Id);
        Matches(sim);
        var military = sim.State.Extensions.Get<MilitaryGameState>(sim.Content) ?? new MilitaryGameState();
        sim.State.Extensions.Set(sim.Content, military);
        military.ReconSights.Add(new ReconSight(1, grid.HexOf(new(88)), 2));
        Matches(sim);
        military.ReconSights.Clear();
        Matches(sim);

        // A host that edits sight or reveals directly: the kept sight starts over, or reveals the plot again.
        plots[0].Visible.Add(0);
        Matches(sim);
        int seen = Enumerable.Range(0, plots.Length).First(i => plots[i].Visible.Contains(1));
        plots[seen].Revealed.Remove(1);
        Matches(sim);
        Assert.Contains(1, plots[seen].Revealed);
        sim.State.MoveUnit(galley.Id, grid.HexOf(new(44)));
        Matches(sim);
    }

    /// <summary>Kernel work that writes nothing but declares cities' growth, as a turn step that grows a city does.</summary>
    private sealed class Grow(int city) : GameCommand
    {
        public override IReadOnlyList<string>? WriteDomains => [CityStateDomains.Growth];
        public override string? Validate(Simulation sim) => null;
        public override void Apply(Simulation sim) => sim.State.FindCity(city)!.Population++;
    }

    /// <summary>Kernel work that declares sight and leaves a team's memory of a plot it sees stale, which only sight
    /// itself may write, and only with what the team sees.</summary>
    private sealed class Forget(int tile, int team) : GameCommand
    {
        public override IReadOnlyList<string>? WriteDomains => UnitStateDomains.UnitsAndSight;
        public override string? Validate(Simulation sim) => null;
        public override void Apply(Simulation sim)
        {
            var memories = sim.State.Plots[tile].RevealedSnapshots;
            memories[team] = memories[team] with { Route = "world:route_road" };
        }
    }

    /// <summary>Kernel work that declares sight and takes a plot's sight from a team, which only a recompute may write.</summary>
    private sealed class Blind(int tile, int team) : GameCommand
    {
        public override IReadOnlyList<string>? WriteDomains => UnitStateDomains.UnitsAndSight;
        public override string? Validate(Simulation sim) => null;
        public override void Apply(Simulation sim) => sim.State.Plots[tile].Visible.Remove(team);
    }

    /// <summary>Kernel work that declares nothing, as a rule that reshapes the land does, and raises a plot to a peak.</summary>
    private sealed class Raise(int tile) : GameCommand
    {
        public override string? Validate(Simulation sim) => null;
        public override void Apply(Simulation sim) { sim.State.Plots[tile].Height = Levels.Peak; sim.State.Plots[tile].Kind = PlotKind.Peak; }
    }

    // Between two recomputes in kernel work with only declared writes of other domains, the ledger leaves out its plot by
    // plot check. An undeclared write, such as a peak raised, still makes it check and see the change; verification runs
    // the check anyway and catches sight changed under a declaration.
    [Fact]
    public void Kept_sight_checks_its_plots_after_undeclared_writes_and_verification_catches_sight_written_under_a_declaration()
    {
        var sim = Scenario();
        var unit = Add(sim, 0, 40);
        Sight(sim).Recompute(sim);
        using (sim.EnterKernel())
        {
            Assert.True(Move(sim, unit, 41));
            Assert.True(sim.TryApply(new Raise(53), out _));
            Assert.True(Move(sim, unit, 40));
            Assert.True(Move(sim, unit, 41));
        }
        Matches(sim);

        using (sim.EnterKernel())
        {
            Assert.True(Move(sim, unit, 40));
            Assert.Contains(0, sim.State.Plots[41].Visible);
            Assert.True(sim.TryApply(new Blind(41, 0), out _));
            Assert.Throws<InvalidOperationException>(() => Move(sim, unit, 41));
        }
    }

    private static bool Move(Simulation sim, Unit unit, int tile)
    {
        unit.MovesLeft = 300;
        return sim.TryApply(new MoveUnitPathCommand { Player = unit.Owner, Unit = unit.Id, Path = [sim.State.Grid.HexOf(new(tile))] }, out _);
    }

    // The ledger remembers the unit at each index of the unit list and the observer it was noted under. A unit removed
    // takes its observer with it; put back at the same index and on the same plot, it must be noted afresh, not marked
    // seen under an observer the ledger no longer holds. Another unit at that index, or the same one dead or moved, too.
    [Fact]
    public void Kept_sight_notes_a_unit_put_back_at_its_old_index_as_a_fresh_recompute_does()
    {
        var sim = Scenario();
        var grid = sim.State.Grid;
        Add(sim, 0, 40);
        var last = Add(sim, 0, 66);
        Matches(sim);
        sim.State.RemoveUnit(last.Id);
        Matches(sim);
        sim.State.AddUnit(last);
        Matches(sim);
        Assert.Contains(0, sim.State.Plots[66].Visible);
        sim.State.RemoveUnit(last.Id);
        var other = Add(sim, 1, 66);
        Matches(sim);
        other.Health = 0;
        Matches(sim);
        other.Health = 100;
        sim.State.MoveUnit(other.Id, grid.HexOf(new(54)));
        Matches(sim);
    }

    [Fact]
    public void Moves_capture_memories_again_only_after_a_write_they_record_and_verification_catches_a_stale_one()
    {
        var sim = Scenario();
        var grid = sim.State.Grid;
        var city = new City { Id = sim.State.NextCityId++, Owner = 1, Position = grid.HexOf(new(42)), Name = "Hill Fort", Population = 3 };
        sim.State.AddCity(city);
        var unit = Add(sim, 0, 40);
        Sight(sim).Recompute(sim);
        // Kernel work around the commands with no window open, so that write stamps persist between them, as in an AI turn.
        using (sim.EnterKernel())
        {
            Assert.True(Move(sim, unit, 41));
            // The city grows inside a window that declares growth, which memories record: the next move captures the
            // city plot again, as a recompute from scratch would.
            Assert.True(sim.TryApply(new Grow(city.Id), out _));
            Assert.True(Move(sim, unit, 40));
            Assert.Equal(4, sim.State.Plots[42].RevealedSnapshots[0].City!.Population);
            Assert.True(Move(sim, unit, 41));
        }
        Matches(sim);

        // A memory made stale under a declaration that memories do not read is caught at the next move.
        using (sim.EnterKernel())
        {
            Assert.True(Move(sim, unit, 40));
            Assert.True(Move(sim, unit, 41));
            Assert.Contains(0, sim.State.Plots[42].Visible);
            Assert.True(sim.TryApply(new Forget(42, 0), out _));
            Assert.Throws<InvalidOperationException>(() => Move(sim, unit, 40));
        }
    }

    [Fact]
    [Trait("Category", "Verify")]
    public void Ai_turns_keep_sight_and_contacts_as_a_recompute_would_and_play_as_without_verification()
    {
        var verified = GameFactory.CreateAi(mods.Content, seed: 9); verified.VerifyWrites = true;
        var plain = GameFactory.CreateAi(mods.Content, seed: 9);
        for (int turn = 0; turn < 8; turn++)
        {
            // Verification throws when kept sight, a memory left alone or a kept contact scan differs from a fresh one.
            verified.AdvanceTurn(); plain.AdvanceTurn();
            Assert.Equal(plain.ComputeHash(), verified.ComputeHash());
        }
    }
}
