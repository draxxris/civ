using Ariel.Client.Terrain;
using Ariel.Game;
using Flat = System.Numerics.Vector2;

namespace Ariel.Client;

/// <summary>Hands every worked tile its layout, which <see cref="WorkedGround"/> plans and keeps: where its buildings stand
/// and what is planted on it.</summary>
internal sealed partial class MapRenderer
{
    private readonly WorkedGround _workedGround;

    /// <summary>Lays out the buildings, fields and crop of every worked tile and hands them to its site.</summary>
    private void WorkGround(List<ImprovementSite> sites, Dictionary<TileId, int> worked, Dictionary<TileId, RouteTilePlan> routeOf)
    {
        _workedGround.Refresh(TerrainField, worked.Select(w => WorkedSiteOf(w.Key, sites[w.Value])), routeOf);
        foreach (var (tile, index) in worked)
        {
            var layout = _workedGround[tile];
            sites[index] = sites[index] with { Yard = layout.Yard, Cells = layout.Cells, Fields = layout.Fields };
        }
    }

    private WorkedSite WorkedSiteOf(TileId tile, ImprovementSite site) => new(tile, site.Id, site.Crop,
        new Flat(site.Centre.X, site.Centre.Z), site.Yaw, Hash32.Mix((uint)Hash(tile.Value, 13)))
    {
        Farmland = site.Crop != null || _improvements.FieldsOf(site.Id) != null, Mirrored = site.Mirrored,
    };
}
