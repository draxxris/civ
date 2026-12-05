using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class RouteBedTests
{
    private static readonly RouteLook[] GroundLooks =
        [RouteLook.Track, RouteLook.Road, RouteLook.Paved, RouteLook.Highway, RouteLook.Railroad, RouteLook.ElectricRailroad];

    [Fact]
    public void A_bed_is_highest_on_the_centre_line_and_meets_the_ground_by_the_ribbon_edge()
    {
        foreach (var look in GroundLooks)
        {
            float previous = float.MaxValue;
            for (float a = 0; a <= 1.0001f; a += 0.01f)
            {
                float h = RouteBed.Height(look, a);
                Assert.InRange(h, 0, RouteBed.MaxHeight);
                Assert.True(h <= previous + 1e-7f, $"{look} rises outward at {a:F2}");
                Assert.Equal(h, RouteBed.Height(look, -a));
                previous = h;
            }
            Assert.Equal(0, RouteBed.Height(look, 1));
        }
    }

    [Fact]
    public void Railroads_stand_on_a_bank_and_organic_looks_lie_flat()
    {
        Assert.True(RouteBed.Height(RouteLook.Railroad, 0.2f) > 0.005f);
        Assert.Equal(0, RouteBed.Height(RouteLook.Track, 0));
        Assert.Equal(0, RouteBed.Height(RouteLook.Road, 0));
    }

    [Fact]
    public void A_blend_eases_from_one_bed_to_the_other()
    {
        float across = 0.03f;
        Assert.Equal(RouteBed.Height(RouteLook.Railroad, across / RouteLooks.Style(RouteLook.Railroad).Ribbon),
            RouteBed.Height(RouteLook.Railroad, RouteLook.Road, 0, across), 6);
        Assert.Equal(0, RouteBed.Height(RouteLook.Railroad, RouteLook.Road, 1, across), 6);
        float half = RouteBed.Height(RouteLook.Railroad, RouteLook.Road, 0.5f, across);
        Assert.InRange(half, 0.001f, RouteBed.Height(RouteLook.Railroad, RouteLook.Road, 0, across));
    }

    [Fact]
    public void The_flanks_slope_down_away_from_the_centre()
    {
        float ribbon = RouteLooks.Style(RouteLook.Railroad).Ribbon;
        Assert.True(RouteBed.Slope(RouteLook.Railroad, RouteLook.Railroad, 0, 0.6f * ribbon) < -0.01f);
        Assert.Equal(0, RouteBed.Slope(RouteLook.Track, RouteLook.Track, 0, 0.05f), 6);
    }
}
