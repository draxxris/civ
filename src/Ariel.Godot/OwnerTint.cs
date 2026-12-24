using Godot;

namespace Ariel.Client;

/// <summary>
/// Gives a unit model its owner's colour: the surfaces drawn in the material named <see cref="MaterialName"/> (painted
/// near white for this) are tinted with it. A model without that material is left as it is. One tinted material is made
/// for each model material and colour, and shared by every unit that shows it.
/// </summary>
internal sealed class OwnerTint
{
    public const string MaterialName = "owner";
    private readonly Dictionary<(Material, Color), Material> _tinted = [];

    public void Apply(Node node, Color owner)
    {
        if (node is MeshInstance3D { Mesh: { } mesh } instance)
            for (int i = 0; i < mesh.GetSurfaceCount(); i++)
                if (mesh.SurfaceGetMaterial(i) is { ResourceName: MaterialName } material)
                    instance.SetSurfaceOverrideMaterial(i, Tinted(material, owner));
        foreach (var child in node.GetChildren()) Apply(child, owner);
    }

    private Material Tinted(Material material, Color owner)
    {
        if (_tinted.TryGetValue((material, owner), out var cached)) return cached;
        var copy = (Material)material.Duplicate();
        if (copy is BaseMaterial3D standard) standard.AlbedoColor = owner;
        else ((ShaderMaterial)copy).SetShaderParameter(SailCloth.Albedo, owner);
        return _tinted[(material, owner)] = copy;
    }
}
