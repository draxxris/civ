using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

internal sealed partial class MapRenderer
{
    /// <summary>Wall may not stand where the ground drops more than this between two points
    /// <see cref="WallSlopeStep"/> apart (a cliff edge or a steep hillside).</summary>
    private const float WallSlopeRise = 0.06f, WallSlopeStep = 0.05f;

    /// <summary>The wall of every known city that is not hidden and has a wall kit among its buildings, by city id:
    /// planned once per rebuild, for the wall parts and for the city layout inside them.</summary>
    private Dictionary<int, WallSite> WallSites()
    {
        var state = _session.Sim.State;
        var cities = _session.KnownCities().ToList();
        var cityTiles = cities.Select(c => state.Grid.TileAt(c.Position)).ToHashSet();
        var walls = new Dictionary<int, WallSite>();
        foreach (var city in cities)
        {
            var sight = _session.SightOf(city.Position);
            if (sight == Sight.Hidden || _improvements.CityRing(city) is not { } ring || _improvements.WallKitOf(ring) is not { } kit)
                continue;
            var tile = state.Grid.TileAt(city.Position);
            var centre = PositionOf(city.Position);
            var plan = CityWallPlan.Plan(new CityWallInput(CitySeed(city), kit,
                (x, z) => WallStandable(tile, cityTiles, centre.X + (float)x, centre.Z + (float)z)));
            walls[city.Id] = new WallSite(ring, centre, plan, sight == Sight.Visible ? 1f : 0.55f);
        }
        return walls;
    }

    /// <summary>True when city wall may stand at the map point. The city's own tile always takes it, as the old ring
    /// did. On a neighbour the ground must be dry, off rivers, gentle, seen and not a peak, another city or a wooded
    /// tile (scatter would grow through the wall). Improvements on the neighbour do not stop it: farms run up to a
    /// city's walls.</summary>
    private bool WallStandable(TileId cityTile, HashSet<TileId> cityTiles, float x, float z)
    {
        var state = _session.Sim.State;
        if (!state.Grid.TryTile(Hex.FromPixel(x, z, 1), out var tile)) return false;
        if (tile == cityTile) return true;
        if (cityTiles.Contains(tile)) return false;
        if (TerrainField.NearWater(x, z) || TerrainField.Rivers.Near(x, z, RiverClearance)) return false;
        if (Known(tile) is not { } plot || plot.Kind == PlotKind.Peak) return false;
        if (plot.Feature is { } feature && _terrain.Palette.ScatterFor(feature, plot.Terrain)?.Scatter is not null) return false;
        float y = GroundAt(x, z);
        return Mathf.Abs(GroundAt(x + WallSlopeStep, z) - y) < WallSlopeRise && Mathf.Abs(GroundAt(x - WallSlopeStep, z) - y) < WallSlopeRise
            && Mathf.Abs(GroundAt(x, z + WallSlopeStep) - y) < WallSlopeRise && Mathf.Abs(GroundAt(x, z - WallSlopeStep) - y) < WallSlopeRise;
    }
}
