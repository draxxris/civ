using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class CityGridLayoutTests
{
    private static CityPlan Plan(int population, int seed = 42, int roads = 0, Func<double, double, bool>? buildable = null) =>
        CityLayout.Plan(new CityLayoutInput(seed, population, CityStyle.Modern, null, roads, buildable ?? ((_, _) => true)));

    /// <summary>True when a point lies within a grid street (its centre line plus half width).</summary>
    private static bool OnStreet(CityStreet s, double x, double z)
    {
        double dx = s.X1 - s.X0, dz = s.Z1 - s.Z0, length = Math.Sqrt(dx * dx + dz * dz);
        double along = ((x - s.X0) * dx + (z - s.Z0) * dz) / length;
        double across = Math.Abs((x - s.X0) * dz - (z - s.Z0) * dx) / length;
        return along > 0 && along < length && across < CityLayout.GridStreetHalfWidth;
    }

    /// <summary>Each road gets an entry reaching the ground outline along its direction, and no grid street is left on
    /// the line of an entry's street, where the two would draw over each other.</summary>
    [Theory]
    [InlineData(8)]
    [InlineData(20)]
    public void Each_road_enters_at_the_ground_edge_and_no_grid_street_doubles_its_street(int population)
    {
        int roads = 0b110011; // East (along a grid axis) and three across the grid.
        var plan = Plan(population, roads: roads);
        Assert.Equal([0, 1, 4, 5], plan.Entries.Select(e => e.Direction));
        foreach (var entry in plan.Entries)
        {
            var (ux, uz) = entry.Unit;
            Assert.Equal(0, CityWalls.Beyond(plan.Ground, ux * entry.Reach, uz * entry.Reach), 6);
            Assert.DoesNotContain(plan.Streets, s => Math.Abs(ux * s.Z0 - uz * s.X0) < 1e-6 && Math.Abs(ux * s.Z1 - uz * s.X1) < 1e-6
                && s.X0 * ux + s.Z0 * uz > -0.03 && s.X1 * ux + s.Z1 * uz > -0.03);
        }
        // The west half of the axis street through the centre stays: no road runs west.
        Assert.Contains(plan.Streets, s => Math.Abs(s.Z0) < 1e-9 && Math.Abs(s.Z1) < 1e-9 && Math.Min(s.X0, s.X1) < -0.1);
    }

    [Fact]
    public void The_same_seed_gives_the_same_grid()
    {
        var a = Plan(20);
        var b = Plan(20);
        Assert.Equal(a.Lots, b.Lots);
        Assert.Equal(a.Streets, b.Streets);
        Assert.Equal(a.Spaces, b.Spaces);
    }

    [Theory]
    [InlineData(3)]
    [InlineData(8)]
    [InlineData(13)]
    [InlineData(20)]
    public void Buildings_stand_square_to_the_grid_off_every_street_and_open_space(int population)
    {
        var plan = Plan(population);
        Assert.NotEmpty(plan.Lots);
        Assert.NotEmpty(plan.Streets);
        foreach (var lot in plan.Lots)
        {
            Assert.Equal(0, Math.IEEERemainder(lot.Yaw, Math.PI / 2), 9);
            foreach (var (x, z) in lot.Corners().Append((lot.X, lot.Z)))
            {
                Assert.DoesNotContain(plan.Streets, s => OnStreet(s, x, z));
                Assert.DoesNotContain(plan.Spaces, s => Math.Abs(x - s.X) < s.Half && Math.Abs(z - s.Z) < s.Half);
            }
        }
        for (int i = 0; i < plan.Lots.Count; i++)
            for (int j = i + 1; j < plan.Lots.Count; j++)
                Assert.False(CityLayout.Overlaps(plan.Lots[i].Corners(), plan.Lots[j].Corners()));
    }

    [Fact]
    public void A_big_city_opens_a_central_plaza_and_parks()
    {
        var plan = Plan(20);
        var plaza = Assert.Single(plan.Spaces, s => s.Kind == CitySpaceKind.Plaza);
        Assert.True(Math.Abs(plaza.X) < CityLayout.GridPitch && Math.Abs(plaza.Z) < CityLayout.GridPitch, "the plaza is on a central block");
        Assert.Contains(plan.Spaces, s => s.Kind == CitySpaceKind.Park);
        Assert.Empty(Plan(3).Spaces);
    }

    [Fact]
    public void Streets_follow_the_grid_and_stay_on_city_ground()
    {
        foreach (var street in Plan(20).Streets)
        {
            Assert.True(Math.Abs(street.X0 - street.X1) < 1e-9 || Math.Abs(street.Z0 - street.Z1) < 1e-9, "axis aligned");
            Assert.True(CityLayout.HexDistance(street.X0, street.Z0) <= CityLayout.OpenEdge + 0.03);
            Assert.True(CityLayout.HexDistance(street.X1, street.Z1) <= CityLayout.OpenEdge + 0.03);
        }
    }

    [Fact]
    public void A_road_street_still_cuts_through_the_grid()
    {
        // Direction 1 runs at -60 degrees, across the grid.
        var plan = Plan(20, roads: 1 << 1);
        double ux = Math.Cos(-Math.PI / 3), uz = Math.Sin(-Math.PI / 3);
        Assert.DoesNotContain(plan.Lots, l => l.Corners().Any(c =>
            c.X * ux + c.Z * uz > 0 && Math.Abs(c.X * uz - c.Z * ux) < CityLayout.StreetHalfWidth));
        Assert.DoesNotContain(plan.Spaces, s => s.Corners().Any(c =>
            c.X * ux + c.Z * uz > 0 && Math.Abs(c.X * uz - c.Z * ux) < CityLayout.StreetHalfWidth));
    }

    [Fact]
    public void Open_spaces_avoid_unbuildable_ground()
    {
        var plan = Plan(20, buildable: (x, _) => x < 0.2);
        Assert.All(plan.Spaces, s => Assert.All(s.Corners(), c => Assert.True(c.X < 0.2)));
    }
}
