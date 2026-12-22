using System.Text;
using System.Text.Json;
using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>Map resources (bonuses) have 3D models on the map: every resource that a terrain or feature may carry has
/// one, manufactured goods have none, and the model stands on a spot that suits the tile.</summary>
public sealed class BonusModelTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private const string Manufactured = "world:bonusclass_manufactured";

    private IEnumerable<S.BonusDef> Bonuses => mods.Content.Get<S.BonusDef>().All;

    [Fact]
    public void Every_resource_that_can_appear_on_the_map_has_a_model_and_manufactured_ones_do_not()
    {
        var onMap = Bonuses.Where(BonusSpot.OnMap).Select(b => b.Id).Order(StringComparer.Ordinal).ToArray();
        var manufactured = Bonuses.Where(b => b.BonusClass == Manufactured).Select(b => b.Id).ToArray();
        Assert.Empty(onMap.Intersect(manufactured));
        Assert.All(onMap, id => Assert.True(mods.Catalog.ModelPath(id) is not null, $"{id} has no art/models/<id>.glb"));
        Assert.All(Bonuses.Where(b => !BonusSpot.OnMap(b)), b => Assert.Null(mods.Catalog.ModelPath(b.Id)));
        // Goods that only buildings make (future goods, diesel) are not map resources either.
        Assert.All(new[] { "world:diesel", "world:nanobots", "world:smart_medicine" },
            id => Assert.DoesNotContain(id, onMap));
    }

    [Fact]
    public void Resource_models_fit_their_spot_and_sea_models_float()
    {
        var water = WaterTerrains();
        foreach (var bonus in Bonuses.Where(BonusSpot.OnMap))
        {
            var (radius, low, stated) = Extent(mods.Catalog.ModelPath(bonus.Id)!);
            bool sea = SeaOnly(bonus, water);
            // Drawn at the resource scale, a model on its tile's centre stays inside the tile (inner radius ~0.87), so it
            // never stands on the next tile; on a corner it is drawn smaller (BonusSpot.Scale).
            double reach = Math.Max(radius, stated ?? 0) * BonusSpot.ModelScale;
            // One that states the reach it is fitted by (scene extra reach) states no less than it has, or it would not fit.
            Assert.True(stated is null || stated >= radius, $"{bonus.Id} reaches {radius:F3} but states {stated:F3}");
            Assert.True(reach <= BonusSpot.OpenReach, $"{bonus.Id} reaches {reach:F3} from its spot");
            if (sea) Assert.True(low < 0, $"{bonus.Id} should reach below the sea surface");
        }
    }

    [Theory]
    [InlineData("world:continents", 3UL)]
    [InlineData("world:inland_sea", 42UL)]
    [InlineData("world:king_of_the_hill", 7UL)]
    [Trait("Category", "WorldGen")]
    public void Generated_resources_respect_their_terrain_and_shore(string generator, ulong seed)
    {
        var sim = new Simulation(mods.Content, GameFactory.Settings(seed) with { MapGenerator = generator });
        var water = WaterTerrains();
        int placed = 0, atSea = 0;
        foreach (var tile in sim.State.Grid.Tiles)
        {
            var plot = sim.State.Plots[tile.Value];
            if (plot.Bonus is not { } id) continue;
            var bonus = mods.Content.Get<S.BonusDef>(id);
            placed++;
            Assert.True(BonusSpot.OnMap(bonus), $"{id} is not a map resource");
            Assert.NotEqual(Manufactured, bonus.BonusClass);
            bool allowed = plot.Feature is { } feature
                ? bonus.Features.GetValueOrDefault(feature) && bonus.FeatureTerrains.GetValueOrDefault(plot.Terrain)
                : bonus.Terrains.GetValueOrDefault(plot.Terrain);
            Assert.True(allowed, $"{id} on {plot.Terrain}/{plot.Feature}");
            bool wet = water.Contains(plot.Terrain);
            if (wet) atSea++;
            if (!wet)
                Assert.True(plot.Kind switch { PlotKind.Hills => bonus.Hills, PlotKind.Peak => bonus.Peaks, _ => bonus.Flatlands },
                    $"{id} on {plot.Kind}");
            // Sea models float; land models stand on the ground.
            if (SeaOnly(bonus, water)) Assert.True(wet, $"{id} on land");
            if (!bonus.Terrains.Concat(bonus.FeatureTerrains).Any(t => t.Value && water.Contains(t.Key))) Assert.False(wet, $"{id} at sea");
        }
        Assert.True(placed > 0);
        Assert.True(atSea > 0, "no resource spawned on water");
    }

    [Fact]
    public void Sea_resources_spawn_in_the_water()
    {
        // Water plots are "flat" plots, but sea resources allow neither flatlands nor hills: like the original rules,
        // the relief test applies to land only.
        var water = WaterTerrains();
        var sea = Bonuses.Where(b => SeaOnly(b, water)).Select(b => b.Id).ToHashSet(StringComparer.Ordinal);
        Assert.NotEmpty(sea);
        var sim = GameFactory.Create(mods.Content, 1);
        var placed = sim.State.Plots.Where(p => p.Bonus is not null).Select(p => p.Bonus!).ToHashSet(StringComparer.Ordinal);
        Assert.Contains(placed, sea.Contains);
        // A world places only a few oil deposits and puts one offshore only now and then, so look over a few worlds.
        Assert.Contains(Enumerable.Range(1, 8), seed => GameFactory.Create(mods.Content, (ulong)seed).State.Plots
            .Any(p => p.Bonus == "world:oil" && water.Contains(p.Terrain)));
    }

    [Fact]
    public void Resource_fills_an_unworked_tile_and_moves_to_a_corner_once_something_is_built()
    {
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        var field = new TerrainField(snapshot, 3, new TerrainTuning { WarpAmplitude = 0, FlatNoise = 0 });
        var (x, z) = TerrainTestMaps.Centre(snapshot.Grid.HexOf(new TileId(5 * 16 + 5)));
        // A model as large as the centre allows.
        double reach = BonusSpot.OpenReach / BonusSpot.ModelScale;
        var open = BonusSpot.Place(field, x, z, water: false, reach, built: false);
        Assert.Equal(BonusSpot.Centre, open.Spot);
        Assert.Equal(BonusSpot.ModelScale, open.Scale);
        Assert.Equal((0.0, 0.0), BonusSpot.Offset(open.Spot));

        var built = BonusSpot.Place(field, x, z, water: false, reach, built: true);
        Assert.Equal(0, built.Spot);
        var (ox, oz) = BonusSpot.Offset(0);
        Assert.True(ox < 0 && oz < 0, "spot 0 is back-left");
        // On the corner it is drawn smaller, so it and its cleared disc stay inside the tile.
        Assert.True(reach * built.Scale <= BonusSpot.CornerReach + 1e-9);
        Assert.True(built.ClearRadius <= BonusSpot.CornerReach);
        // A model that asks for a clearing wider than itself gets it, at the scale it is drawn; a narrower one changes nothing.
        Assert.Equal(0.5 * BonusSpot.ModelScale, BonusSpot.Place(field, x, z, water: false, 0.2, built: false, clearing: 0.5).ClearRadius, 9);
        Assert.Equal(open, BonusSpot.Place(field, x, z, water: false, reach, built: false, clearing: 0.1));
        // A small model keeps the resource scale on a corner.
        Assert.Equal(BonusSpot.ModelScale, BonusSpot.Scale(0, 0.2));
        for (int spot = 0; spot < BonusSpot.Count; spot++)
        {
            var (sx, sz) = BonusSpot.Offset(spot);
            Assert.Equal(BonusSpot.Distance, Math.Sqrt(sx * sx + sz * sz), 6);
            // Every edge line (inner radius sqrt(3)/2) is at least the corner reach away from the spot.
            for (int edge = 0; edge < 6; edge++)
            {
                double a = edge * Math.PI / 3;
                Assert.True(Math.Sqrt(3) / 2 - (sx * Math.Cos(a) + sz * Math.Sin(a)) >= BonusSpot.CornerReach - 1e-9);
            }
        }
    }

    [Fact]
    public void Sea_resource_fills_open_water_and_moves_to_a_corner_once_something_is_built()
    {
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.DeepWater);
        var field = new TerrainField(snapshot, 3);
        var (x, z) = TerrainTestMaps.Centre(snapshot.Grid.HexOf(new TileId(5 * 16 + 5)));
        double reach = BonusSpot.OpenReach / BonusSpot.ModelScale;
        var open = BonusSpot.Place(field, x, z, water: true, reach, built: false);
        Assert.Equal((BonusSpot.Centre, BonusSpot.ModelScale), (open.Spot, open.Scale));
        var built = BonusSpot.Place(field, x, z, water: true, reach, built: true);
        Assert.NotEqual(BonusSpot.Centre, built.Spot);
        Assert.True(reach * built.Scale <= BonusSpot.CornerReach + 1e-9);
        // Boats that leave the middle of the tile free keep the resource there, small enough to fit between them.
        var ringed = BonusSpot.Place(field, x, z, water: true, reach, built: true, stance: new() { Room = 0.3 });
        Assert.Equal(BonusSpot.Centre, ringed.Spot);
        Assert.Equal(0.3, reach * ringed.Scale, 9);
        // The room matters only once something is built.
        Assert.Equal(open, BonusSpot.Place(field, x, z, water: true, reach, built: false, stance: new() { Room = 0.3 }));
    }

    [Fact]
    public void Spot_moves_away_from_rivers()
    {
        var snapshot = TerrainTestMaps.Mixed(seed: 11);
        var field = new TerrainField(snapshot, 3);
        int moved = 0, checkedTiles = 0;
        for (int tile = 0; tile < snapshot.Relief.Length; tile++)
        {
            if (snapshot.Rivers[tile] == 0 || snapshot.Relief[tile] is not (ReliefClass.Flat or ReliefClass.Hills)) continue;
            var (x, z) = TerrainTestMaps.Centre(snapshot.Grid.HexOf(new TileId(tile)));
            bool Wet(int spot)
            {
                // The spot or the edge of a model standing on it.
                var (ox, oz) = BonusSpot.Offset(spot);
                return Enumerable.Range(-1, 7).Any(k => field.Rivers.Near(
                    x + ox + (k < 0 ? 0 : BonusSpot.Footprint * Math.Cos(k * Math.PI / 3)),
                    z + oz + (k < 0 ? 0 : BonusSpot.Footprint * Math.Sin(k * Math.PI / 3)), 0.06));
            }
            int chosen = BonusSpot.Choose(field, x, z, water: false);
            checkedTiles++;
            if (Wet(0)) moved++;
            if (Enumerable.Range(0, BonusSpot.Count).Any(s => !Wet(s))) Assert.False(Wet(chosen), $"tile {tile} spot {chosen}");
        }
        Assert.True(checkedTiles > 10);
        Assert.True(moved > 0, "no preferred spot was in a river, so nothing was tested");
    }

    [Fact]
    public void Spot_stays_in_the_water_for_sea_resources_and_ashore_for_land_ones()
    {
        // West half deep water, east half land: the tiles on the shore line offer both kinds of spot.
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        for (int row = 0; row < snapshot.Height; row++)
            for (int col = 0; col < 8; col++) snapshot.Relief[row * snapshot.Width + col] = ReliefClass.DeepWater;
        var field = new TerrainField(snapshot, 3, new TerrainTuning { WarpAmplitude = 0, FlatNoise = 0 });
        foreach (int col in new[] { 7, 8 })
        {
            int tile = 6 * snapshot.Width + col;
            var (x, z) = TerrainTestMaps.Centre(snapshot.Grid.HexOf(new TileId(tile)));
            bool water = col == 7;
            var (ox, oz) = BonusSpot.Offset(BonusSpot.Choose(field, x, z, water));
            double h = field.HeightAt(x + ox, z + oz);
            if (water) Assert.True(h < -0.04, $"sea spot on the beach ({h:F3})");
            else Assert.True(h > 0.02, $"land spot in the sea ({h:F3})");
        }
    }

    [Fact]
    public void Scatter_keeps_the_resource_spot_clear_but_not_the_rest_of_the_tile()
    {
        var palette = new TerrainPalette(mods.Catalog);
        var session = TerrainTestMaps.RevealedSession(mods.Content, 16, 16);
        foreach (var plot in session.Sim.State.Plots) plot.Feature = "world:forest";
        var snapshot = TerrainSnapshot.From(session, palette.LayerOf, palette.FeatureGroundOf);
        var field = new TerrainField(snapshot, 17, new TerrainTuning { WarpAmplitude = 0, FlatNoise = 0 });
        var extras = new int[snapshot.Relief.Length];
        var place = new BonusPlace(2, BonusSpot.ModelScale, 0.36);
        Array.Fill(extras, ScatterPlanner.BonusClearing(place));
        var planner = new ScatterPlanner(mods.Catalog);
        var chunk = new TerrainChunk(0, 0, 0, 0, snapshot.Width, -2, snapshot.Height + 1);
        var open = planner.Plan(chunk, snapshot, field, palette);
        var cleared = planner.Plan(chunk, snapshot, field, palette, extras);
        var (ox, oz) = BonusSpot.Offset(place.Spot);
        bool InSpot(ScatterInstance p)
        {
            // The unwrapped hex under the prop: props past the seam keep their unwrapped x.
            var (cx, cz) = Hex.FromPixel(p.X, p.Z, 1).ToPixel(1);
            double dx = p.X - cx - ox, dz = p.Z - cz - oz;
            return dx * dx + dz * dz < place.ClearRadius * place.ClearRadius;
        }
        Assert.Contains(open, InSpot);
        Assert.DoesNotContain(cleared, InSpot);
        Assert.Equal(open.Count(p => !InSpot(p)), cleared.Count);
    }

    [Fact]
    public void Resource_showcase_scenario_puts_every_resource_on_a_tile_it_may_spawn_on()
    {
        string file = Path.Combine(AppContext.BaseDirectory, "../../../../../tools/shots/scenarios/resources.json");
        using var doc = JsonDocument.Parse(File.ReadAllText(file));
        var shown = new List<string>();
        foreach (var tile in doc.RootElement.GetProperty("tiles").EnumerateArray())
        {
            if (!tile.TryGetProperty("bonus", out var id)) continue;
            var bonus = mods.Content.Get<S.BonusDef>(id.GetString()!);
            string terrain = tile.GetProperty("terrain").GetString()!;
            string kind = tile.GetProperty("kind").GetString()!;
            bool allowed = tile.TryGetProperty("feature", out var feature)
                ? bonus.Features.GetValueOrDefault(feature.GetString()!) && bonus.FeatureTerrains.GetValueOrDefault(terrain)
                : bonus.Terrains.GetValueOrDefault(terrain);
            Assert.True(allowed, $"{bonus.Id} on {terrain}");
            bool sea = mods.Content.Get<S.TerrainDef>(terrain).IsWater;
            Assert.True(sea || (kind == "Hills" ? bonus.Hills : kind == "Peak" ? bonus.Peaks : bonus.Flatlands), $"{bonus.Id} on {kind}");
            shown.Add(bonus.Id);
        }
        Assert.Equal(Bonuses.Where(BonusSpot.OnMap).Select(b => b.Id).Order(StringComparer.Ordinal), shown.Order(StringComparer.Ordinal));
    }

    private HashSet<string> WaterTerrains() =>
        mods.Content.Get<S.TerrainDef>().All.Where(t => t.IsWater).Select(t => t.Id).ToHashSet(StringComparer.Ordinal);

    private static bool SeaOnly(S.BonusDef bonus, HashSet<string> water)
    {
        var allowed = bonus.Terrains.Where(t => t.Value).Select(t => t.Key)
            .Concat(bonus.Features.Any(f => f.Value) ? bonus.FeatureTerrains.Where(t => t.Value).Select(t => t.Key) : [])
            .ToArray();
        return allowed.Length > 0 && allowed.All(water.Contains);
    }

    /// <summary>How far a model reaches across the ground from its origin, and its lowest point: every vertex of every
    /// primitive of every part, at the part's offset; and the reach it states in its scene extras, if any.</summary>
    private static (double Radius, double Low, double? Stated) Extent(string path)
    {
        var bytes = File.ReadAllBytes(path);
        Assert.True(Encoding.ASCII.GetString(bytes, 0, 4) == "glTF", $"{path} is not a GLB (run git lfs pull)");
        int length = BitConverter.ToInt32(bytes, 12);
        int binary = 20 + length + 8;
        using var json = JsonDocument.Parse(bytes.AsMemory(20, length));
        var root = json.RootElement;
        var accessors = root.GetProperty("accessors");
        var views = root.GetProperty("bufferViews");
        var meshes = root.GetProperty("meshes");
        double radius = 0, low = double.MaxValue;
        foreach (var node in root.GetProperty("nodes").EnumerateArray())
        {
            double tx = 0, tz = 0;
            if (node.TryGetProperty("translation", out var t)) (tx, tz) = (t[0].GetDouble(), t[2].GetDouble());
            foreach (var primitive in meshes[node.GetProperty("mesh").GetInt32()].GetProperty("primitives").EnumerateArray())
            {
                var accessor = accessors[primitive.GetProperty("attributes").GetProperty("POSITION").GetInt32()];
                var view = views[accessor.GetProperty("bufferView").GetInt32()];
                int start = binary + Offset(view) + Offset(accessor);
                int stride = view.TryGetProperty("byteStride", out var s) ? s.GetInt32() : 12;
                for (int i = 0; i < accessor.GetProperty("count").GetInt32(); i++)
                {
                    int at = start + i * stride;
                    double x = tx + BitConverter.ToSingle(bytes, at), z = tz + BitConverter.ToSingle(bytes, at + 8);
                    radius = Math.Max(radius, Math.Sqrt(x * x + z * z));
                    low = Math.Min(low, BitConverter.ToSingle(bytes, at + 4));
                }
            }
        }
        double? stated = root.GetProperty("scenes")[0].TryGetProperty("extras", out var extras) && extras.TryGetProperty("reach", out var given)
            ? given.GetDouble() : null;
        return (radius, low, stated);

        static int Offset(JsonElement element) => element.TryGetProperty("byteOffset", out var o) ? o.GetInt32() : 0;
    }
}
