using Ariel.Content;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The hurry and conscription anger decays declare nothing and widen by their anger turns only before they lower
/// a city's, so a turn in which no city of the player has anger stamps nothing, and every kept answer that reads the
/// anger survives it. A turn in which one city has anger stamps its domain alone, and verification checks each window
/// wrote only that. Each runs the step in its declared window inside kernel work, as the turn does.</summary>
public sealed class AngerDecayWriteWindowTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    /// <summary>Kernel work around the step, so that write stamps persist; it edits nothing itself.</summary>
    private sealed class Script(Action<Simulation> body) : GameCommand
    {
        public override string? Validate(Simulation sim) => null;
        public override void Apply(Simulation sim) => body(sim);
    }

    /// <summary>Two cities of player 0, the first with the given anger turns.</summary>
    private (Simulation Sim, City Angry) World(int conscriptAnger, int hurryAnger)
    {
        var sim = GameFactory.Scenario(mods.Content);
        var angry = new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(new(39)), Population = 4 };
        var calm = new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(new(44)), Population = 3 };
        sim.State.AddCity(angry);
        sim.State.AddCity(calm);
        angry.Extensions.Set(sim.Content, new CityRuleState { ConscriptAngerTurns = conscriptAnger });
        angry.Extensions.Set(sim.Content, new EconomyCityState { HurryAngerTurns = hurryAnger });
        calm.Extensions.Set(sim.Content, new CityRuleState());
        calm.Extensions.Set(sim.Content, new EconomyCityState());
        sim.VerifyWrites = true;
        return (sim, angry);
    }

    /// <summary>Run a per-player step for player 0 in its declared window and return the write stamp before it.</summary>
    private static long Run(Simulation sim, string id)
    {
        var system = (IPlayerTurnSystem)sim.Content.TurnSystems.Get(id);
        long stamp = sim.WriteStamp;
        using (sim.OpenWriteWindow(system.WriteDomains, system.Id)) system.Run(sim, 0);
        return stamp;
    }

    private void InKernel(Simulation sim, Action<Simulation> body) =>
        Assert.True(sim.TryApply(new Script(body) { Player = 0 }, out var error), error);

    [Theory]
    [InlineData("economy:anger")]
    [InlineData("cities:conscript_anger")]
    public void A_decay_without_anger_stamps_nothing(string step)
    {
        var (sim, _) = World(conscriptAnger: 0, hurryAnger: 0);
        InKernel(sim, s =>
        {
            long stamp = Run(s, step);
            Assert.False(s.WrittenSince(0, stamp)); // no domain and not the remainder
        });
    }

    [Theory]
    [InlineData("economy:anger", EconomyStateDomains.HurryAnger)]
    [InlineData("cities:conscript_anger", CityStateDomains.ConscriptAnger)]
    public void A_decay_with_anger_stamps_its_anger_turns_alone(string step, string domain)
    {
        var (sim, angry) = World(conscriptAnger: 2, hurryAnger: 2);
        ulong anger = sim.Content.StateDomains.Mask([domain], out bool unknown);
        Assert.False(unknown);
        InKernel(sim, s =>
        {
            long stamp = Run(s, step);
            Assert.True(s.WrittenSince(0, stamp));
            Assert.False(s.WrittenSince(anger, stamp));
        });
        // The step lowered its own anger turns by one and left the other kind's.
        Assert.Equal(3, angry.Extensions.Get<CityRuleState>(sim.Content)!.ConscriptAngerTurns + angry.Extensions.Get<EconomyCityState>(sim.Content)!.HurryAngerTurns);
    }

    [Fact]
    public void A_city_without_the_cities_state_widens_the_conscription_decay_to_everything()
    {
        var (sim, angry) = World(conscriptAnger: 0, hurryAnger: 0);
        angry.Extensions.Remove<CityRuleState>(sim.Content);
        InKernel(sim, s =>
        {
            long stamp = Run(s, "cities:conscript_anger");
            Assert.True(s.WrittenSince(s.Content.StateDomains.AllMask, stamp)); // the remainder
        });
        Assert.NotNull(angry.Extensions.Get<CityRuleState>(sim.Content));
    }
}
