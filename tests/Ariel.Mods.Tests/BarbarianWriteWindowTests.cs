using Ariel.Content;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Barbarian behaviour declares what a plain move writes (<see cref="UnitStateDomains.MoveWrites"/>), as a move
/// command does: a march writes only that, and verification checks it; a fight widens its window to everything; a
/// civilian sent against a city it can never attack stays put. Each runs the system in its declared window inside kernel
/// work, as the turn does.</summary>
public sealed class BarbarianWriteWindowTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    /// <summary>Kernel work around the system, so that write stamps persist; it edits the state directly, so it declares
    /// nothing.</summary>
    private sealed class Script(Action<Simulation> body) : GameCommand
    {
        public override string? Validate(Simulation sim) => null;
        public override void Apply(Simulation sim) => body(sim);
    }

    private static Unit Add(Simulation sim, int owner, int tile, string type = "military:warrior")
    {
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = owner, Type = type, Position = sim.State.Grid.HexOf(new(tile)) };
        sim.State.AddUnit(unit);
        sim.Content.Services.Get<IUnitService>().Single().Initialize(sim, unit.Id);
        return unit;
    }

    /// <summary>A city of player 0 at (9, 3), a barbarian player, and every plot revealed to every team, so that no move
    /// widens by a first reveal.</summary>
    private static (Simulation Sim, int Barbarian, TileId City) World(ContentDb content)
    {
        var sim = GameFactory.Scenario(content);
        int barbarian = GameFactory.EnsureBarbarian(sim);
        var city = sim.State.Grid.TileAt(9, 3);
        sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Name = "Target", Position = sim.State.Grid.HexOf(city), Population = 1 });
        foreach (var plot in sim.State.Plots)
            foreach (var team in sim.State.Teams) plot.Revealed.Add(team.Id);
        sim.VerifyWrites = true;
        return (sim, barbarian, city);
    }

    /// <summary>Run barbarian behaviour in its declared window and return the write stamp before it.</summary>
    internal static long Behave(Simulation sim)
    {
        var system = sim.Content.TurnSystems.Get("barbarians:behavior");
        long stamp = sim.WriteStamp;
        using (sim.OpenWriteWindow(system.WriteDomains, system.Id)) system.Run(sim);
        return stamp;
    }

    internal static void InKernel(Simulation sim, Action<Simulation> body) =>
        Assert.True(sim.TryApply(new Script(body) { Player = 0 }, out var error), error);

    [Fact]
    public void A_march_writes_only_what_a_move_declares()
    {
        var (sim, barbarian, city) = World(mods.Content);
        var raider = Add(sim, barbarian, sim.State.Grid.TileAt(2, 3).Value);
        sim.Rules().Visibility.Recompute(sim);
        ulong moves = sim.Content.StateDomains.Mask(UnitStateDomains.MoveWrites, out bool unknown);
        Assert.False(unknown);
        var start = raider.Position;

        InKernel(sim, s =>
        {
            long stamp = Behave(s);
            Assert.NotEqual(start, raider.Position);
            Assert.True(s.State.Grid.Distance(s.State.Grid.TileAt(raider.Position), city) < s.State.Grid.Distance(s.State.Grid.TileAt(start), city));
            Assert.False(s.WrittenSince(moves, stamp));
        });
    }

    [Fact]
    public void A_fight_widens_the_window_to_everything()
    {
        var (sim, barbarian, _) = World(mods.Content);
        var raider = Add(sim, barbarian, sim.State.Grid.TileAt(2, 3).Value);
        var victim = Add(sim, 0, sim.State.Grid.TileAt(3, 3).Value);
        victim.Health = 5;
        sim.Rules().Visibility.Recompute(sim);

        InKernel(sim, s =>
        {
            long stamp = Behave(s);
            Assert.NotEmpty(s.Rules().Combat.History(s));
            Assert.True(s.WrittenSince(s.Content.StateDomains.AllMask, stamp));
        });
    }

    [Fact]
    public void A_civilian_sent_against_a_city_stays_put_and_writes_nothing_more()
    {
        var (sim, barbarian, city) = World(mods.Content);
        var worker = Add(sim, barbarian, sim.State.Grid.TileAt(7, 3).Value, "military:worker");
        sim.Rules().Visibility.Recompute(sim);
        ulong moves = sim.Content.StateDomains.Mask(UnitStateDomains.MoveWrites, out _);
        var start = worker.Position;
        var hash = sim.ComputeHash();

        InKernel(sim, s =>
        {
            long stamp = Behave(s);
            Assert.False(s.WrittenSince(moves, stamp));
        });

        Assert.Equal(start, worker.Position);
        Assert.Equal(hash, sim.ComputeHash());
        Assert.Null(sim.Rules().Paths.FindPath(sim, worker.Id, sim.State.Grid.HexOf(city), attack: true));
    }
}
