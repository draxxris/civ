using System.Security.Cryptography;
using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>Chunk-local prop batches. Wrap copies share instance transforms and colours in one MultiMesh.</summary>
internal sealed partial class ScatterRenderer(GameCatalog catalog, float[] copies) : Node3D
{
    private static readonly GltfDocumentExtensionConvertImporterMesh MeshConverter = RegisterMeshConverter();
    private readonly Dictionary<string, ArrayMesh?> _meshes = new(StringComparer.Ordinal);
    /// <summary>glTF scenes being parsed on a worker (<see cref="Prefetch"/>), one at a time in the order asked, by path.
    /// <see cref="Load"/> takes a model's scene from here when it is queued and extracts it on the main thread.</summary>
    private readonly Dictionary<string, Task<Node>> _parsing = new(StringComparer.Ordinal);
    private Task _lastParse = Task.CompletedTask;
    private readonly Dictionary<TextureKey, Texture2D> _textures = new();
    private readonly Dictionary<Texture2D, Texture2D> _foliage = new();
    private readonly Dictionary<int, (Node3D Root, List<Batch> Batches)> _chunks = new();
    private readonly record struct TextureKey(int Width, int Height, Image.Format Format, string ContentHash);
    /// <summary>A MultiMesh of props with each one's sunlight (<see cref="ChunkSunlight"/>) and the sight its colour was
    /// last set for.</summary>
    private sealed record Batch(MultiMesh Mesh, ScatterInstance[] Instances, float[] Light, Sight[] Sight, bool Shadows = false);

    public void Rebuild(int chunk, IReadOnlyList<ScatterInstance> instances, TerrainSnapshot snapshot, ChunkSunlight sunlight)
    {
        if (_chunks.Remove(chunk, out var old)) old.Root.Free();
        var root = new Node3D();
        var batches = new List<Batch>();
        AddChild(root);
        RenderStats.CountScatter(chunk, instances, KeepProp);
        // Keep deterministic spatial thinning without changing the planner's density/blending contract.
        // Measured on the huge-map FPS probe: half density keeps the default camera above 20 FPS. Tree sets keep two
        // thirds so forests read as dense groves; re-check the probe if forest-heavy maps drop frames.
        var shadows = new List<(ScatterInstance Prop, Transform3D Box)>();
        foreach (var group in instances.Where(KeepProp).GroupBy(instance => (instance.Set, instance.ModelIndex)))
        {
            var paths = catalog.ScatterModels(group.Key.Set);
            var modelPath = paths[group.Key.ModelIndex];
            bool darkenBase = TreeSets.Contains(group.Key.Set);
            var mesh = Model(modelPath, darkenBase);
            if (mesh == null) continue;
            var lodPath = catalog.ScatterLodModel(modelPath);
            var lodMesh = lodPath is not null ? Model(lodPath, darkenBase) : null;
            var props = group.ToArray();
            var multi = new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true,
                Mesh = mesh, InstanceCount = props.Length,
            };
            MultiMesh? lodMulti = lodMesh is null ? null : new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true,
                Mesh = lodMesh, InstanceCount = props.Length,
            };
            var bounds = mesh.GetAabb();
            for (int i = 0; i < props.Length; i++)
            {
                var prop = props[i];
                var basis = new Basis(Vector3.Up, prop.Yaw).Scaled(new Vector3(prop.Scale, prop.Scale * prop.Stretch, prop.Scale));
                float tilt = MathF.Sqrt(prop.TiltX * prop.TiltX + prop.TiltZ * prop.TiltZ);
                // Rotating about up × d tips the prop's top towards d.
                if (tilt > 1e-4f)
                    basis = new Basis(Vector3.Up.Cross(new Vector3(prop.TiltX, 0, prop.TiltZ) / tilt).Normalized(), tilt) * basis;
                var ground = new Vector3(prop.X, prop.Y, prop.Z);
                // Sink the model's base Bury of its height below the ground, along its own leaning up.
                var xform = new Transform3D(basis, ground - basis.Y * (bounds.Position.Y + prop.Bury * bounds.Size.Y));
                multi.SetInstanceTransform(i, xform);
                lodMulti?.SetInstanceTransform(i, xform);
                if (ShadowOf(prop) is { } style) shadows.Add((prop, ContactShadows.Box(ground, bounds, prop.Scale, style)));
            }
            // A prop takes the sunlight at its middle, a little above the ground, as a tree's crown does.
            var light = props.Select(p => sunlight.At(p.X, p.Y + PropLightAbove, p.Z)).ToArray();
            if (lodMulti is not null)
            {
                AddBatch(root, batches, new Batch(multi, props, light, new Sight[props.Length]), snapshot, null,
                    rangeEnd: LodSwitchDistance, endMargin: LodFadeMargin,
                    fade: GeometryInstance3D.VisibilityRangeFadeModeEnum.Self);
                AddBatch(root, batches, new Batch(lodMulti, props, light, new Sight[props.Length]), snapshot, null,
                    rangeBegin: LodSwitchDistance, beginMargin: LodFadeMargin, rangeEnd: MaxVisibilityRange,
                    fade: GeometryInstance3D.VisibilityRangeFadeModeEnum.Self);
            }
            else
            {
                AddBatch(root, batches, new Batch(multi, props, light, new Sight[props.Length]), snapshot, null);
            }
        }
        if (shadows.Count > 0)
        {
            var multi = new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true,
                Mesh = ContactShadows.Mesh, InstanceCount = shadows.Count,
            };
            for (int i = 0; i < shadows.Count; i++) multi.SetInstanceTransform(i, shadows[i].Box);
            AddBatch(root, batches, new Batch(multi, shadows.Select(s => s.Prop).ToArray(), new float[shadows.Count],
                new Sight[shadows.Count], Shadows: true),
                snapshot, ContactShadows.Material);
        }
        _chunks[chunk] = (root, batches);
    }

    private const float MaxVisibilityRange = 34f;
    private const float LodSwitchDistance = 13f;
    private const float LodFadeMargin = 1.5f;

    /// <summary>Draws a batch in each wrap copy, coloured for the tiles' sight.</summary>
    private void AddBatch(Node3D root, List<Batch> batches, Batch batch, TerrainSnapshot snapshot, Material? material,
        float rangeBegin = 0f, float beginMargin = 0f, float rangeEnd = MaxVisibilityRange, float endMargin = 0f,
        GeometryInstance3D.VisibilityRangeFadeModeEnum fade = GeometryInstance3D.VisibilityRangeFadeModeEnum.Disabled)
    {
        UpdateColours(batch, snapshot, force: true);
        batches.Add(batch);
        foreach (float offset in copies)
            root.AddChild(new MultiMeshInstance3D
            {
                Multimesh = batch.Mesh, Position = new Vector3(offset, 0, 0),
                VisibilityRangeBegin = rangeBegin, VisibilityRangeBeginMargin = beginMargin,
                VisibilityRangeEnd = rangeEnd, VisibilityRangeEndMargin = endMargin,
                VisibilityRangeFadeMode = fade,
                MaterialOverride = material,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            });
    }

    /// <summary>The contact shadow that sets a prop on the ground, if it has one: the planner's own choice (river-mouth
    /// boulders), else every tree and every cliff or sea-stack rock, which would otherwise seem to float above the ground.</summary>
    private static ContactShadows.Style? ShadowOf(ScatterInstance prop)
    {
        if (TreeSets.Contains(prop.Set)) return ContactShadows.Tree;
        if (prop.Shadow) return ContactShadows.Rock;
        if (prop.Set == ScatterPlanner.SeaStackSet) return ContactShadows.Row;
        return null;
    }

    private static readonly HashSet<string> TreeSets = new(StringComparer.Ordinal) { "forest", "forest_snow", "jungle" };

    /// <summary>Fraction of tree-set candidates drawn. The rest are thinned deterministically to protect the frame rate.</summary>
    public static double TreeKeep { get; set; } = 2.0 / 3.0;
    /// <summary>Fraction of all other candidates (rocks, ...) drawn.</summary>
    public static double OtherKeep { get; set; } = 0.5;

    /// <summary>Sets both keeps for a scenery preference; maps built afterwards use them. Normal is the tuned default.</summary>
    public static void SetDensity(SceneryDensity density) => (TreeKeep, OtherKeep) = density switch
    {
        SceneryDensity.Low => (1.0 / 3.0, 0.25),
        SceneryDensity.High => (1.0, 1.0),
        _ => (2.0 / 3.0, 0.5),
    };

    private static readonly Color SeaRockTint = new(1.25f, 1.0f, 0.92f);

    /// <summary>A prop's colour in full cast shadow: terrain.gdshader's cast_shadow and its cool tint.</summary>
    private static readonly Color CastShade = new(0.62f * 0.94f, 0.62f * 0.97f, 0.62f * 1.04f);

    /// <summary>How far above its foot a prop takes its sunlight, in world units.</summary>
    private const float PropLightAbove = 0.05f;

    /// <summary>Whether a planned prop is drawn: the rest are thinned to protect the frame rate.</summary>
    public static bool KeepProp(ScatterInstance instance)
    {
        // Cliff walls and sea stacks are placed exactly; thinning a wall would leave gaps in it.
        if (instance.Exact) return true;
        // Explicit integer mixing is stable across processes and independent of candidate order or count.
        uint hash = 2166136261u;
        hash = unchecked((hash ^ (uint)instance.Tile) * 16777619u);
        hash = unchecked((hash ^ (uint)instance.ModelIndex) * 16777619u);
        hash = unchecked((hash ^ (uint)BitConverter.SingleToInt32Bits(instance.X)) * 16777619u);
        hash = unchecked((hash ^ (uint)BitConverter.SingleToInt32Bits(instance.Z)) * 16777619u);
        hash ^= hash >> 16;
        hash = unchecked(hash * 0x7feb352du);
        hash ^= hash >> 15;
        return hash % 10000 < (TreeSets.Contains(instance.Set) ? TreeKeep : OtherKeep) * 10000;
    }

    /// <summary>Fog changes only colours, not candidates, transforms, model loads or wrap copies.</summary>
    public void UpdateVisibility(TerrainSnapshot snapshot)
    {
        foreach (var chunk in _chunks.Values)
            foreach (var batch in chunk.Batches) UpdateColours(batch, snapshot, force: false);
    }

    private static void UpdateColours(Batch batch, TerrainSnapshot snapshot, bool force)
    {
        for (int i = 0; i < batch.Instances.Length; i++)
        {
            var sight = snapshot.Sight[batch.Instances[i].Tile];
            if (!force && batch.Sight[i] == sight) continue;
            float fog = sight == Sight.Visible ? 1f : 0.55f;
            if (batch.Shadows)
            {
                // A contact shadow's colour is its strength; fogged ground is already dim.
                float strength = fog * (ShadowOf(batch.Instances[i])?.Strength ?? 1f);
                batch.Mesh.SetInstanceColor(i, new Color(strength, strength, strength));
                batch.Sight[i] = sight;
                continue;
            }
            // Rocks rooted in the sea (cliff walls, sea stacks) are warm, weathered coastal stone.
            var tint = batch.Instances[i].Y < 0 ? SeaRockTint : new Color(1, 1, 1);
            // In a mountain's shadow a prop dims to the ground's cool shade (terrain.gdshader, cast_shadow).
            var shade = new Color(1, 1, 1).Lerp(CastShade, 1 - batch.Light[i]);
            batch.Mesh.SetInstanceColor(i, new Color(fog * tint.R * shade.R, fog * tint.G * shade.G, fog * tint.B * shade.B));
            batch.Sight[i] = sight;
        }
    }

    /// <summary>Share of a tree's height its trunk and lower crown darken over toward the ground, and how dark its foot
    /// is: the shade under its own leaves and off the ground around it.</summary>
    private const float BaseReach = 0.55f, BaseShade = 0.70f;

    /// <summary>Darkens a model toward its foot in its vertex colours (which its material multiplies into its colour), so a
    /// tree's trunk and the underside of its crown read as shaded by the crown above them.</summary>
    private static void DarkenBase(ArrayMesh mesh)
    {
        var bounds = mesh.GetAabb();
        float bottom = bounds.Position.Y, height = Math.Max(bounds.Size.Y, 1e-6f);
        var surfaces = new List<(Godot.Collections.Array Arrays, Material Material)>();
        for (int i = 0; i < mesh.GetSurfaceCount(); i++) surfaces.Add((mesh.SurfaceGetArrays(i), mesh.SurfaceGetMaterial(i)));
        mesh.ClearSurfaces();
        foreach (var (arrays, material) in surfaces)
        {
            var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var colours = new Color[vertices.Length];
            for (int v = 0; v < vertices.Length; v++)
            {
                float t = Math.Clamp((vertices[v].Y - bottom) / height / BaseReach, 0f, 1f);
                float shade = BaseShade + (1 - BaseShade) * t * t * (3 - 2 * t);
                colours[v] = new Color(shade, shade, shade);
            }
            arrays[(int)Mesh.ArrayType.Color] = colours;
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, material);
        }
    }

    private ArrayMesh? Model(string path, bool darkenBase)
    {
        if (_meshes.TryGetValue(path, out var cached)) return cached;
        return _meshes[path] = Load(path, darkenBase);
    }

    /// <summary>Starts parsing, on a worker, the glTF scene of every model the planned props draw that is not loaded or
    /// queued yet, so the parse overlaps the terrain's preparation instead of running inside <see cref="Rebuild"/>.
    /// Only the parse moves: reading the document and generating its scene outside the tree, which Godot supports on
    /// other threads. The extraction stays on the main thread, because it reads textures back from the rendering
    /// server, and such a call from a worker waits for the main thread, which would be waiting for it.</summary>
    public void Prefetch(IEnumerable<IReadOnlyList<ScatterInstance>> plans)
    {
        _ = MeshConverter;
        foreach (var plan in plans)
            foreach (var instance in plan)
            {
                if (!KeepProp(instance)) continue;
                var path = catalog.ScatterModels(instance.Set)[instance.ModelIndex];
                QueueParse(path);
                if (catalog.ScatterLodModel(path) is { } lodPath) QueueParse(lodPath);
            }
    }

    private void QueueParse(string path)
    {
        if (_meshes.ContainsKey(path) || _parsing.ContainsKey(path)) return;
        var parse = _lastParse.ContinueWith(_ => Parse(path), CancellationToken.None, TaskContinuationOptions.None,
            TaskScheduler.Default);
        _lastParse = parse;
        _parsing[path] = parse;
    }

    /// <summary>A model's glTF document as a scene outside the tree.</summary>
    private static Node Parse(string path)
    {
        using var document = new GltfDocument();
        using var state = new GltfState();
        var error = document.AppendFromFile(path, state);
        if (error != Error.Ok) throw new InvalidOperationException($"glTF import failed: {error}");
        return document.GenerateScene(state);
    }

    private static GltfDocumentExtensionConvertImporterMesh RegisterMeshConverter()
    {
        var converter = new GltfDocumentExtensionConvertImporterMesh();
        GltfDocument.RegisterGltfDocumentExtension(converter);
        return converter;
    }

    private ArrayMesh? Load(string path, bool darkenBase)
    {
        Node? root = null;
        try
        {
            _ = MeshConverter;
            if (_parsing.Remove(path, out var parsing)) root = parsing.GetAwaiter().GetResult();
            else root = Parse(path);
            var mesh = new ArrayMesh();
            Extract(root, Transform3D.Identity, mesh);
            if (darkenBase) DarkenBase(mesh);
            if (mesh.GetSurfaceCount() == 0) throw new InvalidOperationException("Model has no renderable surfaces");
            return mesh;
        }
        catch (Exception e)
        {
            GD.PushWarning($"Could not load scatter model {path}: {e.Message}");
            return null;
        }
        finally { root?.Free(); }
    }

    /// <summary>Bake the complete scene transform, keeping every bark, leaf and plant surface and its UVs.
    /// The importer preserves glTF MASK as alpha scissor; duplicating the material keeps its cutoff and culling.
    /// Cutout surfaces are the foliage, so they get the shared muted foliage grade and a matte finish.</summary>
    private void Extract(Node node, Transform3D parent, ArrayMesh target)
    {
        var transform = node is Node3D spatial ? parent * spatial.Transform : parent;
        if (node is MeshInstance3D { Mesh: not null } instance)
        {
            for (int surface = 0; surface < instance.Mesh.GetSurfaceCount(); surface++)
            {
                using var tool = new SurfaceTool();
                tool.AppendFrom(instance.Mesh, surface, transform);
                var source = instance.GetActiveMaterial(surface);
                var material = source?.Duplicate() as StandardMaterial3D ?? new StandardMaterial3D();
                material.AlbedoTexture = ShareTexture(material.AlbedoTexture);
                if (material.Transparency == BaseMaterial3D.TransparencyEnum.AlphaScissor)
                {
                    if (!AuthoredColours(source)) material.AlbedoTexture = GradeFoliage(material.AlbedoTexture);
                    material.Roughness = 1f;
                    material.MetallicSpecular = 0.25f;
                }
                material.NormalEnabled = false;
                material.NormalTexture = null;
                material.VertexColorUseAsAlbedo = true;
                tool.SetMaterial(material);
                tool.Commit(target);
            }
        }
        foreach (var child in node.GetChildren()) Extract(child, transform, target);
    }

    /// <summary>Whether a material's glTF extras say its colours are painted for the game as they are: the procedural
    /// trees' toon foliage (tools/art/tree_models.py), which the pack grade would mute.</summary>
    private static bool AuthoredColours(Material? material) =>
        material is not null && material.HasMeta("extras")
        && material.GetMeta("extras").AsGodotDictionary() is { } extras
        && extras.TryGetValue("authoredColours", out var authored) && authored.AsBool();

    /// <summary>One graded copy per shared leaf texture, so batching and texture sharing are unchanged.</summary>
    private Texture2D? GradeFoliage(Texture2D? texture)
    {
        if (texture is null) return null;
        if (_foliage.TryGetValue(texture, out var graded)) return graded;
        using var image = texture.GetImage();
        if (image.IsEmpty()) return _foliage[texture] = texture;
        if (image.IsCompressed()) image.Decompress();
        image.ClearMipmaps();
        image.Convert(Image.Format.Rgba8);
        var data = image.GetData();
        FoliageGrade.Apply(data);
        using var result = Image.CreateFromData(image.GetWidth(), image.GetHeight(), false, Image.Format.Rgba8, data);
        result.GenerateMipmaps();
        return _foliage[texture] = ImageTexture.CreateFromImage(result);
    }

    private Texture2D? ShareTexture(Texture2D? texture)
    {
        if (texture is null) return null;
        using var image = texture.GetImage();
        if (image.IsEmpty()) return texture;

        var key = new TextureKey(image.GetWidth(), image.GetHeight(), image.GetFormat(),
            Convert.ToHexString(SHA256.HashData(image.GetData())));
        if (_textures.TryGetValue(key, out var shared)) return shared;
        _textures.Add(key, texture);
        return texture;
    }
}
