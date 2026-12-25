using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>
/// Contoured parts: a part named <c>contour*</c> follows the ground under it vertex by vertex rather than standing on it as
/// one rigid piece: each vertex keeps its height above the part's base, measured from the ground at its own place, so a
/// field of stalks or a marsh pond rolls with the land instead of resting on a flat foundation. Its normals turn with the
/// ground's slope there. Every rebuild merges the contoured parts of one material into one mesh per world copy, in the
/// part's own material, with the fog in the vertex colour (times the model's baked shade). Such a part carries its own
/// ground: it takes no earth patch or contact shadow. A part named <c>bank*</c> (rock or heaped earth that is one with the
/// slope it stands in) is bent the same way, but takes an earth patch round its foot and is drawn with the model's shader,
/// or, where its glTF material has a texture, in that (improvement_baked.gdshader).
/// Its vertices' UVs (the second ones, when it has a texture), when it has them, name the place in the part (x, z) whose ground carries each one: loose stones and
/// blocks name one place for all their vertices, so they move with the ground but keep their shape. The part named just
/// <c>bank</c> is the body the rest lie on: it also goes down wherever its own ground lies lower, so a back that runs into a
/// hill meets the ground beyond it. A bank never climbs
/// higher than <see cref="BankClimb"/> above the ground at its origin: a mountain beside it rises over its end.
/// Scene extras <c>{"dugIn": {"parts": "bank", "halfWidth": 0.2, "height": 0.3}}</c> name the banks that sink into a hill instead of standing
/// on it, and what of their front they must cover (<see cref="DugIn"/>); they share one
/// origin, at the opening.
/// An animal (a part named <c>beast*</c>) is bent only in its legs (ImprovementRenderer.Footing.cs).
/// </summary>
internal sealed partial class ImprovementRenderer
{
    private const string ContourPrefix = "contour", BankPrefix = "bank";
    private const float BankClimb = 0.18f;
    /// <summary>The same for a bank's body, which rising ground closes over instead.</summary>
    private const float BodyClimb = 0.02f;
    /// <summary>One surface of a contoured part in its mesh's own space. Tangents, four numbers a point (the last is the
    /// binormal's sign), are kept only where the material has a normal map to read by them; otherwise there are none. Body is true of a bank's body.</summary>
    private sealed record ContourSurface(Material Material, Vector3[] Points, Vector3[] Normals, float[] Tangents, Vector2[] Uvs,
        Color[] Colours, int[] Triangles, bool Body)
    {
        /// <summary>For a surface with a texture baked for it (improvement_baked.gdshader), its place on that texture; else empty.</summary>
        public Vector2[] Baked { get; init; } = [];
        /// <summary>The moves and lights of its points (ImprovementRenderer.Motion.cs); null when it has none.</summary>
        public VertexMotion[]? Motion { get; init; }
    }

    /// <summary>Triangles in the last contoured meshes (one world copy).</summary>
    public int ContourTriangles { get; private set; }

    private static bool IsContour(string name) => name.StartsWith(ContourPrefix, StringComparison.OrdinalIgnoreCase);
    private static bool IsBank(string name) => name.StartsWith(BankPrefix, StringComparison.OrdinalIgnoreCase);

    /// <summary>The surfaces of a part named <c>contour*</c>, <c>bank*</c> or <c>beast*</c>, or null for any other part.</summary>
    private static ContourSurface[]? ContourOf(string name, ArrayMesh mesh)
    {
        if (!IsContour(name) && !IsBank(name) && !IsBeast(name)) return null;
        var surfaces = new ContourSurface[mesh.GetSurfaceCount()];
        for (int s = 0; s < surfaces.Length; s++)
        {
            var arrays = mesh.SurfaceGetArrays(s);
            var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var normals = arrays[(int)Mesh.ArrayType.Normal].AsVector3Array();
            var material = mesh.SurfaceGetMaterial(s);
            // A texture's places are the first UVs, as glTF importers expect; the places that carry the vertices are then the second.
            bool baked = material is ShaderMaterial;
            var uvs = arrays[(int)(baked ? Mesh.ArrayType.TexUV2 : Mesh.ArrayType.TexUV)].AsVector2Array();
            var colours = arrays[(int)Mesh.ArrayType.Color].AsColorArray();
            var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
            if (indices.Length == 0) indices = Enumerable.Range(0, points.Length).ToArray();
            if (normals.Length != points.Length) normals = Enumerable.Repeat(Vector3.Up, points.Length).ToArray();
            if (colours.Length != points.Length) colours = Enumerable.Repeat(Colors.White, points.Length).ToArray();
            float[] tangents = material is BaseMaterial3D { NormalEnabled: true }
                ? arrays[(int)Mesh.ArrayType.Tangent].AsFloat32Array() : [];
            surfaces[s] = new ContourSurface(material, points, normals, tangents, uvs.Length == points.Length ? uvs : [],
                colours, indices, name.Equals(BankPrefix, StringComparison.OrdinalIgnoreCase))
            {
                Baked = baked ? arrays[(int)Mesh.ArrayType.TexUV].AsVector2Array() : [],
            };
        }
        return surfaces;
    }

    /// <summary>True when a model's rock sinks into a hill (scene extras <c>dugIn</c>).</summary>
    public bool IsDugIn(string id) => ModelOf(id)?.Dug.Any(dug => dug != null) == true;

    private double Ground(double x, double z) => ground((float)x, (float)z);

    private static (double X, double Z) Ahead(Placement placement)
    {
        var ahead = (placement.Basis * Vector3.Back).Normalized();
        return (ahead.X, ahead.Z);
    }

    /// <summary>How each piece sinks into a hill, as the scene extra <c>dugIn</c> says; null for those it does not name.</summary>
    private static DugIn?[] DugOf(GltfState state, List<string> names, List<Piece> pieces)
    {
        var dug = new DugIn?[pieces.Count];
        if (ExtraOf(state, "dugIn") is not { } asked) return dug;
        var extra = asked.AsGodotDictionary();
        int[] parts = extra["parts"].AsString().Split(',', StringSplitOptions.TrimEntries).Select(name => names.IndexOf(name)).ToArray();
        if (parts.Any(part => part < 0 || pieces[part].Contour == null))
            throw new InvalidOperationException("Scene extra dugIn names a part that is no bank");
        var points = parts.SelectMany(part => pieces[part].Contour!).SelectMany(surface => surface.Points).Select(p => ((double)p.X, (double)p.Y, (double)p.Z)).ToArray();
        var how = new DugIn(points, extra["halfWidth"].AsDouble(), extra["height"].AsDouble());
        foreach (int part in parts) dug[part] = how;
        return dug;
    }

    /// <summary>Bend every placed contoured part over the ground, one mesh per material, and add each once per world copy.</summary>
    private void AddContours(List<Placement> placements)
    {
        ContourTriangles = 0;
        var meshes = new Dictionary<Material, (List<Vector3> Vertices, List<Vector3> Normals, List<float> Tangents, List<Vector2> Uvs, List<Vector2> Baked, List<Color> Colours, List<int> Indices)>();
        var moved = new Dictionary<Material, List<(int First, VertexMotion[] Motion)>>();
        foreach (var placement in placements)
        {
            if (placement.Lost || _models[placement.Id]!.Pieces[placement.Piece].Contour is not { } surfaces) continue;
            if (ground(placement.At.X, placement.At.Z) <= SeaLevel) continue;
            // Only a bank, which has a patch: it stands among the model's rigid parts and must be shaded as they are.
            var model = _models[placement.Id]!;
            bool patched = model.Shader != null && model.Pieces[placement.Piece].Footprint != null;
            // What moves needs the model's shader too, patch or none: its glTF material would leave it still.
            var shaded = model.Shader is { } shader && (patched || surfaces.Any(s => s.Motion != null)) ? ShaderMaterialOf(shader, contoured: true) : null;
            float foot = drawnGround(placement.At.X, placement.At.Z);
            var dug = model.Dug[placement.Piece];
            double hill = dug == null ? 0 : DugIn.Hill(Ground, placement.At.X, placement.At.Z, Ahead(placement));
            Stood? stood = model.Pieces[placement.Piece].Footing is { } footing
                ? new Stood(footing, new Transform3D(placement.Basis, placement.At), drawnGround) : null;
            foreach (var surface in surfaces)
            {
                var drawnIn = surface.Baked.Length > 0 ? surface.Material : shaded ?? surface.Material;
                if (!meshes.TryGetValue(drawnIn, out var mesh))
                    meshes[drawnIn] = mesh = (new(), new(), new(), new(), new(), new(), new());
                int first = mesh.Vertices.Count;
                var motion = surface.Motion == null ? null : new VertexMotion[surface.Motion.Length];
                if (motion != null)
                {
                    if (!moved.TryGetValue(drawnIn, out var list)) moved[drawnIn] = list = new();
                    list.Add((first, motion));
                }
                for (int i = 0; i < surface.Points.Length; i++)
                {
                    var local = placement.Basis * surface.Points[i];
                    var at = placement.At + new Vector3(local.X, 0, local.Z);
                    var normal = (placement.Basis * surface.Normals[i]).Normalized();
                    var carried = at;
                    if (patched && surface.Uvs.Length > 0)
                        carried = placement.At + placement.Basis * new Vector3(surface.Uvs[i].X, 0, surface.Uvs[i].Y);
                    bool loose = new Vector2(carried.X - at.X, carried.Z - at.Z).LengthSquared() > 1e-8f;
                    var slope = stood?.Up ?? NormalAt(carried.X, carried.Z);
                    // On the terrain as drawn, so it neither floats over its facets on a brow nor lets them show through in a hollow.
                    float land = drawnGround(carried.X, carried.Z);
                    if (patched) land = Math.Min(land, foot + BankClimb);
                    if (surface.Body) land = Math.Min(land, Math.Min(drawnGround(at.X, at.Z), foot + BodyClimb));
                    // A small stone must stand out of the earth patch, which lies a little over the ground.
                    if (loose) land = Math.Max(land, Math.Min(ground(carried.X, carried.Z), foot + BankClimb)) + Lift + SlopeLift * (1 - slope.Y);
                    if (dug != null)
                    {
                        // Judged where the point is carried, so a block sinks as one piece.
                        var from = surface.Uvs.Length > 0 && loose ? surface.Uvs[i] : new Vector2(surface.Points[i].X, surface.Points[i].Z);
                        var (height, pressed) = dug.Settle(from.X, local.Y, from.Y, drawnGround(at.X, at.Z) - land, hill);
                        local.Y = (float)height;
                        normal = new Vector3(normal.X * (float)pressed, normal.Y, normal.Z * (float)pressed).Normalized();
                    }
                    at.Y = stood?.Height(at.X, at.Z, local.Y) ?? land + local.Y;
                    mesh.Vertices.Add(at);
                    if (motion != null) motion[i] = Carried(surface.Motion![i], placement, stood, land);
                    var turn = new Basis(new Quaternion(Vector3.Up, slope));
                    mesh.Normals.Add(loose ? normal : turn * normal);
                    if (surface.Tangents.Length > 0)
                    {
                        int k = i * 4;
                        var tangent = turn * (placement.Basis * new Vector3(surface.Tangents[k], surface.Tangents[k + 1], surface.Tangents[k + 2])).Normalized();
                        mesh.Tangents.AddRange([tangent.X, tangent.Y, tangent.Z, surface.Tangents[k + 3]]);
                    }
                    if (shaded != null) mesh.Uvs.Add(new Vector2(local.Y, Wear(placement)));
                    else if (surface.Uvs.Length > 0) mesh.Uvs.Add(surface.Uvs[i]);
                    if (surface.Baked.Length > 0) mesh.Baked.Add(surface.Baked[i]);
                    var c = surface.Colours[i];
                    mesh.Colours.Add(new Color(c.R * placement.Fog, c.G * placement.Fog, c.B * placement.Fog, c.A));
                }
                // Mirrored, a triangle's corners run the other way round.
                bool mirrored = placement.Basis.Determinant() < 0;
                for (int i = 0; i < surface.Triangles.Length; i += 3)
                {
                    mesh.Indices.Add(first + surface.Triangles[i]);
                    mesh.Indices.Add(first + surface.Triangles[mirrored ? i + 2 : i + 1]);
                    mesh.Indices.Add(first + surface.Triangles[mirrored ? i + 1 : i + 2]);
                }
            }
        }
        foreach (var (material, mesh) in meshes)
        {
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = mesh.Vertices.ToArray();
            arrays[(int)Mesh.ArrayType.Normal] = mesh.Normals.ToArray();
            if (mesh.Tangents.Count > 0) arrays[(int)Mesh.ArrayType.Tangent] = mesh.Tangents.ToArray();
            if (mesh.Uvs.Count == mesh.Vertices.Count) arrays[(int)Mesh.ArrayType.TexUV] = mesh.Uvs.ToArray();
            if (mesh.Baked.Count > 0) arrays[(int)Mesh.ArrayType.TexUV2] = mesh.Baked.ToArray();
            arrays[(int)Mesh.ArrayType.Color] = mesh.Colours.ToArray();
            arrays[(int)Mesh.ArrayType.Index] = mesh.Indices.ToArray();
            var format = moved.TryGetValue(material, out var moves) ? AddMotion(arrays, mesh.Vertices.Count, moves) : 0;
            var contoured = new ArrayMesh();
            contoured.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays, flags: format);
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

    /// <summary>A point's moves carried onto the map with it: its pivots where the part stands, its axes turned with it.</summary>
    private static VertexMotion Carried(VertexMotion motion, Placement placement, Stood? stood, float land)
    {
        Vector4 Pivot(Vector4 p)
        {
            var local = placement.Basis * new Vector3(p.X, p.Y, p.Z);
            var at = placement.At + new Vector3(local.X, 0, local.Z);
            return new Vector4(at.X, stood?.Height(at.X, at.Z, local.Y) ?? land + local.Y, at.Z, p.W);
        }
        Vector4 Axis(Vector4 a, Vector4 pivot)
        {
            var turned = placement.Basis * new Vector3(a.X, a.Y, a.Z);
            // A turn's axis keeps its length, and mirrored it turns the other way.
            float length = new Vector3(a.X, a.Y, a.Z).Length();
            turned = turned.Normalized() * length;
            if (placement.Basis.Determinant() < 0 && Turns(pivot.W)) turned = -turned;
            return new Vector4(turned.X, turned.Y, turned.Z, a.W);
        }
        motion.Pivot1 = Pivot(motion.Pivot1);
        motion.Axis1 = Axis(motion.Axis1, motion.Pivot1);
        motion.Pivot2 = Pivot(motion.Pivot2);
        motion.Axis2 = Axis(motion.Axis2, motion.Pivot2);
        return motion;
    }

    /// <summary>Puts the moved surfaces' data into a merged mesh's arrays; the rest of it stands still.</summary>
    private static Mesh.ArrayFormat AddMotion(Godot.Collections.Array arrays, int count, List<(int First, VertexMotion[] Motion)> moves)
    {
        var custom = new float[4][];
        for (int c = 0; c < 4; c++) custom[c] = new float[count * 4];
        var extra = new Vector2[count];
        foreach (var (first, motion) in moves)
            for (int i = 0; i < motion.Length; i++)
            {
                var one = motion[i];
                ReadOnlySpan<Vector4> four = [one.Pivot1, one.Axis1, one.Pivot2, one.Axis2];
                for (int c = 0; c < 4; c++)
                    for (int k = 0; k < 4; k++) custom[c][(first + i) * 4 + k] = four[c][k];
                extra[first + i] = one.Extra;
            }
        for (int c = 0; c < 4; c++) arrays[(int)Mesh.ArrayType.Custom0 + c] = custom[c];
        // A baked surface's second UVs are its texture's: its parts move whole (improvement_baked.gdshader), with no weight or light.
        if (arrays[(int)Mesh.ArrayType.TexUV2].VariantType == Variant.Type.Nil) arrays[(int)Mesh.ArrayType.TexUV2] = extra;
        return CustomFormat;
    }
}
