using System.Numerics;
using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class RouteBreaksTests
{
    /// <summary>Every half path of many tiles of straight line, bend and dead end, for a look and its neighbours' look.</summary>
    private static IEnumerable<(RouteTilePlan Plan, RoutePath Path)> Paths(RouteLook look, RouteLook neighbour)
    {
        int[][] shapes = [[0], [0, 3], [0, 2], [1, 4], [2, 5]];
        for (int q = 0; q < 12; q++)
            for (int r = 0; r < 12; r++)
                foreach (var shape in shapes)
                {
                    var plan = Plan(look, neighbour, q, r, shape);
                    foreach (var path in plan.Paths) yield return (plan, path);
                }
    }

    private static RouteTilePlan Plan(RouteLook look, RouteLook neighbour, int q, int r, int[] directions, RouteCity? city = null)
    {
        var links = directions.Order().Select(d =>
        {
            var n = new Hex(q, r).Neighbor(d);
            // Any fixed bend will do, as long as it differs from link to link.
            return new RouteLinkInput(d, neighbour, Centre(n.Q, n.R), MathF.Sin(q * 12.9898f + r * 78.233f + d), MathF.Cos(q * 39.346f + r * 11.135f + d), d < 3);
        }).ToList();
        return RoutePlan.Plan(look, Centre(q, r), links, city);
    }

    private static Vector2 Centre(int q, int r)
    {
        var (x, z) = new Hex(q, r).ToPixel(1);
        return new Vector2((float)x, (float)z);
    }

    [Theory]
    [InlineData(RouteLook.Maglev)]
    [InlineData(RouteLook.Jumplane)]
    public void A_sound_deck_is_whole(RouteLook look) =>
        Assert.All(Paths(look, look), half => Assert.Null(RouteBreaks.Of(half.Plan, half.Path, 0)));

    [Fact]
    public void A_ground_route_has_no_deck_to_lose() =>
        Assert.All(Paths(RouteLook.Railroad, RouteLook.Railroad), half => Assert.Null(RouteBreaks.Of(half.Plan, half.Path, 1)));

    [Theory]
    [InlineData(RouteLook.Maglev)]
    [InlineData(RouteLook.Jumplane)]
    public void Some_worn_half_paths_lose_a_stretch_of_deck_and_some_stay_whole(RouteLook look)
    {
        var breaks = Paths(look, look).Select(half => RouteBreaks.Of(half.Plan, half.Path, 1)).ToList();
        double share = breaks.Count(b => b != null) / (double)breaks.Count;

        Assert.InRange(share, RouteBreaks.Share - 0.15, RouteBreaks.Share + 0.15);
        // Not one notch repeated: the stretches differ in place and length.
        Assert.True(breaks.OfType<RouteBreak>().Select(b => MathF.Round(b.From, 2)).Distinct().Count() > 5);
        Assert.True(breaks.OfType<RouteBreak>().Select(b => MathF.Round(b.Length, 2)).Distinct().Count() > 5);
    }

    [Theory]
    [InlineData(RouteLook.Maglev, RouteLook.Maglev)]
    [InlineData(RouteLook.Jumplane, RouteLook.Maglev)]
    [InlineData(RouteLook.Maglev, RouteLook.Railroad)]
    [InlineData(RouteLook.Jumplane, RouteLook.Road)]
    public void A_lost_stretch_keeps_clear_of_the_edge_the_inner_end_and_the_crossfade(RouteLook look, RouteLook neighbour)
    {
        Assert.Contains(Paths(look, neighbour), half => RouteBreaks.Of(half.Plan, half.Path, 1) != null);
        foreach (var (plan, path) in Paths(look, neighbour))
        {
            if (RouteBreaks.Of(plan, path, 1) is not { } lost) continue;
            Assert.InRange(lost.Length, RouteBreaks.MinLength - 1e-4f, RouteBreaks.MaxLength + 1e-4f);
            Assert.True(lost.From >= RouteBreaks.EdgeMargin - 1e-4f);
            Assert.True(lost.To <= path.Length - RouteBreaks.InnerMargin + 1e-4f);
            Assert.DoesNotContain(path.Samples, s => s.Blend > 0 && s.Along >= lost.From - RouteBreaks.EdgeMargin + 1e-4f);
        }
    }

    [Fact]
    public void The_same_path_always_loses_the_same_stretch()
    {
        var first = Paths(RouteLook.Maglev, RouteLook.Maglev).Select(half => RouteBreaks.Of(half.Plan, half.Path, 1)).ToList();
        var second = Paths(RouteLook.Maglev, RouteLook.Maglev).Select(half => RouteBreaks.Of(half.Plan, half.Path, 1)).ToList();

        Assert.Equal(first, second);
    }

    [Fact]
    public void A_deck_into_a_city_station_and_one_merging_into_a_junction_stay_whole()
    {
        var city = new RouteCity([0.4f, 0.4f, 0.4f, 0.4f, 0.4f, 0.4f]);
        for (int q = 0; q < 12; q++)
            for (int r = 0; r < 12; r++)
            {
                var inCity = Plan(RouteLook.Maglev, RouteLook.Maglev, q, r, [0, 3], city);
                Assert.All(inCity.Paths, path => Assert.Null(RouteBreaks.Of(inCity, path, 1)));
                var junction = Plan(RouteLook.Maglev, RouteLook.Maglev, q, r, [0, 2, 3]);
                var merging = junction.Paths.Where(path => path.End == RouteEnd.Merge).ToList();
                Assert.NotEmpty(merging);
                Assert.All(merging, path => Assert.Null(RouteBreaks.Of(junction, path, 1)));
            }
    }

    /// <summary>At a junction the decks overlap and each is cut where another is nearer (<see cref="RouteJunction"/>). A
    /// lost stretch there would be half covered by the next deck, so none lies within a deck's width of another path.</summary>
    [Theory]
    [InlineData(RouteLook.Maglev, new[] { 0, 2, 3 })]
    [InlineData(RouteLook.Maglev, new[] { 0, 1, 3, 4 })]
    [InlineData(RouteLook.Jumplane, new[] { 0, 2, 4 })]
    [InlineData(RouteLook.Jumplane, new[] { 0, 1, 2, 3, 4, 5 })]
    public void A_lost_stretch_keeps_clear_of_the_other_decks_of_a_junction(RouteLook look, int[] directions)
    {
        int lostStretches = 0;
        for (int q = 0; q < 12; q++)
            for (int r = 0; r < 12; r++)
            {
                var plan = Plan(look, look, q, r, directions);
                foreach (var path in plan.Paths)
                {
                    if (RouteBreaks.Of(plan, path, 1) is not { } lost) continue;
                    lostStretches++;
                    var others = RouteJunction.Others(plan, path);
                    foreach (var s in RouteJunction.Resample(path, 0.02f).Where(s => s.Along >= lost.From && s.Along <= lost.To))
                        Assert.True(RouteJunction.Distance(others, s.Position) >= RouteBreaks.Clearance - 1e-3f,
                            $"tile {q},{r} direction {path.Direction}: {RouteJunction.Distance(others, s.Position)} at {s.Along} of {path.Length}");
                }
            }
        Assert.True(lostStretches > 0);
    }
}
