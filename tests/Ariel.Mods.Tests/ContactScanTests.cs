using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The kept contact scan visits only tiles where a contact may have become possible since its last scan, and
/// meets exactly the teams a full scan would: a unit that arrives next to another team's unit, a border that grows next
/// to a unit, and a plot a team newly sees through reconnaissance each make a contact on the scan after. Verification
/// (<see cref="Simulation.VerifyWrites"/>) follows each kept scan with a full one that must find nothing left to meet.</summary>
public sealed class ContactScanTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private static Unit Add(Simulation sim, int owner, int tile)
    {
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = owner, Type = "military:warrior", Position = sim.State.Grid.HexOf(new(tile)) };
        sim.State.AddUnit(unit);
        return unit;
    }

    private Simulation Scenario()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.VerifyWrites = true;
        foreach (var plot in sim.State.Plots) plot.Owner = null;
        return sim;
    }

    private static bool Met(Simulation sim) => sim.Rules().Relations.HasMet(sim, sim.TeamOf(0).Id, sim.TeamOf(1).Id);

    /// <summary>Recompute sight and scan for contacts in the game and in a loaded copy, whose scan has nothing to compare
    /// with and visits every tile; both must meet the same teams.</summary>
    private static void Scan(Simulation sim)
    {
        sim.Rules().Visibility.Recompute(sim);
        var scratch = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        scratch.Rules().Relations.DiscoverContacts(scratch);
        sim.Rules().Relations.DiscoverContacts(sim);
        Assert.Equal(Met(scratch), Met(sim));
        Assert.Equal(scratch.ComputeHash(), sim.ComputeHash());
    }

    [Theory]
    [InlineData("unit")]
    [InlineData("border")]
    [InlineData("sight")]
    public void A_kept_scan_meets_on_the_tiles_that_changed_as_a_full_scan_does(string arrival)
    {
        var sim = Scenario();
        var grid = sim.State.Grid;
        var mover = Add(sim, 0, 13);
        var other = Add(sim, 1, 19);
        Scan(sim);
        Assert.False(Met(sim));
        sim.State.MoveUnit(mover.Id, grid.HexOf(new(14)));
        Scan(sim);
        Assert.False(Met(sim));

        switch (arrival)
        {
            case "unit":
                sim.State.MoveUnit(mover.Id, grid.HexOf(new(18)));
                break;
            case "border":
                // Team 0's border reaches the tile next to team 1's unit, which neither side's units see.
                sim.State.Plots[20].Owner = 0;
                break;
            case "sight":
                // Reconnaissance shows team 0 the tile of team 1's unit, far from its own.
                var military = sim.State.Extensions.Get<MilitaryGameState>(sim.Content) ?? new MilitaryGameState();
                sim.State.Extensions.Set(sim.Content, military);
                military.ReconSights.Add(new ReconSight(sim.TeamOf(0).Id, grid.HexOf(new(19)), 1));
                break;
        }
        Scan(sim);
        Assert.True(Met(sim));
    }
}
