using Godot;

namespace Ariel.Client;

/// <summary>
/// City building models Blender wrote: the residences (tools/art/city_buildings.py, models/city_lots.glb) and the modern
/// towers and blocks kit (tools/art/city_towers.py, models/city_modern.glb). One mesh per named top-level node, standing
/// on y = 0 with +X the lot's width and +Z its depth. They carry geometry and a face kind in the UV; the city_house and
/// city_tower shaders paint them. Loaded once, at runtime, through Godot's glTF importer.
/// </summary>
internal sealed class LotModels
{
    /// <summary>Where the client keeps the models: art of the client's own, since the lot kinds are the client's
    /// (<see cref="Ariel.Client.Terrain.CityLayout"/>), not a mod's content.</summary>
    public static string Path => ProjectSettings.GlobalizePath("res://models/city_lots.glb");

    /// <summary>The modern kit: per style a lobby, storey-high floors and crowns per shaft section, and setback ledges.</summary>
    public static string ModernPath => ProjectSettings.GlobalizePath("res://models/city_modern.glb");

    /// <summary>The street props (tools/art/city_props.py): campfire, well, gas lamp and street lamp, near models only.</summary>
    public static string PropsPath => ProjectSettings.GlobalizePath("res://models/city_props.glb");

    private readonly Dictionary<string, ArrayMesh> _meshes = new();

    /// <summary>The mesh called <paramref name="name"/>, or null when the file is missing or has no such model.</summary>
    public ArrayMesh? Get(string name) => _meshes.GetValueOrDefault(name);

    /// <summary>Model <paramref name="name"/> and its variants (<c>{name}_v1</c>, <c>_v2</c> and so on) that may stand in for it.</summary>
    public int Variants(string name)
    {
        int n = 1;
        while (_meshes.ContainsKey($"{name}_v{n}")) n++;
        return n;
    }

    /// <summary>How many shaft sections a modern kit style has: its floor pieces, <c>{style}_floor0</c> upward.</summary>
    public int Sections(string style)
    {
        int k = 0;
        while (_meshes.ContainsKey($"{style}_floor{k}")) k++;
        return k;
    }

    public static LotModels Load(string? path)
    {
        var models = new LotModels();
        if (path == null) return models;
        Node? root = null;
        try
        {
            using var document = new GltfDocument();
            using var state = new GltfState();
            var error = document.AppendFromFile(path, state);
            if (error != Error.Ok) throw new InvalidOperationException($"glTF import failed: {error}");
            root = document.GenerateScene(state);
            foreach (var child in root.GetChildren())
            {
                // Another renderer may have registered the importer-mesh converter, which turns these into MeshInstance3D.
                ArrayMesh? mesh = child switch
                {
                    MeshInstance3D { Mesh: ArrayMesh m } => m,
                    ImporterMeshInstance3D { Mesh: { } importer } => importer.GetMesh(),
                    _ => null,
                };
                if (mesh != null) models._meshes[child.Name.ToString()] = mesh;
            }
        }
        catch (Exception e) { GD.PushWarning($"Could not load city lot models {path}: {e.Message}"); }
        finally { root?.Free(); }
        return models;
    }
}
