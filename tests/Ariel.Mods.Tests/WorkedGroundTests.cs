using System.Numerics;
using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The layouts of worked tiles kept from one refresh of the map to the next: each is planned again when, and only when,
/// something it depends on changed, and the kept ones always equal those planned from scratch.</summary>
public sealed class WorkedGroundTests
{
    private const string Farm = "farm", Plantation = "plantation", Orchard = "orchard", Waterworks = "waterworks";

    /// <summary>A cottage with a cart, a mansion, and a shed among trees that is no house with a yard.</summary>
    private sealed class Models : IWorkedModels
    {
        private static (GroundBox Box, bool House)[] Parts(string improvement) => improvement switch
        {
            Farm => [(Part(0.16f, -0.45f, -0.2f, 0.17f, 0.1f), false), (Part(-0.27f, -0.4f, 0.3f, 0.18f, 0.12f), true)],
            Plantation => [(Part(-0.12f, -0.48f, 0, 0.29f, 0.235f), true)],
            // A tower, the pump house beside it and the pipe between them, linked.
            Waterworks => [(Part(0.2f, -0.45f, 0, 0.12f, 0.12f), false), (Part(-0.2f, -0.4f, 0.2f, 0.16f, 0.11f), true),
                (Part(0, -0.43f, 0.1f, 0.1f, 0.02f), false)],
            _ => [(Part(-0.3f, -0.4f, 0.2f, 0.12f, 0.1f), false)],
        };

        private static GroundBox Part(float x, float z, float turn, float halfX, float halfZ) =>
            new(new Vector2(x, z), new Vector2(MathF.Cos(turn), MathF.Sin(turn)), new Vector2(halfX, halfZ));

        public IReadOnlyList<GroundBox?> UsualYard(WorkedSite site)
        {
            Vector2 Turned(Vector2 v) => site.Along * v.X + new Vector2(-site.Along.Y, site.Along.X) * v.Y;
            return [.. Parts(site.Improvement).Select(p => (GroundBox?)new GroundBox(site.Centre + Turned(p.Box.Centre), Turned(p.Box.Along), p.Box.Half)), null];
        }

        public IEnumerable<(GroundBox Ground, float Reach)> UsualFootprints(WorkedSite site) =>
            UsualYard(site).Where(b => b != null).Select(b => (new GroundBox(b!.Value.Centre, Vector2.UnitX, Vector2.Zero), b.Value.Half.X));

        public int HousePart(WorkedSite site) => Array.FindIndex(Parts(site.Improvement), p => p.House);

        public IReadOnlyList<int> LinksOf(WorkedSite site) => site.Improvement == Waterworks ? [0, 0, 0, 3] : [];

        public CropRows RowsOf(string crop) => crop switch
        {
            "corn" => new CropRows(0.25f, 0.21f, true),
            "grapes" => new CropRows(0.3f, 0.27f, true, 0.15f),
            "apples" => new CropRows(0.5f, 0.5f, false, 0.25f),
            _ => new CropRows(0.31f, 0.28f, false),
        };
    }

    /// <summary>A map that can be edited, with its layouts kept over the edits.</summary>
    private sealed class World
    {
        public const int Width = 14, Height = 10;
        private readonly TerrainSnapshot _land = TerrainTestMaps.Uniform(ReliefClass.Flat, Width, Height);
        private TerrainField? _field;
        public WorkedGround Kept { get; } = new(new Models());
        public SortedDictionary<int, (string Improvement, string? Crop, float Yaw, Vector2 Moved)> Sites { get; } = new();
        public Dictionary<int, RouteLook> Roads { get; } = new();

        public static int Tile(int col, int row) => row * Width + (col + Width) % Width;

        public World Work(int col, int row, string improvement = Farm, string? crop = null, float yaw = 0.2f)
        {
            Sites[Tile(col, row)] = (improvement, crop, yaw, Vector2.Zero);
            return this;
        }

        public World Road(params (int Col, int Row)[] tiles)
        {
            foreach (var (col, row) in tiles) Roads[Tile(col, row)] = RouteLook.Road;
            return this;
        }

        /// <summary>Edits the terrain, as a refresh of the map does: in a new snapshot, whether or not anything is different.</summary>
        public World Shape(Action<TerrainSnapshot> edit) { edit(_land); return this; }

        public Vector2 Centre(int col, int row) => CentreOf(_land.Grid.HexOf(new TileId(Tile(col, row))));

        private Vector2 CentreOf(Hex hex) { var (x, z) = hex.ToPixel(1); return new Vector2((float)x, (float)z); }

        /// <summary>The routes, planned anew every time.</summary>
        private Dictionary<TileId, RouteTilePlan> Routes()
        {
            var plans = new Dictionary<TileId, RouteTilePlan>();
            foreach (var (tile, look) in Roads)
            {
                var hex = _land.Grid.HexOf(new TileId(tile));
                var links = new List<RouteLinkInput>();
                for (int d = 0; d < 6; d++)
                    if (_land.Grid.Neighbor(new TileId(tile), d) is { } other && Roads.TryGetValue(other.Value, out var theirs))
                    {
                        uint pair = Hash32.Mix((uint)(Math.Min(tile, other.Value) * 1000 + Math.Max(tile, other.Value)));
                        links.Add(new RouteLinkInput(d, theirs, CentreOf(hex.Neighbor(d)), Hash32.Unit(pair, 1) * 2 - 1, Hash32.Unit(pair, 2) * 2 - 1, tile < other.Value));
                    }
                plans[new TileId(tile)] = RoutePlan.Plan(look, CentreOf(hex), links);
            }
            return plans;
        }

        /// <summary>Refreshes the layouts kept, asserts that they equal those planned from scratch, and returns the tiles planned.</summary>
        public int[] Refresh()
        {
            var snapshot = TerrainTestMaps.Copy(_land);
            _field = _field?.With(snapshot) ?? new TerrainField(snapshot, 5);
            var sites = Sites.Select(s => new WorkedSite(new TileId(s.Key), s.Value.Improvement, s.Value.Crop,
                CentreOf(_land.Grid.HexOf(new TileId(s.Key))) + s.Value.Moved, s.Value.Yaw, Hash32.Mix((uint)s.Key))).ToArray();
            Kept.Refresh(_field, sites, Routes());
            var fresh = new WorkedGround(new Models());
            fresh.Refresh(_field, sites, Routes());
            Assert.Equal(sites.Length, Kept.Count);
            Assert.Equal(sites.Length, fresh.Planned.Count);
            foreach (var site in sites)
            {
                var (kept, planned) = (Kept[site.Tile], fresh[site.Tile]);
                Assert.Equal(planned.Yard, kept.Yard);
                Assert.Equal(planned.Cells, kept.Cells);
                Assert.Equal(planned.Fields, kept.Fields);
            }
            return Kept.Planned.Select(t => t.Value).Order().ToArray();
        }
    }

    /// <summary>A farm at (5, 5) with a road and one at (8, 5) without, a plantation by the sea at (12, 1), a farm at the west
    /// seam (0, 7) and an orchard far from all of them.</summary>
    private static World Scene() => new World().Work(5, 5).Work(8, 5).Work(12, 1, Plantation, "cotton").Work(0, 7).Work(3, 1, Orchard, "apples")
        .Road((4, 5), (5, 5), (6, 5)).Shape(s => s.Relief[World.Tile(13, 1)] = ReliefClass.ShallowWater);

    private static readonly int Roadside = World.Tile(5, 5), Open = World.Tile(8, 5), Shore = World.Tile(12, 1), Seam = World.Tile(0, 7);

    [Theory]
    [InlineData(4, 6)]
    [InlineData(4, 5)]
    [InlineData(5, 6)]
    public void A_road_never_moves_linked_parts_apart(int from, int to)
    {
        var world = new World().Work(5, 5, Waterworks).Road([.. Enumerable.Range(from, to - from + 1).Select(c => (c, 5))]);
        world.Refresh();
        var tile = new TileId(World.Tile(5, 5));
        var usual = new Models().UsualYard(new WorkedSite(tile, Waterworks, null, world.Centre(5, 5), 0.2f, 0));
        var moved = world.Kept[tile].Yard!;
        var parts = moved.Take(3).Select(p => p!.Value).ToArray();
        // The road does take the ground they usually stand on.
        Assert.NotEqual(usual[0]!.Value.Centre, parts[0].Centre);
        float scale = parts[0].Half.X / usual[0]!.Value.Half.X;
        for (int i = 0; i < 3; i++)
        {
            var (a, b) = (usual[i]!.Value, usual[(i + 1) % 3]!.Value);
            var next = parts[(i + 1) % 3];
            // The same distance apart, and the same bearing and turn from one another, at the size built.
            Assert.Equal(Vector2.Distance(a.Centre, b.Centre) * scale, Vector2.Distance(parts[i].Centre, next.Centre), 4);
            Assert.Equal(Vector2.Dot(b.Centre - a.Centre, a.Along) * scale, Vector2.Dot(next.Centre - parts[i].Centre, parts[i].Along), 4);
            Assert.Equal(Vector2.Dot(a.Along, b.Along), Vector2.Dot(parts[i].Along, next.Along), 4);
        }
    }

    [Fact]
    public void Nothing_is_planned_again_while_nothing_changes()
    {
        var world = Scene();
        Assert.Equal(5, world.Refresh().Length);
        var before = world.Kept[new TileId(Roadside)];
        Assert.Empty(world.Refresh());
        Assert.Same(before, world.Kept[new TileId(Roadside)]);
        Assert.NotNull(before.Yard);
        Assert.NotEmpty(before.Fields);
        Assert.NotEmpty(world.Kept[new TileId(Shore)].Cells);
        Assert.NotEmpty(world.Kept[new TileId(Open)].Fields);
    }

    /// <summary>One edit of the scene, and the tiles whose layout it touches, no more.</summary>
    public static TheoryData<string> Edits => [.. AllEdits.Keys];

    private static readonly Dictionary<string, (Action<World> Edit, int[] Planned)> AllEdits = new()
    {
        ["another improvement"] = (w => w.Work(8, 5, Plantation), [Open]),
        ["another crop"] = (w => w.Work(12, 1, Plantation, "grapes"), [Shore]),
        ["fields instead of a crop"] = (w => w.Work(12, 1, Plantation), [Shore]),
        ["another turn"] = (w => w.Work(5, 5, yaw: -0.3f), [Roadside]),
        ["a model that stands elsewhere"] = (w => w.Sites[Open] = (Farm, null, 0.2f, new Vector2(0.1f, 0)), [Open]),
        ["a road onto the tile"] = (w => w.Road((8, 5)), [Open]),
        ["a road on the next tile"] = (w => w.Road((9, 5)), [Open]),
        ["a road off the next tile"] = (w => w.Roads.Remove(World.Tile(4, 5)), [Roadside]),
        ["a better road on the tile"] = (w => w.Roads[Roadside] = RouteLook.Railroad, [Roadside]),
        ["a better road on the next tile"] = (w => w.Roads[World.Tile(6, 5)] = RouteLook.Paved, [Roadside]),
        ["a road two tiles away"] = (w => w.Road((8, 7)), []),
        ["a road over the seam"] = (w => w.Road((-1, 7)), [Seam]),
        ["a road through the seam"] = (w => w.Road((-1, 7), (0, 7)), [Seam]),
        ["a farm on the next tile"] = (w => w.Work(9, 5), [Open, World.Tile(9, 5)]),
        ["a farm beside one on a road"] = (w => w.Work(6, 4), [Roadside, World.Tile(6, 4)]),
        ["a farm over the seam"] = (w => w.Work(-1, 7), [Seam, World.Tile(-1, 7)]),
        ["no farm any more"] = (w => w.Sites.Remove(Open), []),
        ["sea on the next tile"] = (w => w.Shape(s => s.Relief[World.Tile(9, 5)] = ReliefClass.ShallowWater), [Open]),
        ["more sea by the shore"] = (w => w.Shape(s => s.Relief[World.Tile(12, 0)] = ReliefClass.ShallowWater), [Shore]),
        ["unknown ground on the next tile"] = (w => w.Shape(s => s.Relief[World.Tile(9, 5)] = ReliefClass.Hidden), [Open]),
        ["sea over the seam"] = (w => w.Shape(s => s.Relief[World.Tile(-1, 7)] = ReliefClass.ShallowWater), [Seam]),
        ["a river along the tile"] = (w => w.Shape(s => TerrainTestMaps.SetRiver(s, Open, 1)), [Open]),
        ["a hill by the shore"] = (w => w.Shape(s => s.Relief[Shore] = ReliefClass.Hills), [Shore]),
        ["a hill inland, which takes no ground"] = (w => w.Shape(s => s.Relief[Open] = ReliefClass.Hills), []),
        ["sea far from everything"] = (w => w.Shape(s => s.Relief[World.Tile(5, 9)] = ReliefClass.ShallowWater), []),
    };

    [Theory]
    [MemberData(nameof(Edits))]
    public void Only_the_tiles_an_edit_touches_are_planned_again(string name)
    {
        var world = Scene();
        world.Refresh();
        var (edit, planned) = AllEdits[name];
        edit(world);
        Assert.Equal(planned.Order(), world.Refresh());
        Assert.Empty(world.Refresh());
    }

    /// <summary>A neighbour's buildings, and how far its own neighbour's fields reach, matter as much as what is on the tile.</summary>
    [Fact]
    public void A_change_passes_on_through_the_tiles_beside_it_only_as_far_as_it_reaches()
    {
        // A row of farms, a road through the first two: their fields keep off the patchwork of the others.
        var world = new World().Work(4, 4).Work(5, 4).Work(6, 4).Work(7, 4).Work(8, 4).Road((4, 4), (5, 4));
        world.Refresh();
        // The third grows corn now, round the same house: the second may use the ground its fields took, and the fourth's
        // patchwork may no longer reach over to it.
        world.Work(6, 4, crop: "corn");
        var planned = world.Refresh();
        Assert.Contains(World.Tile(5, 4), planned);
        Assert.Contains(World.Tile(6, 4), planned);
        Assert.Contains(World.Tile(7, 4), planned);
        Assert.DoesNotContain(World.Tile(8, 4), planned);
        // The last tile's house turns: its neighbour keeps off it, and no other tile is near enough.
        world.Work(8, 4, yaw: -0.4f);
        planned = world.Refresh();
        Assert.Contains(World.Tile(7, 4), planned);
        Assert.DoesNotContain(World.Tile(6, 4), planned);
    }

    [Fact]
    public void Another_map_starts_clean_and_a_tile_worked_twice_is_an_error()
    {
        var ground = new WorkedGround(new Models());
        WorkedSite Site(int tile) => new(new TileId(tile), Farm, null, new Vector2(3, 3), 0, 1);
        var none = new Dictionary<TileId, RouteTilePlan>();
        ground.Refresh(new TerrainField(TerrainTestMaps.Uniform(ReliefClass.Flat, 8, 8), 1), [Site(20), Site(21)], none);
        ground.Refresh(new TerrainField(TerrainTestMaps.Uniform(ReliefClass.Flat, 9, 8), 1), [Site(20)], none);
        Assert.Equal([new TileId(20)], ground.Planned);
        Assert.Equal(1, ground.Count);
        var field = new TerrainField(TerrainTestMaps.Uniform(ReliefClass.Flat, 9, 8), 1);
        Assert.Throws<ArgumentException>(() => ground.Refresh(field, [Site(20), Site(20)], none));
        // What a failed refresh leaves behind is not trusted.
        ground.Refresh(field, [Site(20)], none);
        Assert.Equal([new TileId(20)], ground.Planned);
    }

    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    public void Kept_layouts_equal_fresh_ones_after_every_edit(int seed)
    {
        var random = new Random(seed);
        int Any() => random.Next(World.Width * World.Height);
        string?[] crops = [null, null, "corn", "grapes", "apples", "cotton"];
        var world = new World();
        void Work(int tile) => world.Sites[tile] = (random.Next(3) switch { 0 => Farm, 1 => Plantation, _ => Orchard },
            crops[random.Next(crops.Length)], random.NextSingle() - 0.5f, Vector2.Zero);
        void Road(int tile) => world.Roads[tile] = random.Next(4) switch { 0 => RouteLook.Railroad, 1 => RouteLook.Paved, 2 => RouteLook.Maglev, _ => RouteLook.Road };
        void Edit()
        {
            int tile = Any();
            switch (random.Next(9))
            {
                case 0 or 1: Work(tile); break;
                case 2: world.Sites.Remove(tile); break;
                case 3 or 4: Road(tile); break;
                case 5: world.Roads.Remove(tile); break;
                case 6: world.Shape(s => s.Relief[tile] = (ReliefClass)random.Next(6)); break;
                case 7: world.Shape(s => TerrainTestMaps.SetRiver(s, tile, random.Next(6))); break;
                default: break;
            }
        }
        for (int i = 0; i < 30; i++) Work(Any());
        for (int i = 0; i < 25; i++) Road(Any());
        world.Refresh();
        int kept = 0;
        for (int step = 0; step < 14; step++)
        {
            for (int edits = random.Next(4); edits > 0; edits--) Edit();
            kept += world.Sites.Count - world.Refresh().Length;
        }
        Assert.True(kept > 100, $"only {kept} layouts were kept");
    }

    /// <summary>Where the ground is said to be the same, every height and river answer is; and an edit leaves most of a map so.</summary>
    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void Ground_said_to_be_the_same_has_the_same_heights_and_rivers(bool wrap)
    {
        var random = new Random(4);
        var land = TerrainTestMaps.Copy(TerrainTestMaps.Mixed(14, 10, seed: 3), wrap);
        var field = new TerrainField(TerrainTestMaps.Copy(land), 2);
        int same = 0, different = 0;
        for (int step = 0; step < 8; step++)
        {
            int edited = random.Next(land.Relief.Length);
            switch (step % 4)
            {
                case 0: land.Relief[edited] = (ReliefClass)random.Next(6); break;
                case 1: TerrainTestMaps.SetRiver(land, edited, random.Next(6)); break;
                case 2:
                    int edge = random.Next(6);
                    TerrainTestMaps.SetCliff(land, edited, edge);
                    land.CliffLifts[edited] |= (byte)(1 << edge);
                    break;
                default: land.Owner[edited]++; break;
            }
            var next = field.With(TerrainTestMaps.Copy(land));
            if (step % 4 == 3) Assert.True(next.SameGround(field));
            foreach (var tile in land.Grid.Tiles)
            {
                if (!next.SameGroundAt(field, tile)) { different++; continue; }
                same++;
                var (x, z) = land.Grid.HexOf(tile).ToPixel(1);
                for (int k = 0; k < 4; k++)
                {
                    double px = x + (random.NextDouble() * 2 - 1) * TerrainField.SameReach * 0.7, pz = z + (random.NextDouble() * 2 - 1) * TerrainField.SameReach * 0.7;
                    Assert.Equal(field.SurfaceHeightAt(px, pz), next.SurfaceHeightAt(px, pz));
                    Assert.Equal(field.Rivers.Near(px, pz), next.Rivers.Near(px, pz));
                }
            }
            field = next;
        }
        Assert.True(same > 600 && different > 50, $"{same} same, {different} different");
    }

    /// <summary>A river's water never stands above the water upstream, so lower ground at its source lowers its channel, and
    /// the ground beside it, all the way down.</summary>
    [Fact]
    public void Ground_far_down_a_river_changes_with_its_source()
    {
        var land = TerrainTestMaps.Uniform(ReliefClass.Hills, 20, 9);
        int Tile(int col, int row) => land.Grid.TileAt(col, row).Value;
        for (int col = 2; col < 14; col++)
        {
            TerrainTestMaps.SetRiver(land, Tile(col, 4), 4);
            TerrainTestMaps.SetRiver(land, Tile(col, 4), 5);
        }
        land.Relief[Tile(14, 4)] = land.Relief[Tile(14, 5)] = ReliefClass.ShallowWater;
        var before = new TerrainField(TerrainTestMaps.Copy(land), 2);
        for (int row = 3; row <= 6; row++)
            for (int col = 1; col <= 3; col++) land.Relief[Tile(col, row)] = ReliefClass.Flat;
        AssertDiffers(before, before.With(TerrainTestMaps.Copy(land)), Tile(9, 4));
    }

    /// <summary>A bluff stands lower toward the ends of the raised ground it belongs to, so more of that ground raises it.</summary>
    [Fact]
    public void Ground_on_a_bluff_changes_with_how_far_the_bluff_runs()
    {
        var land = TerrainTestMaps.Uniform(ReliefClass.Flat, 24, 9);
        void Raise(int col)
        {
            int tile = land.Grid.TileAt(col, 4).Value;
            TerrainTestMaps.SetCliff(land, tile, 5);
            land.CliffLifts[tile] |= 1 << 5;
        }
        // The end of the run is within reach of its height, but further off than any tile whose own data shapes the ground.
        for (int col = 2; col <= 12; col++) Raise(col);
        var before = new TerrainField(TerrainTestMaps.Copy(land), 2, new TerrainTuning { CliffEndTaper = 8 });
        for (int col = 13; col <= 18; col++) Raise(col);
        AssertDiffers(before, before.With(TerrainTestMaps.Copy(land)), land.Grid.TileAt(7, 4).Value);
    }

    /// <summary>The ground on a tile differs, and is said to.</summary>
    private static void AssertDiffers(TerrainField before, TerrainField after, int tile)
    {
        var (x, z) = after.Snapshot.Grid.HexOf(new TileId(tile)).ToPixel(1);
        Assert.Contains(Enumerable.Range(-6, 13), k => before.SurfaceHeightAt(x, z + k * 0.15) != after.SurfaceHeightAt(x, z + k * 0.15));
        Assert.False(after.SameGround(before));
        Assert.False(after.SameGroundAt(before, new TileId(tile)));
        Assert.True(after.SameGroundAt(after.With(TerrainTestMaps.Copy(after.Snapshot)), new TileId(tile)));
    }
}
