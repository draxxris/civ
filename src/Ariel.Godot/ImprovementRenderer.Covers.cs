using Godot;

namespace Ariel.Client;

/// <summary>
/// Textured ground covers: a part named <c>cover_&lt;texture&gt;</c> is a flat patch modelled in the GLB of an improvement
/// (a farm's fields, a vineyard's rows) or a resource (the salt's crust) that is not drawn as a mesh but draped, vertex by
/// vertex, over the height field and painted with <c>res://Improvements/&lt;texture&gt;.png</c> where its UVs put it. Its
/// vertex colour alpha feathers the edge, and so does the texture's own alpha, for a picture that has an outline. Every
/// rebuild merges all covers of one texture into one mesh, drawn under the earth patches.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    private const string CoverPrefix = "cover_";

    /// <summary>A cover part's patch in its mesh's own space: the texture name, the points (y ignored), their UVs and
    /// edge alphas, and the triangles.</summary>
    private sealed record Cover(string Texture, Vector3[] Points, Vector2[] Uvs, float[] Alphas, int[] Triangles);

    private readonly Dictionary<string, ShaderMaterial> _coverMaterials = new(StringComparer.Ordinal);

    /// <summary>Triangles in the last cover meshes (one world copy).</summary>
    public int CoverTriangles { get; private set; }

    /// <summary>The cover of a part named <c>cover_&lt;texture&gt;</c>, or null for any other part.</summary>
    private static Cover? CoverOf(string name, ArrayMesh mesh)
    {
        if (!name.StartsWith(CoverPrefix, StringComparison.OrdinalIgnoreCase) || mesh.GetSurfaceCount() == 0) return null;
        // The texture is the name's next word: cover_fields, cover_vineyard_2 -> fields, vineyard.
        string texture = name[CoverPrefix.Length..].Split('_', '.')[0];
        var arrays = mesh.SurfaceGetArrays(0);
        var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
        var uvs = arrays[(int)Mesh.ArrayType.TexUV].AsVector2Array();
        var colours = arrays[(int)Mesh.ArrayType.Color].AsColorArray();
        var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
        if (indices.Length == 0) indices = Enumerable.Range(0, points.Length).ToArray();
        if (uvs.Length != points.Length) throw new InvalidOperationException($"Cover {name} has no UVs");
        var alphas = colours.Length == points.Length ? colours.Select(c => c.A).ToArray() : Enumerable.Repeat(1f, points.Length).ToArray();
        return new Cover(texture, points, uvs, alphas, indices);
    }

    /// <summary>Drape every placed cover, one mesh per texture, and add each once per world copy.</summary>
    private void AddCovers(List<Placement> placements)
    {
        CoverTriangles = 0;
        var meshes = new Dictionary<string, (List<Vector3> Vertices, List<Vector3> Normals, List<Vector2> Uvs, List<Color> Colours, List<int> Indices)>(StringComparer.Ordinal);
        foreach (var placement in placements)
        {
            if (_models[placement.Id]!.Pieces[placement.Piece].Cover is not { } cover) continue;
            var centre = placement.At;
            if (ground(centre.X, centre.Z) <= SeaLevel) continue;
            if (!meshes.TryGetValue(cover.Texture, out var mesh))
                meshes[cover.Texture] = mesh = (new(), new(), new(), new(), new());
            int first = mesh.Vertices.Count;
            for (int i = 0; i < cover.Points.Length; i++)
            {
                var p = cover.Points[i];
                var at = placement.At + placement.Basis * new Vector3(p.X, 0, p.Z);
                var normal = NormalAt(at.X, at.Z);
                at.Y = ground(at.X, at.Z) + Lift + SlopeLift * (1 - normal.Y);
                mesh.Vertices.Add(at);
                mesh.Normals.Add(normal);
                mesh.Uvs.Add(cover.Uvs[i]);
                mesh.Colours.Add(new Color(placement.Fog, placement.Fog, placement.Fog, cover.Alphas[i]));
            }
            foreach (int index in cover.Triangles) mesh.Indices.Add(first + index);
        }
        foreach (var (texture, mesh) in meshes)
        {
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = mesh.Vertices.ToArray();
            arrays[(int)Mesh.ArrayType.Normal] = mesh.Normals.ToArray();
            arrays[(int)Mesh.ArrayType.TexUV] = mesh.Uvs.ToArray();
            arrays[(int)Mesh.ArrayType.Color] = mesh.Colours.ToArray();
            arrays[(int)Mesh.ArrayType.Index] = mesh.Indices.ToArray();
            var draped = new ArrayMesh();
            draped.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            draped.SurfaceSetMaterial(0, CoverMaterial(texture));
            CoverTriangles += mesh.Indices.Count / 3;
            foreach (float offset in copies)
                AddChild(new MeshInstance3D
                {
                    Mesh = draped, Position = new Vector3(offset, 0, 0), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                });
        }
    }

    /// <summary>The ground_cover material for one texture. It draws before the earth patches (render priority), so a
    /// building's trodden yard lies on its fields.</summary>
    private ShaderMaterial CoverMaterial(string texture)
    {
        if (_coverMaterials.TryGetValue(texture, out var material)) return material;
        material = new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/ground_cover.gdshader"), RenderPriority = DrawOrder.GroundCover };
        if (PlainTexture.Load(ClientFiles.Path($"Improvements/{texture}.png"), $"Improvement cover {texture} texture") is { } image)
            material.SetShaderParameter("cover_texture", image);
        return _coverMaterials[texture] = material;
    }
}
