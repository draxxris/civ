using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>
/// What stands on a city's streets besides its buildings (<see cref="CityPlan.Props"/>): the campfire of an ancient
/// town, the well of a classical to renaissance one, the gas lamps of an industrial one and the street lamps of a modern
/// one, models of tools/art/city_props.py painted by the city_house shader. They have no far shells, so they draw only
/// near the camera. An elevated station (<see cref="CityLotKind.ElevatedStation"/>) is a model of the modern kit, raised
/// to the line's deck; a railway station (<see cref="CityLotKind.RailStation"/>) is one of the residences'.
/// </summary>
internal sealed partial class CityRenderer
{
    private static readonly Color PropStone = new(0.72f, 0.69f, 0.62f), PropRoof = new(0.68f, 0.33f, 0.2f);
    private static readonly Color StationStone = new(0.82f, 0.78f, 0.7f), StationGlass = new(0.28f, 0.46f, 0.52f);
    private static readonly Color RailStationBrick = new(0.62f, 0.3f, 0.2f), RailStationSlate = new(0.32f, 0.34f, 0.4f);

    /// <summary>The props' own city_house material: their patterns scaled to their size, and the foot darkening a wall
    /// gets over the props' first few millimetres only, not their whole height.</summary>
    private ShaderMaterial PropMaterial()
    {
        if (_propMaterial != null) return _propMaterial;
        _propMaterial = SurfaceMaterials.Create("city_house");
        _propMaterial.SetShaderParameter("building_scale", 0.6f);
        return _propMaterial;
    }

    private void AddStreetProps(Dictionary<string, Batch> batches, int siteIndex, CitySite site)
    {
        if (site.Plan.Props.Count == 0) return;
        var models = _propModels ??= LotModels.Load(LotModels.PropsPath);
        foreach (var prop in site.Plan.Props)
        {
            string name = prop.Kind switch
            {
                CityPropKind.Campfire => "campfire",
                CityPropKind.Well => "well",
                CityPropKind.GasLamp => "gas_lamp",
                _ => "street_lamp",
            };
            float y = ground(site.Centre.X + (float)prop.X, site.Centre.Z + (float)prop.Z) - site.Centre.Y;
            var at = new Transform3D(new Basis(Vector3.Up, (float)prop.Yaw), new Vector3((float)prop.X, y, (float)prop.Z));
            uint seed = (uint)(prop.X * 7919 + prop.Z * 104729) * 2654435761u;
            Put(batches, siteIndex, site, models, PropMaterial(), name, at, PropStone, PropRoof, seed);
        }
    }

    /// <summary>A station, standing on the ground under its outer end, where its line comes in: a maglev or jumplane deck
    /// at its height above the ground there (the modern kit's maglev_station), or a railroad's track at ground level (the
    /// residences' rail_station). Piers, plinths and foundations reach down past lower ground under the rest.</summary>
    private void AddStation(Dictionary<string, Batch> batches, int siteIndex, CitySite site, CityLot lot)
    {
        bool rail = lot.Kind == CityLotKind.RailStation;
        var turn = new Basis(Vector3.Up, (float)lot.Yaw);
        // The outer end of the line, which lies off the lot's middle for a railway station.
        var end = turn * new Vector3((float)lot.Width / 2, 0, rail ? -(float)CityLayout.RailStationTrackOffset : 0);
        float y = ground(site.Centre.X + (float)lot.X + end.X, site.Centre.Z + (float)lot.Z + end.Z) - site.Centre.Y;
        var nominal = rail
            ? new Vector2((float)CityLayout.RailStationLength, (float)CityLayout.RailStationBreadth)
            : new Vector2((float)CityLayout.StationLength, (float)CityLayout.StationBreadth);
        var basis = turn * Basis.FromScale(new Vector3((float)lot.Width / nominal.X, 1f, (float)lot.Depth / nominal.Y));
        var at = new Transform3D(basis, new Vector3((float)lot.X, y, (float)lot.Z));
        if (rail)
            Put(batches, siteIndex, site, _lotModels ??= LotModels.Load(LotModels.Path), HouseMaterial(), "rail_station", at,
                RailStationBrick, RailStationSlate, (uint)lot.Variant);
        else
            Put(batches, siteIndex, site, _modernModels ??= LotModels.Load(LotModels.ModernPath), ModernMaterial(), "maglev_station", at,
                StationStone, StationGlass, (uint)lot.Variant);
    }
}
