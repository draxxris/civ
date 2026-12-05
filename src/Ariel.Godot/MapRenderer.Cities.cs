using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

internal sealed partial class MapRenderer
{

    /// <summary>Buildings keep this far from rivers.</summary>
    private const double RiverClearance = 0.04;

    /// <summary>One site per known city that is not hidden: its buildings, laid out round its walls
    /// (<see cref="WallSites"/>) and roads.</summary>
    private List<(TileId Tile, CitySite Site)> CitySites(Dictionary<int, WallSite> wallSites)
    {
        var state = _session.Sim.State;
        var cities = _session.KnownCities().ToList();
        var cityTiles = cities.Select(c => state.Grid.TileAt(c.Position)).ToHashSet();
        var sites = new List<(TileId, CitySite)>();
        foreach (var city in cities)
        {
            var sight = _session.SightOf(city.Position);
            if (sight == Sight.Hidden) continue;
            var tile = state.Grid.TileAt(city.Position);
            var centre = PositionOf(city.Position);
            // A fogged city looks as it did when last seen: in the era it was in then, with the roads and clearings
            // its neighbours had then.
            var look = LookOf(sight == Sight.Visible ? LiveEra(city.Owner) : _session.PerceivedPlot(tile)?.City?.Era);
            var style = look.Style;
            var walls = wallSites.TryGetValue(city.Id, out var wall) ? wall.Plan.Walls : null;
            var links = CityLinks(tile, cityTiles);
            var input = new CityLayoutInput(CitySeed(city), city.Population, style, walls, RoadDirections(tile),
                (x, z) => Buildable(tile, cityTiles, centre.X + (float)x, centre.Z + (float)z))
            {
                Landmark = look.Landmark,
                ElevatedStations = Directions(links, l => l is RouteLook.Maglev or RouteLook.Jumplane),
                RailStations = Directions(links, l => l is RouteLook.Railroad or RouteLook.ElectricRailroad),
            };
            var mouths = links.Select(l => l is { } drawn ? RouteLooks.Style(drawn).Surface : 0f).ToArray();
            sites.Add((tile, new CitySite(centre, CityLayout.Plan(input), style, look.Ground, walls != null,
                sight == Sight.Visible ? 1f : 0.55f, mouths)));
        }
        return sites;
    }

    /// <summary>The bit mask of the directions whose link is drawn in a look that <paramref name="takes"/> accepts.</summary>
    private static int Directions(RouteLook?[] links, Func<RouteLook, bool> takes) =>
        Enumerable.Range(0, links.Length).Where(d => links[d] is { } look && takes(look)).Aggregate(0, (m, d) => m | 1 << d);

    private string? LiveEra(int player) =>
        _session.Sim.State.PlayerById(player).Extensions.Get<CityPlayerState>(_session.Sim.Content)?.CurrentEra;

    /// <summary>The look of cities in an era (the starting era when unknown), from the mods; huts on dirt when none
    /// says.</summary>
    private CityAppearance LookOf(string? era)
    {
        var sim = _session.Sim;
        string shown = era ?? sim.Settings.StartingEra;
        return sim.Content.Services.Get<ICityAppearanceService>().Select(s => s.Era(shown)).FirstOrDefault(a => a != null)
            ?? new CityAppearance(CityStyle.Huts, CityGround.Dirt);
    }

    /// <summary>What the local team may know of a plot: the plot itself while in sight (no copy needed), else its
    /// remembered snapshot. Null for a plot never seen.</summary>
    private (string? Route, string? Improvement, string? Feature, string Terrain, PlotKind Kind)? Known(TileId tile)
    {
        var plot = _session.Sim.State.Plots[tile.Value];
        var sight = _session.SightOf(plot);
        if (sight == Sight.Visible) return (plot.Route, plot.Improvement, plot.Feature, plot.Terrain, plot.Kind);
        if (sight == Sight.Hidden || _session.PerceivedPlot(tile) is not { } memory) return null;
        return (memory.Route, memory.Improvement, memory.Feature, memory.Terrain, memory.Kind);
    }

    private static int CitySeed(City city) =>
        unchecked(city.Id * 73856093 ^ city.Position.Q * 19349663 ^ city.Position.R * 83492791);

    /// <summary>Directions (Hex.Directions order) toward neighbours with a route: the links <see cref="PlanRoute"/> draws.</summary>
    private int RoadDirections(TileId tile)
    {
        int mask = 0;
        foreach (var (d, _, _) in RoutedNeighbours(tile)) mask |= 1 << d;
        return mask;
    }

    /// <summary>Per direction, the look of the route link drawn into a city (<see cref="LinkLook"/>), null where there is
    /// none. It sets how wide the city's lane opens to meet it (<see cref="CitySite.Mouths"/>; 0 for a link raised on a
    /// deck) and which station a line ends in (<see cref="CityLayoutInput.ElevatedStations"/>,
    /// <see cref="CityLayoutInput.RailStations"/>).</summary>
    private RouteLook?[] CityLinks(TileId tile, HashSet<TileId> cityTiles)
    {
        var content = _session.Sim.Content;
        var own = _session.PerceivedPlot(tile)?.Route is { } route ? RouteLooks.Of(content, route) : RouteLook.Road;
        var links = new RouteLook?[6];
        foreach (var (d, n, theirs) in RoutedNeighbours(tile))
            links[d] = LinkLook(own, RouteLooks.Of(content, theirs), true, cityTiles.Contains(n), tile.Value < n.Value);
        return links;
    }

    /// <summary>Where the routes toward each neighbour stop at a city's ground (<see cref="RouteCity"/>).</summary>
    private static RouteCity MouthsOf(CityPlan plan)
    {
        var reach = new float[6];
        foreach (var entry in plan.Entries) reach[entry.Direction] = (float)entry.Reach;
        return new RouteCity(reach);
    }

    /// <summary>True when a building may stand at the map point: away from sea, lakes and rivers. (Flat land can lie
    /// close to height 0, so a height test would empty low cities.) On a neighbour tile the
    /// point must also be seen, not a peak, free of another city, of improvement models and of trees.</summary>
    private bool Buildable(TileId cityTile, HashSet<TileId> cityTiles, float x, float z)
    {
        if (TerrainField.NearWater(x, z) || TerrainField.Rivers.Near(x, z, RiverClearance)) return false;
        var state = _session.Sim.State;
        if (!state.Grid.TryTile(Hex.FromPixel(x, z, 1), out var tile)) return false;
        if (tile == cityTile) return true;
        if (cityTiles.Contains(tile)) return false;
        if (Known(tile) is not { } plot || plot.Kind == PlotKind.Peak) return false;
        if (plot.Improvement is { } improvement && _improvements.Has(improvement)) return false;
        return plot.Feature is not { } feature || _terrain.Palette.ScatterFor(feature, plot.Terrain)?.Scatter is null;
    }
}
