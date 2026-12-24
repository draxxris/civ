using Godot;

namespace Ariel.Client;

/// <summary>
/// The sails of a ship's model: <c>sail_N</c> meshes whose second UV set says how far each vertex moves when the sail
/// fills (tools/art/units/shipkit.py). Their materials are replaced by one that looks the same at rest and billows by the
/// instance parameters <see cref="ShipRig"/> sets.
/// </summary>
internal static class SailCloth
{
    public const string NodePrefix = "sail_";
    /// <summary>0 at rest to 1 full.</summary>
    public static readonly StringName Billow = "billow";
    public static readonly StringName Phase = "billow_phase";
    private static readonly StringName AlbedoTexture = "albedo_texture";
    public static readonly StringName Albedo = "albedo";
    private static readonly StringName Roughness = "roughness";

    /// <summary>Put the sail material on every sail under <paramref name="model"/>; surfaces drawn in one material share
    /// its replacement, which keeps its name (<see cref="OwnerTint"/>).</summary>
    public static void Apply(Node model) => Apply(model, []);

    private static void Apply(Node node, Dictionary<Material, ShaderMaterial> made)
    {
        if (node is MeshInstance3D { Mesh: ArrayMesh mesh } && ((string)node.Name).StartsWith(NodePrefix, StringComparison.Ordinal))
            for (int i = 0; i < mesh.GetSurfaceCount(); i++)
                if ((mesh.SurfaceGetFormat(i) & Mesh.ArrayFormat.FormatTexUV2) != 0
                    && mesh.SurfaceGetMaterial(i) is BaseMaterial3D source)
                {
                    if (!made.TryGetValue(source, out var cloth)) made[source] = cloth = Cloth(source);
                    mesh.SurfaceSetMaterial(i, cloth);
                }
        foreach (var child in node.GetChildren()) Apply(child, made);
    }

    private static ShaderMaterial Cloth(BaseMaterial3D source)
    {
        var shader = source.CullMode == BaseMaterial3D.CullModeEnum.Disabled
            ? "res://shaders/sail_cloth_double.gdshader" : "res://shaders/sail_cloth.gdshader";
        var cloth = new ShaderMaterial
        {
            ResourceName = source.ResourceName, RenderPriority = source.RenderPriority, Shader = GD.Load<Shader>(shader),
        };
        cloth.SetShaderParameter(AlbedoTexture, source.AlbedoTexture);
        cloth.SetShaderParameter(Albedo, source.AlbedoColor);
        cloth.SetShaderParameter(Roughness, source.Roughness);
        return cloth;
    }
}
