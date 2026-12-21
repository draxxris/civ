using Godot;

namespace Ariel.Client;

/// <summary>
/// Contoured parts: a part named <c>contour*</c> follows the ground under it vertex by vertex rather than standing on it as
/// one rigid piece: each vertex keeps its height above the part's base, measured from the ground at its own place, so a
/// field of stalks or a marsh pond rolls with the land instead of resting on a flat foundation. Its normals turn with the
/// ground's slope there. Every rebuild merges the contoured parts of one material into one mesh per world copy, in the
/// part's own material, with the fog in the vertex colour (times the model's baked shade). Such a part carries its own
/// ground: it takes no earth patch or contact shadow.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    private const string ContourPrefix = "contour";

    /// <summary>One surface of a contoured part in its mesh's own space.</summary>
    private sealed record ContourSurface(Material Material, Vector3[] Points, Vector3[] Normals, Vector2[] Uvs, Color[] Colours,
        int[] Triangles);

    /// <summary>Triangles in the last contoured meshes (one world copy).</summary>
    public int ContourTriangles { get; private set; }

    private static bool IsContour(string name) => name.StartsWith(ContourPrefix, StringComparison.OrdinalIgnoreCase);

    /// <summary>The surfaces of a part named <c>contour*</c>, or null for any other part.</summary>
    private static ContourSurface[]? ContourOf(string name, ArrayMesh mesh)
    {
        if (!IsContour(name)) return null;
        var surfaces = new ContourSurface[mesh.GetSurfaceCount()];
        for (int s = 0; s < surfaces.Length; s++)
        {
            var arrays = mesh.SurfaceGetArrays(s);
            var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var normals = arrays[(int)Mesh.ArrayType.Normal].AsVector3Array();
            var uvs = arrays[(int)Mesh.ArrayType.TexUV].AsVector2Array();
            var colours = arrays[(int)Mesh.ArrayType.Color].AsColorArray();
            var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
            if (indices.Length == 0) indices = Enumerable.Range(0, points.Length).ToArray();
            if (normals.Length != points.Length) normals = Enumerable.Repeat(Vector3.Up, points.Length).ToArray();
            if (colours.Length != points.Length) colours = Enumerable.Repeat(Colors.White, points.Length).ToArray();
            surfaces[s] = new ContourSurface(mesh.SurfaceGetMaterial(s), points, normals, uvs.Length == points.Length ? uvs : [],
                colours, indices);
        }
        return surfaces;
    }

    /// <summary>Bend every placed contoured part over the ground, one mesh per material, and add each once per world copy.</summary>
    private void AddContours(List<Placement> placements)
    {
        ContourTriangles = 0;
        var meshes = new Dictionary<Material, (List<Vector3> Vertices, List<Vector3> Normals, List<Vector2> Uvs, List<Color> Colours, List<int> Indices)>();
        foreach (var placement in placements)
        {
            if (placement.Lost || _models[placement.Id]!.Pieces[placement.Piece].Contour is not { } surfaces) continue;
            if (ground(placement.At.X, placement.At.Z) <= SeaLevel) continue;
            foreach (var surface in surfaces)
            {
                if (!meshes.TryGetValue(surface.Material, out var mesh))
                    meshes[surface.Material] = mesh = (new(), new(), new(), new(), new());
                int first = mesh.Vertices.Count;
                for (int i = 0; i < surface.Points.Length; i++)
                {
                    var local = placement.Basis * surface.Points[i];
                    var at = placement.At + new Vector3(local.X, 0, local.Z);
                    var slope = NormalAt(at.X, at.Z);
                    // On the terrain as drawn, so it neither floats over its facets on a brow nor lets them show through in a hollow.
                    at.Y = drawnGround(at.X, at.Z) + local.Y;
                    mesh.Vertices.Add(at);
                    mesh.Normals.Add(new Basis(new Quaternion(Vector3.Up, slope)) * (placement.Basis * surface.Normals[i]).Normalized());
                    if (surface.Uvs.Length > 0) mesh.Uvs.Add(surface.Uvs[i]);
                    var c = surface.Colours[i];
                    mesh.Colours.Add(new Color(c.R * placement.Fog, c.G * placement.Fog, c.B * placement.Fog, c.A));
                }
                foreach (int index in surface.Triangles) mesh.Indices.Add(first + index);
            }
        }
        foreach (var (material, mesh) in meshes)
        {
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = mesh.Vertices.ToArray();
            arrays[(int)Mesh.ArrayType.Normal] = mesh.Normals.ToArray();
            if (mesh.Uvs.Count == mesh.Vertices.Count) arrays[(int)Mesh.ArrayType.TexUV] = mesh.Uvs.ToArray();
            arrays[(int)Mesh.ArrayType.Color] = mesh.Colours.ToArray();
            arrays[(int)Mesh.ArrayType.Index] = mesh.Indices.ToArray();
            var contoured = new ArrayMesh();
            contoured.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            contoured.SurfaceSetMaterial(0, material);
            ContourTriangles += mesh.Indices.Count / 3;
            foreach (float offset in copies)
            {
                var node = new MeshInstance3D
                {
                    Mesh = contoured, Position = new Vector3(offset, 0, 0), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                };
                SunShadows.MakeCaster(node);
                AddChild(node);
            }
        }
    }
}
