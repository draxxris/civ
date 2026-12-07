using Ariel.Client.Terrain;
using Godot;
using Flat = System.Numerics.Vector2;

namespace Ariel.Client;

/// <summary>
/// A farm's fields: a model whose scene extras say <c>{"fields": "&lt;texture&gt;"}</c> gets, instead of one patch of a
/// patchwork texture, the fields <see cref="FieldPlan"/> laid out over its tile (the map renderer plans them, since it
/// knows the tile's rivers, roads and neighbours). Each field is its own rectangle, draped over the height field and
/// painted with one crop cut from <c>res://Improvements/&lt;texture&gt;.png</c> (a swatch: a piece of that texture
/// holding a single crop). Every rebuild merges all fields of one texture into one mesh (field_plot.gdshader), drawn
/// with the other ground covers.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    /// <summary>A piece of a cover texture that holds one crop, in texels from the top left.</summary>
    private readonly record struct Swatch(float Left, float Top, float Right, float Bottom);

    /// <summary>The single crops in each fields texture (see src/Ariel.Godot/Improvements/README.md), and the texture's
    /// size in texels.</summary>
    private static readonly Dictionary<string, Swatch[]> FieldSwatches = new(StringComparer.Ordinal)
    {
        ["fields"] =
        [
            new(97, 782, 423, 998), new(600, 550, 818, 703), // wheat
            new(592, 302, 983, 468), new(150, 37, 378, 243), // green rows
            new(12, 317, 368, 458), new(822, 789, 1018, 998), // ploughed earth
        ],
    };
    private const float SwatchTexels = 1024;
    /// <summary>World units one tile of a fields texture spans: the size its crops were drawn for.</summary>
    private const float SwatchTile = 1.45f;
    /// <summary>A field's mesh has a vertex at least this often, so it follows the ground.</summary>
    private const float FieldStep = 0.05f;
    /// <summary>A field's mesh reaches this far past the field on every side, for the worn earth the shader fades out
    /// round it.</summary>
    private const float FieldSkirt = 0.03f;

    private readonly Dictionary<string, ShaderMaterial> _fieldMaterials = new(StringComparer.Ordinal);

    /// <summary>Triangles in the last field meshes (one world copy).</summary>
    public int FieldTriangles { get; private set; }

    /// <summary>The fields texture a model asks for (scene extras <c>fields</c>), or null when it has no fields.</summary>
    public string? FieldsOf(string id) => ModelOf(id)?.Fields;

    /// <summary>Where the parts of a placed model touch the ground: the middle and rough radius of each part's
    /// footprint, in world space.</summary>
    public IEnumerable<(Flat At, float Radius)> Footprints(ImprovementSite site)
    {
        if (ModelOf(site.Id) is not { } model) yield break;
        var turn = new Basis(Vector3.Up, site.Yaw);
        foreach (var piece in model.Pieces)
        {
            if (piece.Footprint is not { } footprint) continue;
            var at = site.Centre + turn * (piece.Offset + piece.Basis * new Vector3(footprint.Centre.X, 0, footprint.Centre.Y));
            yield return (new Flat(at.X, at.Z), footprint.Radius);
        }
    }

    /// <summary>Drape every site's fields, one mesh per texture, and add each once per world copy.</summary>
    private void AddFields(IReadOnlyList<ImprovementSite> sites)
    {
        FieldTriangles = 0;
        var meshes = new Dictionary<string, (List<Vector3> Vertices, List<Vector3> Normals, List<Vector2> Uvs, List<Vector2> Locals, List<Color> Colours, List<int> Indices)>(StringComparer.Ordinal);
        foreach (var site in sites)
        {
            if (site.Fields.Count == 0 || FieldsOf(site.Id) is not { } texture || !FieldSwatches.TryGetValue(texture, out var swatches)) continue;
            if (!meshes.TryGetValue(texture, out var mesh)) meshes[texture] = mesh = (new(), new(), new(), new(), new(), new());
            foreach (var plot in site.Fields)
            {
                var swatch = swatches[(int)(plot.Chance(11) * swatches.Length) % swatches.Length];
                // The crop keeps the size it was drawn at, unless the field is larger than the swatch: then it is
                // stretched just enough to fill the field.
                float texel = SwatchTile / SwatchTexels;
                float width = (swatch.Right - swatch.Left) * texel, depth = (swatch.Bottom - swatch.Top) * texel;
                float scale = Math.Min(1, Math.Min(width / (2 * plot.HalfLength), depth / (2 * plot.HalfWidth)));
                var middle = new Vector2(swatch.Left + swatch.Right, swatch.Top + swatch.Bottom) / 2;
                var span = new Vector2(plot.HalfLength, plot.HalfWidth) * scale / texel;
                // Turned end for end or side for side, so two fields of one crop differ.
                if (plot.Chance(12) < 0.5f) span.X = -span.X;
                if (plot.Chance(13) < 0.5f) span.Y = -span.Y;
                // The mesh runs past the field by the skirt: places beyond -1 and 1.
                var reach = new Vector2(1 + FieldSkirt / plot.HalfLength, 1 + FieldSkirt / plot.HalfWidth);
                int nx = Math.Max(1, (int)MathF.Ceiling(2 * (plot.HalfLength + FieldSkirt) / FieldStep));
                int nz = Math.Max(1, (int)MathF.Ceiling(2 * (plot.HalfWidth + FieldSkirt) / FieldStep));
                int first = mesh.Vertices.Count;
                for (int j = 0; j <= nz; j++)
                    for (int i = 0; i <= nx; i++)
                    {
                        var local = new Vector2(2f * i / nx - 1, 2f * j / nz - 1) * reach;
                        var p = plot.At(local.X, local.Y);
                        var normal = NormalAt(p.X, p.Y);
                        mesh.Vertices.Add(new Vector3(p.X, ground(p.X, p.Y) + Lift + SlopeLift * (1 - normal.Y), p.Y));
                        mesh.Normals.Add(normal);
                        mesh.Uvs.Add((middle + span * local) / SwatchTexels);
                        mesh.Locals.Add(local);
                        // The half sizes ride in the colour (at most half a world unit each) for the shader's edge.
                        mesh.Colours.Add(new Color(site.Fog, plot.HalfLength * 2, plot.HalfWidth * 2, 1));
                    }
                for (int j = 0; j < nz; j++)
                    for (int i = 0; i < nx; i++)
                    {
                        int a = first + j * (nx + 1) + i, b = a + 1, c = a + nx + 1, d = c + 1;
                        mesh.Indices.AddRange([a, b, c, b, d, c]);
                    }
            }
        }
        foreach (var (texture, mesh) in meshes)
        {
            if (mesh.Indices.Count == 0) continue;
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = mesh.Vertices.ToArray();
            arrays[(int)Mesh.ArrayType.Normal] = mesh.Normals.ToArray();
            arrays[(int)Mesh.ArrayType.TexUV] = mesh.Uvs.ToArray();
            arrays[(int)Mesh.ArrayType.TexUV2] = mesh.Locals.ToArray();
            arrays[(int)Mesh.ArrayType.Color] = mesh.Colours.ToArray();
            arrays[(int)Mesh.ArrayType.Index] = mesh.Indices.ToArray();
            var draped = new ArrayMesh();
            draped.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            draped.SurfaceSetMaterial(0, FieldMaterial(texture));
            FieldTriangles += mesh.Indices.Count / 3;
            foreach (float offset in copies)
                AddChild(new MeshInstance3D
                {
                    Mesh = draped, Position = new Vector3(offset, 0, 0), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                });
        }
    }

    /// <summary>The field_plot material for one texture, drawn with the ground covers: under the earth patches.</summary>
    private ShaderMaterial FieldMaterial(string texture)
    {
        if (_fieldMaterials.TryGetValue(texture, out var material)) return material;
        material = new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/field_plot.gdshader"), RenderPriority = DrawOrder.GroundCover };
        if (PlainTexture.Load($"res://Improvements/{texture}.png", $"Improvement fields {texture} texture") is { } image)
            material.SetShaderParameter("cover_texture", image);
        return _fieldMaterials[texture] = material;
    }
}
