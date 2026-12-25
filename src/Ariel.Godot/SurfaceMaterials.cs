using Godot;

namespace Ariel.Client;

/// <summary>Shader materials whose shader samples the project's plain surface textures. A shader asks for one by declaring
/// a <c>&lt;name&gt;_texture</c> uniform, and <see cref="Create"/> binds every one it declares: the city wall textures
/// (src/Ariel.Godot/Walls), the improvement textures (src/Ariel.Godot/Improvements), the weathering marks
/// (src/Ariel.Godot/Weathering) and the ground textures (src/Ariel.Godot/Ground). The improvement and wall kits, the city
/// houses, the city ground, the route ribbons and the terrain's leaf litter share them.</summary>
internal static class SurfaceMaterials
{
    private static readonly (string Name, string Folder)[] Textures =
    [
        ("rubble", "Walls"), ("ashlar", "Walls"), ("slate", "Walls"), ("wood", "Walls"), ("paving", "Walls"),
        ("thatch", "Improvements"), ("plaster", "Improvements"), ("tile", "Improvements"),
        ("cracks", "Weathering"), ("asphalt", "Ground"), ("gravel", "Ground"), ("needles", "Ground"), ("leaves", "Ground"), ("fronds", "Ground"),
    ];

    /// <summary>A material of <c>res://shaders/&lt;shader&gt;.gdshader</c> with each surface texture it declares bound.</summary>
    public static ShaderMaterial Create(string shader)
    {
        var material = new ShaderMaterial { Shader = GD.Load<Shader>($"res://shaders/{shader}.gdshader") };
        Bind(material);
        return material;
    }

    /// <summary>Binds each surface texture the material's shader declares, for a material made elsewhere.</summary>
    public static void Bind(ShaderMaterial material)
    {
        var uniforms = new HashSet<string>(StringComparer.Ordinal);
        foreach (var uniform in material.Shader.GetShaderUniformList()) uniforms.Add(uniform.AsGodotDictionary()["name"].AsString());
        foreach (var (name, folder) in Textures)
            if (uniforms.Contains($"{name}_texture")
                && PlainTexture.Load(ClientFiles.Path($"{folder}/{name}.png"), $"{folder} {name} texture") is { } texture)
                material.SetShaderParameter($"{name}_texture", texture);
    }
}
