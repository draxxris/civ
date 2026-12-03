using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class CityWallPlanTests
{
    private static (double X, double Z)[] Box(double halfX, double halfZ) =>
        [(-halfX, -halfZ), (halfX, -halfZ), (halfX, halfZ), (-halfX, halfZ)];

    /// <summary>A kit sized like High Walls: 0.2 long curtain modules, towers 0.12 across half, a gatehouse and a
    /// ditch.</summary>
    private static readonly WallKit Kit = new(0.2, 0.12, 0.2, 0.2, 0.12, new Dictionary<WallPartKind, (double X, double Z)[]>
    {
        [WallPartKind.Curtain] = Box(0.1, 0.03),
        [WallPartKind.Tower] = Box(0.12, 0.12),
        [WallPartKind.Gate] = Box(0.2, 0.06),
        [WallPartKind.Ditch] = Box(0.1, 0.05),
        [WallPartKind.Bridge] = Box(0.06, 0.06),
    });

    private static CityWallPlan Plan(int seed, Func<double, double, bool>? standable = null) =>
        CityWallPlan.Plan(new CityWallInput(seed, Kit, standable ?? ((_, _) => true)));

    [Fact]
    public void The_same_seed_gives_the_same_wall()
    {
        Assert.Equal(Plan(7).Parts, Plan(7).Parts);
        Assert.NotEqual(Plan(7).Parts, Plan(8).Parts);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    [InlineData(4)]
    [InlineData(5)]
    public void The_outline_is_star_shaped_and_turns_counter_clockwise(int seed)
    {
        var outline = Plan(seed).Walls.Outline;
        for (int i = 0; i < outline.Count; i++)
        {
            var (ax, az) = outline[i];
            var (bx, bz) = outline[(i + 1) % outline.Count];
            Assert.True(ax * bz - az * bx > 0, $"corner {i} of {outline.Count}");
        }
    }

    [Fact]
    public void Open_ground_lets_walls_reach_past_the_tile_with_bastions()
    {
        int beyond = 0, bastions = 0;
        for (int seed = 0; seed < 20; seed++)
        {
            var walls = Plan(seed).Walls;
            if (walls.Outline.Any(p => CityLayout.HexDistance(p.X, p.Z) > 0.9)) beyond++;
            // A bastion adds four corners to the base outline of six or seven.
            if (walls.Outline.Count > 7) bastions++;
        }
        Assert.Equal(20, beyond);
        Assert.True(bastions >= 10, $"{bastions} of 20 walls have bastions");
    }

    [Fact]
    public void Refused_ground_keeps_the_wall_on_the_city_tile()
    {
        foreach (int seed in new[] { 1, 2, 3 })
        {
            var plan = Plan(seed, (x, z) => CityLayout.HexDistance(x, z) <= 0.8660254);
            Assert.All(plan.Walls.Outline, p => Assert.True(CityLayout.HexDistance(p.X, p.Z) <= CityWallPlan.Home + 1e-9));
        }
    }

    [Fact]
    public void Wall_line_never_crosses_refused_ground()
    {
        // Ground east of x = 0.95 is refused (a river or a coast).
        static bool Standable(double x, double z) => CityLayout.HexDistance(x, z) <= 0.8660254 || x < 0.95;
        for (int seed = 0; seed < 10; seed++)
        {
            var outline = Plan(seed, Standable).Walls.Outline;
            for (int i = 0; i < outline.Count; i++)
            {
                var a = outline[i];
                var b = outline[(i + 1) % outline.Count];
                for (int s = 0; s <= 20; s++)
                {
                    double x = a.X + (b.X - a.X) * s / 20, z = a.Z + (b.Z - a.Z) * s / 20;
                    Assert.True(Standable(x, z), $"seed {seed}: ({x:F3}, {z:F3})");
                }
            }
        }
    }

    [Fact]
    public void The_outline_does_not_depend_on_the_kit()
    {
        var small = Kit with { TowerHalf = 0.08, GateHalf = 0.1, DitchLength = 0 };
        Assert.Equal(Plan(11).Walls.Outline,
            CityWallPlan.Plan(new CityWallInput(11, small, (_, _) => true)).Walls.Outline);
    }

    [Fact]
    public void One_gate_faces_front_left_with_a_bridge_before_it()
    {
        var plan = Plan(3);
        var gate = Assert.Single(plan.Parts, p => p.Kind == WallPartKind.Gate);
        Assert.Equal(CityWallPlan.GateAngle, Math.Atan2(gate.Z, gate.X), 3);
        var bridge = Assert.Single(plan.Parts, p => p.Kind == WallPartKind.Bridge);
        Assert.True(Math.Sqrt(bridge.X * bridge.X + bridge.Z * bridge.Z) > Math.Sqrt(gate.X * gate.X + gate.Z * gate.Z));
    }

    [Fact]
    public void Modules_stretch_only_a_little()
    {
        // A short stub between a tower and the gate may squeeze one module; runs of modules stay close to their length.
        var modules = Enumerable.Range(0, 10).SelectMany(seed => Plan(seed).Parts)
            .Where(p => p.Kind is WallPartKind.Curtain or WallPartKind.Ditch).ToList();
        Assert.All(modules, p => Assert.InRange(p.Stretch, 0.35, 1.5));
        Assert.True(modules.Count(p => p.Stretch is >= 0.66 and <= 1.34) >= modules.Count * 0.85);
    }

    [Theory]
    [InlineData(CityStyle.Huts)]
    [InlineData(CityStyle.Modern)]
    public void A_city_laid_out_inside_a_planned_wall_keeps_clear_of_it(CityStyle style)
    {
        var walls = Plan(9).Walls;
        var lots = CityLayout.Plan(new CityLayoutInput(42, 20, style, walls, 0, (_, _) => true)).Lots;
        Assert.Contains(lots, l => !l.Outside);
        foreach (var lot in lots)
        {
            Assert.DoesNotContain(walls.Obstacles, o => CityLayout.Overlaps(lot.Corners(), o));
            Assert.All(lot.Corners(), c => Assert.Equal(lot.Outside, walls.Beyond(c.X, c.Z) > 0));
        }
    }
}
