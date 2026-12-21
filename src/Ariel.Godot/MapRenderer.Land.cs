using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;
using Flat = System.Numerics.Vector2;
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
        // The sites whose models ask for fields, by tile, and every tile's route plan: fields are laid out last, once
        // all that stands or runs on the ground is known.
        var farmed = new Dictionary<TileId, int>();
        var routeOf = new Dictionary<TileId, RouteTilePlan>();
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
                if (_improvements.FieldsOf(improvement) != null && !cities.Any(c => c.Tile == tile)) farmed[tile] = sites.Count;
                sites.Add(PlaceImprovement(improvement, centre, tile.Value, plot.RiverEdges, fog) with
                {
                    Decayed = (plot.Disrepair & PlotDisrepair.Improvement) != 0,
                });
            }
            if (PlaceBonus(plot, centre, tile.Value, fog) is { } bonus) sites.Add(bonus);
        }
        DrawRoutes(roads, routeParts, routes);
        LayFields(sites, farmed, routeOf);
        _improvements.Rebuild(sites, walls.Values);
        _cities.Rebuild(cities.Select(c => c.Site).ToList());
        _land.Mesh = marks.Build(_opaque);
        _roads.Mesh = roads.Build(_terrain.RoadMaterial);
        _routeParts.Mesh = routeParts.Build(_terrain.RouteStructureMaterial);
        _routeGround.Mesh = routeParts.BuildGround(_terrain.RouteGroundMaterial);
        _landIcons.Mesh = icons.Build(_landIconMaterial);
        _atlas.Flush();
    }

    /// <summary>Lays out the fields of every farmed tile (<see cref="FieldPlan"/>) and hands them to its site. A field
    /// keeps off the sea, rivers, the routes of its tile and the tiles round it, and the buildings of any farm there, so
    /// farms side by side share one patchwork and each tile's fields fit what is on it.</summary>
    private void LayFields(List<ImprovementSite> sites, Dictionary<TileId, int> farmed, Dictionary<TileId, RouteTilePlan> routeOf)
    {
        // Clear ground kept round a building's footprint, beside a route's ribbon, and the height at or under which
        // the ground is sea.
        const float YardMargin = 0.03f, RouteMargin = 0.035f, SeaLevel = 0.0005f;
        var grid = _session.Sim.State.Grid;
        var field = TerrainField;
        foreach (var (tile, index) in farmed)
        {
            var hex = grid.HexOf(tile);
            var centre = PositionOf(hex);
            var around = new List<TileId> { tile };
            var neighbours = new List<(Flat Centre, bool Farmed)>();
            for (int d = 0; d < 6; d++)
            {
                // Unwrapped neighbour centre, so a tile across the wrap seam lies beside this one.
                var other = PositionOf(hex.Neighbor(d));
                bool isFarmed = grid.Neighbor(tile, d) is TileId n && n != tile && farmed.ContainsKey(n);
                if (grid.Neighbor(tile, d) is TileId near && near != tile) around.Add(near);
                neighbours.Add((new Flat(other.X, other.Z), isFarmed));
            }
            // Buildings and routes of the tile and the tiles round it, moved beside this tile where the map wraps.
            var yards = new List<(Flat At, float Radius)>();
            var lines = new List<(Flat[] Line, float Reach)>();
            foreach (var t in around)
            {
                float apart = centre.X - PositionOf(grid.HexOf(t)).X;
                bool wraps = grid.Spec.Wrap && Math.Abs(apart) > field.Period / 2;
                var move = new Flat(wraps ? (float)(Math.Round(apart / field.Period) * field.Period) : 0, 0);
                if (farmed.TryGetValue(t, out int site))
                    foreach (var (at, radius) in _improvements.Footprints(sites[site])) yards.Add((at + move, radius + YardMargin));
                if (routeOf.TryGetValue(t, out var plan))
                    foreach (var path in plan.Paths)
                        lines.Add((path.Samples.Select(s => s.Position + move).ToArray(), RouteLooks.Style(path.Own).Ribbon + RouteMargin));
            }
            bool Taken(Flat p)
            {
                if (field.SurfaceHeightAt(p.X, p.Y) <= SeaLevel || field.Rivers.Near(p.X, p.Y)) return true;
                foreach (var (at, radius) in yards)
                    if (Flat.DistanceSquared(at, p) < radius * radius) return true;
                foreach (var (line, reach) in lines)
                    if (RouteJunction.Distance([line], p) < reach) return true;
                return false;
            }
            sites[index] = sites[index] with
            {
                Fields = FieldPlan.Plots(new Flat(centre.X, centre.Z), neighbours, 1f, Taken),
            };
        }
    }

    /// <summary>Where an improvement model stands and how it turns. A model that faces the river (scene extras
    /// <c>"faceRiver": true</c>) stands on the near bank of the drawn river curve closest to the tile centre: its origin on
    /// the waterline and its +X side straight across the water, so its Z axis runs along the river there. The rest stand
    /// on the tile centre with a hashed turn.</summary>
    private ImprovementSite PlaceImprovement(string improvement, Vector3 centre, int tile, byte riverEdges, float fog)
    {
        if (riverEdges != 0 && _improvements.FacesRiver(improvement) && TerrainField.Rivers.NearBank(centre.X, centre.Z) is { } bank)
            // Basis(Up, yaw) turns +X to (cos yaw, 0, -sin yaw).
            return new ImprovementSite(improvement, new Vector3((float)bank.X, centre.Y, (float)bank.Z),
                (float)Math.Atan2(-bank.AcrossZ, bank.AcrossX), fog);
        return new ImprovementSite(improvement, centre, Signed(Hash(tile, 7)) * ImprovementTurn, fog);
    }

    /// <summary>A resource model where the terrain placed it (<see cref="TerrainRenderer.BonusPlaces"/>): filling the
    /// tile from its centre while nothing is built there, otherwise on a corner spot clear of rivers and on the right
    /// side of the shore, drawn as large as the place allows. Places exist only for revealed resources with a
    /// model.</summary>
    private ImprovementSite? PlaceBonus(RevealedPlotSnapshot plot, Vector3 centre, int tile, float fog)
    {
        var places = _terrain.BonusPlaces;
        if (plot.Bonus is not { } bonus || tile >= places.Length || places[tile] is not { } place) return null;
        var (x, z) = Ariel.Client.Terrain.BonusSpot.Offset(place.Spot);
        return new ImprovementSite(bonus, centre + new Vector3((float)x, 0, (float)z), Signed(Hash(tile, 11)) * BonusTurn, fog)
        {
            Scale = (float)place.Scale,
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
