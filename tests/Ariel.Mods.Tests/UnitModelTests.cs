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

    /// <summary>A model is drawn between a half and twice the usual size, so a mistyped percentage cannot hide a unit.</summary>
    [Fact]
    public void A_models_size_is_a_sensible_percentage()
    {
        var units = mods.Content.Get<S.UnitDef>().All;
        Assert.All(units, u => Assert.InRange(u.ModelSize, 50, 200));
    }

    /// <summary>The shift moves a model along its length by a share of the tile's width: no further than half a tile, so a
    /// unit stays on its tile, and zero unless the unit's data says otherwise.</summary>
    [Fact]
    public void A_models_shift_stays_within_half_a_tile()
    {
        var units = mods.Content.Get<S.UnitDef>().All;
        Assert.All(units, u => Assert.InRange(u.ModelShift, -S.UnitDef.MaxModelShift, S.UnitDef.MaxModelShift));
        Assert.Equal(50, S.UnitDef.MaxModelShift);
        Assert.Equal(11, units.Count(u => u.ModelShift != 0));
        Assert.Equal(10, units.Single(u => u.Id == "military:cog").ModelShift);
        Assert.Equal(0, units.Single(u => u.Id == "military:galley").ModelShift);
    }

    /// <summary>A draught only lowers a model, and by no more than a hull's depth, so a unit cannot sink out of sight.</summary>
    [Fact]
    public void A_models_draught_is_shallow() =>
        Assert.All(mods.Content.Get<S.UnitDef>().All, u => Assert.InRange(u.ModelDraft, 0, S.UnitDef.MaxModelDraft));

    /// <summary>Helicopters, the dropship and the hover tank bob and dip their noses; aircraft only bank, by their domain's
    /// data; a missile is stilled by its own.</summary>
    [Fact]
    public void Hovering_units_and_aircraft_have_the_motion_their_data_gives()
    {
        var units = mods.Content.Get<S.UnitDef>().All;
        Assert.Equal(
            ["military:ah64_gunship", "military:dropship", "military:future_armor", "military:gunship", "military:hybrid_gunship"],
            units.Where(u => u.ModelMotion is { Bob: > 0, Pitch: > 0 }).Select(u => u.Id).Order(StringComparer.Ordinal));
        Assert.True(mods.Content.Get<S.DomainDef>().Get("military:domain_air").ModelMotion is { Bank: > 0, Bob: 0, Pitch: 0 });
        Assert.Equal(new S.AirMotion(), units.Single(u => u.Id == "military:tactical_nuke").ModelMotion);
    }

    /// <summary>A ship's arrows and guns leave from the <c>muzzle*</c> nodes of its model: without them the ship turns to fight
    /// and nothing happens. A torpedo needs none, nor does a model that strikes by itself.</summary>
    [Fact]
    public void Ships_that_shoot_have_the_muzzles_their_attack_fires()
    {
        var shooters = mods.Content.Get<S.UnitDef>().All
            .Where(u => u.ShipAnimation is { Attack: not (S.ShipAttack.None or S.ShipAttack.Torpedo or S.ShipAttack.Model) }).ToArray();
        Assert.NotEmpty(shooters);
        Assert.Empty(shooters.Where(unit =>
        {
            var bytes = File.ReadAllBytes(mods.Catalog.ModelPath(unit.Id)!);
            using var json = JsonDocument.Parse(bytes.AsMemory(20, BitConverter.ToInt32(bytes, 12)));
            return !json.RootElement.GetProperty("nodes").EnumerateArray().Any(node =>
                node.TryGetProperty("name", out var name) && name.GetString()!.StartsWith("muzzle", StringComparison.Ordinal));
        }).Select(u => u.Id));
    }

    /// <summary>Every sea unit floats as a ship, big ships swaying half as far as the rest. The two models that are not
    /// remodelled are set down to their waterline by data alone, and strike by their own clips and weapon.</summary>
    [Fact]
    public void Every_ship_sways_and_big_ships_sway_half_as_far()
    {
        var units = mods.Content.Get<S.UnitDef>().All;
        Assert.Empty(units.Where(u => u.Domain == "military:domain_sea" && u.ShipAnimation == null).Select(u => u.Id));
        Assert.Equal(
            ["military:battleship", "military:carrier", "military:cruiser", "military:fusion_battleship",
                "military:fusion_carrier", "military:fusion_cruiser", "military:fusion_transport", "military:missile_cruiser",
                "military:nuclear_carrier", "military:ship_of_the_line", "military:transport", "military:ww2_battleship"],
            units.Where(u => u.ShipAnimation is { Sway: 50 }).Select(u => u.Id).Order(StringComparer.Ordinal));
        Assert.Empty(units.Where(u => u.ShipAnimation is { Sway: not (50 or 100) }).Select(u => u.Id));
        Assert.All(units.Where(u => u.ShipAnimation is { Attack: S.ShipAttack.Model }), u => Assert.True(u.ModelDraft > 0));
    }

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
