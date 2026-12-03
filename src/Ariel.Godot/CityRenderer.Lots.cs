using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>Residences: huts, timber houses, brick houses, terraces and the church, from the Blender models in
/// <see cref="LotModels"/>. A model stands at its nominal footprint; the lot's width and depth stretch it a little to fit, and
/// its height (the storeys) is never stretched, so windows keep their size. A terrace is a row of bays, an end bay at each
/// end.</summary>
internal sealed partial class CityRenderer
{
    /// <summary>The nominal footprint (width, depth) of each model, as tools/art/city_buildings.py builds it.</summary>
    private static readonly Vector2 HouseSize = new(0.14f, 0.11f), TimberSize = new(0.14f, 0.108f), HutSize = new(0.14f, 0.1f),
        RoundHutSize = new(0.1f, 0.1f), BaySize = new(0.11f, 0.115f), ChurchSize = new(0.16f, 0.32f);

    private ShaderMaterial HouseMaterial()
    {
        if (_houseMaterial != null) return _houseMaterial;
        _houseMaterial = new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/city_house.gdshader") };
        _houseMaterial.SetShaderParameter("building_scale", (float)CityLayout.BuildingScale);
        return _houseMaterial;
    }

    private void AddResidence(Dictionary<string, Batch> batches, int siteIndex, CitySite site, CityLot lot)
    {
        uint seed = (uint)lot.Variant;
        float w = (float)lot.Width, d = (float)lot.Depth;
        int floors = lot.Floors;
        var (low, _) = GroundSpan(site, lot);
        AddFootShadow(site, lot, low, (float)lot.Height);
        switch (lot.Kind)
        {
            case CityLotKind.RoundHut:
                Place(batches, siteIndex, site, lot, "round_hut", RoundHutSize, 0, w, d, Pick(MudTints, seed, 1), Pick(ThatchTints, seed, 2));
                break;
            case CityLotKind.Hut:
                Place(batches, siteIndex, site, lot, "hut", HutSize, 0, w, d, Pick(MudTints, seed, 1), Pick(ThatchTints, seed, 2));
                break;
            case CityLotKind.TimberHouse:
                Place(batches, siteIndex, site, lot, $"timber_{Math.Clamp(floors, 2, 3)}", TimberSize, 0, w, d, Pick(PlasterTints, seed, 1), Pick(ClayTints, seed, 2));
                break;
            case CityLotKind.House:
                string roofShape = Hash(seed, 3) % 2 == 0 ? "hip" : "gable";
                Place(batches, siteIndex, site, lot, $"house_{roofShape}_{Math.Clamp(floors, 2, 3)}", HouseSize, 0, w, d, Pick(BrickTints, seed, 1), Pick(SlateTints, seed, 2));
                break;
            case CityLotKind.Terrace:
                var wall = Pick(BrickTints, seed, 1);
                var roof = Pick(SlateTints, seed, 2);
                int bays = Math.Clamp(Mathf.RoundToInt(w / BaySize.X), 2, 4);
                float bay = w / bays;
                for (int i = 0; i < bays; i++)
                {
                    string end = i == 0 ? "endL" : i == bays - 1 ? "endR" : "mid";
                    Place(batches, siteIndex, site, lot, $"terrace_{end}_{Math.Clamp(floors, 2, 4)}", BaySize, -w / 2 + bay * (i + 0.5f), bay, d, wall, roof);
                }
                break;
            case CityLotKind.Church:
                Place(batches, siteIndex, site, lot, "church", ChurchSize, 0, w, d, new Color(0.9f, 0.9f, 0.9f), SlateTints[0]);
                break;
        }
    }

    /// <summary>Adds residence model <paramref name="name"/> at local x offset <paramref name="x"/> across the lot, stretched
    /// to <paramref name="width"/> by <paramref name="depth"/>.</summary>
    private void Place(Dictionary<string, Batch> batches, int siteIndex, CitySite site, CityLot lot, string name, Vector2 nominal, float x,
        float width, float depth, Color wall, Color roof) =>
        Place(batches, siteIndex, site, lot, _lotModels ??= LotModels.Load(LotModels.Path), HouseMaterial(), name, nominal,
            new Vector2(x, 0), new Vector2(width, depth), wall, roof);

    /// <summary>Adds model <paramref name="name"/> of <paramref name="models"/> at <paramref name="offset"/> (x across the lot,
    /// y up from its foot), stretched from its <paramref name="nominal"/> footprint to <paramref name="size"/>, standing on the
    /// lowest ground under the lot: the full model for near views and its far shell for distant ones. Instances sit relative to
    /// the city centre. Instance colour carries the wall tint, custom the roof or glass tint and a seed.</summary>
    private void Place(Dictionary<string, Batch> batches, int siteIndex, CitySite site, CityLot lot, LotModels models, ShaderMaterial material,
        string name, Vector2 nominal, Vector2 offset, Vector2 size, Color wall, Color accent)
    {
        var (low, _) = GroundSpan(site, lot);
        float yaw = (float)lot.Yaw;
        uint seed = (uint)lot.Variant;
        var turn = new Basis(Vector3.Up, yaw);
        var local = turn * new Vector3(offset.X, 0, 0);
        var basis = turn * Basis.FromScale(new Vector3(size.X / nominal.X, 1f, size.Y / nominal.Y));
        var at = new Transform3D(basis, new Vector3((float)lot.X + local.X, low - site.Centre.Y + offset.Y, (float)lot.Z + local.Z));
        Put(batches, siteIndex, site, models, material, name, at, wall, accent, seed);
    }

    /// <summary>Adds model <paramref name="name"/> at <paramref name="at"/> (relative to the city centre): the full model
    /// for near views and its far shell, if it has one, for distant ones. Instance colour carries the wall tint and fog,
    /// custom the roof, glass or water tint and a seed.</summary>
    private void Put(Dictionary<string, Batch> batches, int siteIndex, CitySite site, LotModels models, ShaderMaterial material,
        string name, Transform3D at, Color wall, Color accent, uint seed)
    {
        float fog = site.Fog;
        var tint = Shade(wall, seed, 1) * fog;
        var accentTint = Shade(accent, seed, 2) * fog;
        var instance = new Instance(at, new Color(tint, fog), new Color(accentTint, (seed % 997) / 997f));
        foreach (var (suffix, lod) in new[] { ("", Lod.Near), ("_far", Lod.Far) })
            if (models.Get(name + suffix) is { } mesh)
                BatchOf(batches, $"{siteIndex}:{name}{suffix}", mesh, material, site.Centre, lod).Instances.Add(instance);
    }
}
