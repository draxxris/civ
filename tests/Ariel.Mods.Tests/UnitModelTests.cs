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
        Assert.Empty(Models(HasBareCutOut));
    }

    /// <summary>A rigging helper stands for a bone or an effect. Drawn, it is a stray needle, and the unit is centred,
    /// sized and seated by it: a sloop with such needles to one side lay at the edge of its tile.</summary>
    [Fact]
    public void Rigging_helpers_are_not_drawn() => Assert.Empty(Models(DrawsHelper));

    /// <summary>The largest texture coordinate the shipped unit models use is 58.2, on a tank's tiled track. The three work
    /// boats once drew their hull picture with the coordinates meant for a tiling team colour (-100 to 595), so the picture
    /// repeated a hundred times into noise. Above this limit a textured part is suspect.</summary>
    private const float LargestTextureCoordinate = 64;

    [Fact]
    public void Textured_parts_have_texture_coordinates_in_a_sane_range() =>
        Assert.Empty(Models((model, binary) => HasWildCoordinates(model, binary)));

    private string?[] Models(Func<JsonElement, bool> fault) => Models((model, _) => fault(model));

    private string?[] Models(Func<JsonElement, byte[], bool> fault)
    {
        var models = mods.Content.Get<S.UnitDef>().All.Select(u => mods.Catalog.ModelPath(u.Id)).OfType<string>()
            .Distinct(StringComparer.Ordinal).ToArray();
        Assert.True(models.Length > 250, $"only {models.Length} unit models found");
        return models.Where(path =>
        {
            var bytes = File.ReadAllBytes(path);
            Assert.True(Encoding.ASCII.GetString(bytes, 0, 4) == "glTF", $"{path} is not a GLB (run mise run assets)");
            using var json = JsonDocument.Parse(bytes.AsMemory(20, BitConverter.ToInt32(bytes, 12)));
            return fault(json.RootElement, bytes[(28 + BitConverter.ToInt32(bytes, 12))..]);
        }).Select(Path.GetFileNameWithoutExtension).ToArray();
    }

    private static bool HasBareCutOut(JsonElement model) =>
        model.TryGetProperty("materials", out var materials) && materials.EnumerateArray().Any(m =>
            m.TryGetProperty("alphaMode", out var mode) && mode.GetString() is "MASK" or "BLEND" && !HasTexture(m));

    private static bool DrawsHelper(JsonElement model) => model.GetProperty("nodes").EnumerateArray().Any(node =>
        node.TryGetProperty("mesh", out var mesh) && node.TryGetProperty("name", out var name)
        && (name.GetString()!.StartsWith("Bone", StringComparison.Ordinal) || name.GetString()!.StartsWith("DUMMY_", StringComparison.Ordinal)
            || name.GetString()!.StartsWith("EFFECT_", StringComparison.Ordinal))
        && !model.GetProperty("meshes")[mesh.GetInt32()].GetProperty("primitives").EnumerateArray().Any(part =>
            part.TryGetProperty("material", out var material) && HasTexture(model.GetProperty("materials")[material.GetInt32()])));

    private static bool HasWildCoordinates(JsonElement model, byte[] binary)
    {
        if (!model.TryGetProperty("materials", out var materials))
            return false;
        return model.GetProperty("meshes").EnumerateArray().SelectMany(mesh => mesh.GetProperty("primitives").EnumerateArray()).Any(part =>
        {
            if (!part.TryGetProperty("material", out var material) || !HasTexture(materials[material.GetInt32()])
                || !part.GetProperty("attributes").TryGetProperty("TEXCOORD_0", out var index))
                return false;
            var accessor = model.GetProperty("accessors")[index.GetInt32()];
            var view = model.GetProperty("bufferViews")[accessor.GetProperty("bufferView").GetInt32()];
            var start = (view.TryGetProperty("byteOffset", out var at) ? at.GetInt32() : 0)
                + (accessor.TryGetProperty("byteOffset", out var within) ? within.GetInt32() : 0);
            return Enumerable.Range(0, accessor.GetProperty("count").GetInt32() * 2)
                .Any(i => Math.Abs(BitConverter.ToSingle(binary, start + i * 4)) > LargestTextureCoordinate);
        });
    }

    private static bool HasTexture(JsonElement material) =>
        material.TryGetProperty("pbrMetallicRoughness", out var surface) && surface.TryGetProperty("baseColorTexture", out _);
}
