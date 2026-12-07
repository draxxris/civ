using System.Numerics;
using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class FieldPlanTests
{
    private static Vector2 Centre(int q, int r)
    {
        var (x, z) = new Hex(q, r).ToPixel(1);
        return new Vector2((float)x, (float)z);
    }

    private static List<(Vector2 Centre, bool Farmed)> Around(int q, int r, Func<Hex, bool> farmed) =>
        Enumerable.Range(0, 6).Select(d => new Hex(q, r).Neighbor(d)).Select(n => (Centre(n.Q, n.R), farmed(n))).ToList();

    private static IReadOnlyList<FieldPlot> Plots(int q, int r, Func<Hex, bool> farmed, Func<Vector2, bool>? taken = null) =>
        FieldPlan.Plots(Centre(q, r), Around(q, r, farmed), 1, taken ?? (_ => false));

    private static IEnumerable<Vector2> Corners(FieldPlot plot) =>
        new[] { (-1, -1), (1, -1), (1, 1), (-1, 1) }.Select(c => plot.At(c.Item1, c.Item2));

    /// <summary>The tile of a point: the nearest centre among a tile and the six round it.</summary>
    private static Hex TileOf(Vector2 p, int q, int r) =>
        Enumerable.Range(0, 6).Select(d => new Hex(q, r).Neighbor(d)).Prepend(new Hex(q, r)).MinBy(h => Vector2.DistanceSquared(p, Centre(h.Q, h.R)));

    [Fact]
    public void A_lone_farm_fills_most_of_its_tile_with_whole_fields_inside_it()
    {
        for (int q = 0; q < 6; q++)
            for (int r = 0; r < 6; r++)
            {
                var plots = Plots(q, r, _ => false);
                Assert.InRange(plots.Count, 10, 40);
                Assert.All(plots, plot => Assert.All(Corners(plot), corner => Assert.Equal(new Hex(q, r), TileOf(corner, q, r))));
                // Hexes have outer radius 1: an area of about 2.6, of which whole fields inside it can take a good part.
                Assert.True(plots.Sum(p => 4 * p.HalfLength * p.HalfWidth) > 0.7f, $"{q},{r}: {plots.Count} fields");
            }
    }

    [Fact]
    public void Farms_side_by_side_share_one_lattice_and_draw_no_field_twice()
    {
        var mine = Plots(2, 2, h => h == new Hex(3, 2));
        var theirs = Plots(3, 2, h => h == new Hex(2, 2));

        Assert.Empty(mine.Select(p => p.Seed).Intersect(theirs.Select(p => p.Seed)));
        // Fields reach over the shared edge, which a lone farm's never do.
        Assert.Contains(mine.Concat(theirs), plot => Corners(plot).Select(c => TileOf(c, 2, 2)).Distinct().Count() > 1);
        // Both tiles cut their rows the same way: every field has the row depth, and the fields of one row one width.
        Assert.All(mine.Concat(theirs), plot => Assert.Equal(FieldPlan.RowDepth / 2 - FieldPlan.Verge, plot.HalfWidth, 4));
    }

    [Fact]
    public void No_field_lies_on_taken_ground()
    {
        // A road straight through the tile's centre, east to west.
        var centre = Centre(2, 2);
        bool Road(Vector2 p) => MathF.Abs(p.Y - centre.Y) < 0.1f;
        var plots = Plots(2, 2, _ => false, Road);

        Assert.NotEmpty(plots);
        Assert.All(plots, plot => Assert.All(Corners(plot).Append(plot.Centre), p => Assert.False(Road(p))));
        Assert.Contains(plots, plot => plot.Centre.Y < centre.Y);
        Assert.Contains(plots, plot => plot.Centre.Y > centre.Y);
    }

    [Fact]
    public void The_same_tile_always_gets_the_same_fields() =>
        Assert.Equal(Plots(4, 1, _ => false), Plots(4, 1, _ => false));

    [Fact]
    public void Fields_differ_from_tile_to_tile()
    {
        var a = Plots(0, 0, _ => false).Select(p => p.Centre - Centre(0, 0)).ToList();
        var b = Plots(1, 0, _ => false).Select(p => p.Centre - Centre(1, 0)).ToList();

        Assert.DoesNotContain(a, p => b.Any(o => Vector2.Distance(p, o) < 0.01f));
    }
}
