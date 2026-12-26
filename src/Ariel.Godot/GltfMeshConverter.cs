using Godot;

namespace Ariel.Client;

/// <summary>Registers Godot's glTF importer-mesh converter once for the process so runtime glTF imports produce
/// renderable <see cref="MeshInstance3D"/> nodes instead of <see cref="ImporterMeshInstance3D"/>.</summary>
internal static class GltfMeshConverter
{
    private static readonly GltfDocumentExtensionConvertImporterMesh Instance = Register();

    private static GltfDocumentExtensionConvertImporterMesh Register()
    {
        var converter = new GltfDocumentExtensionConvertImporterMesh();
        GltfDocument.RegisterGltfDocumentExtension(converter);
        return converter;
    }

    /// <summary>Ensures the converter is registered and kept alive before importing a glTF document.</summary>
    public static void EnsureRegistered() => _ = Instance;
}
