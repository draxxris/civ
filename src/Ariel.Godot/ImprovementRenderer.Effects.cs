using Godot;

namespace Ariel.Client;

/// <summary>
/// Moving effects a model asks for: the scene extra <c>effects</c> is a list of <c>{"kind", "at": [x, y, z], "radius",
/// "height"}</c>, in the model's authored units and turned and scaled with it. One with <c>"where": "land"</c> or
/// <c>"sea"</c> shows only there, for a resource that lies differently on each (an oil pit ashore, a slick at sea). The kinds are <c>steam</c> (a raymarched
/// column, steam_volume.gdshader), <c>tar</c> (bubbles swelling and bursting on a pool of tar, tar_bubbles.gdshader), <c>slick</c> (oil spread over the sea, oil_slick.gdshader), <c>bubbles</c> (gas rising
/// through the sea from <c>height</c> below its surface, rising_bubbles.gdshader) and <c>stain</c> (oil soaked into the
/// ground, lying along the slope and spread down it, oil_stain.gdshader). Their shaders place everything from the time alone, so an
/// effect costs the processor nothing between rebuilds: every rebuild draws all effects of one kind as one MultiMesh.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    private enum EffectKind { Steam, Tar, Slick, Bubbles, Stain }

    /// <summary>One effect of a model, in the model's authored units. AtSea is where it shows: on sea tiles only, on land
    /// only, or on both when null.</summary>
    private readonly record struct Effect(EffectKind Kind, Vector3 At, float Radius, float Height, bool? AtSea);

    /// <summary>Bubbles on a pool of tar and in a column of gas.</summary>
    private const int TarBubbles = 18, GasBubbles = 80;

    private readonly Dictionary<EffectKind, ArrayMesh> _effectMeshes = new();

    /// <summary>The effects a model's scene extras list; none when it asks for none.</summary>
    private static Effect[] EffectsOf(GltfState state)
    {
        if (ExtraOf(state, "effects") is not { } listed) return [];
        return listed.AsGodotArray().Select(entry =>
        {
            var effect = entry.AsGodotDictionary();
            string name = effect["kind"].AsString();
            if (!Enum.TryParse<EffectKind>(name, ignoreCase: true, out var kind))
                throw new InvalidOperationException($"Unknown effect {name}");
            bool? atSea = !effect.TryGetValue("where", out var where) ? null : where.AsString() switch
            {
                "sea" => true, "land" => false, var other => throw new InvalidOperationException($"Unknown place {other}"),
            };
            var at = effect["at"].AsGodotArray();
            return new Effect(kind, new Vector3(at[0].AsSingle(), at[1].AsSingle(), at[2].AsSingle()),
                effect["radius"].AsSingle(), effect["height"].AsSingle(), atSea);
        }).ToArray();
    }

    private void AddEffects(IReadOnlyList<ImprovementSite> sites)
    {
        var batches = new Dictionary<EffectKind, List<(Transform3D At, Color Custom)>>();
        foreach (var site in sites)
        {
            if (ModelOf(site.Id) is not { Effects.Length: > 0 } model) continue;
            var turn = new Basis(Vector3.Up, site.Yaw);
            for (int i = 0; i < model.Effects.Length; i++)
            {
                var effect = model.Effects[i];
                if ((effect.AtSea is { } sea && sea != IsAtSea(site)) || site.Stance.Without.Contains(effect.Kind.ToString())) continue;
                var at = site.Centre + turn * (effect.At * site.Scale);
                at.Y = ground(at.X, at.Z) + effect.At.Y * site.Scale;
                float seed = Seed(site.Centre, i) % 1000 / 1000f;
                // The steam's box is 1 wide before it is scaled; the others' unit shapes are 1 in radius.
                float across = effect.Radius * site.Scale * (effect.Kind == EffectKind.Steam ? 2 : 1);
                if (!batches.TryGetValue(effect.Kind, out var list)) batches[effect.Kind] = list = new();
                var basis = Basis.FromScale(new Vector3(across, effect.Height * site.Scale, across));
                var fall = Vector2.Zero;
                if (effect.Kind == EffectKind.Stain)
                {
                    // Sheared along the slope under it, which the shader spreads it down.
                    var up = NormalAt(at.X, at.Z);
                    fall = new Vector2(up.X, up.Z) / up.Y;
                    basis = new Basis(new Vector3(across, -fall.X * across, 0), Vector3.Up, new Vector3(0, -fall.Y * across, across));
                    at.Y += Lift;
                }
                list.Add((new Transform3D(basis, at), new Color(site.Fog, seed, fall.X, fall.Y)));
            }
        }
        foreach (var (kind, list) in batches)
        {
            var multi = new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true,
                Mesh = EffectMesh(kind), InstanceCount = list.Count,
            };
            for (int i = 0; i < list.Count; i++)
            {
                multi.SetInstanceTransform(i, list[i].At);
                multi.SetInstanceCustomData(i, list[i].Custom);
            }
            foreach (float offset in copies)
                AddChild(new MultiMeshInstance3D
                {
                    Multimesh = multi, Position = new Vector3(offset, 0, 0), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                });
        }
    }

    private ArrayMesh EffectMesh(EffectKind kind)
    {
        if (_effectMeshes.TryGetValue(kind, out var mesh)) return mesh;
        mesh = kind switch
        {
            EffectKind.Steam => UnitBox(),
            EffectKind.Slick or EffectKind.Stain => UnitSquare(),
            EffectKind.Tar => Motes(TarBubbles, Dome(), new Aabb(new Vector3(-1.4f, -0.2f, -1.4f), new Vector3(2.8f, 1.2f, 2.8f))),
            EffectKind.Bubbles => Motes(GasBubbles, Quad(), new Aabb(new Vector3(-1.2f, -1.1f, -1.2f), new Vector3(2.4f, 1.3f, 2.4f))),
            _ => throw new ArgumentOutOfRangeException(nameof(kind)),
        };
        mesh.SurfaceSetMaterial(0, EffectMaterial(kind));
        return _effectMeshes[kind] = mesh;
    }

    private ShaderMaterial EffectMaterial(EffectKind kind)
    {
        string shader = kind switch
        {
            EffectKind.Steam => "steam_volume", EffectKind.Tar => "tar_bubbles", EffectKind.Slick => "oil_slick",
            EffectKind.Bubbles => "rising_bubbles", EffectKind.Stain => "oil_stain",
            _ => throw new ArgumentOutOfRangeException(nameof(kind)),
        };
        var material = new ShaderMaterial { Shader = GD.Load<Shader>($"res://shaders/{shader}.gdshader") };
        // The gas, the slick and the steam blend over the water; the tar is solid.
        if (kind is EffectKind.Bubbles or EffectKind.Slick) material.RenderPriority = DrawOrder.Falls;
        if (kind == EffectKind.Steam) material.RenderPriority = DrawOrder.Mist;
        if (kind is EffectKind.Steam or EffectKind.Slick or EffectKind.Stain) material.SetShaderParameter("cloud_noise", cloudNoise);
        if (kind is EffectKind.Steam or EffectKind.Tar) material.SetShaderParameter("sun_direction", MapRenderer.SunToward);
        return material;
    }

    /// <summary>A flat square from -1 to 1, facing up.</summary>
    private static ArrayMesh UnitSquare()
    {
        using var tool = new SurfaceTool();
        using var plane = new PlaneMesh { Size = Vector2.One * 2 };
        tool.AppendFrom(plane, 0, Transform3D.Identity);
        return tool.Commit();
    }

    /// <summary>A box from -0.5 to 0.5 across and 0 to 1 up, only its outside drawn.</summary>
    private static ArrayMesh UnitBox()
    {
        using var tool = new SurfaceTool();
        using var box = new BoxMesh { Size = Vector3.One };
        tool.AppendFrom(box, 0, new Transform3D(Basis.Identity, new Vector3(0, 0.5f, 0)));
        return tool.Commit();
    }

    /// <summary>One mote's shape: its points, its corners (UV), and its triangles.</summary>
    private readonly record struct MoteShape(Vector3[] Points, Vector2[] Corners, int[] Triangles);

    /// <summary>A quad whose four points all lie at the origin; the shader spreads them by their corners (-1..1).</summary>
    private static MoteShape Quad() =>
        new(new Vector3[4], [new(-1, -1), new(1, -1), new(-1, 1), new(1, 1)], [0, 1, 2, 2, 1, 3]);

    /// <summary>The upper half of a unit sphere.</summary>
    private static MoteShape Dome()
    {
        const int Sides = 20, Rings = 8;
        var points = new List<Vector3> { Vector3.Up };
        var triangles = new List<int>();
        for (int ring = 1; ring <= Rings; ring++)
            for (int side = 0; side < Sides; side++)
            {
                float down = ring * Mathf.Pi / 2 / Rings, turn = side * Mathf.Tau / Sides;
                points.Add(new Vector3(Mathf.Sin(down) * Mathf.Cos(turn), Mathf.Cos(down), Mathf.Sin(down) * Mathf.Sin(turn)));
                int next = (side + 1) % Sides, at = 1 + (ring - 1) * Sides;
                if (ring == 1) triangles.AddRange([0, at + side, at + next]);
                else triangles.AddRange([at + side - Sides, at + side, at + next, at + side - Sides, at + next, at + next - Sides]);
            }
        return new MoteShape(points.ToArray(), new Vector2[points.Count], triangles.ToArray());
    }

    /// <summary>Many copies of one shape in one mesh, all at the origin, that their shader puts in place: UV2 is a mote's
    /// phase and direction and the colour four random numbers, all the same over one mote; the normals are the points'
    /// own directions. The phases are evenly spaced, so as many are out at any time.</summary>
    private static ArrayMesh Motes(int count, MoteShape shape, Aabb bounds)
    {
        var random = new Random(count);
        int size = shape.Points.Length;
        var motion = new Vector2[count * size];
        var colours = new Color[count * size];
        var indices = new List<int>(count * shape.Triangles.Length);
        for (int i = 0; i < count; i++)
        {
            var move = new Vector2(i / (float)count, random.NextSingle());
            var colour = new Color(random.NextSingle(), random.NextSingle(), random.NextSingle(), random.NextSingle());
            Array.Fill(motion, move, i * size, size);
            Array.Fill(colours, colour, i * size, size);
            foreach (int corner in shape.Triangles) indices.Add(i * size + corner);
        }
        T[] Repeat<T>(T[] one) => Enumerable.Repeat(one, count).SelectMany(all => all).ToArray();
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = Repeat(shape.Points);
        arrays[(int)Mesh.ArrayType.Normal] = Repeat(shape.Points.Select(p => p == Vector3.Zero ? Vector3.Up : p.Normalized()).ToArray());
        arrays[(int)Mesh.ArrayType.TexUV] = Repeat(shape.Corners);
        arrays[(int)Mesh.ArrayType.TexUV2] = motion;
        arrays[(int)Mesh.ArrayType.Color] = colours;
        arrays[(int)Mesh.ArrayType.Index] = indices.ToArray();
        var mesh = new ArrayMesh { CustomAabb = bounds };
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        return mesh;
    }
}
