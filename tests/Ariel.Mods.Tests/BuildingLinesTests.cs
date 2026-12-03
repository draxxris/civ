using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>City calculations add each building's lines built once from its definition. With
/// <see cref="Simulation.VerifyWrites"/> on, every city calculation also adds them field by field, the way they were
/// added before, and throws unless both give the same lines in the same order and the same typed vectors. This asks
/// every city of a played game, and of the same game with buildings added that reach every kind of line.</summary>
public sealed class BuildingLinesTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    [Fact]
    public void Built_building_lines_equal_the_field_by_field_lines_in_every_city_of_a_played_game()
    {
        var sim = GameFactory.CreateAi(mods.Content, seed: 5, players: 4, era: "foundation:era_industrial");
        int lines = 0;
        for (int turn = 0; turn < 12; turn++)
        {
            sim.AdvanceTurn();
            if (turn % 4 == 3) lines += CheckEveryCity(sim);
        }
        // Buildings with bonus, vicinity, tech, power, specialist, obsolete, per-building and global lines, so every
        // kind of line meets cities that do and do not have what it needs.
        var special = sim.Content.Get<S.BuildingDef>().All.Where(b => !b.BonusYieldChanges.IsEmpty
            || !b.BonusHappinessChanges.IsEmpty || !b.VicinityBonusYieldChanges.IsEmpty || !b.TechCommerceChanges.IsEmpty
            || !b.TechSpecialistChanges.IsEmpty || !b.TechYieldModifiers.IsEmpty || b.PowerYieldModifiers != default
            || !b.FreeSpecialistCounts.IsEmpty || b.ObsoleteSafeCommerceChanges != default || !b.BuildingHappinessChanges.IsEmpty
            || !b.GlobalBuildingExtraCommerces.IsEmpty || b.AreaHappiness != 0 || b.GlobalYieldModifiers != default)
            .Select(b => b.Id).ToArray();
        Assert.True(special.Length > 50);
        foreach (var (city, i) in sim.State.Cities.Select((c, i) => (c, i)))
            city.Buildings.AddRange(special.Where((_, j) => j % 3 == i % 3 && !city.Buildings.Contains(special[j])));
        int added = CheckEveryCity(sim);
        Assert.True(added > lines / 3, $"{added} lines with the added buildings, {lines} before");
    }

    // Every city's calculation, fresh: outside kernel work nothing is kept, so each source contributes and the
    // building lines are checked against the reference.
    private static int CheckEveryCity(Simulation sim)
    {
        sim.VerifyWrites = true;
        int lines = 0;
        try
        {
            foreach (var city in sim.State.Cities)
                lines += ModifierSink.Collect(ModifierContext.ForCity(sim, city.Owner, city)).Lines.Count;
        }
        finally { sim.VerifyWrites = false; }
        Assert.NotEmpty(sim.State.Cities);
        return lines;
    }
}
