using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class DugInTests
{
    private const double HalfWidth = 0.2, Opening = 0.3, Full = 0.5;

    /// <summary>A block of rock as high as <see cref="Full"/> behind an opening, and low rock beside it.</summary>
    private static DugIn Mound()
    {
        var points = new List<(double, double, double)>();
        for (double x = -0.9; x <= 0.91; x += 0.05)
            for (double z = -0.6; z <= 0.05; z += 0.05) points.Add((x, Math.Abs(x) < 0.45 ? Full : 0.1, z));
        return new DugIn(points, HalfWidth, Opening);
    }

    [Fact]
    public void Level_ground_leaves_the_mound_as_it_is()
    {
        Assert.Equal(0, DugIn.Hill((x, z) => 0.02 * Math.Sin(9 * z), 1, 2, (0, 1)));
        Assert.Equal((Full, 1.0), Mound().Settle(0, Full, -0.4, 0, hill: 0));
    }

    [Fact]
    public void On_a_hill_the_rock_still_covers_the_opening_and_what_frames_it_stays()
    {
        var mound = Mound();
        Assert.InRange(mound.Settle(0, Full, 0, 0, hill: 1).Y, Opening, Opening + 0.1 * Full);
        Assert.Equal(Opening, mound.Settle(0, Opening, 0, 0, hill: 1).Y, 6);
        Assert.Equal(0.1, mound.Settle(0.1, 0.1, 0, 0, hill: 1).Y, 6);
    }

    [Fact]
    public void Behind_the_opening_the_rock_goes_down_whole_until_it_stands_a_little_out_of_the_hill()
    {
        var mound = Mound();
        const double Over = 0.2;
        var top = mound.Settle(0, Full, -0.4, Over, hill: 1);
        Assert.Equal(Over + DugIn.Proud * Full, top.Y, 6);
        Assert.Equal(1, top.Pressed);
        Assert.Equal(0.1, top.Y - mound.Settle(0, Full - 0.1, -0.4, Over, hill: 1).Y, 6);
    }

    [Fact]
    public void Nothing_that_stood_on_the_ground_is_let_down_out_of_sight_where_the_hill_does_not_rise()
    {
        var mound = Mound();
        Assert.True(mound.Settle(0, 0.1, -0.4, 0, hill: 1).Y > 0);
        Assert.Equal(-0.1, mound.Settle(0, -0.1, -0.4, 0, hill: 1).Y);
        Assert.Equal(0.1, mound.Settle(0.8, 0.1, -0.2, 0, hill: 1).Y, 6);
    }

    [Fact]
    public void On_hills_a_model_stands_a_little_down_the_slope_and_its_opening_lies_lower()
    {
        const int Tile = 5 * 16 + 5;
        for (int seed = 1; seed <= 24; seed++)
        {
            var map = TerrainTestMaps.Uniform(ReliefClass.Flat);
            var (x, z) = TerrainTestMaps.Centre(map.Grid.HexOf(new TileId(Tile)));
            Assert.Equal(0, DownhillTurn.Down(new TerrainField(map, seed), x, z, 0.1f));
            map.Relief[Tile] = ReliefClass.Hills;
            var field = new TerrainField(map, seed);
            float yaw = DownhillTurn.Of(field, x, z, 0.1f);
            double down = DownhillTurn.Down(field, x, z, yaw);
            Assert.InRange(down, 0, DownhillTurn.Furthest);
            double At(double far) => field.HeightAt(x + Math.Sin(yaw) * far, z + Math.Cos(yaw) * far);
            if (down > 0) Assert.True(At(0.38 + down) < At(0.38), $"seed {seed} moved up the slope");
        }
    }
}
