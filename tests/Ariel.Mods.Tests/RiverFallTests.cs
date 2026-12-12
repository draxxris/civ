using Ariel.Client;
using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;
using Xunit.Sdk;

namespace Ariel.Mods.Tests;

/// <summary>A river that reaches a cliff pours over it as a waterfall at one hex corner, over a ledge rock that sits on the
/// rock wall, and a river along a cliff edge runs on at the foot. These tests pin that geometry.</summary>
/// <remarks>Each theory builds one arrangement per layout and runs a group of checks on it, reporting every check that
/// fails. Every check runs in every turn, on the wrap seam and at both river widths: direction tables, the seam and
/// width-relative sizes change what it sees. Moving the strip to another tile (the chunk-line placements) changes which
/// chunk owns and meshes each piece of water, and the tile hashes that place the wall's columns and wiggle the river's
/// course. So checks that mesh the water or measure clearance from the columns (<see cref="Every"/>) also run in those
/// placements; checks on the river's course, the ground and the ledge alone (<see cref="FieldLayouts"/>) do not, since
/// another draw of the course's wiggle tests nothing new.</remarks>
public sealed class RiverFallTests
{
    // The strip's tiles, in its own frame (see Layout): the raised tile the river falls from, its raised neighbour to the
    // east the river comes down beside, and the low tiles to its south-east and south-west.
    private static readonly Hex High = new(0, 0), East = new(1, 0), Below = new(0, 1), West = new(-1, 1);

    /// <summary>One way to lay the strip on a <see cref="Size"/> × <see cref="Size"/> map: mirrored across its own line
    /// when <see cref="Mirror"/>, then turned <see cref="Turns"/> sixths of a circle anticlockwise (east to north-east),
    /// with its high tile at offset (<see cref="Col"/>, <see cref="Row"/>), on a map that wraps when <see cref="Wrap"/>,
    /// with rivers <see cref="RiverWidth"/> wide. Every direction and both ends of a curve reach the fall in one of the
    /// turns, and the placements put the fall on chunk lines and on the wrap seam.</summary>
    public sealed record Layout(string Name, int Turns = 0, bool Mirror = false, int Col = 10, int Row = 10, bool Wrap = false,
        double RiverWidth = 0.16, bool ChunkLine = false)
    {
        public const int Size = 16;

        private Hex Origin => HexGrid.FromOffset(Col, Row);

        /// <summary>Where a hex of the strip's frame lies on the map, unwrapped: near the high tile.</summary>
        public Hex Place(Hex h)
        {
            if (Mirror) h = new(h.Q + h.R, -h.R);
            for (int i = 0; i < Turns; i++) h = new(h.Q + h.R, -h.Q);
            return Origin + h;
        }

        /// <summary>The hex of the strip's frame a map hex lies at; on a wrapping map, its nearest copy.</summary>
        public Hex Unplace(Hex hex)
        {
            var h = hex - Origin;
            if (Wrap)
                h = new[] { h, new Hex(h.Q - Size, h.R), new Hex(h.Q + Size, h.R) }.MinBy(c => c.DistanceTo(new Hex(0, 0)));
            for (int i = 0; i < Turns; i++) h = new(-h.R, h.Q + h.R);
            return Mirror ? new(h.Q + h.R, -h.R) : h;
        }

        /// <summary>The map direction a direction of the strip's frame points in.</summary>
        public int Direction(int d) => ((Mirror ? 6 - d : d) + Turns) % 6;

        public override string ToString() => Name;
    }

    private static readonly Layout[] Layouts =
    [
        .. Enumerable.Range(0, 6).Select(t => new Layout($"turned {t}", t)),
        .. Enumerable.Range(0, 6).Select(t => new Layout($"mirrored, turned {t}", t, Mirror: true)),
        // Every column of a chunk, on and off a chunk row's line (row 10's centres lie on one).
        .. from col in Enumerable.Range(8, 4) from row in new[] { 9, 10 } where (col, row) != (10, 10)
           select new Layout($"at {col},{row}", Col: col, Row: row, ChunkLine: true),
        // The fall's corner on the seam, and on either side of it.
        new("across the seam at 15,9", Col: 15, Row: 9, Wrap: true),
        new("across the seam at 0,10", Col: 0, Row: 10, Wrap: true),
        new("across the seam at 15,10", Col: 15, Row: 10, Wrap: true),
        new("across the seam, turned 3", 3, Col: 0, Row: 10, Wrap: true),
        new("across the seam, mirrored, turned 2", 2, Mirror: true, Col: 15, Row: 9, Wrap: true),
        new("a narrow river", RiverWidth: 0.05),
        new("a wide river", RiverWidth: 0.3),
    ];

    /// <summary>Every layout, for checks on the meshes the chunks build or on the wall's columns.</summary>
    public static TheoryData<string> Every => new(Layouts.Select(l => l.Name));

    /// <summary>Every layout but the chunk-line placements, for checks on the river's course, the ground and the ledge.</summary>
    public static TheoryData<string> FieldLayouts => new(Layouts.Where(l => !l.ChunkLine).Select(l => l.Name));

    /// <summary>A strip of seven raised tiles through the high tile, along its frame's east-west line, with a wall on their
    /// south-west and south-east sides (or the tiles <paramref name="raised"/> lists, walled the same way), laid on the map
    /// as <paramref name="layout"/> says. With <paramref name="river"/>, a
    /// river comes down between the high tile and its east neighbour, runs along the wall edge of the high tile and on
    /// between the low tiles below it. With <paramref name="sea"/>, the low side is sea instead and the river ends at the
    /// wall. <paramref name="rivers"/>, when given, replaces that river with these edges (a tile and a direction, in the
    /// strip's frame). <paramref name="hills"/> lists tiles that stand a tier higher as hills, with no cliff to any
    /// neighbour.</summary>
    private static Scene Strip(string layout = "turned 0", bool cliff = true, bool river = true,
        bool sea = false, (Hex Tile, int Direction)[]? rivers = null, Hex[]? raised = null, Hex[]? hills = null)
    {
        var at = Layouts.Single(l => l.Name == layout);
        var s = new TerrainSnapshot(new MapSpec(Layout.Size, Layout.Size, at.Wrap));
        var grid = s.Grid;
        for (int i = 0; i < s.Relief.Length; i++)
        {
            s.Relief[i] = ReliefClass.Flat; s.Sight[i] = Sight.Visible;
            var h = at.Unplace(grid.HexOf(new TileId(i)));
            if (sea && h.R > 0) s.Relief[i] = ReliefClass.ShallowWater;
            if (hills != null && hills.Contains(h)) { s.Relief[i] = ReliefClass.Hills; s.Heights[i] = 1; continue; }
            if (raised != null ? !raised.Contains(h) : h.R != 0 || Math.Abs(h.Q) > 3) continue;
            s.Heights[i] = 1;
            if (!cliff) continue;
            foreach (int d in new[] { 4, 5 })
            {
                int dir = at.Direction(d), low = grid.Neighbor(new TileId(i), dir)!.Value.Value;
                s.Cliffs[i] |= (byte)(1 << dir); s.CliffLifts[i] |= (byte)(1 << dir);
                s.Cliffs[low] |= (byte)(1 << (dir + 3) % 6);
            }
        }
        rivers ??= !river ? [] : sea ? [(High, 0), (High, 5)] : [(High, 0), (High, 5), (Below, 3)];
        foreach (var (tile, d) in rivers)
        {
            int dir = at.Direction(d), t = grid.TileAt(at.Place(tile)).Value;
            s.Rivers[t] |= (byte)(1 << dir);
            s.Rivers[grid.Neighbor(new TileId(t), dir)!.Value.Value] |= (byte)(1 << (dir + 3) % 6);
        }
        return new Scene(new TerrainField(s, 3, new TerrainTuning { RiverWidth = at.RiverWidth }), at);
    }

    /// <summary>A strip laid out, with the meshes of the chunks within reach of its fall, each built once on first use.</summary>
    private sealed class Scene(TerrainField terrain, Layout layout)
    {
        private RiverMeshData[]? _riverParts;
        private RiverMeshData? _rivers;
        private WaterfallMeshData[]? _falls;

        public TerrainField Field => terrain;
        public Layout At => layout;

        /// <summary>Each chunk's river mesh.</summary>
        public RiverMeshData[] RiverParts =>
            _riverParts ??= [.. Chunks(terrain).Select(c => RiverMesher.Build(c, terrain)).OfType<RiverMeshData>()];

        /// <summary>The chunks' river meshes run together. Only its vertex attributes are meaningful: the indices of each
        /// part still count from that part's first vertex.</summary>
        public RiverMeshData Rivers => _rivers ??= new RiverMeshData(
            [.. RiverParts.SelectMany(p => p.Positions)], [.. RiverParts.SelectMany(p => p.Normals)],
            [.. RiverParts.SelectMany(p => p.Lanes)], [.. RiverParts.SelectMany(p => p.Flow)],
            [.. RiverParts.SelectMany(p => p.Info)], [.. RiverParts.SelectMany(p => p.Rock)], [.. RiverParts.SelectMany(p => p.Depth)],
            [.. RiverParts.SelectMany(p => p.Channel)],
            [.. RiverParts.SelectMany(p => p.Claim)], [.. RiverParts.SelectMany(p => p.SeaFloor)], [.. RiverParts.SelectMany(p => p.Shore)],
            [.. RiverParts.SelectMany(p => p.Indices)]);

        /// <summary>Each chunk's waterfall mesh.</summary>
        public WaterfallMeshData[] Falls =>
            _falls ??= [.. Chunks(terrain).Select(c => WaterfallMesher.Build(c, terrain)).OfType<WaterfallMeshData>()];

        public void Deconstruct(out TerrainField f, out Layout a) => (f, a) = (terrain, layout);
    }

    /// <summary>Runs every check on the scene and fails with all the checks that failed, by name.</summary>
    private static void Check(Scene scene, params Action<Scene>[] checks)
    {
        var failures = new List<string>();
        foreach (var check in checks)
        {
            try { check(scene); }
            catch (XunitException e) { failures.Add($"{check.Method.Name}: {e.Message}"); }
        }
        if (failures.Count > 0) throw new XunitException(string.Join(Environment.NewLine, failures));
    }

    /// <summary>The hex corner three tiles of the strip share: the mean of their centres, unwrapped.</summary>
    private static (double X, double Z) Corner(Layout at, params Hex[] tiles)
    {
        double x = 0, z = 0;
        foreach (var t in tiles)
        {
            var (px, pz) = at.Place(t).ToPixel(1);
            x += px / tiles.Length; z += pz / tiles.Length;
        }
        return (x, z);
    }

    /// <summary>An x difference between two points, taken the short way round a wrapping map.</summary>
    private static double Dx(TerrainField field, double dx) =>
        field.Snapshot.Grid.Spec.Wrap ? dx - field.Snapshot.Period * Math.Round(dx / field.Snapshot.Period) : dx;

    /// <summary>The chunks within reach of a fall, or all of them when there is none.</summary>
    private static IEnumerable<TerrainChunk> Chunks(TerrainField field)
    {
        var chunks = new TerrainChunks(field.Snapshot.Grid.Spec, field.Tuning).Chunks;
        var falls = field.Rivers.Falls;
        if (!falls.Any()) return chunks;
        return chunks.Where(c => falls.Any(f =>
            Math.Abs(Dx(field, f.X - (c.X0 + c.X1) / 2)) < (c.X1 - c.X0) / 2 + 3 &&
            Math.Abs(f.Z - (c.Z0 + c.Z1) / 2) < (c.Z1 - c.Z0) / 2 + 3));
    }

    // A river comes down between two raised tiles, falls over the wall at the corner they share and runs on at the foot.

    [Theory, MemberData(nameof(FieldLayouts))]
    public void A_river_along_a_cliff_falls_at_its_corner_and_runs_on_along_the_foot(string layout) => Check(Strip(layout),
        FallsAtTheCornerBetweenTheRaisedTiles, GathersToTheWidthOfTheLipBeforeItFalls,
        StartsAtTheFootUnderItsFallNotOnTheBrinkAboveIt, RunsInShortStepsWithNoJumpBetweenSamples,
        ReachesItsFallRunningStraightOutOverTheLipWithoutAKink, RunsStraightAlongTheLipUnderItsFallInsteadOfTurningIntoTheCorner,
        MeetsTheRiverItRunsOnIntoAtOnePointWithOneDirection, RunsOntoItsFallLevelWithItsBanks,
        LedgeStandsNoLowerThanThePlateauBehindAnyPartOfItsLip);

    [Theory, MemberData(nameof(Every))]
    public void The_water_of_a_river_along_a_cliff_runs_among_the_columns_and_is_meshed_over_and_under_its_fall(string layout) =>
        Check(Strip(layout), RunsAgainstTheFaceAfterItsFallAndTheCliffKeepsItsStep,
        RunsOnUnderTheLedgeAndTheTongueLiesOverItWithNoGroundBetween, SoftensInAtTheStartOfTheFootRiverInsteadOfEndingInACut,
        NoGroundShowsThroughTheWaterRunningOntoAFall, ChurnsAgainstTheRockColumnsAndNowhereElse,
        SheetIsAsNarrowAsItsLipAndFallsFromTheLedgeToTheFoot, PoolStaysInTheChannelOfTheRiverAlongTheFoot,
        LiesLevelFromWaterlineToWaterline, GroundUnderTheRiverAlongTheFootStandsNoHigherThanItsWater);

    private static void FallsAtTheCornerBetweenTheRaisedTiles(Scene scene)
    {
        var (field, at) = scene;
        var curve = Assert.Single(field.Rivers.Curves, c => c.Fall != null);
        var fall = curve.Fall!;
        Assert.True(fall.AlongFoot);
        var (cx, cz) = Corner(at, High, East, Below);
        Assert.True(Math.Abs(Dx(field, fall.X - cx)) < 1e-6 && Math.Abs(fall.Z - cz) < 1e-6, "the fall is not at the corner the water arrives at");
        var (lx, lz) = at.Place(Below).ToPixel(1);
        Assert.True(fall.DirectionX * (lx - cx) + fall.DirectionZ * (lz - cz) > 0, "the fall does not drop towards the low tile");
    }

    private static void RunsAgainstTheFaceAfterItsFallAndTheCliffKeepsItsStep(Scene scene)
    {
        var field = scene.Field;
        var curve = field.Rivers.Curves.Single(c => c.Fall != null);
        // The middle of the edge's curve lies just out from the drawn face, on the line the wall's columns stand on.
        int mid = curve.Count / 2;
        var (fx, fz, nx, nz) = field.DrawPoint(curve.X[mid], curve.Z[mid], TerrainField.FaceSnap);
        Assert.True(nx != 0 || nz != 0, "no face beside the river");
        double out_ = (curve.X[mid] - fx) * nx + (curve.Z[mid] - fz) * nz;
        Assert.True(out_ > 0 && out_ < 0.2, $"the river runs {out_:F2} out from the face, not against it");
        // The ground still steps at the face beside it: the trough does not cut into the brink.
        double drop = field.HeightAt(fx - nx * 0.2, fz - nz * 0.2) - field.HeightAt(fx + nx * 0.12, fz + nz * 0.12);
        Assert.True(drop > 0.8 * field.Tuning.CliffRise, $"the cliff beside the river drops only {drop:F2}");
        // The wall's columns there stand with their feet in the channel, below the water.
        double water = field.HeightAt(curve.X[mid], curve.Z[mid]) + field.Rivers.Carve(curve.X[mid], curve.Z[mid]);
        var near = field.CliffRocks(fx - 0.3, fx + 0.3, fz - 0.3, fz + 0.3)
            .Where(r => Dx(field, r.X - fx) * Dx(field, r.X - fx) + (r.Z - fz) * (r.Z - fz) < 0.15 * 0.15).ToArray();
        Assert.NotEmpty(near);
        Assert.All(near, r => Assert.True(r.Y < water, $"a column stands at {r.Y:F3}, above the water at {water:F3}"));
    }

    private static void GathersToTheWidthOfTheLipBeforeItFalls(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var upstream = field.Rivers.Curves.Where(c => c.Fall == null).SelectMany(c => new[]
        {
            (c.X[0], c.Z[0], c.Width[0]), (c.X[^1], c.Z[^1], c.Width[^1]),
        }).Where(e => Math.Abs(Dx(field, e.Item1 - fall.X)) < 1e-6 && Math.Abs(e.Item2 - fall.Z) < 1e-6).ToArray();
        Assert.NotEmpty(upstream);
        Assert.All(upstream, e => Assert.True(e.Item3 <= fall.HalfWidth + 1e-9,
            $"water {e.Item3:F2} wide reaches a lip {fall.HalfWidth:F2} wide"));
    }

    private static void RunsOnUnderTheLedgeAndTheTongueLiesOverItWithNoGroundBetween(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var ledge = field.LedgeOf(fall);
        double Along(double x, double z) => Dx(field, x - ledge.X) * ledge.DirectionX + (z - ledge.Z) * ledge.DirectionZ;
        double Side(double x, double z) => Math.Abs(-Dx(field, x - ledge.X) * ledge.DirectionZ + (z - ledge.Z) * ledge.DirectionX);
        double high = ledge.Foot + 0.5 * (ledge.Y - ledge.Foot);

        // The river's water runs on, unfaded, to the back of the ledge rock...
        var river = scene.Rivers;
        double reach = double.MinValue;
        for (int v = 0; v < river.VertexCount; v++)
        {
            double x = river.Positions[v * 3], y = river.Positions[v * 3 + 1], z = river.Positions[v * 3 + 2];
            if (y < high || Side(x, z) > fall.HalfWidth || river.Info[v * 2] < 0.99) continue;
            reach = Math.Max(reach, Along(x, z));
        }
        Assert.True(reach >= -ledge.BackIn, $"the river stops {-ledge.BackIn - reach:F3} short of the ledge rock");

        // ...where the tongue already lies on top of it, fully faded in.
        var falls = Assert.Single(scene.Falls);
        double tongue = double.MaxValue;
        for (int v = 0; v < falls.WaterVertexCount; v++)
            if (falls.WaterInfo[v * 4] == WaterfallMesher.Lip && falls.WaterInfo[v * 4 + 3] > 0.99)
                tongue = Math.Min(tongue, Along(falls.WaterPositions[v * 3], falls.WaterPositions[v * 3 + 2]));
        Assert.True(tongue <= reach, $"the tongue starts {tongue - reach:F3} past the end of the river");
    }

    private static void StartsAtTheFootUnderItsFallNotOnTheBrinkAboveIt(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var ledge = field.LedgeOf(fall);
        var foot = field.Rivers.Curves.Single(c => c.Fall == fall);
        double half = ledge.Foot + 0.5 * (ledge.Y - ledge.Foot);
        int start = fall.AtStart ? 0 : foot.Count - 1, far = foot.Count - 1 - start;
        double Side(int i) => -Dx(field, foot.X[i] - ledge.X) * ledge.DirectionZ + (foot.Z[i] - ledge.Z) * ledge.DirectionX;
        double downstream = Math.Sign(Side(far));
        // From under the middle of the sheet on, the river runs at the foot. (Back from there it may run in under the
        // brink of a raised tile beside the fall, which hides it.)
        for (int i = 0; i < foot.Count; i++)
            if (Side(i) * downstream >= 0)
                Assert.True(field.HeightAt(foot.X[i], foot.Z[i]) < half, $"sample {i} of the foot river stands on the brink");
        double side = Math.Abs(Side(start));
        // It starts at the far side of the sheet, so its water lies under all of it.
        Assert.True(Side(start) * downstream <= -fall.HalfWidth + 1e-9, $"the foot river starts {side:F3} along the wall from its fall, under its sheet");
    }

    private static void RunsInShortStepsWithNoJumpBetweenSamples(Scene scene)
    {
        foreach (var c in scene.Field.Rivers.Curves)
            for (int i = 1; i < c.Count; i++)
            {
                double dx = c.X[i] - c.X[i - 1], dz = c.Z[i] - c.Z[i - 1], step = Math.Sqrt(dx * dx + dz * dz);
                Assert.True(step < 2 * RiverNetwork.SampleStep, $"a river jumps {step:F2} between samples {i - 1} and {i}");
            }
    }

    private static void ReachesItsFallRunningStraightOutOverTheLipWithoutAKink(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var feed = field.Rivers.Curves.Single(c => c.Feeds == fall);
        int end = feed.FeedsAtStart ? 0 : feed.Count - 1, step = feed.FeedsAtStart ? 1 : -1;
        // Its last segment heads out over the lip, the way the water runs on onto the ledge.
        double dx = (feed.X[end] - feed.X[end + step]), dz = (feed.Z[end] - feed.Z[end + step]);
        double cos = (dx * fall.DirectionX + dz * fall.DirectionZ) / Math.Sqrt(dx * dx + dz * dz);
        Assert.True(cos > Math.Cos(Math.PI / 36), $"the river reaches its fall {Math.Acos(cos) * 180 / Math.PI:F0} degrees off the way it pours");
        // And it turns there gently: no two segments near the fall meet at a sharp angle.
        for (int i = end + step; Math.Abs(i - end) < feed.Count / 2; i += step)
        {
            double ax = feed.X[i] - feed.X[i + step], az = feed.Z[i] - feed.Z[i + step];
            double bx = feed.X[i - step] - feed.X[i], bz = feed.Z[i - step] - feed.Z[i];
            double turn = Math.Acos(Math.Clamp((ax * bx + az * bz) / Math.Sqrt((ax * ax + az * az) * (bx * bx + bz * bz)), -1, 1));
            Assert.True(turn < Math.PI / 12, $"the river turns {turn * 180 / Math.PI:F0} degrees at sample {i} by its fall");
        }
    }

    private static void RunsStraightAlongTheLipUnderItsFallInsteadOfTurningIntoTheCorner(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var foot = field.Rivers.Curves.Single(c => c.Fall == fall);
        for (int i = 0; i < foot.Count; i++)
        {
            double along = Dx(field, foot.X[i] - fall.X) * -fall.DirectionZ + (foot.Z[i] - fall.Z) * fall.DirectionX;
            if (Math.Abs(along) > fall.HalfWidth) continue;
            // Under the sheet its course lies across the fall's direction, so the water the sheet lands in is square to it.
            double out_ = Math.Abs(foot.TX[i] * fall.DirectionX + foot.TZ[i] * fall.DirectionZ);
            Assert.True(out_ < Math.Sin(Math.PI / 18), $"sample {i} of the foot river turns {Math.Asin(out_) * 180 / Math.PI:F0} degrees off the lip under its fall");
        }
    }

    private static void MeetsTheRiverItRunsOnIntoAtOnePointWithOneDirection(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var foot = field.Rivers.Curves.Single(c => c.Fall == fall);
        int node = fall.AtStart ? foot.Link.B : foot.Link.A, end = fall.AtStart ? foot.Count - 1 : 0;
        var next = field.Rivers.Curves.Where(c => c != foot && (c.Link.A == node || c.Link.B == node)).ToArray();
        Assert.NotEmpty(next);
        foreach (var c in next)
        {
            int e = c.Link.A == node ? 0 : c.Count - 1;
            double gx = Dx(field, c.X[e] - foot.X[end]), gz = c.Z[e] - foot.Z[end];
            double gap = Math.Sqrt(gx * gx + gz * gz);
            Assert.True(gap < 1e-9, $"the rivers meet {gap:F3} apart");
            double turn = Math.Abs(c.TX[e] * foot.TZ[end] - c.TZ[e] * foot.TX[end]);
            Assert.True(turn < 1e-9, $"the rivers meet at an angle ({turn:F3})");
        }
    }

    private static void SoftensInAtTheStartOfTheFootRiverInsteadOfEndingInACut(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var foot = field.Rivers.Curves.Single(c => c.Fall == fall);
        int start = fall.AtStart ? 0 : foot.Count - 1;
        var river = scene.Rivers;
        int ends = 0;
        for (int v = 0; v < river.VertexCount; v++)
        {
            double x = river.Positions[v * 3], z = river.Positions[v * 3 + 2];
            // The lanes of the river's first section lie on the line across it through its start sample, each its share of
            // the width out from it (the river feeding the fall reaches that line too, under the lip, at other points).
            double dx = Dx(field, x - foot.X[start]), dz = z - foot.Z[start];
            if (Math.Abs(dx * foot.TX[start] + dz * foot.TZ[start]) > 1e-4) continue;
            double side = -dx * foot.TZ[start] + dz * foot.TX[start];
            if (Math.Abs(side - river.Lanes[v * 2] * foot.Width[start]) > 1e-4) continue;
            ends++;
            Assert.True(river.Info[v * 2] < 0.2, $"the foot river's start shows {river.Info[v * 2]:F2}, a cut across it");
        }
        Assert.True(ends > 0, "no section at the foot river's start");
    }

    private static void NoGroundShowsThroughTheWaterRunningOntoAFall(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var ledge = field.LedgeOf(fall);
        var lattice = new TerrainLattice(field);
        foreach (var river in scene.RiverParts)
            for (int t = 0; t < river.Indices.Length; t += 3)
            {
                int a = river.Indices[t], b = river.Indices[t + 1], c = river.Indices[t + 2];
                // Water triangles on the plateau within reach of the brink, where the drawn ground rounds down. (A river
                // along the foot that runs in under the brink keeps to the foot's level, hidden by the raised ground.)
                if (new[] { a, b, c }.Any(v => Math.Abs(river.Lanes[v * 2]) > 1 || river.Info[v * 2] < 0.5 ||
                    river.Positions[v * 3 + 1] < ledge.Brim - 0.1)) continue;
                double mx = (river.Positions[a * 3] + river.Positions[b * 3] + river.Positions[c * 3]) / 3;
                double mz = (river.Positions[a * 3 + 2] + river.Positions[b * 3 + 2] + river.Positions[c * 3 + 2]) / 3;
                double behind = -(Dx(field, mx - ledge.X) * ledge.DirectionX + (mz - ledge.Z) * ledge.DirectionZ);
                if (behind < ledge.BackIn || behind > FallLedge.BrimReach) continue;
                if (Math.Abs(-Dx(field, mx - ledge.X) * ledge.DirectionZ + (mz - ledge.Z) * ledge.DirectionX) > 0.4) continue;
                // Inside the triangle the ground may not rise above the water by more than the lift the water is drawn with.
                foreach (var (u, w) in new[] { (1 / 3.0, 1 / 3.0), (0.5, 0.5), (0.5, 0), (0, 0.5), (0.2, 0.6), (0.6, 0.2), (0.2, 0.2) })
                {
                    double l = 1 - u - w;
                    double x = river.Positions[a * 3] * l + river.Positions[b * 3] * u + river.Positions[c * 3] * w;
                    double y = river.Positions[a * 3 + 1] * l + river.Positions[b * 3 + 1] * u + river.Positions[c * 3 + 1] * w;
                    double z = river.Positions[a * 3 + 2] * l + river.Positions[b * 3 + 2] * u + river.Positions[c * 3 + 2] * w;
                    double over = lattice.Sample(x, z).Height - y;
                    Assert.True(over < 0.015, $"the ground shows {over:F4} through the water {behind:F2} behind the brink");
                }
            }
    }

    private static void ChurnsAgainstTheRockColumnsAndNowhereElse(Scene scene)
    {
        var field = scene.Field;
        var river = scene.Rivers;
        var rocks = field.CliffRocks(0, field.Period, -3, 30).ToArray();
        int against = 0;
        for (int v = 0; v < river.VertexCount; v++)
        {
            if (Math.Abs(river.Lanes[v * 2]) > 1) continue;
            double x = river.Positions[v * 3], z = river.Positions[v * 3 + 2];
            double nearest = rocks.Min(r => Math.Sqrt(Dx(field, r.X - x) * Dx(field, r.X - x) + (r.Z - z) * (r.Z - z)));
            // Water standing among the columns churns; water well clear of every column does not.
            if (nearest < 0.05) { Assert.True(river.Rock[v] > 0.9, $"water {nearest:F2} from a column shows rock {river.Rock[v]:F2}"); against++; }
            if (nearest > 0.6) Assert.Equal(0f, river.Rock[v]);
        }
        Assert.True(against > 0, "no water stands among the wall's columns");
    }

    private static void SheetIsAsNarrowAsItsLipAndFallsFromTheLedgeToTheFoot(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var ledge = field.LedgeOf(fall);
        var data = Assert.Single(scene.Falls);
        int sheet = 0;
        double lowest = double.MaxValue, highest = double.MinValue;
        for (int v = 0; v < data.WaterVertexCount; v++)
        {
            float part = data.WaterInfo[v * 4];
            if (part is not (WaterfallMesher.Lip or WaterfallMesher.Sheet)) continue;
            sheet++;
            double x = Dx(field, data.WaterPositions[v * 3] - fall.X), y = data.WaterPositions[v * 3 + 1], z = data.WaterPositions[v * 3 + 2] - fall.Z;
            double side = Math.Abs(-x * fall.DirectionZ + z * fall.DirectionX);
            // Mesh positions are single precision: a few millionths of a unit over is rounding, not overreach.
            Assert.True(side <= fall.HalfWidth + 1e-4, $"the sheet reaches {side:F4} along the cliff, past its lip at {fall.HalfWidth:F4}");
            lowest = Math.Min(lowest, y);
            highest = Math.Max(highest, y);
        }
        Assert.True(sheet > 0, "the fall has no sheet");
        Assert.True(highest >= ledge.Y, "the water does not run over the ledge's top");
        Assert.True(lowest < ledge.Foot + 0.03, $"the sheet stops at {lowest:F2}, above the foot at {ledge.Foot:F2}");
        Assert.NotEmpty(data.Mist.Indices);
    }

    private static void PoolStaysInTheChannelOfTheRiverAlongTheFoot(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var (lx, lz) = field.LedgeOf(fall).Landing;
        var data = Assert.Single(scene.Falls);
        for (int v = 0; v < data.WaterVertexCount; v++)
        {
            if (data.WaterInfo[v * 4] != WaterfallMesher.Pool || data.WaterInfo[v * 4 + 3] == 0) continue;
            double x = data.WaterPositions[v * 3], z = data.WaterPositions[v * 3 + 2];
            Assert.True(field.Rivers.Near(x, z), $"the pool reaches ({x:F2}, {z:F2}), out of the river's channel");
        }
        Assert.True(field.Rivers.Near(lx, lz), "the sheet lands outside the river along the foot");
    }

    private static void RunsOntoItsFallLevelWithItsBanks(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var ledge = field.LedgeOf(fall);
        // Just behind the ledge, on the plateau, the channel is barely cut into the ground.
        double x = fall.X - fall.DirectionX * (ledge.BackIn + 0.1), z = fall.Z - fall.DirectionZ * (ledge.BackIn + 0.1);
        double carve = field.Rivers.Carve(x, z);
        Assert.True(carve < 0.01, $"the river runs onto its fall {carve:F3} below its banks");
    }

    /// <summary>Where the brink runs slantwise across the lip, the ground behind the ledge's origin is already rounding
    /// down over the edge. A slab set by that ground alone sank below the plateau beside it, and the wall columns, capped
    /// under the slab, hid the sheet from the open water.</summary>
    private static void LedgeStandsNoLowerThanThePlateauBehindAnyPartOfItsLip(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var ledge = field.LedgeOf(fall);
        for (int k = 0; k <= 8; k++)
        {
            double s = fall.HalfWidth * (k / 4.0 - 1);
            double x = fall.X - fall.DirectionZ * s - fall.DirectionX * 0.25, z = fall.Z + fall.DirectionX * s - fall.DirectionZ * 0.25;
            double ground = field.HeightAt(x, z);
            Assert.True(ground <= ledge.Y, $"the plateau {s:F2} across the lip stands {ground - ledge.Y:F3} above the ledge");
        }
    }

    /// <summary>Water is level across: a cross-section's water lanes all lie at one height, along the foot of a wall (with
    /// a fall or without one) as anywhere else. Where the ground rises above that level, it hides the water instead, except
    /// running onto a fall, where the water follows ground standing only a little above it, so no lane rises further.</summary>
    private static void LiesLevelFromWaterlineToWaterline(Scene scene)
    {
        var data = scene.Rivers;
        for (int v = 0; v < data.VertexCount;)
        {
            int end = v;
            double lo = double.MaxValue, hi = double.MinValue;
            for (; end < data.VertexCount && data.Lanes[end * 2 + 1] == data.Lanes[v * 2 + 1]; end++)
            {
                if (Math.Abs(data.Lanes[end * 2]) > 1) continue;
                double y = data.Positions[end * 3 + 1];
                (lo, hi) = (Math.Min(lo, y), Math.Max(hi, y));
            }
            Assert.True(hi - lo <= RiverMesher.LatticeProud + 1e-4, $"the water across a section at ({data.Positions[v * 3]:F2}, {data.Positions[v * 3 + 2]:F2}) tilts by {hi - lo:F3}");
            v = end;
        }
    }

    /// <summary>The low side climbs towards a wall over an apron of cliff lift, which reaches well out near the end of a run
    /// of wall. Under the water of a river along the foot it is taken away, so that ground does not rise through the level
    /// water and pinch the river to a sliver against the rocks. Its outer half is checked: the inner half runs in under the
    /// wall's columns.</summary>
    private static void GroundUnderTheRiverAlongTheFootStandsNoHigherThanItsWater(Scene scene)
    {
        var field = scene.Field;
        var foot = field.Rivers.Curves.Single(c => c.Foot != null);
        var river = scene.Rivers;
        for (int v = 0; v < river.VertexCount; v++)
        {
            // The water inside its waterlines: on the waterlines it meets the ground, which may stand a little above
            // it on the higher shore where the river rounds a corner.
            double across = river.Lanes[v * 2];
            if (Math.Abs(across) >= 1) continue;
            double x = river.Positions[v * 3], y = river.Positions[v * 3 + 1], z = river.Positions[v * 3 + 2];
            // Only the foot river's own water, on its open side of the centre line.
            int i = Enumerable.Range(0, foot.Count).MinBy(k => Math.Pow(Dx(field, x - foot.X[k]), 2) + Math.Pow(z - foot.Z[k], 2));
            double dx = Dx(field, x - foot.X[i]), dz = z - foot.Z[i];
            double along = dx * foot.TX[i] + dz * foot.TZ[i];
            // Past either end lies the river it runs on into, beyond the end of the wall.
            if (Math.Abs(along) > RiverNetwork.SampleStep || i == 0 && along < -1e-6 || i == foot.Count - 1 && along > 1e-6) continue;
            double side = dx * foot.Foot!.DirectionX + dz * foot.Foot.DirectionZ;
            if (side < 0.25 * foot.Width[i] || side > 0.95 * foot.Width[i]) continue;
            // The water lies flat, so the ground may stand under it by up to the lift it is drawn with (river.gdshader,
            // depth_rise), which still draws the water over it.
            double ground = field.HeightAt(x, z);
            Assert.True(ground <= y + 0.015, $"the ground stands {ground - y:F4} above the water at ({x:F2}, {z:F2}), {side / foot.Width[i]:F2} of the way out");
        }
    }

    /// <summary>Every river, waterfall and mist mesh the chunks build is well formed, whatever it looks like: whole
    /// triangles of three distinct in-range indices, every per-vertex array as long as the positions say, finite
    /// positions and normals, and each connected piece a single sheet with no holes or joins (V − E + F is 1 for each
    /// piece), as every strip, sheet, pool and puff the builders emit is.</summary>
    [Theory]
    [InlineData("turned 0", false)]
    [InlineData("across the seam at 0,10", false)]
    [InlineData("turned 0", true)]
    public void Every_water_mesh_is_whole_triangles_over_finite_vertices_in_single_sheets(string layout, bool sea)
    {
        var scene = Strip(layout, sea: sea);
        Assert.NotEmpty(scene.Falls);
        foreach (var (part, river) in scene.RiverParts.Select((r, i) => ($"river {i}", r)))
            AssertSheets(part, river.Positions, river.Indices, (river.Normals, 3), (river.Lanes, 2), (river.Flow, 2),
                (river.Info, 2), (river.Rock, 1), (river.Depth, 1), (river.Claim, 1));
        foreach (var (part, fall) in scene.Falls.Select((f, i) => ($"fall {i}", f)))
        {
            AssertSheets(part + " water", fall.WaterPositions, fall.WaterIndices, (fall.WaterNormals, 3), (fall.WaterLanes, 2),
                (fall.WaterInfo, 4));
            AssertSheets(part + " mist", fall.Mist.Positions, fall.Mist.Indices, (fall.Mist.Corners, 2), (fall.Mist.Info, 4));
        }
    }

    private static void AssertSheets(string part, float[] positions, int[] indices, params (float[] Values, int Width)[] attributes)
    {
        Assert.True(positions.Length % 3 == 0, $"{part}: {positions.Length} position floats");
        int vertices = positions.Length / 3;
        foreach (var (values, width) in attributes)
            Assert.True(values.Length == vertices * width, $"{part}: {values.Length} floats for {vertices} vertices of {width}");
        Assert.True(positions.All(float.IsFinite), $"{part}: a position is not finite");
        if (attributes.Length > 0 && attributes[0].Width == 3)
            Assert.True(attributes[0].Values.All(float.IsFinite), $"{part}: a normal is not finite");
        Assert.True(indices.Length % 3 == 0, $"{part}: {indices.Length} indices");
        var root = Enumerable.Range(0, vertices).ToArray();
        int Find(int v) => root[v] == v ? v : root[v] = Find(root[v]);
        var edges = new HashSet<(int, int)>();
        var used = new HashSet<int>();
        for (int t = 0; t < indices.Length; t += 3)
        {
            int a = indices[t], b = indices[t + 1], c = indices[t + 2];
            Assert.True(new[] { a, b, c }.All(i => i >= 0 && i < vertices), $"{part}: triangle {t / 3} ({a}, {b}, {c}) of {vertices} vertices");
            Assert.True(a != b && b != c && a != c, $"{part}: triangle {t / 3} ({a}, {b}, {c}) repeats a vertex");
            foreach (var (u, v) in new[] { (a, b), (b, c), (c, a) })
            {
                edges.Add((Math.Min(u, v), Math.Max(u, v)));
                root[Find(u)] = Find(v);
            }
            used.UnionWith([a, b, c]);
        }
        int pieces = used.Select(Find).Distinct().Count();
        Assert.True(used.Count - edges.Count + indices.Length / 3 == pieces,
            $"{part}: {used.Count} vertices, {edges.Count} edges and {indices.Length / 3} triangles in {pieces} pieces");
    }

    // A river that ends at the wall over the sea pours out of its mouth.

    [Theory, MemberData(nameof(Every))]
    public void A_mouth_over_a_sea_cliff_falls_clear_of_the_wall_and_the_sea_stacks(string layout) => Check(Strip(layout, sea: true),
        MouthFallsAndTheRockWallStaysUnderTheWater, NoRockStandsWhereAFallLands, LedgeStandsNoLowerThanThePlateauBehindAnyPartOfItsLip);

    private static void NoRockStandsWhereAFallLands(Scene scene)
    {
        var field = scene.Field;
        var fall = field.Rivers.Falls.Single();
        var ledge = field.LedgeOf(fall);
        double half = FallLedge.Width * ledge.Scale / 2;
        foreach (var rock in field.CliffRocks(fall.X - 1, fall.X + 1, fall.Z - 1, fall.Z + 1))
        {
            double dx = Dx(field, rock.X - ledge.X), dz = rock.Z - ledge.Z;
            double along = dx * ledge.DirectionX + dz * ledge.DirectionZ, side = Math.Abs(-dx * ledge.DirectionZ + dz * ledge.DirectionX);
            // Its broad foot counts: one centred beside a narrow sheet still stands in front of it.
            double radius = TerrainField.CliffRockRadius * rock.Scale;
            Assert.False(side - radius <= half && along > ledge.NoseOut && along <= ledge.NoseOut + 0.2,
                $"a column stands {along - ledge.NoseOut:F2} out from the nose, its foot {half - side + radius:F2} across the sheet");
        }
        foreach (var stack in field.SeaStacks)
        {
            double dx = Dx(field, stack.X - ledge.X), dz = stack.Z - ledge.Z;
            Assert.True(dx * dx + dz * dz > 0.6 * 0.6, $"a sea stack stands {Math.Sqrt(dx * dx + dz * dz):F2} from the fall");
        }
    }

    private static void MouthFallsAndTheRockWallStaysUnderTheWater(Scene scene)
    {
        var (field, at) = scene;
        var mouth = Assert.Single(field.Rivers.Curves, c => c.Link.Kind == RiverLinkKind.Mouth);
        var fall = Assert.IsType<RiverFall>(mouth.Fall);
        Assert.False(fall.AlongFoot);
        var (sx, sz) = at.Place(Below).ToPixel(1);
        Assert.True(fall.DirectionX * Dx(field, sx - fall.X) + fall.DirectionZ * (sz - fall.Z) > 0, "the fall points away from the sea");
        var ledge = field.LedgeOf(fall);
        double half = FallLedge.Width * ledge.Scale / 2, slab = ledge.Y - FallLedge.SlabDepth * ledge.Scale * ledge.Stretch;
        bool[] meets = new bool[2];
        foreach (var rock in field.CliffRocks(fall.X - 1, fall.X + 1, fall.Z - 1, fall.Z + 1))
        {
            double dx = Dx(field, rock.X - ledge.X), dz = rock.Z - ledge.Z;
            double along = dx * ledge.DirectionX + dz * ledge.DirectionZ, side = -dx * ledge.DirectionZ + dz * ledge.DirectionX;
            double radius = TerrainField.CliffRockRadius * rock.Scale;
            // The wall meets the ledge on a side of the lip where a column stands under the ledge, or the foot of one
            // beside it reaches the ledge's side (the ledge's own body fills the face between).
            if (along >= -ledge.BackIn - radius && along <= ledge.NoseOut + radius)
                for (int k = 0; k < 2; k++)
                    if ((2 * k - 1) * side >= -half && Math.Abs(side) - radius <= half + 0.01) meets[k] = true;
            if (Math.Abs(side) > half || along < -ledge.BackIn || along > ledge.NoseOut) continue;
            double lean = Math.Sqrt(rock.TiltX * rock.TiltX + rock.TiltZ * rock.TiltZ);
            double top = rock.Y + TerrainField.CliffRockHeight * rock.Scale * rock.Stretch * Math.Cos(lean);
            Assert.True(top <= slab + 0.01, $"a wall column under the ledge stands at {top:F3}, through the slab at {slab:F3}");
        }
        Assert.True(meets[0] && meets[1], $"the wall does not meet the ledge on {(meets[0] ? "one side" : meets[1] ? "the other side" : "either side")}, so it has a gap");
    }

    // Rivers that meet a wall without pouring over it.

    [Theory, MemberData(nameof(Every))]
    public void A_river_that_does_not_pour_over_a_wall_has_no_fall_and_lies_level(string layout)
    {
        // The edge between the high tile and its east neighbour, ending at the corner on the wall with nothing beyond it.
        Check(Strip(layout, rivers: [(High, 0)]), EndsAtACornerOnABrinkWithNoFall);
        // Only the high tile is raised. The river comes along the edge between its low east neighbour and the tile below
        // it, already at the foot, runs on under the high tile's south-east wall and on between the low tiles.
        Check(Strip(layout, raised: [High], rivers: [(East, 4), (High, 5), (Below, 3)]), RunsOnPastTheEndOfAWallWithNoFall,
            LiesLevelFromWaterlineToWaterline, GroundUnderTheRiverAlongTheFootStandsNoHigherThanItsWater);
        // The same river, with the east neighbour a hill: it comes up the slope of the low tile's own edge to the corner on
        // the wall, so it meets the wall at its foot and pours over nothing, though the third tile there stands high.
        Check(Strip(layout, raised: [High], hills: [East], rivers: [(East, 4), (High, 5), (Below, 3)]),
            RunsOnPastTheEndOfAWallWithNoFall, LiesLevelFromWaterlineToWaterline, GroundUnderTheRiverAlongTheFootStandsNoHigherThanItsWater);
        Check(Strip(layout, cliff: false), LiesLevelFromWaterlineToWaterline);
    }

    private static void EndsAtACornerOnABrinkWithNoFall(Scene scene)
    {
        var curve = Assert.Single(scene.Field.Rivers.Curves);
        Assert.Null(curve.Fall);
        Assert.Empty(scene.Field.Rivers.Falls);
        Assert.Empty(scene.Falls);
    }

    private static void RunsOnPastTheEndOfAWallWithNoFall(Scene scene)
    {
        Assert.Empty(scene.Field.Rivers.Falls);
        Assert.Empty(scene.Falls);
        // It still runs along the foot of the wall it passes under.
        var foot = Assert.Single(scene.Field.Rivers.Curves, c => c.Foot != null);
        Assert.Null(foot.Fall);
    }

    // A river that passes the end of a wall, where the raised ground runs out in a shoulder instead of a face.

    [Theory, MemberData(nameof(FieldLayouts))]
    public void A_river_past_the_end_of_a_wall_meets_the_shoulder_in_a_slope_and_leaves_the_wall_whole(string layout)
    {
        // The high tile and its east neighbour are raised; the high tile's west edge carries no cliff, so its ground ramps
        // down over the west neighbour there: the shoulder at the wall's west end. A river comes round the west neighbour,
        // reaches the corner the wall ends at and runs on along the foot.
        var scene = Strip(layout, raised: [High, East], rivers: ShoulderRivers);
        Check(scene, MeetsTheShoulderInASlopeNotABank, KeepsEveryColumnOfTheWallsLastEdge);
    }

    /// <summary>The tile west of the high tile, the low side of the shoulder at the wall's west end.</summary>
    private static readonly Hex Left = new(-1, 0);

    /// <summary>The river round the west neighbour, past the wall's west end and on along the foot.</summary>
    private static readonly (Hex, int)[] ShoulderRivers = [(Left, 3), (Left, 4), (Left, 5), (High, 4), (High, 5), (East, 4)];

    /// <summary>How much steeper than the river's own banks with no cliff the ground may stand past the end of the wall,
    /// near the corner it ends at. The channel once took the shoulder's lift away inside its carve band only, and the
    /// shoulder stood over the water in a bank 1.2 to 4 steeper than that; eased, it stands at most about 0.7 steeper.</summary>
    private const double ShoulderSlope = 0.8;

    private static void MeetsTheShoulderInASlopeNotABank(Scene scene)
    {
        // Measured against the banks the same rivers carve with no cliff at all, which are as steep as a narrow river's
        // carve makes them.
        var flat = Strip(scene.At.Name, cliff: false, raised: [High, East], rivers: ShoulderRivers);
        var (slope, x, z) = SteepestPastTheWallsEnd(scene.Field, scene.At);
        double bank = SteepestPastTheWallsEnd(flat.Field, flat.At).Slope;
        Assert.True(slope <= bank + ShoulderSlope,
            $"the ground past the end of the wall rises {slope:F2} at ({x:F2}, {z:F2}) from its corner, its banks {bank:F2} with no cliff");
    }

    /// <summary>The steepest the ground stands within 0.7 of the corner the wall ends at, out past that end along the
    /// wall's line, and where, from the corner.</summary>
    private static (double Slope, double X, double Z) SteepestPastTheWallsEnd(TerrainField field, Layout at)
    {
        var (cx, cz) = Corner(at, Left, High, West);
        var (fx, fz) = Corner(at, High, West, Below);
        double ox = Dx(field, cx - fx), oz = cz - fz, length = Math.Sqrt(ox * ox + oz * oz);
        ox /= length; oz /= length;
        const double Step = 0.01;
        var steepest = (Slope: 0.0, X: 0.0, Z: 0.0);
        for (double dx = -0.7; dx <= 0.7; dx += 0.02)
            for (double dz = -0.7; dz <= 0.7; dz += 0.02)
            {
                if (dx * dx + dz * dz > 0.49 || dx * ox + dz * oz < 0.1) continue;
                double x = cx + dx, z = cz + dz;
                double gx = (field.HeightAt(x + Step, z) - field.HeightAt(x - Step, z)) / (2 * Step);
                double gz = (field.HeightAt(x, z + Step) - field.HeightAt(x, z - Step)) / (2 * Step);
                double slope = Math.Sqrt(gx * gx + gz * gz);
                if (slope > steepest.Slope) steepest = (slope, dx, dz);
            }
        return steepest;
    }

    private static void KeepsEveryColumnOfTheWallsLastEdge(Scene scene)
    {
        // The channel eases the shoulder down past the end of the wall only, so the face keeps its full step to the corner
        // and its last edge stands as many columns as it does with no river at all.
        var dry = Strip(scene.At.Name, raised: [High, East], rivers: []);
        int columns = LastEdgeColumns(scene.Field, scene.At), bare = LastEdgeColumns(dry.Field, dry.At);
        Assert.True(columns >= bare, $"the wall's last edge has {columns} columns, {bare} with no river");
    }

    /// <summary>The wall columns along the high tile's south-west edge, the last of the wall before its west end.</summary>
    private static int LastEdgeColumns(TerrainField field, Layout at)
    {
        var (cx, cz) = Corner(at, Left, High, West);
        var (fx, fz) = Corner(at, High, West, Below);
        double ex = Dx(field, fx - cx), ez = fz - cz, length = Math.Sqrt(ex * ex + ez * ez);
        ex /= length; ez /= length;
        return field.CliffRocks(0, field.Period, -3, 30).Count(rock =>
        {
            double rx = Dx(field, rock.X - cx), rz = rock.Z - cz, along = rx * ex + rz * ez;
            return along >= -0.05 && along <= length + 0.05 && Math.Abs(rx * -ez + rz * ex) < 0.2;
        });
    }

    // Rivers at the inside corner of a low tile between two raised tiles, whose walls meet at the corner the three share.

    [Theory, MemberData(nameof(FieldLayouts))]
    public void A_river_round_the_inside_corner_of_two_walls_turns_at_their_feet_with_no_fall(string layout)
    {
        // It runs along the foot of the high tile's wall and on along the foot of its raised east neighbour's. Nothing comes
        // down to the corner between them, so nothing falls there, though the third tile at it stands high for both.
        var scene = Strip(layout, raised: [High, East], rivers: [(High, 5), (East, 4)]);
        Assert.Equal(2, scene.Field.Rivers.Curves.Count(c => c.Foot != null));
        Assert.Empty(scene.Field.Rivers.Falls);
        Assert.Empty(scene.Falls);
    }

    [Theory, MemberData(nameof(FieldLayouts))]
    public void A_river_along_a_zigzag_wall_turns_round_every_corner_without_doubling_back(string layout)
    {
        // It comes down beside the east tile, runs along the feet of three raised tiles' walls, round the inside corners
        // between them and the outside corner at the foot of the high tile, and leaves the wall again beside the west
        // tile. Each foot river lays its course along its own wall; at a corner the two turn together, never running on
        // past it into the next wall and back, nor bulging round it and pinching back in, so no turn along the way is
        // much sharper than the wall's own sixth of a circle at a corner.
        var scene = Strip(layout, rivers: [(Below, 0), (East, 4), (High, 5), (High, 4), (new Hex(-1, 0), 5), (West, 3)]);
        var field = scene.Field;
        Assert.Equal(4, field.Rivers.Curves.Count(c => c.Foot != null));
        var course = FootCourse(field).ToArray();
        var sharpest = (By: 0.0, Where: "");
        for (int i = 1; i < course.Length - 1; i++)
        {
            double ax = Dx(field, course[i].X - course[i - 1].X), az = course[i].Z - course[i - 1].Z;
            double bx = Dx(field, course[i + 1].X - course[i].X), bz = course[i + 1].Z - course[i].Z;
            double turn = Math.Acos(Math.Clamp((ax * bx + az * bz) / Math.Sqrt((ax * ax + az * az) * (bx * bx + bz * bz)), -1, 1));
            if (turn > sharpest.By) sharpest = (turn, course[i].Where);
        }
        Assert.True(sharpest.By < SharpestTurn, $"the foot river turns {sharpest.By * 180 / Math.PI:F0} degrees at {sharpest.Where}");
    }

    [Theory, MemberData(nameof(FieldLayouts))]
    public void A_river_round_the_outside_corner_of_a_wall_bends_no_tighter_than_its_water_is_wide(string layout)
    {
        // Round the outside corner of the high tile, the river's course bends on a circle no tighter than the water's half
        // width, so the inner bank turns round the corner instead of folding back over itself. Measured over the turn
        // itself, within a quarter of a unit of where the two rivers meet; further out each follows its own wall.
        var scene = Strip(layout, rivers: [(Below, 0), (East, 4), (High, 5), (High, 4), (new Hex(-1, 0), 5), (West, 3)]);
        var field = scene.Field;
        var feet = field.Rivers.Curves.Where(c => c.Foot != null).ToArray();
        var turn = feet.SelectMany(a => feet.Where(b => b != a && a.Foot!.High == b.Foot!.High && a.Foot.Low != b.Foot.Low)
            .Select(b => (A: a, B: b))).First();
        int node = turn.A.Link.A == turn.B.Link.A || turn.A.Link.A == turn.B.Link.B ? turn.A.Link.A : turn.A.Link.B;
        // The two curves chained through their shared end, from a's far end to b's.
        var points = new List<(double X, double Z, double W)>();
        void Add(RiverCurve c, bool toward)
        {
            bool atA = c.Link.A == node;
            for (int j = 0; j < c.Count; j++)
            {
                int i = toward == atA ? c.Count - 1 - j : j;
                if (points.Count > 0 && j == 0) continue;
                points.Add((c.X[i], c.Z[i], c.Width[i]));
            }
        }
        Add(turn.A, true);
        int joint = turn.A.Count - 1;
        Add(turn.B, false);
        var tightest = (Ratio: double.PositiveInfinity, Where: "");
        for (int i = 1; i < points.Count - 1; i++)
        {
            if (Math.Sqrt(Math.Pow(Dx(field, points[i].X - points[joint].X), 2) + Math.Pow(points[i].Z - points[joint].Z, 2)) > 0.25)
                continue;
            double ax = Dx(field, points[i].X - points[i - 1].X), az = points[i].Z - points[i - 1].Z;
            double bx = Dx(field, points[i + 1].X - points[i].X), bz = points[i + 1].Z - points[i].Z;
            double cx = ax + bx, cz = az + bz, cross = Math.Abs(ax * bz - az * bx);
            if (cross < 1e-12) continue;
            double radius = Math.Sqrt((ax * ax + az * az) * (bx * bx + bz * bz) * (cx * cx + cz * cz)) / (2 * cross);
            double ratio = radius / points[i].W;
            if (ratio < tightest.Ratio) tightest = (ratio, $"({points[i].X:F2}, {points[i].Z:F2})");
        }
        Assert.True(tightest.Ratio >= 1, $"the river bends on a radius {tightest.Ratio:F2} of its half width at {tightest.Where}");
    }

    [Theory, MemberData(nameof(Every))]
    public void The_strips_of_a_river_along_a_zigzag_wall_meet_at_one_level_round_every_corner(string layout)
    {
        // Where two foot rivers meet at a corner of their walls, both strips end in the same section; its water is drawn
        // at one height by both, so no step or crack shows across the river there.
        var scene = Strip(layout, rivers: [(Below, 0), (East, 4), (High, 5), (High, 4), (new Hex(-1, 0), 5), (West, 3)]);
        var water = new Dictionary<(long X, long Z), List<float>>();
        foreach (var part in scene.RiverParts)
            for (int v = 0; v < part.VertexCount; v++)
            {
                if (Math.Abs(part.Lanes[v * 2]) > 1) continue;
                var key = ((long)Math.Round(part.Positions[v * 3] * 1e4), (long)Math.Round(part.Positions[v * 3 + 2] * 1e4));
                if (!water.TryGetValue(key, out var ys)) water[key] = ys = [];
                ys.Add(part.Positions[v * 3 + 1]);
            }
        var step = water.Select(p => (By: p.Value.Max() - p.Value.Min(), At: p.Key)).MaxBy(p => p.By);
        Assert.True(step.By < 1e-4, $"the water steps {step.By:F4} at ({step.At.X / 1e4:F2}, {step.At.Z / 1e4:F2})");
    }

    /// <summary>Sharpest a river along a zigzag wall may turn between two samples: a little over the wall's own turn at a
    /// corner, a sixth of a circle.</summary>
    private const double SharpestTurn = 70 * Math.PI / 180;

    /// <summary>The samples of the foot rivers chained end to end along the wall, in order, each shared end once.</summary>
    private static IEnumerable<(double X, double Z, string Where)> FootCourse(TerrainField field)
    {
        var rivers = field.Rivers;
        var feet = rivers.Curves.Select((c, k) => (c, k)).Where(p => p.c.Foot != null).ToList();
        // Start at a foot river's end that no other foot river shares, and walk on through the shared ends.
        bool Shared(int node, int k) => feet.Any(p => p.k != k && (p.c.Link.A == node || p.c.Link.B == node));
        var (c, k) = feet.First(p => !Shared(p.c.Link.A, p.k) || !Shared(p.c.Link.B, p.k));
        int from = Shared(c.Link.A, k) ? c.Link.B : c.Link.A;
        var seen = new HashSet<int>();
        bool first = true;
        while (seen.Add(k))
        {
            bool forward = c.Link.A == from;
            for (int j = first ? 0 : 1; j < c.Count; j++)
            {
                int i = forward ? j : c.Count - 1 - j;
                yield return (c.X[i], c.Z[i], $"link {k} sample {i} ({c.X[i]:F2}, {c.Z[i]:F2})");
            }
            first = false;
            int to = forward ? c.Link.B : c.Link.A;
            var next = feet.Where(p => p.k != k && (p.c.Link.A == to || p.c.Link.B == to)).ToList();
            if (next.Count == 0) yield break;
            (c, k) = next[0];
            from = to;
        }
    }

    [Theory, MemberData(nameof(FieldLayouts))]
    public void A_river_that_comes_down_into_the_inside_corner_of_two_walls_falls_there_once(string layout)
    {
        // As above, with a river coming down between the two raised tiles to that corner. It falls there once, for one of
        // the two rivers at the feet to run on from, and its ledge and sheet are built.
        var scene = Strip(layout, raised: [High, East], rivers: [(High, 0), (High, 5), (East, 4)]);
        var (field, at) = scene;
        var fall = Assert.Single(field.Rivers.Falls);
        var (cx, cz) = Corner(at, High, East, Below);
        Assert.True(Math.Abs(Dx(field, fall.X - cx)) < 1e-6 && Math.Abs(fall.Z - cz) < 1e-6,
            $"the fall is at ({fall.X:F2}, {fall.Z:F2}), not at the corner ({cx:F2}, {cz:F2})");
        Assert.Single(field.Rivers.Curves, c => c.Fall != null);
        Assert.NotEmpty(scene.Falls);
    }

    [Fact]
    public void A_river_without_a_cliff_has_no_fall()
    {
        // With no wall anywhere nothing can pour over one, wherever the strip lies; its water is still drawn.
        var scene = Strip(cliff: false);
        Assert.Empty(scene.Field.Rivers.Falls);
        Assert.Empty(scene.Falls);
        Assert.True(scene.Rivers.VertexCount > 0);
    }

    // Rivers that rise at the foot of a wall.

    [Fact]
    public void A_river_that_starts_at_the_foot_of_a_cliff_springs_from_a_pond_under_the_wall()
    {
        // The east edge of the low tile south-west of the high tile, whose upper corner is the foot of the wall under it.
        var (field, _) = Strip(rivers: [(West, 0)]);
        var curve = Assert.Single(field.Rivers.Curves);
        Assert.Null(curve.Fall);
        bool startAtFoot = curve.Z[0] < curve.Z[^1];
        Assert.False(startAtFoot ? curve.StartsDry : curve.EndsDry);
        Assert.True(startAtFoot ? curve.EndsDry : curve.StartsDry);
        // It rises in a pond.
        Assert.IsType<RiverPond>(startAtFoot ? curve.StartPond : curve.EndPond);
    }

    [Theory, MemberData(nameof(Every))]
    public void A_river_that_rises_at_the_foot_of_a_wall_springs_from_a_pond_seated_against_it(string layout)
    {
        // Only the high tile is raised. The river rises at the corner where its south-east wall ends, and runs along the
        // foot of that wall and on between the low tiles. No river comes over the brink, so nothing falls.
        (Hex, int)[] rivers = [(High, 5), (Below, 3)];
        CheckSpring(Strip(layout, raised: [High], rivers: rivers), SpringsFromAPondInTheCorner, SeatsItsPondAgainstTheWall);
        // The east neighbour is a hill: it slopes down to the corner with no wall of its own, so the pond still hugs the
        // one wall there.
        CheckSpring(Strip(layout, raised: [High], hills: [East], rivers: rivers), SpringsFromAPondInTheCorner,
            SeatsItsPondAgainstTheWall);
        // The wall the river rises along meets the raised east neighbour's wall at the corner it rises in. The columns of
        // both crowd in there, so the pond stands clear of them.
        CheckSpring(Strip(layout, rivers: rivers), KeepsItsPondClearOfBothWallsOfAnElbow);
    }

    /// <summary>Checks a spring at the foot of a wall: nothing falls, the wall stands unbroken along the river, and the
    /// river eases out to its pond.</summary>
    private static void CheckSpring(Scene scene, params Action<Scene>[] more) => Check(scene,
        [s => Assert.Empty(s.Field.Rivers.Falls), KeepsEveryColumn, LeadsOutToItsPondWithoutATurn, .. more]);

    /// <summary>The wall stands unbroken along the river: every stretch of the river along the foot, out of its lead-out
    /// to the pond, has a column of the wall beside it, so neither the channel nor the pond's bowl opened a gap in it.
    /// (The checks on the pond find the columns at the pond itself.)</summary>
    private static void KeepsEveryColumn(Scene scene)
    {
        var field = scene.Field;
        var (foot, pond) = FootSpring(field, scene.At);
        var rocks = field.CliffRocks(-1, field.Period + 1, -100, 100).ToList();
        for (int i = 0; i < foot.Count; i++)
        {
            if (Math.Sqrt(Math.Pow(Dx(field, foot.X[i] - pond.X), 2) + Math.Pow(foot.Z[i] - pond.Z, 2)) < LeadOutClear) continue;
            double nearest = rocks.Min(r => Math.Sqrt(Math.Pow(Dx(field, r.X - foot.X[i]), 2) + Math.Pow(r.Z - foot.Z[i], 2)));
            Assert.True(nearest < WallBeside, $"the wall leaves a gap {nearest:F3} from the river at sample {i} of {foot.Count}");
        }
    }

    /// <summary>Distance from a spring's middle, in world units, inside which <see cref="KeepsEveryColumn"/> leaves the
    /// river along the foot alone: it leads out from the wall to the pond there.</summary>
    private const double LeadOutClear = 0.5;

    /// <summary>Most a column of the wall stands from the river along its foot, in world units: the river runs
    /// <see cref="RiverNetwork.FootOffset"/> out from the face and the columns <see cref="TerrainField.FaceOut"/> out, a
    /// few hundredths apart along it, a little further where the face wanders, the river rounds a corner or runs wide. A stretch of
    /// wall gone leaves a gap of a quarter or more.</summary>
    private const double WallBeside = 0.22;

    private static void KeepsItsPondClearOfBothWallsOfAnElbow(Scene scene)
    {
        var field = scene.Field;
        var (_, pond) = FootSpring(field, scene.At);
        foreach (var rock in field.CliffRocks(-1, field.Period + 1, -100, 100))
        {
            double gap = Math.Sqrt(Math.Pow(Dx(field, rock.X - pond.X), 2) + Math.Pow(rock.Z - pond.Z, 2))
                - TerrainField.CliffRockRadius * rock.Scale - pond.Radius * (1 + RiverPond.Lobes);
            Assert.True(gap > 0, $"a wall column stands {-gap:F3} into the spring's pond");
        }
    }

    private static void SpringsFromAPondInTheCorner(Scene scene)
    {
        var (field, at) = scene;
        Assert.Empty(field.Rivers.Falls);
        var (foot, pond) = FootSpring(field, at);
        // It rises in a spring: a pool broader than the river along the foot, but smaller than a pond in the open, so it
        // fits in the cramped corner.
        Assert.True(pond.Spring);
        double river = foot.Width.Min();
        Assert.True(pond.Radius >= 1.2 * river, $"a spring of radius {pond.Radius:F3} on a river {river:F3} wide");
        Assert.True(pond.Radius < 0.8 * RiverNetwork.PondScale * field.Tuning.RiverWidth, $"a spring of radius {pond.Radius:F3}");
        // It lies in that corner, out in the low tile along the foot of the wall.
        var (cx, cz) = Corner(at, High, East, Below);
        double off = Math.Sqrt(Math.Pow(Dx(field, pond.X - cx), 2) + Math.Pow(pond.Z - cz, 2));
        Assert.True(off < pond.Radius * (1 + RiverPond.Lobes) + 0.45, $"a spring's pond of radius {pond.Radius:F3}, {off:F3} from its corner");
        Assert.True(field.Snapshot.TryTile(Hex.FromPixel(pond.X, pond.Z, 1), out int tile));
        Assert.Equal(foot.Foot!.Low, tile);
    }

    [Theory, MemberData(nameof(Every))]
    public void A_spring_bubbles_on_its_water_under_a_breath_of_mist(string layout)
    {
        var scene = Strip(layout, raised: [High], rivers: [(High, 5), (Below, 3)]);
        var (field, at) = scene;
        var (_, spring) = FootSpring(field, at);
        var parts = Chunks(field).Select(c => SpringMesher.Build(c, field)).OfType<SpringMeshData>().ToArray();
        // Drawn once, by the chunk that holds it.
        var data = Assert.Single(parts);
        Assert.Equal(SpringMesher.Bubbles * 4, data.Bubbles.VertexCount);
        Assert.Equal(SpringMesher.Wisps * 4, data.Mist.VertexCount);
        // Every bubble comes up on the water the river mesher draws inside the spring: at the height of the water lanes
        // (level, or lying on the ground just above it) there.
        var river = scene.Rivers;
        double low = double.MaxValue, high = double.MinValue;
        for (int w = 0; w < river.VertexCount; w++)
        {
            if (Math.Abs(river.Lanes[w * 2]) > 1) continue;
            double d = Math.Sqrt(Math.Pow(Dx(field, river.Positions[w * 3] - spring.X), 2) + Math.Pow(river.Positions[w * 3 + 2] - spring.Z, 2));
            if (d > spring.Radius) continue;
            low = Math.Min(low, river.Positions[w * 3 + 1]);
            high = Math.Max(high, river.Positions[w * 3 + 1]);
        }
        Assert.True(low <= high, "the spring has no water drawn in it");
        for (int v = 0; v < data.Bubbles.VertexCount; v++)
        {
            double off = Math.Sqrt(Math.Pow(Dx(field, data.Bubbles.Positions[v * 3] - spring.X), 2)
                + Math.Pow(data.Bubbles.Positions[v * 3 + 2] - spring.Z, 2));
            double reach = off + data.Bubbles.Info[v * 4];
            Assert.True(reach < spring.Radius, $"a bubble reaches {reach:F3} from the middle of a spring of radius {spring.Radius:F3}");
            // The ground between the lattice's vertices can stand a hair above them.
            Assert.InRange(data.Bubbles.Positions[v * 3 + 1], low, high + SpringMesher.BubbleLift + 0.002);
        }
        // The mist hangs over it.
        for (int v = 0; v < data.Mist.VertexCount; v++)
            Assert.True(data.Mist.Positions[v * 3 + 1] > low, "a wisp of the spring's mist starts under its water");
    }

    [Fact]
    public void A_pond_in_the_open_is_no_spring_and_bubbles_nowhere()
    {
        // No cliff: the river ends in a plain pond.
        var (field, _) = Strip(cliff: false, rivers: [(High, 5), (Below, 3)]);
        Assert.Contains(field.Rivers.Ponds, p => !p.Spring);
        Assert.DoesNotContain(field.Rivers.Ponds, p => p.Spring);
        Assert.All(Chunks(field), c => Assert.Null(SpringMesher.Build(c, field)));
    }

    /// <summary>The curve along the foot of the high tile's south-east wall, and the pond it rises in at the corner it
    /// shares with the east and lower tiles.</summary>
    private static (RiverCurve Foot, RiverPond Pond) FootSpring(TerrainField field, Layout at)
    {
        var foot = Assert.Single(field.Rivers.Curves, c => c.Foot != null);
        Assert.Null(foot.Fall);
        var (cx, cz) = Corner(at, High, East, Below);
        var pond = new[] { foot.StartPond, foot.EndPond }.OfType<RiverPond>()
            .MinBy(p => Math.Abs(Dx(field, p.X - cx)) + Math.Abs(p.Z - cz));
        Assert.NotNull(pond);
        return (foot, pond);
    }

    /// <summary>The pond is seated against the wall's foot: the columns nearest it stand in its cliff-side shore, as they
    /// stand in the river's, but none reaches near its middle. No bank rises between the water and the columns.</summary>
    private static void SeatsItsPondAgainstTheWall(Scene scene)
    {
        var field = scene.Field;
        var (_, pond) = FootSpring(field, scene.At);
        var rocks = field.CliffRocks(-1, field.Period + 1, -100, 100).ToList();
        double shore = pond.Radius * (1 + RiverPond.Lobes), nearest = double.MaxValue;
        TerrainField.CliffRock seat = default;
        foreach (var rock in rocks)
        {
            double reach = TerrainField.CliffRockRadius * rock.Scale;
            double centre = Math.Sqrt(Math.Pow(Dx(field, rock.X - pond.X), 2) + Math.Pow(rock.Z - pond.Z, 2));
            Assert.True(centre - reach > SeatDepth * pond.Radius,
                $"a wall column reaches {centre - reach:F3} from the middle of the spring's pond of radius {pond.Radius:F3}");
            if (centre - reach - shore < nearest) (nearest, seat) = (centre - reach - shore, rock);
        }
        Assert.True(nearest < HugGap, $"the spring's pond stands {nearest:F3} clear of the wall's columns");
        // From the middle of the pond towards the nearest column the water reaches close to the column's foot, and the
        // ground beyond its edge only climbs on to the wall: no bank rises between them and falls away again.
        var river = scene.Rivers;
        double water = double.MinValue;
        for (int w = 0; w < river.VertexCount; w++)
        {
            double d = Math.Sqrt(Math.Pow(Dx(field, river.Positions[w * 3] - pond.X), 2) + Math.Pow(river.Positions[w * 3 + 2] - pond.Z, 2));
            if (Math.Abs(river.Lanes[w * 2]) <= 1 && d < pond.Radius) water = Math.Max(water, river.Positions[w * 3 + 1]);
        }
        Assert.True(water > double.MinValue, "the spring has no water drawn in it");
        double dx = Dx(field, seat.X - pond.X), dz = seat.Z - pond.Z, length = Math.Sqrt(dx * dx + dz * dz);
        double foot = length - TerrainField.CliffRockRadius * seat.Scale, edge = foot, peak = double.MinValue;
        for (double d = 0; d <= foot; d += 0.005)
        {
            double rise = field.HeightAt(pond.X + dx / length * d, pond.Z + dz / length * d) - water;
            if (rise > WaterEdge) edge = Math.Min(edge, d);
            if (d >= edge) peak = Math.Max(peak, rise);
            Assert.True(peak - rise < BankHeight, $"a bank {peak - rise:F3} high stands {d:F3} from the spring's middle towards the wall");
        }
        Assert.True(foot - edge < Math.Max(ShoreGap, ShoreShare * pond.Radius), $"the spring's water ends {foot - edge:F3} short of the wall's columns");
    }

    /// <summary>The river along the wall's foot runs out to its spring's pond with no sharp turn: its heading changes by
    /// less than 25° over every stretch of <see cref="TurnSpan"/> on either side of a sample, out of the pond. Measured
    /// over a span, not sample to sample, since the samples close up near the pond; inside the pond's water the course is
    /// not seen.</summary>
    private static void LeadsOutToItsPondWithoutATurn(Scene scene)
    {
        var field = scene.Field;
        var (foot, pond) = FootSpring(field, scene.At);
        bool InPond(int i) => Math.Sqrt(Math.Pow(Dx(field, foot.X[i] - pond.X), 2) + Math.Pow(foot.Z[i] - pond.Z, 2)) < pond.Radius;
        for (int i = 0, j = 0, k = 0; i < foot.Count; i++)
        {
            while (foot.Arc[i] - foot.Arc[j + 1] >= TurnSpan) j++;
            while (k < foot.Count - 1 && foot.Arc[k] - foot.Arc[i] < TurnSpan) k++;
            if (foot.Arc[i] - foot.Arc[j] < TurnSpan || foot.Arc[k] - foot.Arc[i] < TurnSpan || InPond(j) || InPond(i) || InPond(k)) continue;
            double ax = foot.X[i] - foot.X[j], az = foot.Z[i] - foot.Z[j];
            double bx = foot.X[k] - foot.X[i], bz = foot.Z[k] - foot.Z[i];
            double turn = Math.Abs(Math.Atan2(ax * bz - az * bx, ax * bx + az * bz)) * 180 / Math.PI;
            Assert.True(turn < 25, $"the river along the wall's foot turns {turn:F1}° at sample {i} of {foot.Count}");
        }
    }

    /// <summary>Length of river on either side of a sample over which <see cref="LeadsOutToItsPondWithoutATurn"/> reads
    /// its turn, in world units.</summary>
    private const double TurnSpan = 0.05;

    /// <summary>Most a spring's pond at the foot of a wall stands clear of the wall's columns, in world units.</summary>
    private const double HugGap = 0.15;

    /// <summary>The least share of a spring's radius left between its middle and a wall column.</summary>
    private const double SeatDepth = 0.15;

    /// <summary>How far the ground must stand above a spring's water to count as its shore, in world units: a pond whose
    /// water lies flush with its bed reads level with it.</summary>
    private const double WaterEdge = 0.002;

    /// <summary>Highest a bank between a spring's water and the wall's columns may stand over the ground behind it, in
    /// world units: a ripple of the ground that small is not seen.</summary>
    private const double BankHeight = 0.01;

    /// <summary>Most dry ground a spring may leave between its water and the foot of the nearest wall column, in world
    /// units.</summary>
    private const double ShoreGap = 0.14;

    /// <summary>Most dry ground a large spring may leave between its water and the wall's columns, as a share of its
    /// radius: a wide river's pond stands further out, its bowl reaching back to the wall in proportion.</summary>
    private const double ShoreShare = 0.55;

}
