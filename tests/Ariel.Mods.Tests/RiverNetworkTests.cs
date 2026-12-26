using Ariel.Client;
using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The visual river network: generator-style edge chains render as one connected river that keeps every rules
/// edge and opens into the water; river surfaces lie on the rendered terrain; and river changes dirty every chunk whose
/// terrain or river surface they reshape.</summary>
public sealed class RiverNetworkTests(RiverNetworkTests.DirtyBaseline baseline) : IClassFixture<RiverNetworkTests.DirtyBaseline>
{
    /// <summary>Share the rendered 20 × 20 map across edits; it retains distant clean chunks and both wrap edges.
    /// Build only when an edit test runs.</summary>
    public sealed class DirtyBaseline
    {
        private readonly Lazy<RenderedBaseline> _value = new(() => new());
        public RenderedBaseline Value => _value.Value;
    }

    public sealed class RenderedBaseline
    {
        public TerrainSnapshot Snapshot { get; } = TerrainTestMaps.Mixed(20, 20, seed: 3, cliffs: false);
        public TerrainChunks Chunks { get; }
        public TerrainField Field { get; }
        public TerrainMeshData[] Ground { get; }
        public RiverMeshData?[] Rivers { get; }

        public RenderedBaseline()
        {
            Chunks = new(Snapshot.Grid.Spec);
            Field = new(Snapshot, 2);
            Ground = Chunks.Chunks.Select(c => TerrainMesher.Build(c, Field)).ToArray();
            Rivers = Chunks.Chunks.Select(c => RiverMesher.Build(c, Field)).ToArray();
        }
    }
    private static readonly double Sqrt3 = TerrainTestMaps.Sqrt3;

    /// <summary>Older saves and hand-made scenes may mark the edge crossed by each step of a tile-centre drainage chain. A
    /// chain running straight east crosses opposite edges of every tile, so none of its river edges touch each other.</summary>
    [Fact]
    public void A_straight_generated_chain_becomes_one_connected_river_that_keeps_its_rules_edges_and_reaches_the_sea()
    {
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        const int row = 6, first = 3, length = 6;
        int Tile(int col) => row * snapshot.Width + col;
        snapshot.Relief[Tile(first + length)] = ReliefClass.ShallowWater;
        for (int col = first; col < first + length; col++) TerrainTestMaps.SetRiver(snapshot, Tile(col), 0);

        var graph = RiverGraph.Build(snapshot);

        var edges = graph.Links.Where(l => l.Kind == RiverLinkKind.Edge).Select(l => Segment(l.AX, l.AZ, l.BX, l.BZ)).ToHashSet();
        var expected = Enumerable.Range(first, length - 1).Select(col => RulesEdge(snapshot, Tile(col), Tile(col + 1))).ToHashSet();
        Assert.Equal(expected, edges);
        Assert.Equal(graph.NodeCount, Reachable(graph, 0));
        var mouth = Assert.Single(graph.Links, l => l.Kind == RiverLinkKind.Mouth);
        Assert.Equal(snapshot.Grid.HexOf(new TileId(Tile(first + length))), Hex.FromPixel(mouth.BX, mouth.BZ, 1));
        // Bridges alternate sides, so the only dry end is the source.
        Assert.Single(Enumerable.Range(0, graph.NodeCount), n => graph.LinksAt(n).Count == 1 && !graph.IsOpen(n));
    }

    /// <summary>The generator lays a river corner to corner along land edges and ends it at the first corner that touches
    /// water. That end opens one mouth into the water; the source stays a dry end; nothing is bridged through a tile. A
    /// shore edge marked as well at the same corner does not open a second mouth.</summary>
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void A_river_ending_at_a_corner_beside_water_opens_one_mouth_into_it(bool shoreBit)
    {
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        const int row = 6;
        int Tile(int col) => row * snapshot.Width + col;
        // The south-west and south-east edges of a row of tiles join corner to corner; the last one's south-east edge
        // ends at its corner 0, where the tile to its east is water.
        snapshot.Relief[Tile(6)] = ReliefClass.ShallowWater;
        for (int col = 3; col <= 5; col++)
        {
            TerrainTestMaps.SetRiver(snapshot, Tile(col), 4);
            TerrainTestMaps.SetRiver(snapshot, Tile(col), 5);
        }
        if (shoreBit) TerrainTestMaps.SetRiver(snapshot, Tile(5), 0);

        var graph = RiverGraph.Build(snapshot);

        Assert.DoesNotContain(graph.Links, l => l.Kind is RiverLinkKind.Bridge or RiverLinkKind.Creek);
        var mouth = Assert.Single(graph.Links, l => l.Kind == RiverLinkKind.Mouth);
        Assert.Equal(snapshot.Grid.HexOf(new TileId(Tile(6))), Hex.FromPixel(mouth.BX, mouth.BZ, 1));
        Assert.Equal(graph.NodeCount, Reachable(graph, 0));
        Assert.Single(Enumerable.Range(0, graph.NodeCount), n => graph.LinksAt(n).Count == 1 && !graph.IsOpen(n));
    }

    /// <summary>Water cannot slope across a river, so a river running along the foot of a mountain range must have its two
    /// water edges at one height, while the mountain still rises beside it.</summary>
    [Fact]
    public void A_river_beside_mountains_is_level_across_and_the_mountain_still_rises_beside_it()
    {
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        const int row = 6;
        for (int col = 2; col < 11; col++)
        {
            snapshot.Relief[(row - 1) * snapshot.Width + col] = ReliefClass.Peak;
            if (col < 10) TerrainTestMaps.SetRiver(snapshot, row * snapshot.Width + col, 0);
        }
        var field = new TerrainField(snapshot, 8);
        int checkedSamples = 0;
        foreach (var curve in field.Rivers.Curves)
            for (int i = 3; i < curve.Count - 3; i += 2)
            {
                double edge = curve.Width[i], nx = -curve.TZ[i], nz = curve.TX[i];
                double left = field.HeightAt(curve.X[i] + nx * edge, curve.Z[i] + nz * edge);
                double right = field.HeightAt(curve.X[i] - nx * edge, curve.Z[i] - nz * edge);
                // Within 2% of a summit's rise: on a steep bend the inner edge reads a floor a little upstream.
                Assert.Equal(left, right, 0.02);
                checkedSamples++;
            }
        Assert.True(checkedSamples > 20);
        var (px, pz) = snapshot.Grid.HexOf(new TileId((row - 1) * snapshot.Width + 6)).ToPixel(1);
        Assert.True(field.HeightAt(px, pz) > field.Tuning.PeakBase + 0.3);
    }

    /// <summary>Watermills stand on the near bank of the river closest to their tile centre: the bank point is on the
    /// waterline, the across direction points over the water away from the tile and is square to the river's course, and
    /// the answer does not depend on which wrap copy of the map is asked.</summary>
    [Fact]
    public void The_near_bank_of_a_tile_is_on_the_waterline_and_faces_straight_across_the_river()
    {
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        const int row = 6;
        int[] chain = [13, 14, 15, 0, 1, 2];
        foreach (int col in chain) TerrainTestMaps.SetRiver(snapshot, row * snapshot.Width + col, 0);
        var field = new TerrainField(snapshot, 4);
        int checkedBanks = 0;
        foreach (int tile in Enumerable.Range(0, snapshot.Relief.Length).Where(t => snapshot.Rivers[t] != 0))
        {
            var (cx, cz) = snapshot.Grid.HexOf(new TileId(tile)).ToPixel(1);
            var bank = Assert.NotNull(field.Rivers.NearBank(cx, cz));
            Assert.Equal(1, Math.Sqrt(bank.AcrossX * bank.AcrossX + bank.AcrossZ * bank.AcrossZ), 1e-9);
            Assert.True(bank.AcrossX * (bank.X - cx) + bank.AcrossZ * (bank.Z - cz) > 0, "the river lies beyond the bank");
            var (distance, width) = CentreLine(field, bank.X, bank.Z);
            Assert.Equal(width, distance, 0.01);
            // Half a river width straight across reaches the centre line, and the waterline runs on along the course.
            Assert.Equal(0, CentreLine(field, bank.X + bank.AcrossX * width, bank.Z + bank.AcrossZ * width).Distance, 0.01);
            foreach (double along in new[] { -0.05, 0.05 })
                Assert.Equal(width, CentreLine(field, bank.X - bank.AcrossZ * along, bank.Z + bank.AcrossX * along).Distance, 0.015);
            var copy = Assert.NotNull(field.Rivers.NearBank(cx + field.Period, cz));
            Assert.Equal(bank.X + field.Period, copy.X, 1e-9);
            Assert.Equal(bank.Z, copy.Z, 1e-9);
            Assert.Equal(bank.AcrossX, copy.AcrossX, 1e-9);
            Assert.Equal(bank.AcrossZ, copy.AcrossZ, 1e-9);
            checkedBanks++;
        }
        Assert.Equal(chain.Length + 1, checkedBanks);
    }

    [Fact]
    public void River_surfaces_lie_on_the_rendered_terrain_triangles()
    {
        var field = new TerrainField(TerrainTestMaps.Mixed(), 8);
        var chunks = new TerrainChunks(field.Snapshot.Grid.Spec);
        int checkedVertices = 0;
        foreach (var chunk in chunks.Chunks.Take(6))
        {
            var river = RiverMesher.Build(chunk, field);
            if (river == null) continue;
            var ground = TerrainMesher.Build(chunk, field);
            for (int v = 0; v < river.VertexCount; v++)
            {
                double x = river.Positions[v * 3], z = river.Positions[v * 3 + 2];
                // Odd lattice rows start half a step in, so keep clear of the chunk's east and west edges.
                if (!chunk.Contains(x - 0.2, z) || !chunk.Contains(x + 0.2, z)) continue;
                // The wet bank drapes over the ground; the water between the waterlines lies level instead (see
                // RiverFallTests), at the ground of its lower waterline, so it never floats over the ground at both.
                double across = river.Lanes[v * 2];
                if (Math.Abs(across) > 1)
                    Assert.Equal(TerrainTestMaps.HeightAt(ground, x, z), river.Positions[v * 3 + 1], 5e-4);
                else if (across == -1)
                {
                    // The waterlines of one section are its lanes at -1 and +1.
                    int w = v + 1;
                    while (river.Lanes[w * 2] != 1) w++;
                    double wx = river.Positions[w * 3];
                    if (!chunk.Contains(wx - 0.2, river.Positions[w * 3 + 2]) || !chunk.Contains(wx + 0.2, river.Positions[w * 3 + 2])) continue;
                    double gap = Math.Min(river.Positions[v * 3 + 1] - TerrainTestMaps.HeightAt(ground, x, z),
                        river.Positions[w * 3 + 1] - TerrainTestMaps.HeightAt(ground, river.Positions[w * 3], river.Positions[w * 3 + 2]));
                    Assert.True(gap < 5e-4, $"the water floats {gap:F4} over the ground at both its waterlines");
                }
                checkedVertices++;
            }
        }
        Assert.True(checkedVertices > 100);
    }

    [Theory]
    [InlineData(10, 0, 0)] // north boundary: the ordinary terrain ring misses a changed chunk
    [InlineData(2, 3, 2)] // a moved long connector changes terrain beyond the ordinary terrain ring
    [InlineData(0, 3, 2)] // west edge: the wrap image reshapes east chunks
    public void Changing_a_river_edge_dirties_every_chunk_whose_terrain_or_river_surface_changes(int col, int row, int direction)
    {
        var rendered = baseline.Value;
        var before = rendered.Snapshot;
        var after = TerrainTestMaps.Mixed(20, 20, seed: 3, cliffs: false);
        int tile = row * before.Width + col;
        after.Relief[tile] = ReliefClass.Flat;
        after.Sight[tile] = Sight.Visible;
        if ((after.Rivers[tile] & (1 << direction)) != 0) after.Rivers[tile] &= (byte)~(1 << direction);
        else TerrainTestMaps.SetRiver(after, tile, direction);
        var chunks = rendered.Chunks;
        var dirty = TerrainChunks.DirtyChunks(chunks.Signatures(before), chunks.Signatures(after)).ToHashSet();
        var newField = rendered.Field.With(after);
        var changed = new HashSet<int>();
        // A one-tile edit can only reshape a chunk that reads the tile: the chunk's terrain ring, its river ring and its
        // cliff ring are TerrainChunks' documented bounds on every tile that can change its ground, river surface or
        // cliffs, so a chunk outside all three is provably unchanged. Every chunk in the widest ring (plus every chunk
        // the signatures already call dirty) is still meshed and compared, so "every changed chunk is dirty" keeps full
        // coverage instead of assuming the signature it checks.
        double reaches = Math.Max(chunks.RingRadius, Math.Max(chunks.RiverRingRadius, chunks.CliffRingRadius));
        var (editX, editZ) = before.Grid.HexOf(new TileId(tile)).ToPixel(1);
        foreach (var chunk in chunks.Chunks.Where(c => dirty.Contains(c.Id)
            || InInfluenceRing(c, editX, editZ, before.Period, reaches)))
        {
            bool sameGround = Same(rendered.Ground[chunk.Id], TerrainMesher.Build(chunk, newField));
            bool sameRiver = Same(rendered.Rivers[chunk.Id], RiverMesher.Build(chunk, newField));
            if (sameGround && sameRiver) continue;
            changed.Add(chunk.Id);
            Assert.Contains(chunk.Id, dirty);
        }
        Assert.NotEmpty(changed);
        Assert.True(dirty.Count < chunks.Chunks.Count);
        if (col == 0)
            Assert.Contains(changed, id => chunks.Chunks[id].Column == chunks.Columns - 1);
        else
        {
            // Both the north-boundary edit and the connector edit need more than the ordinary terrain ring.
            Assert.Contains(changed, id => !InInfluenceRing(chunks.Chunks[id], editX, editZ, before.Period, chunks.RingRadius));
            if (row != 0)
            {
                // Keep this a long-connector regression, not just another isolated river-edge edit.
                var previousBridges = RiverGraph.Build(before).Links.Where(l => l.Kind == RiverLinkKind.Bridge)
                    .Select(l => Segment(l.AX, l.AZ, l.BX, l.BZ)).ToHashSet();
                Assert.Contains(RiverGraph.Build(after).Links, l => l.Kind == RiverLinkKind.Bridge && l.Length > 1.5
                    && !previousBridges.Contains(Segment(l.AX, l.AZ, l.BX, l.BZ)));
            }
        }
    }

    /// <summary>Whether a tile centre lies in a chunk's influence ring: its rectangle grown by <paramref name="radius"/>,
    /// across the map wrap. Mirrors how <see cref="TerrainChunks"/> collects the tiles that can change a chunk.</summary>
    private static bool InInfluenceRing(TerrainChunk chunk, double x, double z, double period, double radius)
    {
        double dx = new[] { x - period, x, x + period }.Min(px => Math.Max(Math.Max(chunk.X0 - px, px - chunk.X1), 0));
        double dz = Math.Max(Math.Max(chunk.Z0 - z, z - chunk.Z1), 0);
        return Math.Sqrt(dx * dx + dz * dz) <= radius;
    }

    private static bool Same(TerrainMeshData a, TerrainMeshData b) =>
        a.Positions.SequenceEqual(b.Positions) && a.Normals.SequenceEqual(b.Normals);

    private static bool Same(RiverMeshData? a, RiverMeshData? b)
    {
        if (a == null || b == null) return a == b;
        return a.Positions.SequenceEqual(b.Positions) && a.Normals.SequenceEqual(b.Normals)
            && a.Info.SequenceEqual(b.Info) && a.Flow.SequenceEqual(b.Flow)
            && a.Lanes.SequenceEqual(b.Lanes) && a.Indices.SequenceEqual(b.Indices);
    }

    /// <summary>The shared edge of two neighbouring tiles: the segment through its midpoint, perpendicular to the centres.</summary>
    private static (double, double, double, double) RulesEdge(TerrainSnapshot s, int a, int b)
    {
        var (ax, az) = s.Grid.HexOf(new TileId(a)).ToPixel(1);
        var (bx, bz) = s.Grid.HexOf(new TileId(b)).ToPixel(1);
        double mx = (ax + bx) / 2, mz = (az + bz) / 2, ux = -(bz - az) / Sqrt3 / 2, uz = (bx - ax) / Sqrt3 / 2;
        return Segment(mx - ux, mz - uz, mx + ux, mz + uz);
    }

    private static (double, double, double, double) Segment(double ax, double az, double bx, double bz)
    {
        static double R(double v) => Math.Round(v, 6);
        var (p, q) = ((R(ax), R(az)), (R(bx), R(bz)));
        return p.CompareTo(q) <= 0 ? (p.Item1, p.Item2, q.Item1, q.Item2) : (q.Item1, q.Item2, p.Item1, p.Item2);
    }

    /// <summary>A river along the feet of a line of peaks: the ground at its banks climbs at each mountain's foot and sinks
    /// at each saddle between them, but the water never runs uphill on its way to the sea.</summary>
    [Fact]
    public void A_river_along_a_line_of_peaks_never_runs_uphill()
    {
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        const int row = 6;
        int Tile(int col) => row * snapshot.Width + col;
        snapshot.Relief[Tile(11)] = ReliefClass.ShallowWater;
        for (int col = 2; col <= 10; col++)
        {
            if (col % 2 == 0) snapshot.Relief[Tile(col)] = ReliefClass.Peak;
            TerrainTestMaps.SetRiver(snapshot, Tile(col), 4);
            TerrainTestMaps.SetRiver(snapshot, Tile(col), 5);
        }

        AssertRunsDownhill(new TerrainField(snapshot, 1));
    }

    /// <summary>A river running out to the sea keeps the coast's own line across its mouth: beside its water and the banks
    /// of its channel, the sea floods only where it would without the river, so it never stands up the channel between the
    /// banks, nor over a bank the river carves under sea level short of the coast. Out from a water share of 0.2, where
    /// the river hands its water over to the sea, the ground itself lies there no lower than sea level.</summary>
    [Fact]
    public void A_river_mouth_keeps_the_coast_line_beside_its_water()
    {
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        const int row = 6;
        int Tile(int col) => row * snapshot.Width + col;
        for (int col = 11; col < snapshot.Width; col++) snapshot.Relief[Tile(col)] = ReliefClass.ShallowWater;
        var bare = new TerrainField(snapshot, 1);
        for (int col = 2; col <= 10; col++)
        {
            TerrainTestMaps.SetRiver(snapshot, Tile(col), 4);
            TerrainTestMaps.SetRiver(snapshot, Tile(col), 5);
        }
        var field = new TerrainField(snapshot, 1);
        Assert.NotEmpty(field.Rivers.Curves);

        int near = 0;
        for (double z = 7; z < 12; z += 0.02)
            for (double x = 14; x < 21; x += 0.02)
            {
                // The coast's own ground, beside the river's water and the wall its channel rises to the shore over.
                if (field.WaterShare(x, z) <= 0 || field.Rivers.Wetted(x, z, 0, 1.5) > 0 || bare.HeightAt(x, z) < 0) continue;
                near++;
                Assert.False(field.Flooded(x, z), $"the sea floods the river's bank at ({x:F2}, {z:F2})");
                if (field.WaterShare(x, z) >= 0.2)
                    Assert.True(field.HeightAt(x, z) >= 0, $"the river takes the shore under sea level at ({x:F2}, {z:F2})");
            }
        Assert.True(near > 100);
    }

    /// <summary>Where a river's water hands over to the sea (from a water share of 0.2 out), the sea's sheet lies at sea
    /// level and is drawn only where the rendered ground lies under it. Where the height field takes the channel well under
    /// sea level, the meshed ground must follow it under, or the sea is hidden in a hole the river has already left to
    /// it.</summary>
    [Fact]
    public void A_river_mouth_keeps_its_meshed_channel_under_the_sea()
    {
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        const int row = 6;
        int Tile(int col) => row * snapshot.Width + col;
        for (int col = 11; col < snapshot.Width; col++) snapshot.Relief[Tile(col)] = ReliefClass.ShallowWater;
        for (int col = 2; col <= 10; col++)
        {
            TerrainTestMaps.SetRiver(snapshot, Tile(col), 4);
            TerrainTestMaps.SetRiver(snapshot, Tile(col), 5);
        }
        var field = new TerrainField(snapshot, 1);
        var chunks = new TerrainChunks(field.Snapshot.Grid.Spec);
        int handed = 0;
        foreach (var chunk in chunks.Chunks)
        {
            TerrainMeshData? ground = null;
            for (double z = Math.Max(chunk.Z0, 7) + 0.01; z < Math.Min(chunk.Z1, 12); z += 0.03)
                for (double x = Math.Max(chunk.X0, 14) + 0.01; x < Math.Min(chunk.X1, 21); x += 0.03)
                {
                    if (!chunk.Contains(x - 0.2, z) || !chunk.Contains(x + 0.2, z)) continue;
                    if (field.WaterShare(x, z) < 0.2 || field.Rivers.Channel(x, z) < 0.999 || field.HeightAt(x, z) > -2 * HandOverDepth) continue;
                    ground ??= TerrainMesher.Build(chunk, field);
                    handed++;
                    double height = TerrainTestMaps.HeightAt(ground, x, z);
                    Assert.True(height <= -HandOverDepth, $"the meshed channel stands at {height:F3} at ({x:F2}, {z:F2})");
                }
        }
        Assert.True(handed > 20);
    }

    /// <summary>Two curves that meet end to end are one river: its water keeps one width through the node, so the strips
    /// meet without a step, also where one of them keeps its full width all along (a mouth, a run along a cliff foot)
    /// and the other narrows (RiverNarrowing).</summary>
    [Theory]
    [InlineData(0)]
    [InlineData(5)]
    [InlineData(9)]
    public void Curves_meeting_end_to_end_keep_one_width_through_the_node(int seed)
    {
        var field = seed == 0 ? MouthField() : new TerrainField(TerrainTestMaps.Mixed(16, 12, seed, cliffs: true), seed);
        var rivers = field.Rivers;
        int nodes = 0;
        for (int node = 0; node < rivers.Graph.NodeCount; node++)
        {
            var links = rivers.Graph.LinksAt(node);
            if (links.Count != 2) continue;
            var ends = links.Select(l => rivers.Curves[l]).Select(c => c.Link.A == node ? c.Width[0] : c.Width[^1]).ToArray();
            nodes++;
            Assert.True(Math.Abs(ends[0] - ends[1]) < 1e-3, $"the water steps from {ends[0]:F3} to {ends[1]:F3} wide at node {node}");
        }
        Assert.True(nodes > 0);
    }

    /// <summary>At a mouth the strip carries the sea's own floor, so over a bank the river carved under sea level, which
    /// the sea leaves dry, the strip is not told the sea lies there.</summary>
    [Fact]
    public void A_river_strip_carries_the_sea_floor_at_a_mouth()
    {
        var field = MouthField();
        int carvedDry = 0;
        foreach (var chunk in new TerrainChunks(field.Snapshot.Grid.Spec).Chunks)
        {
            if (RiverMesher.Build(chunk, field) is not { } mesh) continue;
            for (int v = 0; v < mesh.VertexCount; v++)
            {
                double x = mesh.Positions[v * 3], y = mesh.Positions[v * 3 + 1], z = mesh.Positions[v * 3 + 2];
                if (field.WaterShare(x, z) > 0)
                {
                    Assert.Equal(field.SeaFloorAt(x, z), mesh.SeaFloor[v], 4);
                    if (Math.Abs(mesh.Lanes[v * 2]) > 1 && y < 0 && mesh.SeaFloor[v] >= 0) carvedDry++;
                }
                else Assert.True(mesh.SeaFloor[v] > 0);
            }
        }
        Assert.True(carvedDry > 0, "no bank the river carved under sea level lies beside the mouth");
    }

    /// <summary>Each river end that opens into the sea has a corner on each bank where the bank meets the coast: on ground
    /// the sea leaves dry just past the river's water, with the sea a little way back toward the mouth.</summary>
    [Fact]
    public void A_river_mouth_has_a_corner_on_each_bank_where_it_meets_the_coast()
    {
        var field = MouthField();
        var corners = field.MouthCorners;
        Assert.Equal(2, corners.Count);
        foreach (var corner in corners)
        {
            Assert.False(field.Flooded(corner.X, corner.Z), $"the corner at ({corner.X:F2}, {corner.Z:F2}) is under the sea");
            Assert.True(field.Rivers.Wetted(corner.X, corner.Z, 1, 1.001) < 1, "the corner lies in the river's water");
            Assert.True(field.Flooded(corner.X - corner.UpX * 0.15, corner.Z - corner.UpZ * 0.15),
                "the coast lies nowhere near the corner");
            // Its seam runs from the corner down the bank under the sea, toward the mouth.
            Assert.Equal((corner.X, corner.Z), (corner.Seam[0], corner.Seam[1]));
            Assert.True(corner.Seam.Length >= 4 && corner.SeamLength > 0.1, $"the seam is {corner.SeamLength:F2} long");
            for (int i = 2; i < corner.Seam.Length; i += 2)
                Assert.True(field.Flooded(corner.Seam[i], corner.Seam[i + 1]), "a seam point past the corner is dry");
            var end = corner.AlongSeam(1);
            Assert.True((end.X - corner.X) * corner.UpX + (end.Z - corner.Z) * corner.UpZ < -0.1, "the seam runs upstream");
        }
        // One on each side of the river.
        Assert.True(corners[0].OutX * corners[1].OutX + corners[0].OutZ * corners[1].OutZ < -0.5);
    }

    [Fact]
    public void The_beach_thins_up_a_river_mouths_seam_to_nothing_at_its_corner()
    {
        var field = MouthField();
        foreach (var corner in field.MouthCorners)
        {
            // Beside the seam the beach's measure grows from the sea end up to the corner, where none is left.
            double Up(double share)
            {
                var (x, z) = corner.AlongSeam(share);
                return field.MouthShoreAt(x + corner.OutX * 0.05, z + corner.OutZ * 0.05).Up;
            }
            Assert.True(Up(0.9) < 0.1, $"no full beach down the seam ({Up(0.9):F2})");
            Assert.True(Up(0.2) > Up(0.5), $"the beach does not thin toward the corner ({Up(0.2):F2}, {Up(0.5):F2})");
            // Far past the shore's reach (0.18 and its ragged edge, shore.gdshaderinc).
            Assert.True(Up(0) > 0.4, $"beach left at the corner ({Up(0):F2})");
        }
        Assert.Equal(MouthShore.None, field.MouthShoreAt(2, 2));
    }

    /// <summary>A river along row 6 into the sea east of it (see
    /// <see cref="A_river_mouth_keeps_the_coast_line_beside_its_water"/>).</summary>
    private static TerrainField MouthField()
    {
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        const int row = 6;
        int Tile(int col) => row * snapshot.Width + col;
        for (int col = 11; col < snapshot.Width; col++) snapshot.Relief[Tile(col)] = ReliefClass.ShallowWater;
        for (int col = 2; col <= 10; col++)
        {
            TerrainTestMaps.SetRiver(snapshot, Tile(col), 4);
            TerrainTestMaps.SetRiver(snapshot, Tile(col), 5);
        }
        return new TerrainField(snapshot, 1);
    }

    /// <summary>sea_hand_over_depth in sea.gdshaderinc: the depth over which the sea fades in at its shore.</summary>
    private const double HandOverDepth = 0.02;

    /// <summary>Walk each curve in flow order (sources first), reading the water where the mesher reads it, at the lower
    /// of its two waterlines, and require it never to stand more than a sliver above the lowest water upstream of it.
    /// Pond flares are skipped: a pond's water is level at its own shore, not at the flared waterline.</summary>
    internal static void AssertRunsDownhill(TerrainField field)
    {
        const double Sliver = 0.01;
        var rivers = field.Rivers;
        Assert.NotEmpty(rivers.Curves);
        var level = new double[rivers.Graph.NodeCount];
        Array.Fill(level, double.PositiveInfinity);
        var worst = (Climb: 0.0, Where: "");
        foreach (int k in rivers.Flow.Order)
        {
            var c = rivers.Curves[k];
            Assert.True(c.Downstream is 1 or -1, $"link {k} has no flow");
            double lowest = level[rivers.Flow.Upstream(c.Link, k)];
            for (int j = 0; j < c.Count; j++)
            {
                int i = c.Downstream > 0 ? j : c.Count - 1 - j;
                if (InFlare(c.StartPond, c.Arc[i]) || InFlare(c.EndPond, c.Arc[^1] - c.Arc[i])) continue;
                double nx = -c.TZ[i] * c.Width[i], nz = c.TX[i] * c.Width[i];
                double water = Math.Min(field.HeightAt(c.X[i] + nx, c.Z[i] + nz), field.HeightAt(c.X[i] - nx, c.Z[i] - nz));
                if (water - lowest > worst.Climb) worst = (water - lowest, $"link {k} sample {i} ({c.X[i]:F2}, {c.Z[i]:F2})");
                lowest = Math.Min(lowest, water);
            }
            int down = rivers.Flow.Downhill(c.Link, k);
            level[down] = Math.Min(level[down], lowest);
        }
        Assert.True(worst.Climb <= Sliver, $"the water climbs {worst.Climb:F3} at {worst.Where}");

        static bool InFlare(RiverPond? pond, double fromEnd) => pond is { } p && fromEnd <= RiverNetwork.PondFlare * p.Radius;
    }

    /// <summary>Brute force over every curve and wrap copy: the distance from (x, z) to the nearest river centre line and
    /// the water half width there.</summary>
    private static (double Distance, double Width) CentreLine(TerrainField field, double x, double z)
    {
        var best = (Distance: double.MaxValue, Width: 0.0);
        foreach (var c in field.Rivers.Curves)
            foreach (double shift in new[] { -field.Period, 0, field.Period })
                for (int i = 0; i + 1 < c.Count; i++)
                {
                    double ax = c.X[i] + shift, bx = c.X[i + 1] + shift, vx = bx - ax, vz = c.Z[i + 1] - c.Z[i];
                    double t = Math.Clamp(((x - ax) * vx + (z - c.Z[i]) * vz) / (vx * vx + vz * vz), 0, 1);
                    double d = Math.Sqrt(Math.Pow(x - ax - t * vx, 2) + Math.Pow(z - c.Z[i] - t * vz, 2));
                    if (d < best.Distance) best = (d, c.Width[i] + t * (c.Width[i + 1] - c.Width[i]));
                }
        return best;
    }

    private static int Reachable(RiverGraph graph, int start)
    {
        var seen = new HashSet<int> { start };
        var pending = new Stack<int>([start]);
        while (pending.TryPop(out int node))
            foreach (int l in graph.LinksAt(node))
                foreach (int next in new[] { graph.Links[l].A, graph.Links[l].B })
                    if (seen.Add(next)) pending.Push(next);
        return seen.Count;
    }
}
