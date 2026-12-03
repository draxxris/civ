using Godot;

namespace Ariel.Client;

/// <summary>
/// The residence models Blender wrote (tools/art/city_buildings.py, src/Ariel.Godot/models/city_lots.glb): one mesh per
/// named top-level node, standing on y = 0 with +X the lot's width and +Z its depth. They carry geometry and a face kind in
/// the UV; the city_house shader paints them. Loaded once, at runtime, through Godot's glTF importer.
/// </summary>
internal sealed class LotModels
{
    /// <summary>Where the client keeps the models: art of the client's own, since the lot kinds are the client's
    /// (<see cref="Ariel.Client.Terrain.CityLayout"/>), not a mod's content.</summary>
    public static string Path => ProjectSettings.GlobalizePath("res://models/city_lots.glb");

    private readonly Dictionary<string, ArrayMesh> _meshes = new();

    /// <summary>The mesh called <paramref name="name"/>, or null when the file is missing or has no such model.</summary>
    public ArrayMesh? Get(string name) => _meshes.GetValueOrDefault(name);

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
