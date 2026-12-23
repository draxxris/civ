using System.Text;
using System.Text.Json;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>The unit models' materials suit the way they are drawn.</summary>
public sealed class UnitModelTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    /// <summary>A cut-out or see-through part takes its shape from its texture's alpha: without the texture, a ship's
    /// rigging or an archer's arrows are solid white sheets.</summary>
    [Fact]
    public void Cut_out_and_see_through_parts_have_a_texture()
    {
        var models = mods.Content.Get<S.UnitDef>().All.Select(u => mods.Catalog.ModelPath(u.Id)).OfType<string>()
            .Distinct(StringComparer.Ordinal).ToArray();
        Assert.True(models.Length > 250, $"only {models.Length} unit models found");
        Assert.Empty(models.Where(HasBareCutOut).Select(Path.GetFileNameWithoutExtension));
    }

    private static bool HasBareCutOut(string path)
    {
        var bytes = File.ReadAllBytes(path);
        Assert.True(Encoding.ASCII.GetString(bytes, 0, 4) == "glTF", $"{path} is not a GLB (run mise run assets)");
        using var json = JsonDocument.Parse(bytes.AsMemory(20, BitConverter.ToInt32(bytes, 12)));
        return json.RootElement.TryGetProperty("materials", out var materials) && materials.EnumerateArray().Any(m =>
            m.TryGetProperty("alphaMode", out var mode) && mode.GetString() is "MASK" or "BLEND"
            && !(m.TryGetProperty("pbrMetallicRoughness", out var surface) && surface.TryGetProperty("baseColorTexture", out _)));
    }
}
