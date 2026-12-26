using System.Numerics;
using Ariel.Client.Terrain;
using Ariel.Content;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>A worked tile that roads run through: where its buildings, its crop and its fields go, for every set of
/// neighbours the roads may lead to.</summary>
public sealed class RoadsideLayoutTests
{
    private static readonly Vector2 Centre = At(new Hex(3, 2));
    private static readonly CropRows Ridges = new(0.25f, 0.21f, true), Trellis = new(0.3f, 0.27f, true, 0.15f),
        Bushes = new(0.31f, 0.28f, false), Trees = new(0.5f, 0.5f, false, 0.25f);
    /// <summary>A cottage at the back left with a cart beside it, and a mansion, on the ground they usually cover.</summary>
    private static readonly GroundBox Cottage = Box(-0.27f, -0.4f, 0.3f, 0.18f, 0.12f), Cart = Box(0.16f, -0.45f, -0.2f, 0.17f, 0.1f),
        Mansion = Box(-0.12f, -0.48f, 0, 0.29f, 0.235f);

    /// <summary>How many neighbours the roads of a tile lead to.</summary>
    public static TheoryData<int> Connections => [0, 1, 2, 3, 4, 5, 6];

    private static Vector2 At(Hex hex)
    {
        var (x, z) = hex.ToPixel(1);
        return new Vector2((float)x, (float)z);
    }

    private static GroundBox Box(float x, float z, float turn, float halfX, float halfZ) =>
        new(Centre + new Vector2(x, z), new Vector2(MathF.Cos(turn), MathF.Sin(turn)), new Vector2(halfX, halfZ));

    private static RouteTilePlan Roads(RouteLook look, float swerve, params int[] directions) => RoutePlan.Plan(look, Centre,
        directions.Select(d => new RouteLinkInput(d, look, At(new Hex(3, 2).Neighbor(d)), swerve * (d % 2 == 0 ? 1 : -1), -swerve, d < 3)).ToArray());

    /// <summary>Every set of so many directions, with some of the ways the roads may swerve.</summary>
    private static IEnumerable<(string Name, RouteTilePlan Plan)> All(int connections) =>
        from set in Enumerable.Range(0, 64)
        let directions = Enumerable.Range(0, 6).Where(d => (set >> d & 1) != 0).ToArray()
        where directions.Length == connections
        from look in new[] { RouteLook.Road, RouteLook.Paved, RouteLook.Railroad }
        from swerve in new[] { -1f, 0f, 0.7f }
        select ($"{look} [{string.Join(",", directions)}] swerving {swerve}", Roads(look, swerve, directions));

    /// <summary>The half width kept clear about the middle of a route, less than what the ground is told is taken by the
    /// error its raster may make.</summary>
    private static float Clear(RouteTilePlan plan)
    {
        var style = RouteLooks.Style(plan.Look);
        return (style.Ribbon + style.Surface) / 2;
    }

    private static float FromRoad(RouteTilePlan plan, Vector2 p) => plan.Paths.Count == 0 ? Vector2.Distance(plan.Centre, p)
        : plan.Paths.Min(path => RouteJunction.Distance(path.Samples.Select(s => s.Position).ToArray(), p));

    private static TileGround Ground(RouteTilePlan plan) =>
        new(plan, new Vector2(MathF.Cos(0.2f), MathF.Sin(0.2f)), p => FromRoad(plan, p) < Clear(plan) + TileGround.Error);

    private static bool InTile(Vector2 p) => Enumerable.Range(0, 6).All(k =>
        Vector2.Dot(p - Centre, new Vector2(MathF.Cos(k * MathF.PI / 3), MathF.Sin(k * MathF.PI / 3))) <= MathF.Sqrt(3) / 2);

    private static IEnumerable<Vector2> Inside(GroundBox box) =>
        from i in Enumerable.Range(-5, 11) from j in Enumerable.Range(-5, 11) select box.At(i / 5f, j / 5f);

    private static void AssertClear(string name, RouteTilePlan plan, IEnumerable<Vector2> points) => Assert.All(points, p =>
    {
        Assert.True(InTile(p), $"{name}: {p - Centre} is outside the tile");
        Assert.True(FromRoad(plan, p) >= Clear(plan), $"{name}: {p - Centre} is on the road");
    });

    [Theory]
    [MemberData(nameof(Connections))]
    public void Buildings_stand_whole_beside_the_roads_and_apart(int connections)
    {
        foreach (var (name, plan) in All(connections))
            foreach (var usual in new[] { new[] { Cottage, Cart }, [Mansion] })
            {
                var places = YardPlan.Places(Ground(plan), usual);
                Assert.True(places[0] != null, $"{name}: no room for the main building");
                foreach (var place in places)
                {
                    if (place is not { } box) continue;
                    AssertClear(name, plan, Inside(box));
                    // The front still faces the camera.
                    Assert.True(box.Along.X > 0.85f, $"{name}: turned to {box.Along}");
                }
                if (places.Count > 1 && places[1] is { } cart) Assert.False(cart.Overlaps(places[0]!.Value), name);
                if (connections <= 4) Assert.True(places.All(p => p != null), $"{name}: no room for the cart");
            }
    }

    private static ClearedUnit Unit(params GroundBox[] parts) =>
        new(LinkedParts.Around(parts), parts.SelectMany(RoadClearing.PointsOf).ToArray());

    [Theory]
    [MemberData(nameof(Connections))]
    public void Only_what_a_road_covers_moves_clear_of_it_and_of_the_rest(int connections)
    {
        ClearedUnit[] units = [Unit(Box(-0.35f, -0.3f, 0.2f, 0.11f, 0.1f), Box(-0.12f, -0.34f, 0.1f, 0.1f, 0.04f)), Unit(Box(0.3f, 0.3f, 0, 0.1f, 0.08f))];
        foreach (var (name, plan) in All(connections))
        {
            bool OnRoad(Vector2 p) => FromRoad(plan, p) < Clear(plan);
            var cleared = RoadClearing.Cleared(Ground(plan), OnRoad, units);
            for (int unit = 0; unit < units.Length; unit++)
            {
                if (cleared?[unit] is not { } to) continue;
                Assert.Contains(units[unit].Ground, OnRoad);
                AssertClear(name, plan, units[unit].Ground.Select(p => LinkedParts.Carried(new GroundBox(p, Vector2.UnitX, Vector2.Zero), units[unit].Around, to).Centre));
                var other = cleared[1 - unit] ?? units[1 - unit].Around;
                Assert.False(to.Wider(-0.02f).Overlaps(other.Wider(-0.02f)), name);
            }
        }
    }

    [Fact]
    public void A_part_turns_to_fit_where_it_would_not_at_its_usual_angle()
    {
        // A long shed across the tile, and a road straight along the screen through its middle.
        ClearedUnit[] units = [Unit(Box(0, 0, 0, 0.62f, 0.12f))];
        var plan = Roads(RouteLook.Road, 0, 1, 4);
        var to = RoadClearing.Cleared(Ground(plan), p => FromRoad(plan, p) < Clear(plan), units)![0]!.Value;
        Assert.Equal(units[0].Around.Half, to.Half);
        Assert.True(MathF.Abs(Vector2.Dot(to.Along, units[0].Around.Along)) < 0.9f, $"turned only to {to.Along}");
    }

    [Fact]
    public void A_part_with_nowhere_to_go_stays_where_it_is()
    {
        // Wider than any ground six roads leave.
        ClearedUnit[] units = [Unit(Box(0, 0, 0, 0.6f, 0.6f))];
        var plan = Roads(RouteLook.Road, 0, 0, 1, 2, 3, 4, 5);
        Assert.Null(RoadClearing.Cleared(Ground(plan), p => FromRoad(plan, p) < Clear(plan), units));
    }

    [Fact]
    public void Buildings_keep_their_usual_ground_where_no_road_takes_it()
    {
        // A road out of the front of the tile, too steep to turn a building to.
        var places = YardPlan.Places(Ground(Roads(RouteLook.Road, 0, 4)), [Cottage, Cart]);
        Assert.Equal([Cottage, Cart], places.Select(p => p!.Value));
    }

    [Fact]
    public void A_building_too_large_for_the_ground_between_the_roads_is_built_smaller()
    {
        var place = YardPlan.Places(Ground(Roads(RouteLook.Road, 0, 0, 1, 2, 3, 4, 5)), [Mansion])[0]!.Value;
        Assert.InRange(place.Half.X, Mansion.Half.X * 0.5f, Mansion.Half.X * 0.9f);
        Assert.Equal(Mansion.Half.X / Mansion.Half.Y, place.Half.X / place.Half.Y, 3);
        Assert.Empty(YardPlan.Places(Ground(Roads(RouteLook.Road, 0, 0)), []));
    }

    [Theory]
    [MemberData(nameof(Connections))]
    public void Rows_fill_the_ground_between_the_roads_without_crossing_one(int connections)
    {
        foreach (var (name, plan) in All(connections))
            foreach (var rows in new[] { Ridges, Trellis, Bushes, Trees })
            {
                var ground = Ground(plan);
                var cells = RoadsideRows.Cells(ground, rows, 5);
                Assert.NotEmpty(cells);
                // Up to four roads leave ground worth planting: a third of the tile, rows and the paths between them.
                if (connections <= 4)
                    Assert.True(cells.Count * rows.Gap * rows.Step > 0.8f, $"{name}, {rows}: {cells.Count} cells");
                float half = rows.Joined ? rows.Step / 2 : 0;
                AssertClear(name, plan, cells.SelectMany(c => new[] { c.Centre, c.Centre - c.Along * half, c.Centre + c.Along * half }));
                for (int i = 0; i < cells.Count; i++)
                {
                    // Every row runs along a road and shows its front to the camera.
                    Assert.Contains(ground.Axes, axis => axis == cells[i].Along);
                    Assert.True(cells[i].Across.Y > 0, name);
                    if (i == 0 || cells[i - 1].Closes) continue;
                    Assert.Equal(rows.Step, Vector2.Distance(cells[i - 1].Centre, cells[i].Centre), 3);
                    Assert.Equal(ground.PieceAt(cells[i - 1].Centre), ground.PieceAt(cells[i].Centre));
                }
                if (!rows.Joined)
                    foreach (var (cell, i) in cells.Select((c, i) => (c, i)))
                        Assert.All(cells.Skip(i + 1), other => Assert.True(Vector2.Distance(cell.Centre, other.Centre) > rows.Step * 0.6f, $"{name}: crowded"));
            }
    }

    [Theory]
    [MemberData(nameof(Connections))]
    public void Bending_rows_keep_off_the_roads_and_meet_at_every_joint(int connections)
    {
        foreach (var (name, plan) in All(connections))
        foreach (var crop in new[] { Trellis, Ridges })
        {
            var rows = crop with { Bends = true };
            var ground = Ground(plan);
            var cells = new ContourRows().Cells(ground, plan, rows, 5);
            int straight = RoadsideRows.Cells(ground, rows, 5).Count;
            Assert.True(cells.Count >= 0.85f * straight, $"{name}: {cells.Count} cells where straight rows hold {straight}");
            float half = rows.Step / 2;
            AssertClear(name, plan, cells.SelectMany(c => new[] { c.Centre, c.Centre - c.Along * half, c.Centre + c.Along * half }));
            for (int i = 1; i < cells.Count; i++)
            {
                if (cells[i - 1].Closes) continue;
                var (a, b) = (cells[i - 1], cells[i]);
                Assert.True(Vector2.Distance(a.Centre + a.Along * half, b.Centre - b.Along * half) < 0.002f
                    || Vector2.Distance(a.Centre - a.Along * half, b.Centre + b.Along * half) < 0.002f, $"{name}: a row is broken");
                Assert.True(Vector2.Dot(a.Along, b.Along) >= MathF.Cos(ContourRows.MostBend) - 0.001f, $"{name}: a row turns sharply");
            }
            Assert.Equal(cells, new ContourRows().Cells(ground, plan, rows, 5));
            // Fruit never hangs on the far side, and no two rows meet at a post.
            Assert.All(cells, c => Assert.True(c.Across.Y > -0.26f, $"{name}: faces away, {c.Along}"));
            var ends = new List<(int Row, Vector2 At)>();
            for (int i = 0, row = 0; i < cells.Count; i++)
            {
                ends.Add((row, cells[i].Centre - cells[i].Along * half));
                ends.Add((row, cells[i].Centre + cells[i].Along * half));
                if (cells[i].Closes) row++;
            }
            Assert.All(ends, e => Assert.All(ends.Where(o => o.Row != e.Row),
                o => Assert.True(Vector2.Distance(e.At, o.At) > 0.05f, $"{name}: rows meet at {e.At - Centre}")));
        }
    }

    [Theory]
    [MemberData(nameof(Connections))]
    public void Plants_along_bending_rows_keep_off_the_roads_and_each_other(int connections)
    {
        foreach (var (name, plan) in All(connections))
            foreach (var crop in new[] { Bushes, Trees })
            {
                var rows = crop with { Bends = true };
                var ground = Ground(plan);
                var cells = new ContourRows().Cells(ground, plan, rows, 5);
                int straight = RoadsideRows.Cells(ground, rows, 5).Count;
                Assert.True(cells.Count >= 0.85f * straight, $"{name}: {cells.Count} plants where straight rows hold {straight}");
                AssertClear(name, plan, cells.Select(c => c.Centre));
                for (int i = 0; i < cells.Count; i++)
                {
                    Assert.True(cells[i].Closes && cells[i].Across.Y > -0.01f, name);
                    Assert.All(cells.Skip(i + 1),
                        other => Assert.True(Vector2.Distance(cells[i].Centre, other.Centre) > rows.Step * 0.6f, $"{name}: crowded"));
                }
            }
    }

    [Fact]
    public void A_planner_used_again_lays_out_what_a_new_one_would()
    {
        var planner = new ContourRows();
        foreach (var (name, plan) in All(3))
        {
            var ground = Ground(plan);
            foreach (var crop in new[] { Trellis, Bushes })
                Assert.Equal(new ContourRows().Cells(ground, plan, crop, 5), planner.Cells(ground, plan, crop, 5));
        }
    }

    [Fact]
    public void Rows_round_a_bend_in_the_road_bend_with_it()
    {
        var plan = Roads(RouteLook.Road, 0.4f, 0, 2);
        var cells = new ContourRows().Cells(Ground(plan), plan, Trellis with { Bends = true }, 5);
        Assert.Contains(Enumerable.Range(1, cells.Count - 1),
            i => !cells[i - 1].Closes && Vector2.Dot(cells[i - 1].Along, cells[i].Along) < MathF.Cos(0.1f));
    }

    [Fact]
    public void Plants_round_a_bend_in_the_road_follow_it()
    {
        var plan = Roads(RouteLook.Road, 0.4f, 0, 2);
        var cells = new ContourRows().Cells(Ground(plan), plan, Bushes with { Bends = true }, 5);
        Assert.True(cells.Select(c => MathF.Round(MathF.Atan2(c.Along.Y, c.Along.X), 1)).Distinct().Count() > 3);
    }

    [Fact]
    public void No_more_cells_are_planted_than_the_crop_wants()
    {
        var plan = Roads(RouteLook.Road, 0.4f, 0, 2);
        var cells = new ContourRows().Cells(Ground(plan), plan, Trellis with { Bends = true, Most = 9 }, 5);
        Assert.Equal(9, cells.Count);
        Assert.True(cells[^1].Closes);
    }

    [Theory]
    [MemberData(nameof(Connections))]
    public void Fields_lie_whole_between_the_roads(int connections)
    {
        foreach (var (name, plan) in All(connections))
        {
            var fields = RoadsideRows.Fields(Ground(plan), 5);
            if (connections <= 4) Assert.True(fields.Count >= 4, $"{name}: {fields.Count} fields");
            var boxes = fields.Select(f => new GroundBox(f.Centre, f.Along, new Vector2(f.HalfLength, f.HalfWidth))).ToArray();
            foreach (var (box, i) in boxes.Select((b, i) => (b, i)))
            {
                AssertClear(name, plan, Inside(box));
                Assert.All(boxes.Skip(i + 1), other => Assert.False(box.Overlaps(other), $"{name}: fields overlap"));
            }
        }
    }

    [Fact]
    public void Nothing_is_planted_where_a_building_stands()
    {
        var ground = Ground(Roads(RouteLook.Road, 0.4f, 0, 3));
        var yard = YardPlan.Places(ground, [Cottage, Cart]).Select(p => p!.Value).ToArray();
        ground.Clear(p => yard.Any(box => box.Wider(0.03f).DistanceSquared(p) == 0));
        Assert.All(RoadsideRows.Cells(ground, Ridges, 5), cell => Assert.All(yard, box => Assert.True(box.DistanceSquared(cell.Centre) > 0)));
    }

    /// <summary>The same rule on the open tile and on one with a road: the crop is one field before the house.</summary>
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void No_crop_stands_beside_or_behind_a_house_on_its_own_ground(bool road)
    {
        foreach (var house in new[] { Cottage, Mansion })
        {
            var yard = new HouseYard(house);
            IReadOnlyList<CropCell> cells;
            if (road)
            {
                // Out of the front of the tile, so the house's ground is most of it.
                var ground = Ground(Roads(RouteLook.Road, 0, 4, 5));
                int home = ground.PieceAt(house.Centre);
                ground.Clear(p => yard.Holds(p, ground.PieceAt(p) == home));
                cells = RoadsideRows.Cells(ground, Bushes, 5);
            }
            else cells = CropPlan.Cells(Centre, Vector2.UnitX, Bushes, 5, p => yard.Holds(p, own: true));
            float front = Enumerable.Range(0, 4).Max(k => house.At(k < 2 ? -1 : 1, k % 2 == 0 ? -1 : 1).Y);
            Assert.True(cells.Count >= 8);
            Assert.All(cells, c => Assert.True(c.Centre.Y > front, $"{c.Centre - Centre} is level with the house"));
        }
    }

    [Fact]
    public void Ground_across_a_road_from_a_house_keeps_clear_of_its_sides_and_back_only()
    {
        var yard = new HouseYard(Mansion);
        var beside = Mansion.At(1, 0);
        Assert.True(yard.Holds(beside + new Vector2(HouseYard.Around - 0.01f, 0), own: false));
        Assert.False(yard.Holds(beside + new Vector2(HouseYard.Around + 0.01f, 0), own: false));
        Assert.True(yard.Holds(beside + new Vector2(HouseYard.Around + 0.01f, 0), own: true));
        var before = new Vector2(Mansion.Centre.X, yard.Front + 0.01f);
        Assert.False(yard.Holds(before, own: false) || yard.Holds(before, own: true));
    }

    [Fact]
    public void A_straight_road_has_both_sides_planted_along_it()
    {
        // Direction 0 is east and 3 west, so the road runs across the screen.
        var cells = RoadsideRows.Cells(Ground(Roads(RouteLook.Road, 0, 0, 3)), Trellis, 5);
        Assert.All(cells, c => Assert.True(c.Along.X > 0.999f));
        Assert.Contains(cells, c => c.Centre.Y < Centre.Y);
        Assert.Contains(cells, c => c.Centre.Y > Centre.Y);
    }

    [Fact]
    public void The_same_tile_is_always_laid_out_alike()
    {
        var plan = Roads(RouteLook.Road, 0.6f, 0, 2, 4);
        Assert.Equal(YardPlan.Places(Ground(plan), [Cottage, Cart]), YardPlan.Places(Ground(plan), [Cottage, Cart]));
        Assert.Equal(RoadsideRows.Cells(Ground(plan), Bushes, 9), RoadsideRows.Cells(Ground(plan), Bushes, 9));
        Assert.Equal(RoadsideRows.Fields(Ground(plan), 9), RoadsideRows.Fields(Ground(plan), 9));
    }
}
