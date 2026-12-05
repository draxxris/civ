using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class CityLayoutTests
{
    /// <summary>A hex wall line at hex distance 0.745 with a thin wall strip just outside each edge, and a gate toward
    /// 120 degrees.</summary>
    private static CityWalls Walls()
    {
        var obstacles = new List<(double X, double Z)[]>();
        for (int k = 0; k < 6; k++)
        {
            double a0 = (30 + 60 * k) * Math.PI / 180, a1 = (90 + 60 * k) * Math.PI / 180;
            (double, double) P(double a, double r) => (Math.Cos(a) * r, Math.Sin(a) * r);
            obstacles.Add([P(a0, 0.86), P(a1, 0.86), P(a1, 0.9), P(a0, 0.9)]);
        }
        var outline = CityLayout.Hexagon(0.745);
        double outer = obstacles.SelectMany(o => o).Max(p => CityWalls.Beyond(outline, p.X, p.Z));
        return new CityWalls(outline, obstacles, 2 * Math.PI / 3, outer);
    }

    private static CityPlan Plan(int population, CityStyle style = CityStyle.Huts, CityWalls? walls = null, int roads = 0,
        Func<double, double, bool>? buildable = null) =>
        CityLayout.Plan(new CityLayoutInput(42, population, style, walls, roads, buildable ?? ((_, _) => true)));

    [Fact]
    public void The_same_input_gives_the_same_layout()
    {
        Assert.Equal(Plan(14, walls: Walls()).Lots, Plan(14, walls: Walls()).Lots);
    }

    [Fact]
    public void Larger_cities_have_more_buildings()
    {
        int[] counts = [Plan(3).Lots.Count, Plan(8).Lots.Count, Plan(13).Lots.Count, Plan(20).Lots.Count];
        Assert.True(counts.Zip(counts.Skip(1)).All(p => p.First < p.Second), string.Join(",", counts));
    }

    [Fact]
    public void A_big_modern_city_mixes_towers_blocks_and_shorter_slabs()
    {
        var lots = Plan(20, CityStyle.Modern).Lots;
        Assert.Contains(lots, l => l.Kind == CityLotKind.Block);
        var towers = lots.Where(l => l.Kind == CityLotKind.Tower).ToList();
        var slabs = lots.Where(l => l.Kind == CityLotKind.Slab).ToList();
        Assert.NotEmpty(towers);
        Assert.NotEmpty(slabs);
        Assert.All(slabs, s => Assert.True(s.Width > 1.4 * s.Depth, "a slab is long and narrow"));
        Assert.True(slabs.Max(s => s.Floors) < towers.Max(t => t.Floors));
        Assert.DoesNotContain(Plan(8, CityStyle.Modern).Lots, l => l.Kind == CityLotKind.Slab);
    }

    [Theory]
    [InlineData(CityStyle.Huts)]
    [InlineData(CityStyle.Victorian)]
    [InlineData(CityStyle.Modern)]
    public void No_building_overlaps_a_wall_or_another_building(CityStyle style)
    {
        var walls = Walls();
        var lots = Plan(20, style, walls).Lots;
        foreach (var lot in lots)
            Assert.DoesNotContain(walls.Obstacles, o => CityLayout.Overlaps(lot.Corners(), o));
        AssertApart(lots);
        AssertApart(Plan(16, style).Lots);
    }

    /// <summary>No two buildings meet, eaves and all (<see cref="CityLot.Extent"/>).</summary>
    private static void AssertApart(IReadOnlyList<CityLot> lots)
    {
        for (int i = 0; i < lots.Count; i++)
            for (int j = i + 1; j < lots.Count; j++)
                Assert.False(CityLayout.Overlaps(lots[i].Extent.Corners(), lots[j].Extent.Corners()),
                    $"{lots[i].Kind} at ({lots[i].X:F3}, {lots[i].Z:F3}) meets {lots[j].Kind} at ({lots[j].X:F3}, {lots[j].Z:F3})");
    }

    [Theory]
    [InlineData(8, false)]
    [InlineData(13, true)]
    [InlineData(20, true)]
    public void Buildings_spill_outside_the_walls_only_from_size_11(int population, bool spills)
    {
        var walls = Walls();
        var lots = Plan(population, walls: walls).Lots;
        Assert.Equal(spills, lots.Any(l => l.Outside));
        foreach (var lot in lots)
            Assert.All(lot.Corners(), c =>
                Assert.True(lot.Outside ? walls.Beyond(c.X, c.Z) > 0 : walls.Beyond(c.X, c.Z) < 0));
    }

    [Fact]
    public void Size_16_spills_more_than_size_11_and_open_cities_never_spill()
    {
        Assert.True(Plan(20, walls: Walls()).Lots.Count(l => l.Outside) > Plan(12, walls: Walls()).Lots.Count(l => l.Outside));
        Assert.All(Plan(20).Lots, l => Assert.False(l.Outside));
    }

    [Fact]
    public void Size_16_has_taller_buildings()
    {
        foreach (var style in Enum.GetValues<CityStyle>())
            Assert.True(Plan(20, style).Lots.Max(l => l.Floors) > Plan(13, style).Lots.Max(l => l.Floors), style.ToString());
    }

    [Fact]
    public void Streets_toward_roads_and_the_gate_stay_clear()
    {
        var lots = Plan(20, CityStyle.Modern, Walls(), roads: 1).Lots;
        foreach (double angle in new[] { 0, 2 * Math.PI / 3 })
        {
            double ux = Math.Cos(angle), uz = Math.Sin(angle);
            Assert.DoesNotContain(lots, l => l.Corners().Any(c =>
                c.X * ux + c.Z * uz > 0 && Math.Abs(c.X * uz - c.Z * ux) < CityLayout.StreetHalfWidth));
        }
    }

    [Fact]
    public void Buildings_only_stand_where_the_ground_allows()
    {
        var lots = Plan(13, buildable: (x, _) => x < 0).Lots;
        Assert.NotEmpty(lots);
        Assert.All(lots, l => Assert.All(l.Corners(), c => Assert.True(c.X < 0)));
    }

    private static CityPlan Marked(CityStyle style, CityLandmark landmark, int roads = 0b111111, int stations = 0, CityWalls? walls = null,
        int railStations = 0) =>
        CityLayout.Plan(new CityLayoutInput(42, 16, style, walls, roads, (_, _) => true)
        {
            Landmark = landmark, ElevatedStations = stations, RailStations = railStations,
        });

    [Theory]
    [InlineData(CityStyle.Huts, CityLandmark.Campfire, CityPropKind.Campfire)]
    [InlineData(CityStyle.Victorian, CityLandmark.Well, CityPropKind.Well)]
    [InlineData(CityStyle.Victorian, CityLandmark.GasLamps, CityPropKind.GasLamp)]
    [InlineData(CityStyle.Modern, CityLandmark.StreetLamps, CityPropKind.StreetLamp)]
    public void A_landmark_stands_clear_of_the_buildings_on_the_city_ground(CityStyle style, CityLandmark landmark, CityPropKind kind)
    {
        foreach (var walls in new[] { null, Walls() })
        {
            var plan = Marked(style, landmark, walls: walls);
            Assert.NotEmpty(plan.Props);
            Assert.All(plan.Props, p => Assert.Equal(kind, p.Kind));
            if (kind is CityPropKind.Campfire or CityPropKind.Well) Assert.Single(plan.Props);
            foreach (var prop in plan.Props)
            {
                Assert.True(CityWalls.Beyond(plan.Ground, prop.X, prop.Z) < 0, $"{prop.Kind} at ({prop.X:F3}, {prop.Z:F3}) off the ground");
                Assert.DoesNotContain(plan.Lots, l => InsideLot(l.Extent, prop.X, prop.Z));
                if (walls != null)
                    Assert.DoesNotContain(walls.Obstacles, o => InsidePolygon(o, prop.X, prop.Z));
            }
        }
    }

    [Fact]
    public void A_campfire_or_well_stands_where_the_lanes_meet()
    {
        var prop = Assert.Single(Marked(CityStyle.Huts, CityLandmark.Campfire).Props);
        Assert.True(Math.Sqrt(prop.X * prop.X + prop.Z * prop.Z) < 0.2, $"campfire at ({prop.X:F3}, {prop.Z:F3})");
    }

    [Theory]
    [InlineData(CityStyle.Huts, CityLandmark.Campfire)]
    [InlineData(CityStyle.Modern, CityLandmark.StreetLamps)]
    public void Props_never_move_a_building(CityStyle style, CityLandmark landmark) =>
        Assert.Equal(Marked(style, CityLandmark.None).Lots, Marked(style, landmark).Lots);

    [Fact]
    public void Props_are_repeatable() =>
        Assert.Equal(Marked(CityStyle.Modern, CityLandmark.StreetLamps).Props, Marked(CityStyle.Modern, CityLandmark.StreetLamps).Props);

    [Theory]
    [InlineData(CityStyle.Modern, CityLandmark.StreetLamps, false)]
    [InlineData(CityStyle.Victorian, CityLandmark.GasLamps, true)]
    [InlineData(CityStyle.Modern, CityLandmark.StreetLamps, true)]
    public void A_line_ends_in_a_station_along_it_and_buildings_under_it_give_way(CityStyle style, CityLandmark landmark, bool rail)
    {
        var plan = rail ? Marked(style, landmark, roads: 0b000011, railStations: 0b000001)
            : Marked(style, landmark, roads: 0b000011, stations: 0b000001);
        var kind = rail ? CityLotKind.RailStation : CityLotKind.ElevatedStation;
        var station = Assert.Single(plan.Lots, l => l.Kind is CityLotKind.ElevatedStation or CityLotKind.RailStation);
        Assert.Equal(kind, station.Kind);
        var entry = Assert.Single(plan.Entries, e => e.Direction == 0);
        var (ux, uz) = entry.Unit;
        // Its line (the lot's middle, or the railway station's track off it toward local -Z) is the entry's.
        double offset = rail ? CityLayout.RailStationTrackOffset : 0;
        double trackX = station.X - Math.Sin(station.Yaw) * offset, trackZ = station.Z - Math.Cos(station.Yaw) * offset;
        Assert.True(Math.Abs(trackX * uz - trackZ * ux) < 1e-9);
        // Its outer end where the line stops (and a little past it).
        double outer = trackX * ux + trackZ * uz + station.Width / 2;
        double mouth = RoutePlan.MouthDistance((float)entry.Reach, (float)(Math.Sqrt(3) / 2));
        Assert.Equal(rail ? CityLayout.RailStationOverlap : CityLayout.StationOverlap, outer - mouth, 9);
        // Inside the tile: the shared edge lies sqrt(3) / 2 from the centre.
        Assert.True(outer < Math.Sqrt(3) / 2, $"outer end {outer:F3} past the tile edge");
        // Local +X points outward along the line.
        Assert.True(Math.Cos(station.Yaw) * ux - Math.Sin(station.Yaw) * uz > 0.999);
        AssertApart(plan.Lots);
        Assert.DoesNotContain(plan.Props, p => InsideLot(station, p.X, p.Z));
    }

    [Fact]
    public void A_line_raised_on_a_deck_takes_the_elevated_station_over_a_railway_station()
    {
        var plan = Marked(CityStyle.Modern, CityLandmark.StreetLamps, roads: 0b000011, stations: 0b000001, railStations: 0b000001);
        Assert.Equal(CityLotKind.ElevatedStation, Assert.Single(plan.Lots, l => l.Kind is CityLotKind.ElevatedStation or CityLotKind.RailStation).Kind);
    }

    private static bool InsideLot(CityLot lot, double x, double z) => InsidePolygon(lot.Corners(), x, z);

    private static bool InsidePolygon(IReadOnlyList<(double X, double Z)> polygon, double x, double z) =>
        CityWalls.Beyond(polygon, x, z) < 0;
}

public sealed class CityAppearanceTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    [Fact]
    public void Every_shipped_era_has_a_city_look()
    {
        var services = mods.Content.Services.Get<ICityAppearanceService>();
        Assert.All(mods.Content.Get<Ariel.Content.Schema.EraDef>().All, era =>
            Assert.Contains(services, s => s.Era(era.Id) != null));
    }
}
