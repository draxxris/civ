using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Verifies the four-tier dedicated medic unit line (Shaman -> Medicus -> Field Surgeon -> Ambulance):
/// healing aura math, cumulative upgrade equivalence, zero-strength destruction when caught alone, and AI
/// role/support behavior.</summary>
public sealed class MedicUnitTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private readonly ContentDb _content = mods.Content;

    private Simulation CreateFlatLand(int width = 12, int height = 8)
    {
        var spec = new MapSpec(width, height, false);
        var plots = Enumerable.Range(0, spec.Width * spec.Height).Select(_ => new Plot { Terrain = "world:grass", AreaId = 1 }).ToArray();
        var sim = Simulation.CreateScenario(_content, GameFactory.Settings(1, []), spec, plots, _ => { });
        foreach (var t in sim.State.Grid.Tiles)
        {
            var p = sim.State.Plots[t.Value];
            p.Terrain = "world:grass";
            p.AreaId = 1;
            p.Revealed.Add(0);
            p.Visible.Add(0);
            p.Revealed.Add(1);
            p.Visible.Add(1);
        }
        return sim;
    }

    [Theory]
    [InlineData("military:shaman", 1, 10, 0)]
    [InlineData("military:medicus", 1, 15, 5)]
    [InlineData("military:field_surgeon", 2, 20, 10)]
    [InlineData("military:ambulance", 3, 25, 15)]
    public void DedicatedMedic_ProvidesExpectedSameAndAdjacentTileHealRates(string medicType, int expectedMoves, int expectedSameBonus, int expectedAdjBonus)
    {
        var def = _content.Get<UnitDef>(medicType);
        Assert.Equal(0, def.Strength);
        Assert.Null(def.Capture);
        Assert.Equal(expectedMoves, def.Moves);

        var sim = CreateFlatLand();
        var grid = sim.State.Grid;
        var pos = grid.HexOf(grid.TileAt(4, 4));
        var adjPos = grid.HexOf(grid.TileAt(5, 4));

        var sameWarrior = sim.Rules().Units.Create(sim, 0, "military:warrior", pos);
        sameWarrior.Health = 50;
        var adjWarrior = sim.Rules().Units.Create(sim, 0, "military:warrior", adjPos);
        adjWarrior.Health = 50;

        int baseSame = sim.Rules().Units.HealRate(sim, sameWarrior.Id);
        int baseAdj = sim.Rules().Units.HealRate(sim, adjWarrior.Id);

        sim.Rules().Units.Create(sim, 0, medicType, pos);

        Assert.Equal(baseSame + expectedSameBonus, sim.Rules().Units.HealRate(sim, sameWarrior.Id));
        Assert.Equal(baseAdj + expectedAdjBonus, sim.Rules().Units.HealRate(sim, adjWarrior.Id));
    }

    [Fact]
    public void UpgradingShamanThroughAmbulance_MatchesFreshlyTrainedHealRates()
    {
        var sim = CreateFlatLand();
        var grid = sim.State.Grid;
        var cityHex = grid.HexOf(grid.TileAt(4, 4));
        var adjHex = grid.HexOf(grid.TileAt(5, 4));
        var city = new City { Id = sim.State.NextCityId++, Owner = 0, Population = 4, Position = cityHex };
        city.Buildings.Add("cities:palace");
        sim.State.AddCity(city);
        sim.State.PlotAt(cityHex).Owner = 0;

        var team = sim.TeamOf(0);
        team.Techs.Add("research:naturopathy");
        sim.State.PlayerById(0).Treasury = 100_000;

        var sameWarrior = sim.Rules().Units.Create(sim, 0, "military:warrior", cityHex);
        sameWarrior.Health = 50;
        var adjWarrior = sim.Rules().Units.Create(sim, 0, "military:warrior", adjHex);
        adjWarrior.Health = 50;
        int baseSame = sim.Rules().Units.HealRate(sim, sameWarrior.Id);
        int baseAdj = sim.Rules().Units.HealRate(sim, adjWarrior.Id);

        var medic = sim.Rules().Units.Create(sim, 0, "military:shaman", cityHex);
        foreach (var (tech, target, expectedSame, expectedAdj) in new[]
        {
            ("research:anatomy", "military:medicus", 15, 5),
            ("research:medicine", "military:field_surgeon", 20, 10),
            ("research:modern_health_care", "military:ambulance", 25, 15),
        })
        {
            team.Techs.Add(tech);
            medic.MovesLeft = 100;
            Assert.True(sim.TryApply(new UpgradeUnitCommand { Player = 0, Unit = medic.Id, Target = target }, out var err), err);
            medic = sim.State.FindUnit(medic.Id)!;
            Assert.Equal(target, medic.Type);
            Assert.Equal(baseSame + expectedSame, sim.Rules().Units.HealRate(sim, sameWarrior.Id));
            Assert.Equal(baseAdj + expectedAdj, sim.Rules().Units.HealRate(sim, adjWarrior.Id));
        }
    }

    [Fact]
    public void UnescortedMedic_IsDestroyedNotCapturedByEnemy()
    {
        var sim = CreateFlatLand();
        var grid = sim.State.Grid;
        var medicHex = grid.HexOf(grid.TileAt(5, 4));
        var enemyHex = grid.HexOf(grid.TileAt(4, 4));

        sim.State.TeamById(0).Wars.Add(1);
        sim.State.TeamById(1).Wars.Add(0);

        var medic = sim.Rules().Units.Create(sim, 0, "military:shaman", medicHex);
        var attacker = sim.Rules().Units.Create(sim, 1, "military:warrior", enemyHex);

        Assert.True(sim.TryApply(new MoveUnitPathCommand { Player = 1, Unit = attacker.Id, Path = [sim.State.Grid.TileAt(medicHex)] }, out var error), error);
        Assert.Null(sim.State.FindUnit(medic.Id));
        Assert.DoesNotContain(sim.State.Units, u => u.Owner == 1 && u.Type == "military:shaman");
    }

    [Fact]
    public void AiMovesDedicatedMedic_ToAccompanyWoundedSoldierStack()
    {
        var sim = CreateFlatLand();
        var grid = sim.State.Grid;
        var cityHex = grid.HexOf(grid.TileAt(2, 4));
        var woundedHex = grid.HexOf(grid.TileAt(4, 4));

        var city = new City { Id = sim.State.NextCityId++, Owner = 0, Population = 4, Position = cityHex };
        city.Buildings.Add("cities:palace");
        sim.State.AddCity(city);
        sim.State.PlotAt(cityHex).Owner = 0;

        var medic = sim.Rules().Units.Create(sim, 0, "military:field_surgeon", cityHex);
        var wounded = sim.Rules().Units.Create(sim, 0, "military:warrior", woundedHex);
        wounded.Health = 55;
        // Garrison so the city doesn't pull the wounded warrior back as a defender.
        sim.Rules().Units.Create(sim, 0, "military:warrior", cityHex);
        sim.Rules().Units.Create(sim, 0, "military:warrior", cityHex);

        sim.Content.PlayerAIs.Get("ai:standard").Decide(sim, 0).ToArray();

        var updatedMedic = sim.State.FindUnit(medic.Id)!;
        Assert.True(grid.Distance(updatedMedic.Position, woundedHex) < grid.Distance(cityHex, woundedHex),
            $"Expected Field Surgeon to move toward wounded soldier at {woundedHex}, but it is at {updatedMedic.Position}.");
    }
}
