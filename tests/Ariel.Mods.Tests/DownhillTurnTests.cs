using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class DownhillTurnTests
{
    private const int Tile = 5 * 16 + 5;
    /// <summary>Hills tried: where each one's mound stands on its tile, and so which way it falls, varies with the seed.</summary>
    private const int Seeds = 24;

    /// <summary>The ground round one tile among flat ones, and that tile's centre.</summary>
    private static (TerrainField Field, double X, double Z) Ground(ReliefClass relief, int seed)
    {
        var map = TerrainTestMaps.Uniform(ReliefClass.Flat);
        map.Relief[Tile] = relief;
        var (x, z) = TerrainTestMaps.Centre(map.Grid.HexOf(new TileId(Tile)));
        return (new TerrainField(map, seed), x, z);
    }

    /// <summary>How far the ground falls from behind a model turned by <paramref name="yaw"/> to in front of it.</summary>
    private static double Fall(TerrainField field, double x, double z, float yaw)
    {
        double dx = Math.Sin(yaw), dz = Math.Cos(yaw);
        return field.HeightAt(x - dx * 0.45, z - dz * 0.45) - field.HeightAt(x + dx * 0.65, z + dz * 0.65);
    }

    [Fact]
    public void Level_ground_keeps_the_usual_turn()
    {
        var (field, x, z) = Ground(ReliefClass.Flat, seed: 3);
        Assert.Equal(0.2f, DownhillTurn.Of(field, x, z, 0.2f));
    }

    [Theory]
    [InlineData(-0.5f, DownhillTurn.Least)]
    [InlineData(1f, DownhillTurn.Most)]
    public void An_opening_on_a_hill_turns_only_toward_a_greater_fall_and_stays_in_sight_of_the_camera(float usual, float nearest)
    {
        int turned = 0;
        for (int seed = 1; seed <= Seeds; seed++)
        {
            var (field, x, z) = Ground(ReliefClass.Hills, seed);
            float turn = DownhillTurn.Of(field, x, z, usual);
            Assert.InRange(turn, DownhillTurn.Least, DownhillTurn.Most);
            if (Math.Abs(turn - nearest) < 1e-4f) continue;
            turned++;
            Assert.True(Fall(field, x, z, turn) > Fall(field, x, z, nearest), $"seed {seed} turned to {turn}, up the slope");
        }
        Assert.True(turned > 0, "no hill turned the model");
    }

    [Fact]
    public void A_mirrored_model_turns_as_far_the_other_way()
    {
        var (flat, x, z) = Ground(ReliefClass.Flat, seed: 3);
        Assert.Equal(-DownhillTurn.Most, DownhillTurn.Of(flat, x, z, -1f, mirrored: true));
        for (int seed = 1; seed <= Seeds; seed++)
        {
            var (field, hx, hz) = Ground(ReliefClass.Hills, seed);
            Assert.InRange(DownhillTurn.Of(field, hx, hz, 0f, mirrored: true), -DownhillTurn.Most, -DownhillTurn.Least);
        }
    }
}
