using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;
using Schema = Ariel.Content.Schema;

namespace Ariel.Client;

internal sealed partial class MapRenderer
{
    /// <summary>Most a settlement layout turns either way from its authored pose, so fronts still face the camera.</summary>
    private const float ImprovementTurn = 0.45f;
    /// <summary>Most a resource model turns either way, so herds and groves vary from tile to tile.</summary>
    private const float BonusTurn = 0.7f;

    /// <summary>Feature marks, routes, improvement and resource models and improvement icons. The ground itself, relief,
    /// rivers and borders are the <see cref="TerrainRenderer"/>'s job.</summary>
    private void BuildLand()
    {
        var sim = _session.Sim;
        var marks = new MeshBuilder { Ground = GroundAt };
        var icons = new MeshBuilder { DefaultUv = _atlas.WhiteUv, Ground = GroundAt };
        var roads = new RoadMesh(TerrainField, DrawnGroundAt);
        var routeParts = new RouteParts(TerrainField);
        var sites = new List<ImprovementSite>();
        var routes = new List<PlannedRoute>();
        // The sites that work their ground, by tile, and every tile's route plan: their buildings, fields and crops are
        // laid out last, once all that runs over the ground is known.
        var worked = new Dictionary<TileId, int>();
        var routeOf = new Dictionary<TileId, RouteTilePlan>();
        _routeCities = _session.KnownCities().Select(c => sim.State.Grid.TileAt(c.Position)).ToHashSet();
        // Cities first: a route stops at the edge of a city's ground, where the city's own street takes over.
        var walls = WallSites();
        var cities = CitySites(walls);
        var mouths = cities.ToDictionary(c => c.Tile, c => MouthsOf(c.Site.Plan));
        foreach (var tile in sim.State.Grid.Tiles)
        {
            var sight = _session.SightOf(sim.State.Plots[tile.Value]);
            if (_session.PerceivedPlot(tile) is not { } plot) continue;
            var centre = PositionOf(sim.State.Grid.HexOf(tile));
            float fog = sight == Sight.Visible ? 1f : 0.55f;
            DrawFeature(marks, centre, tile.Value, plot, fog);
            if (PlanRoute(tile, centre, plot, mouths) is { } route)
            {
                routes.Add(route);
                routeOf[tile] = route.Plan;
            }
            DrawImprovementIcon(icons, centre, plot, fog);
            if (plot.Improvement is { } improvement && _improvements.Has(improvement))
            {
                string? known = plot.Bonus is { } there && _session.BonusVisible(there) ? there : null;
                string? crop = _improvements.CropOf(improvement, known);
                // Farmland is laid out wherever it is; any other improvement only has something to move where a road runs.
                bool farmland = (crop ?? _improvements.FieldsOf(improvement)) != null;
                if ((farmland || routeOf.ContainsKey(tile)) && !cities.Any(c => c.Tile == tile)) worked[tile] = sites.Count;
                sites.Add(PlaceImprovement(improvement, centre, tile.Value, plot.RiverEdges, fog) with
                {
                    Crop = crop,
                    Resource = known,
                    Owner = plot.Owner is { } owner ? OwnerColor(owner) : null,
                    Decayed = (plot.Disrepair & PlotDisrepair.Improvement) != 0,
                });
            }
            if (PlaceBonus(plot, centre, tile.Value, fog) is { } bonus) sites.Add(bonus);
        }
        DrawRoutes(roads, routeParts, routes);
        WorkGround(sites, worked, routeOf);
        _improvements.Rebuild(sites, walls.Values);
        _cities.Rebuild(cities.Select(c => c.Site).ToList());
        _land.Mesh = marks.Build(_opaque);
        _roads.Mesh = roads.Build(_terrain.RoadMaterial);
        _routeParts.Mesh = routeParts.Build(_terrain.RouteStructureMaterial);
        _routeGround.Mesh = routeParts.BuildGround(_terrain.RouteGroundMaterial);
        _landIcons.Mesh = icons.Build(_landIconMaterial);
        _atlas.Flush();
    }

    /// <summary>Where an improvement model stands and how it turns. A model that faces the river (scene extras
    /// <c>"faceRiver": true</c>) stands on the near bank of the drawn river curve closest to the tile centre: its origin on
    /// the waterline and its +X side straight across the water, so its Z axis runs along the river there. The rest stand
    /// on the tile centre with a hashed turn (none for one laid out along the hex grid, <c>"gridAligned": true</c>), or, when the model asks for it (<c>"faceDownhill": true</c>) and the tile slopes,
    /// with its front down the slope, laid out left for right when the resource stands on the right of the tile. One dug into the
    /// hill (<c>dugIn</c>) also stands a little way down it.</summary>
    private ImprovementSite PlaceImprovement(string improvement, Vector3 centre, int tile, byte riverEdges, float fog)
    {
        if (riverEdges != 0 && _improvements.FacesRiver(improvement) && TerrainField.Rivers.NearBank(centre.X, centre.Z) is { } bank)
            // Basis(Up, yaw) turns +X to (cos yaw, 0, -sin yaw).
            return new ImprovementSite(improvement, new Vector3((float)bank.X, centre.Y, (float)bank.Z),
                (float)Math.Atan2(-bank.AcrossZ, bank.AcrossX), fog);
        float turn = _improvements.IsGridAligned(improvement) ? 0 : Signed(Hash(tile, 7)) * ImprovementTurn;
        if (!_improvements.FacesDownhill(improvement)) return new ImprovementSite(improvement, centre, turn, fog);
        // It lies on the right of its tile, beside the resource; with the resource on the right it is laid out the other way.
        var places = _terrain.BonusPlaces;
        bool mirrored = tile < places.Length && places[tile] is { } place && Ariel.Client.Terrain.BonusSpot.OnRight(place.Spot);
        float yaw = DownhillTurn.Of(TerrainField, centre.X, centre.Z, turn, mirrored);
        double down = _improvements.IsDugIn(improvement) ? DownhillTurn.Down(TerrainField, centre.X, centre.Z, yaw) : 0;
        var stand = centre + new Vector3(Mathf.Sin(yaw), 0, Mathf.Cos(yaw)) * (float)down;
        return new ImprovementSite(improvement, stand, yaw, fog) { Mirrored = mirrored };
    }

    /// <summary>A resource model where the terrain placed it (<see cref="TerrainRenderer.BonusPlaces"/>): filling the
    /// tile from its centre while nothing is built there, otherwise on a corner spot clear of rivers and on the right
    /// side of the shore, drawn as large as the place allows; one its improvement has pushed out into a ring turns
    /// with that improvement. Places exist only for revealed resources with a
    /// model.</summary>
    private ImprovementSite? PlaceBonus(RevealedPlotSnapshot plot, Vector3 centre, int tile, float fog)
    {
        var places = _terrain.BonusPlaces;
        if (plot.Bonus is not { } bonus || tile >= places.Length || places[tile] is not { } place) return null;
        var (x, z) = Ariel.Client.Terrain.BonusSpot.Offset(place.Spot);
        var stance = _improvements.StanceOf(plot.Improvement, bonus);
        float turn = stance.Ring > 0 ? Signed(Hash(tile, 7)) * ImprovementTurn : Signed(Hash(tile, 11)) * BonusTurn;
        return new ImprovementSite(bonus, centre + new Vector3((float)x, 0, (float)z), turn, fog)
        {
            Scale = (float)place.Scale, Stance = stance,
        };
    }

    private static int Hash(int tile, int salt)
    {
        uint x = (uint)(tile * 73856093 ^ salt * 19349663);
        x ^= x >> 13; x *= 0x5bd1e995; x ^= x >> 15;
        return (int)(x & 0x7fffffff);
    }

    private static Vector3 Scatter(int tile, int index, float radius)
    {
        float a = Hash(tile, index * 2) % 628 / 100f;
        float r = radius * (0.35f + 0.65f * (Hash(tile, index * 2 + 1) % 100) / 100f);
        return new Vector3(Mathf.Cos(a) * r, 0, Mathf.Sin(a) * r * 0.9f);
    }

    private static void Mark(MeshBuilder b, Vector3 at, float width, float height, Color body, Color light)
    {
        var baseLeft = at + new Vector3(-width / 2, YRelief, 0);
        var baseRight = at + new Vector3(width / 2, YRelief, 0);
        var top = at + new Vector3(0, YRelief, -height);
        b.Tri(baseLeft, baseRight, top, body);
        b.Tri(baseLeft, top, at + new Vector3(0, YRelief, 0), light);
    }

    private void DrawFeature(MeshBuilder b, Vector3 centre, int tile, RevealedPlotSnapshot plot, float fog)
    {
        if (plot.Feature is not { } id) return;
        if (_terrain.Palette.ScatterFor(id, plot.Terrain)?.Scatter is not null) return;
        if (MapStyle.FeatureOf(_session.Sim.Content, id) is not { } style || style.Marks == 0) return;
        var body = Ui.ToColor(style.Tint.Scale(0.8f * fog));
        var light = Ui.ToColor(style.Tint.Lerp(Rgb.Hex(0xffffff), 0.25f).Scale(0.85f * fog));
        for (int i = 0; i < style.Marks; i++)
            Mark(b, centre + Scatter(tile, i, 0.62f) + new Vector3(0, 0, 0.12f), 0.24f, 0.32f, body, light);
    }

    private static Vector3 Up(float y) => new(0, y, 0);

    private static float Signed(int hash) => hash % 2001 / 1000f - 1f;

    private void DrawImprovementIcon(MeshBuilder icons, Vector3 centre, RevealedPlotSnapshot plot, float fog)
    {
        var tint = new Color(fog, fog, fog);
        if (plot.Improvement is { } improvement && !_improvements.Has(improvement)) DrawIcon(icons, improvement, centre + new Vector3(0.34f, YIcons, 0.26f), 0.56f, tint, new Color(0.7f, 0.55f, 0.4f));
    }

    /// <summary>The yields overlay: every visible tile's yields as icons (<see cref="YieldStack"/>). A tile not in
    /// sight shows none, as its yields are not known now.</summary>
    private void BuildMapYields()
    {
        var icons = new MeshBuilder { DefaultUv = _atlas.WhiteUv, Ground = GroundAt };
        var grid = _session.Sim.State.Grid;
        foreach (var tile in grid.Tiles)
            if (_session.OverlayOf(tile)?.Yields is { } yields)
                YieldStack.Draw(icons, _atlas, PositionOf(grid.HexOf(tile), YOverlay), yields, grey: false);
        _mapYields.Mesh = icons.Build(_yieldIconMaterial);
    }

    private void DrawIcon(MeshBuilder icons, string id, Vector3 at, float size, Color tint, Color fallback)
    {
        if (_atlas.UvOf(id) is Rect2 uv) icons.Icon(at, size, uv, tint);
        else icons.Disc(at, size * 0.28f, fallback * tint, 10);
    }
}
