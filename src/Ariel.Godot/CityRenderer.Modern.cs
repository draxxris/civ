using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>Modern blocks and towers: stretched boxes with ribbon or glass walls (city_building shader), a plinth, a
/// projecting slab at every floor and a coping on the roof, so the windows sit between real ledges.</summary>
internal sealed partial class CityRenderer
{
    /// <summary>Facade kinds for the city_building shader (instance custom alpha).</summary>
    private const float Concrete = 0, Ribbon = 3, Glass = 4;
    private const float S = (float)CityLayout.BuildingScale;
    /// <summary>Bodies reach this far below the lowest corner, so no gap shows on uneven ground.</summary>
    private const float Sink = 0.01f;

    private static Mesh? _boxMesh;

    /// <summary>A unit box standing on y = 0, centred on X and Z, without a bottom.</summary>
    private static Mesh BoxMesh()
    {
        if (_boxMesh != null) return _boxMesh;
        Vector3 P(float x, float y, float z) => new(x - 0.5f, y, z - 0.5f);
        var faces = new[]
        {
            new[] { P(0, 1, 0), P(1, 1, 0), P(1, 1, 1), P(0, 1, 1) }, new[] { P(0, 0, 1), P(1, 0, 1), P(1, 1, 1), P(0, 1, 1) },
            new[] { P(1, 0, 0), P(0, 0, 0), P(0, 1, 0), P(1, 1, 0) }, new[] { P(1, 0, 1), P(1, 0, 0), P(1, 1, 0), P(1, 1, 1) },
            new[] { P(0, 0, 0), P(0, 0, 1), P(0, 1, 1), P(0, 1, 0) },
        };
        var vertices = new List<Vector3>();
        var normals = new List<Vector3>();
        foreach (var face in faces)
        {
            var cross = (face[1] - face[0]).Cross(face[2] - face[0]).Normalized();
            var middle = (face[0] + face[1] + face[2] + face[3]) / 4;
            bool flip = cross.Dot(middle - new Vector3(0, 0.5f, 0)) > 0;
            var normal = flip ? cross : -cross;
            for (int k = 1; k + 1 < face.Length; k++)
            {
                vertices.Add(face[0]);
                if (flip) { vertices.Add(face[k + 1]); vertices.Add(face[k]); }
                else { vertices.Add(face[k]); vertices.Add(face[k + 1]); }
                normals.Add(normal); normals.Add(normal); normals.Add(normal);
            }
        }
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices.ToArray();
        arrays[(int)Mesh.ArrayType.Normal] = normals.ToArray();
        var mesh = new ArrayMesh();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        return _boxMesh = mesh;
    }

    private ShaderMaterial ModernMaterial()
    {
        if (_modernMaterial != null) return _modernMaterial;
        _modernMaterial = new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/city_building.gdshader") };
        _modernMaterial.SetShaderParameter("building_scale", S);
        return _modernMaterial;
    }

    private void AddModern(Dictionary<string, Batch> batches, CitySite site, CityLot lot)
    {
        float w = (float)lot.Width, d = (float)lot.Depth, h = (float)lot.Height, yaw = (float)lot.Yaw, fog = site.Fog;
        var turn = new Basis(Vector3.Up, yaw);
        var centre = site.Centre + new Vector3((float)lot.X, 0, (float)lot.Z);
        var (low, high) = GroundSpan(site, lot);
        float baseY = low - Sink, top = high + h, storey = (float)CityLayout.StoreyHeight(site.Style);
        uint seed = (uint)lot.Variant;
        AddFootShadow(site, lot, low, h);

        void Add(float x, float z, float y0, float y1, float sx, float sz, Color colour, float kind)
        {
            var local = turn * new Vector3(x, 0, z);
            var basis = turn * Basis.FromScale(new Vector3(sx, y1 - y0, sz));
            var at = new Transform3D(basis, new Vector3(centre.X + local.X, y0, centre.Z + local.Z));
            var tint = Shade(colour, seed, (int)kind) * fog;
            BatchOf(batches, "box", BoxMesh(), ModernMaterial(), Vector3.Zero, Lod.Always).Instances.Add(new Instance(at, new Color(tint, fog), new Color(sx, y1 - y0, sz, kind)));
        }

        // The body, with slabs projecting at every floor, a plinth and a coping, in concrete.
        void Body(float x, float z, float y0, float y1, float sx, float sz, Color wall, float kind)
        {
            Add(x, z, y0, y1, sx, sz, wall, kind);
            var concrete = new Color(0.66f, 0.65f, 0.62f);
            Add(x, z, y0, y0 + 0.012f, sx + 0.008f, sz + 0.008f, concrete * 0.8f, Concrete);
            int floors = Mathf.RoundToInt((y1 - y0) / storey);
            for (int k = 1; k < floors; k++)
                Add(x, z, y1 - k * storey - 0.003f, y1 - k * storey + 0.003f, sx + 0.012f, sz + 0.012f, concrete, Concrete);
            float lip = 0.006f, rim = 0.012f;
            Add(x, z + sz / 2, y1, y1 + rim, sx + lip, lip, concrete, Concrete);
            Add(x, z - sz / 2, y1, y1 + rim, sx + lip, lip, concrete, Concrete);
            Add(x + sx / 2, z, y1, y1 + rim, lip, sz, concrete, Concrete);
            Add(x - sx / 2, z, y1, y1 + rim, lip, sz, concrete, Concrete);
        }

        if (lot.Kind == CityLotKind.Block)
        {
            Body(0, 0, baseY, top, w, d, FacadeTints[seed % FacadeTints.Length], Ribbon);
            if (lot.Floors >= 3) Add(w * 0.15f, -d * 0.1f, top + 0.012f, top + 0.012f + 0.016f * S, w * 0.35f, d * 0.35f, new Color(0.36f, 0.36f, 0.38f), Concrete);
            return;
        }
        var glass = GlassTints[seed % GlassTints.Length];
        if (lot.Floors >= 12)
        {
            // A setback crown and a mast above the main shaft.
            float shaft = top - Mathf.Round(lot.Floors * 0.2f) * storey;
            Body(0, 0, baseY, shaft, w, d, glass, Glass);
            Body(0, 0, shaft, top, w * 0.72f, d * 0.72f, glass, Glass);
            Add(0, 0, top + 0.012f, top + 0.1f * S, 0.006f * S, 0.006f * S, new Color(0.36f, 0.36f, 0.38f), Concrete);
        }
        else Body(0, 0, baseY, top, w, d, glass, Glass);
    }
}
