using Ariel.Client.Terrain;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Where three river curves meet at one node, their strips overlap (<see cref="RiverJunction"/>): each draws only
/// the points nearest its own water, so together they draw one body of water with one bank. Measured on the mesh as the
/// shader draws it: a point is drawn by a strip whose interpolated claim is not negative.</summary>
public sealed class RiverJunctionTests
{
    private const int Row = 4, First = 3, Length = 6, Fork = 6;

    /// <summary>A river along the zigzag of hex edges below one row of tiles, and a tributary that joins it at the bottom
    /// corner of one of them: down the edge between that tile's two southern neighbours and on along the south-west
    /// one's southern edges.</summary>
    private static TerrainField Fork3()
    {
        var s = TerrainTestMaps.Uniform(ReliefClass.Flat);
        for (int col = First; col < First + Length; col++)
        {
            TerrainTestMaps.SetRiver(s, Row * s.Width + col, 4);
            TerrainTestMaps.SetRiver(s, Row * s.Width + col, 5);
        }
        var grid = s.Grid;
        var southWest = grid.HexOf(new TileId(Row * s.Width + Fork)).Neighbor(4);
        Assert.True(s.TryTile(southWest, out int tile));
        TerrainTestMaps.SetRiver(s, tile, 0);
        TerrainTestMaps.SetRiver(s, tile, 5);
        TerrainTestMaps.SetRiver(s, tile, 4);
        return new TerrainField(s, 3);
    }

    /// <summary>One triangle of a strip, with the strip piece (connected part of the mesh) it belongs to.</summary>
    private sealed record Triangle(int Piece, RiverMeshData Mesh, int A, int B, int C);

    [Fact]
    public void The_strips_at_a_fork_draw_their_union_once_with_one_surface_on_every_seam()
    {
        var field = Fork3();
        var graph = field.Rivers.Graph;
        int node = Enumerable.Range(0, graph.NodeCount).Single(n => graph.LinksAt(n).Count == 3);
        var arm = field.Rivers.Curves[graph.LinksAt(node)[0]];
        var (nx, nz) = arm.Link.A == node ? (arm.X[0], arm.Z[0]) : (arm.X[^1], arm.Z[^1]);
        Assert.True(field.Rivers.Curves.Where(c => c.Link.A == node || c.Link.B == node)
            .All(c => RiverJunction.Joins(field.Rivers, c, c.Link.A == node)));

        var triangles = new List<Triangle>();
        int pieces = 0, givenUp = 0;
        foreach (var chunk in new TerrainChunks(field.Snapshot.Grid.Spec).Chunks)
        {
            if (RiverMesher.Build(chunk, field) is not { } mesh) continue;
            var piece = Pieces(mesh);
            for (int t = 0; t < mesh.Indices.Length; t += 3)
                triangles.Add(new Triangle(pieces + piece[mesh.Indices[t]], mesh, mesh.Indices[t], mesh.Indices[t + 1], mesh.Indices[t + 2]));
            pieces += piece.Max() + 1;
            givenUp += mesh.Claim.Count(c => c < 0);
        }
        Assert.True(givenUp > 0, "no strip gives up any point to another at the fork");

        int seams = 0;
        double lanes = 0, level = 0, flow = 0;
        const double reach = 0.7, step = 0.01;
        for (double x = nx - reach; x <= nx + reach; x += step)
            for (double z = nz - reach; z <= nz + reach; z += step)
            {
                var hits = triangles.Select(t => (t, w: Weights(t, x, z))).Where(h => h.w is not null)
                    .Select(h => (h.t.Piece, Claim: At(h.t, h.w!.Value, m => m.Claim, 1), Across: Math.Abs(At(h.t, h.w.Value, m => m.Lanes, 2)),
                        Y: At(h.t, h.w.Value, m => m.Positions, 3, 1), FlowX: At(h.t, h.w.Value, m => m.Flow, 2),
                        FlowZ: At(h.t, h.w.Value, m => m.Flow, 2, 1), Wet: Wet(h.t))).ToList();
                var owners = hits.Where(h => h.Claim >= 0).ToList();
                // Wherever a strip draws bed or water, some strip draws the point: no hole opens at a seam.
                if (hits.Any(h => h.Across <= 2))
                    Assert.True(owners.Count > 0, $"nothing draws ({x:F2}, {z:F2}) at the fork");
                // Where the strip is translucent (the shore and the bank beyond it), only one strip draws a point outside
                // a thin band along each seam, so two layers never stack. Open water is opaque, and near the node, where
                // the centre lines converge and the claims interpolate less exactly, two strips may both draw it.
                if (owners.Any(h => h.Across > 0.85))
                    Assert.True(owners.Where(h => h.Claim > 0.1).Select(h => h.Piece).Distinct().Count() <= 1,
                        $"two strips both draw the bank at ({x:F2}, {z:F2})");
                // Where two strips draw the same point, they draw nearly the same surface there: the values differ only
                // by how each strip's triangles interpolate them.
                foreach (var a in owners)
                    foreach (var b in owners.Where(b => b.Piece > a.Piece))
                    {
                        seams++;
                        // Water where both triangles lie wholly in it: one that reaches past the waterline climbs to
                        // the bank across itself, and the two strips' triangles cross the shore at different places.
                        bool water = a.Wet && b.Wet;
                        // The lane matters from where the stones begin toward the shore and out over the bank.
                        if (Math.Min(a.Across, b.Across) > 0.5) lanes = Math.Max(lanes, Math.Abs(a.Across - b.Across));
                        if (water) level = Math.Max(level, Math.Abs(a.Y - b.Y));
                        if (water) flow = Math.Max(flow, Math.Sqrt((a.FlowX - b.FlowX) * (a.FlowX - b.FlowX) + (a.FlowZ - b.FlowZ) * (a.FlowZ - b.FlowZ)));
                    }
            }
        Assert.True(seams > 0, "no seam between the strips at the fork");
        Assert.True(lanes < 0.08 && level < 0.0025 && flow < 0.12, $"on the seams lanes differ by {lanes:F3}, water levels by {level:F4}, flow by {flow:F3}");
    }

    [Fact]
    public void The_water_runs_on_through_a_fork_instead_of_standing_still_at_it()
    {
        var field = Fork3();
        var graph = field.Rivers.Graph;
        int node = Enumerable.Range(0, graph.NodeCount).Single(n => graph.LinksAt(n).Count == 3);
        var arm = field.Rivers.Curves[graph.LinksAt(node)[0]];
        var (nx, nz) = arm.Link.A == node ? (arm.X[0], arm.Z[0]) : (arm.X[^1], arm.Z[^1]);
        int at = 0;
        foreach (var chunk in new TerrainChunks(field.Snapshot.Grid.Spec).Chunks)
        {
            if (RiverMesher.Build(chunk, field) is not { } mesh) continue;
            for (int v = 0; v < mesh.VertexCount; v++)
            {
                double dx = mesh.Positions[v * 3] - nx, dz = mesh.Positions[v * 3 + 2] - nz;
                if (dx * dx + dz * dz > 1e-8 || Math.Abs(mesh.Lanes[v * 2]) > 0.01) continue;
                Assert.True(Math.Sqrt(mesh.Flow[v * 2] * mesh.Flow[v * 2] + mesh.Flow[v * 2 + 1] * mesh.Flow[v * 2 + 1]) > 0.1,
                    "the water stands still where the rivers meet");
                at++;
            }
        }
        Assert.Equal(3, at);
    }

    /// <summary>Where rivers run into a fork the water of each lies level with the rest at the node, whatever cliff lift the
    /// ground under it stands on: the higher ones ease down to the lowest (<see cref="RiverNetwork"/> measures their water
    /// on the lift, as it draws the ground). Measured on maps of every relief with cliffs and rivers over them.</summary>
    [Theory]
    [InlineData(1)]
    [InlineData(2)]
    [InlineData(3)]
    [InlineData(5)]
    [InlineData(6)]
    [InlineData(7)]
    public void Rivers_running_into_a_fork_meet_at_one_level_even_on_lifted_ground(int seed)
    {
        var field = new TerrainField(TerrainTestMaps.Mixed(seed: seed), 3);
        var rivers = field.Rivers;
        int forks = 0;
        for (int node = 0; node < rivers.Graph.NodeCount; node++)
        {
            var links = rivers.Graph.LinksAt(node);
            if (links.Count < 3 || links.Any(l => rivers.Curves[l].Fall != null || rivers.Curves[l].Feeds != null)) continue;
            var into = links.Where(l => rivers.Flow.Downhill(rivers.Curves[l].Link, l) == node).ToArray();
            // A fork: at least two rivers run in, and one runs on out of it.
            if (into.Length < 2 || into.Length == links.Count) continue;
            var water = into.Select(l => rivers.Curves[l].Water[rivers.Curves[l].Link.A == node ? 0 : rivers.Curves[l].Count - 1]).ToArray();
            Assert.True(water.Max() - water.Min() < 1e-6, $"the rivers into node {node} meet {water.Max() - water.Min():F3} apart");
            forks++;
        }
        Assert.True(forks > 0, "no fork on the map");
    }

    /// <summary>The connected piece of the mesh each vertex belongs to, numbered from 0.</summary>
    private static int[] Pieces(RiverMeshData mesh)
    {
        var parent = Enumerable.Range(0, mesh.VertexCount).ToArray();
        int Find(int v) => parent[v] == v ? v : parent[v] = Find(parent[v]);
        for (int t = 0; t < mesh.Indices.Length; t += 3)
            for (int k = 1; k < 3; k++)
                parent[Find(mesh.Indices[t + k])] = Find(mesh.Indices[t]);
        var roots = new Dictionary<int, int>();
        return Enumerable.Range(0, mesh.VertexCount).Select(v => roots.TryGetValue(Find(v), out int p) ? p : roots[Find(v)] = roots.Count).ToArray();
    }

    /// <summary>The barycentric weights of (x, z) in the triangle seen from above, or null outside it.</summary>
    private static (double A, double B, double C)? Weights(Triangle t, double x, double z)
    {
        var p = t.Mesh.Positions;
        double ax = p[t.A * 3], az = p[t.A * 3 + 2], bx = p[t.B * 3], bz = p[t.B * 3 + 2], cx = p[t.C * 3], cz = p[t.C * 3 + 2];
        double det = (bz - cz) * (ax - cx) + (cx - bx) * (az - cz);
        if (Math.Abs(det) < 1e-12) return null;
        double a = ((bz - cz) * (x - cx) + (cx - bx) * (z - cz)) / det, b = ((cz - az) * (x - cx) + (ax - cx) * (z - cz)) / det;
        double c = 1 - a - b;
        const double eps = -1e-9;
        return a >= eps && b >= eps && c >= eps ? (a, b, c) : null;
    }

    /// <summary>Whether every corner of the triangle lies in the water, inside the waterline.</summary>
    private static bool Wet(Triangle t) => new[] { t.A, t.B, t.C }.All(v => Math.Abs(t.Mesh.Lanes[v * 2]) <= 1);

    /// <summary>A per-vertex value interpolated over the triangle.</summary>
    private static double At(Triangle t, (double A, double B, double C) w, Func<RiverMeshData, float[]> array, int stride, int offset = 0)
    {
        var values = array(t.Mesh);
        return w.A * values[t.A * stride + offset] + w.B * values[t.B * stride + offset] + w.C * values[t.C * stride + offset];
    }
}
