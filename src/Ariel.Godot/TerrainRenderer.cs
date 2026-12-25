using System.Diagnostics;
using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>
/// The 3D terrain: one lit mesh, one sea/lake water mesh, one river surface and one waterfall mesh per chunk (three wrap
/// copies on a wrapping map), shaded from the tile-data textures. A world change rebuilds only the chunks whose dirty signature changed; sight, overlay marks and
/// hover only re-upload <c>tileB</c>.
/// </summary>
internal sealed partial class TerrainRenderer : Node3D
{
    private readonly GameSession _session;
    private readonly TerrainChunks _chunks;
    private readonly TileDataTexture _data;
    private readonly Texture2DArray _textures;
    private readonly ShaderMaterial _terrainMaterial, _waterMaterial, _riverMaterial, _fallMaterial, _mistMaterial,
        _bubbleMaterial, _springMistMaterial;
    private readonly MeshInstance3D[][] _ground, _water, _rivers, _falls, _springs;
    /// <summary>A spring's mist next to a waterfall's: seconds per billow, slower, and its opacity, fainter.</summary>
    private const float SpringMistCycle = 6.5f, SpringMistStrength = 0.3f;
    private readonly HazeRenderer _haze;

    /// <summary>Whether fog, storm clouds and crater smoke are drawn (a graphics preference).</summary>
    public bool ShowHaze { get => _haze.Visible; set => _haze.Visible = value; }
    private readonly float[] _copies;
    private readonly byte[] _marks;
    private readonly int _seed;
    private readonly ScatterPlanner _scatterPlanner;
    /// <summary>Each chunk's props as last planned, by chunk id; a chunk's sunlight takes its neighbours' tree shade.</summary>
    private readonly IReadOnlyList<ScatterInstance>?[] _plans;
    private readonly Canopies _canopies;
    private readonly CanopyShadeTexture _canopyShade;
    private readonly ScatterRenderer _scatter;
    private readonly Func<string, bool> _clearsTile;
    private readonly Func<string, float?> _modelReach;
    private readonly Func<string, float> _modelClearing;
    private readonly Func<string, bool, (double X, double Z, double Radius)?> _clearDisc;
    private readonly Func<string?, string, ResourceStance> _stanceOf;
    private readonly Func<string, string?, string?> _cropOf;
    private ulong[]? _signatures;
    private int _worldRevision = -1;
    private int _hover = -1;

    /// <summary>Terrain shader debug view for screenshot runs (see <c>debug_mode</c> in terrain.gdshader); 0 is normal.</summary>
    public static int DebugMode { get; set; }
    /// <summary>Height tuning for this run (command-line overrides); the defaults in normal play.</summary>
    public static TerrainTuning Tuning { get; set; } = new();
    /// <summary>Scatter density multiplier for this run; 1 in normal play.</summary>
    public static double ScatterDensityScale { get; set; } = 1;

    /// <summary>Switch the terrain shader's debug view without rebuilding anything.</summary>
    /// <summary>Draw the mesh lattice (debug view 7): the compatibility renderer has no wireframe mode.</summary>
    public void SetWireframe(bool on) => SetDebugMode(on ? 7 : 0);

    public void SetDebugMode(int mode) => _terrainMaterial.SetShaderParameter("debug_mode", mode);

    /// <param name="clearsTile">True for an improvement whose 3D model fills its whole tile, so no scatter
    /// props grow through it; other improvements only keep the tile centre clear.</param>
    /// <param name="modelReach">How far the 3D model of a content id (here, a resource) reaches across the ground from
    /// its origin, authored; null when it ships none.</param>
    /// <param name="modelClearing">The radius round that model it asks to keep free of props, authored; 0 for none.</param>
    /// <param name="clearDisc">The disc round its parts an improvement asks to keep free of props instead of the usual one on the
    /// tile centre (a unit there still clears that) (given whether the tile's resource stands on the right), as an offset from the tile centre and a radius; null
    /// for none.</param>
    /// <param name="stanceOf">What an improvement (null for none) makes of a given resource on its tile: hides it, or leaves it room.</param>
    /// <param name="cropOf">The resource whose plants an improvement grows in rows on a tile with a given resource, or null:
    /// a resource grown so has no place of its own.</param>
    /// <param name="assets">The content's palette, terrain textures and cloud noise, shared by every view of it.</param>
    public TerrainRenderer(GameSession session, GameCatalog catalog, ViewAssets assets, Func<string, bool> clearsTile,
        Func<string, float?> modelReach, Func<string, float> modelClearing, Func<string, bool, (double X, double Z, double Radius)?> clearDisc,
        Func<string?, string, ResourceStance> stanceOf,
        Func<string, string?, string?> cropOf)
    {
        _session = session;
        _clearsTile = clearsTile;
        _modelReach = modelReach;
        _modelClearing = modelClearing;
        _clearDisc = clearDisc;
        _stanceOf = stanceOf;
        _cropOf = cropOf;
        var map = session.Sim.State.Map;
        Palette = assets.Palette;
        _textures = assets.TerrainTextures;
        var tuning = Tuning;
        _chunks = new TerrainChunks(map, tuning);
        _plans = new IReadOnlyList<ScatterInstance>?[_chunks.Chunks.Count];
        _data = new TileDataTexture(map.Width, map.Height);
        _marks = new byte[map.Width * map.Height];
        ulong seed = session.Sim.Settings.Seed;
        _seed = unchecked((int)(seed ^ (seed >> 32)));
        Snapshot = new TerrainSnapshot(map);
        Field = new TerrainField(Snapshot, _seed, tuning);
        _copies = map.Wrap ? [-(float)Snapshot.Period, 0f, (float)Snapshot.Period] : [0f];

        _scatterPlanner = new ScatterPlanner(catalog) { DensityScale = ScatterDensityScale };
        _canopies = new Canopies(catalog);
        _canopyShade = new CanopyShadeTexture(_chunks);
        _scatter = new ScatterRenderer(catalog, _copies);
        AddChild(_scatter);

        var warp = TileDataTexture.WarpTexture(Field.Warp);
        var palette = TileDataTexture.PaletteTexture(Palette, WaterTintOf);
        _terrainMaterial = Material("res://shaders/terrain.gdshader", warp, palette);
        SurfaceMaterials.Bind(_terrainMaterial);
        _waterMaterial = Material("res://shaders/water.gdshader", warp, palette);
        _riverMaterial = Material("res://shaders/river.gdshader", warp, palette);
        foreach (var material in new[] { _terrainMaterial, _waterMaterial, _riverMaterial }) _canopyShade.Bind(material);
        var waterNormal = WaterNormal();
        _waterMaterial.SetShaderParameter("water_normal", waterNormal);
        _riverMaterial.SetShaderParameter("water_normal", waterNormal);
        // The sea and lakes first: at a mouth the river lies over them and makes up exactly what the sea leaves out there
        // (see sea.gdshaderinc). At one priority the order would follow the meshes' distances and vary by chunk.
        _waterMaterial.RenderPriority = DrawOrder.Water;
        _fallMaterial = Material("res://shaders/waterfall.gdshader", warp, palette);
        _mistMaterial = Material("res://shaders/waterfall_mist.gdshader", warp, palette);
        // Over the rivers and the sea they pour into, and the mist over the falling water.
        _fallMaterial.RenderPriority = DrawOrder.Falls;
        _mistMaterial.RenderPriority = DrawOrder.Mist;
        // A spring's bubbles lie on its water, and its mist is the falls' mist made thin and slow.
        _bubbleMaterial = Material("res://shaders/spring_bubbles.gdshader", warp, palette);
        _springMistMaterial = Material("res://shaders/waterfall_mist.gdshader", warp, palette);
        _springMistMaterial.SetShaderParameter("cycle", SpringMistCycle);
        _springMistMaterial.SetShaderParameter("strength", SpringMistStrength);
        _bubbleMaterial.RenderPriority = DrawOrder.Falls;
        _springMistMaterial.RenderPriority = DrawOrder.Mist;
        RoadMaterial = Material("res://shaders/road.gdshader", warp, palette);
        SurfaceMaterials.Bind(RoadMaterial);
        // After the rivers, so a road crossing one stays on top.
        RoadMaterial.RenderPriority = DrawOrder.Routes;
        RouteStructureMaterial = Material("res://shaders/route_structure.gdshader", warp, palette);
        RouteGroundMaterial = Material("res://shaders/route_ground.gdshader", warp, palette);
        _ground = _chunks.Chunks.Select(_ => Instances()).ToArray();
        _water = _chunks.Chunks.Select(_ => Instances()).ToArray();
        _rivers = _chunks.Chunks.Select(_ => Instances()).ToArray();
        _falls = _chunks.Chunks.Select(_ => Instances()).ToArray();
        _springs = _chunks.Chunks.Select(_ => Instances()).ToArray();
        _haze = new HazeRenderer(_chunks.Chunks, _copies, Snapshot.Period, assets.CloudNoise);
        AddChild(_haze);
    }

    /// <summary>Draped route ribbons (road.gdshader): lit, fogged and blended with the ground like the terrain.</summary>
    public ShaderMaterial RoadMaterial { get; }
    /// <summary>Route decks, supports and masts (route_structure.gdshader), fogged per pixel.</summary>
    public ShaderMaterial RouteStructureMaterial { get; }
    /// <summary>Sand about the feet of route supports (route_ground.gdshader), blended into the terrain.</summary>
    public ShaderMaterial RouteGroundMaterial { get; }
    /// <summary>Material and scatter lookups for the loaded content.</summary>
    public TerrainPalette Palette { get; }
    /// <summary>The terrain inputs as the local team knows them, as of the last world refresh.</summary>
    public TerrainSnapshot Snapshot { get; private set; }
    /// <summary>The height field the chunks were built from.</summary>
    public TerrainField Field { get; private set; }
    /// <summary>The surface the chunk meshes draw, as of the last world refresh: the field interpolated across each
    /// chunk's lattice, which sits above the field in hollows. Main thread only (it caches lattice heights).</summary>
    public TerrainLattice? Drawn { get; private set; }
    /// <summary>Per tile, the <see cref="BonusSpot"/> where its resource model stands, or -1 for none, as of the last
    /// world refresh. The map seats the models there and the scatter keeps the spot clear.</summary>
    public BonusPlace?[] BonusPlaces { get; private set; } = [];

    /// <summary>Refresh perceived terrain and scatter only after a world revision, before seating map layers.</summary>
    public void RefreshWorld()
    {
        if (_worldRevision == _session.WorldRevision) return;
        RebuildWorld();
        _scatter.UpdateVisibility(Snapshot);
        _haze.Rebuild(Field, Palette.FeatureGrounds);
        _worldRevision = _session.WorldRevision;
    }

    /// <summary>Upload sight and overlay data once, after the map writes its current marks.</summary>
    public void RefreshOverlay() => _data.WriteTileB(Snapshot, _marks, _hover);

    /// <summary>Shared surface controls: uniforms only, with no terrain or sight rebuild.</summary>
    public void SetMapOverlays(MapOverlays overlays)
    {
        foreach (var material in new[] { _terrainMaterial, _waterMaterial, _riverMaterial, _fallMaterial, _mistMaterial,
                     _bubbleMaterial, _springMistMaterial })
        {
            material.SetShaderParameter("show_grid", overlays.Grid);
            material.SetShaderParameter("show_borders", overlays.CulturalBorders);
        }
    }

    /// <summary>Set the work-tile overlay marks; uploaded by the next <see cref="RefreshOverlay"/>.</summary>
    public void SetMarks(IEnumerable<(Hex Hex, byte Mark)> marks)
    {
        Array.Clear(_marks);
        var grid = _session.Sim.State.Grid;
        foreach (var (hex, mark) in marks)
            if (grid.TryTile(hex, out var tile)) _marks[tile.Value] = mark;
    }

    /// <summary>Outline one tile (or none) without rebuilding any mesh.</summary>
    public void SetHover(Hex? hex)
    {
        int tile = hex is Hex h && _session.Sim.State.Grid.TryTile(h, out var id) ? id.Value : -1;
        if (tile == _hover) return;
        _hover = tile;
        _data.WriteTileB(Snapshot, _marks, _hover);
    }

    private void RebuildWorld()
    {
        bool logTimings = MapRenderer.LogTimings;
        long totalStart = logTimings ? Stopwatch.GetTimestamp() : 0;
        Snapshot = TerrainSnapshot.From(_session, Palette.LayerOf, Palette.FeatureGroundOf, Palette.IsCrater);
        Field = Field.With(Snapshot);
        BonusPlaces = ResourcePlaces();
        var extras = ScatterClearings();
        var signatures = _chunks.Signatures(Snapshot, extras);
        var dirty = TerrainChunks.DirtyChunks(_signatures, signatures);
        var prepared = new PreparedChunk?[dirty.Count];
        var field = Field;
        var resolutions = _chunks.Resolutions(Snapshot);
        Drawn = new TerrainLattice(field, (x, z) => _chunks.ResolutionAt(x, z, resolutions));
        double inputsMs = logTimings ? Stopwatch.GetElapsedTime(totalStart).TotalMilliseconds : 0;
        var meshMs = logTimings ? new double[dirty.Count] : null;
        var prepareMs = logTimings ? new double[dirty.Count] : null;
        // Plan the props first: a chunk's sunlight takes the shade of the trees in it and its neighbours.
        long planStart = logTimings ? Stopwatch.GetTimestamp() : 0;
        Parallel.For(0, dirty.Count, i =>
            _plans[dirty[i]] = _scatterPlanner.Plan(_chunks.Chunks[dirty[i]], Snapshot, field, Palette, extras));
        double planMs = logTimings ? Stopwatch.GetElapsedTime(planStart).TotalMilliseconds : 0;
        _scatter.Prefetch(dirty.Select(chunk => _plans[chunk]!));
        Parallel.For(0, dirty.Count, i =>
        {
            long start = logTimings ? Stopwatch.GetTimestamp() : 0;
            var chunk = _chunks.Chunks[dirty[i]];
            var mesh = TerrainMesher.Build(chunk, field, _chunks.Resolution(chunk, resolutions));
            var river = RiverMesher.Build(chunk, field, (x, z) => _chunks.ResolutionAt(x, z, resolutions));
            var falls = WaterfallMesher.Build(chunk, field, (x, z) => _chunks.ResolutionAt(x, z, resolutions));
            var springs = SpringMesher.Build(chunk, field, (x, z) => _chunks.ResolutionAt(x, z, resolutions));
            if (logTimings) meshMs![i] = Stopwatch.GetElapsedTime(start).TotalMilliseconds;
            start = logTimings ? Stopwatch.GetTimestamp() : 0;
            var sunlight = ChunkSunlight.Build(chunk, field, Crowns(chunk));
            prepared[i] = new(sunlight, CanopyShadeTexture.Images(sunlight.CanopyShade()), PrepareGround(mesh, field, sunlight), PrepareWater(mesh, field, sunlight), PrepareRiver(river, sunlight), PrepareFalls(falls),
                PreparePuffs(falls?.Mist), PreparePuffs(springs?.Bubbles), PreparePuffs(springs?.Mist));
            if (logTimings) prepareMs![i] = Stopwatch.GetElapsedTime(start).TotalMilliseconds;
        });
        double built = logTimings ? Stopwatch.GetElapsedTime(totalStart).TotalMilliseconds : 0;
        double assignMs = 0, scatterMs = 0;
        var uploads = logTimings ? new UploadTimings() : null;
        long shadeStart = logTimings ? Stopwatch.GetTimestamp() : 0;
        _canopyShade.Update(dirty, prepared.Select(p => p!.CanopyShade).ToArray());
        double shadeMs = logTimings ? Stopwatch.GetElapsedTime(shadeStart).TotalMilliseconds : 0;
        for (int i = 0; i < dirty.Count; i++)
        {
            // The worker join publishes complete packets. Consume them in dirty-chunk order, then release the arrays.
            var data = prepared[i]!;
            prepared[i] = null;
            var ground = Build(data.Ground, _terrainMaterial, uploads)!;
            var water = Build(data.Water, _waterMaterial, uploads);
            long start = logTimings ? Stopwatch.GetTimestamp() : 0;
            RenderStats.TerrainTriangles[dirty[i]] = ground.SurfaceGetArrayIndexLen(0) / 3;
            foreach (var copy in _ground[dirty[i]]) copy.Mesh = ground;
            foreach (var copy in _water[dirty[i]]) copy.Mesh = water;
            if (logTimings) assignMs += Stopwatch.GetElapsedTime(start).TotalMilliseconds;
            var river = Build(data.River, _riverMaterial, uploads);
            start = logTimings ? Stopwatch.GetTimestamp() : 0;
            foreach (var copy in _rivers[dirty[i]]) copy.Mesh = river;
            var falls = Build(data.Falls, _fallMaterial, uploads);
            if (falls != null && data.Mist != null) AddSurface(falls, data.Mist, _mistMaterial);
            foreach (var copy in _falls[dirty[i]]) copy.Mesh = falls;
            var springs = Build(data.Bubbles, _bubbleMaterial, uploads);
            if (springs != null && data.SpringMist != null) AddSurface(springs, data.SpringMist, _springMistMaterial);
            foreach (var copy in _springs[dirty[i]]) copy.Mesh = springs;
            if (logTimings) assignMs += Stopwatch.GetElapsedTime(start).TotalMilliseconds;
            start = logTimings ? Stopwatch.GetTimestamp() : 0;
            _scatter.Rebuild(dirty[i], _plans[dirty[i]]!, Snapshot, data.Sunlight);
            if (logTimings) scatterMs += Stopwatch.GetElapsedTime(start).TotalMilliseconds;
        }
        _signatures = signatures;
        long tileStart = logTimings ? Stopwatch.GetTimestamp() : 0;
        _data.WriteTileA(Snapshot);
        double tileMs = logTimings ? Stopwatch.GetElapsedTime(tileStart).TotalMilliseconds : 0;
        if (logTimings)
            GD.Print($"terrain: {dirty.Count}/{_chunks.Chunks.Count} chunks, inputs {inputsMs:F2} ms, workers {built - inputsMs:F2} ms, " +
                $"mesh sum {meshMs!.Sum():F2} ms, prepare sum {prepareMs!.Sum():F2} ms, pack {uploads!.PackMs:F2} ms, surfaces {uploads.SurfaceMs:F2} ms, " +
                $"assign {assignMs:F2} ms, scatter plan {planMs:F2} ms, scatter rebuild {scatterMs:F2} ms, canopy shade {shadeMs:F2} ms, tileA {tileMs:F2} ms, total {Stopwatch.GetElapsedTime(totalStart).TotalMilliseconds:F2} ms");
    }

    /// <summary>The crowns of the drawn trees in a chunk and the chunk's neighbours (whose shade reaches over its edge),
    /// in the chunk's own copy of the map. A neighbour not planned yet casts none.</summary>
    private List<Canopy> Crowns(TerrainChunk chunk)
    {
        var props = new List<ScatterInstance>();
        double middle = (chunk.X0 + chunk.X1) / 2;
        for (int dr = -1; dr <= 1; dr++)
            for (int dc = -1; dc <= 1; dc++)
            {
                int id = dc == 0 && dr == 0 ? chunk.Id : _chunks.Neighbour(chunk, dc, dr);
                if (id < 0 || _plans[id] is not { } plan) continue;
                foreach (var prop in plan)
                    if (ScatterRenderer.KeepProp(prop))
                        props.Add(prop with { X = (float)Snapshot.Nearest(prop.X, middle) });
            }
        return _canopies.Of(props);
    }

    private int[] ScatterClearings()
    {
        var state = _session.Sim.State;
        var extras = new int[state.Plots.Length];
        for (int i = 0; i < extras.Length; i++)
            if (_session.PerceivedPlot(new TileId(i))?.Improvement is { } improvement)
                extras[i] = _clearsTile(improvement) ? ScatterPlanner.ClearTile
                    : _clearDisc(improvement, BonusPlaces[i] is { } place && BonusSpot.OnRight(place.Spot)) is { } disc ? ScatterPlanner.AsideClearing(disc.X, disc.Z, disc.Radius)
                    : ScatterPlanner.ClearCentre;
        foreach (var city in _session.KnownCities())
        {
            int tile = state.Grid.TileAt(city.Position).Value;
            if (Snapshot.Sight[tile] == Sight.Hidden) continue;
            // The city's buildings fill its tile.
            extras[tile] |= ScatterPlanner.ClearTile;
        }
        foreach (var unit in _session.VisibleUnits())
            extras[state.Grid.TileAt(unit.Position).Value] |= ScatterPlanner.ClearCentre;
        for (int i = 0; i < extras.Length; i++)
            if (BonusPlaces[i] is { } place) extras[i] |= ScatterPlanner.BonusClearing(place);
        return extras;
    }

    /// <summary>Place every known, revealed resource that ships a model (<see cref="BonusSpot.Place"/>): on the tile
    /// centre while nothing is built there or the improvement leaves it room, on a corner otherwise. A resource its improvement
    /// hides or grows in rows (ImprovementRenderer.Crops.cs draws it) gets none, nor does a city tile: the city's
    /// buildings fill it, and the resource overlay still shows the icon there.</summary>
    private BonusPlace?[] ResourcePlaces()
    {
        var state = _session.Sim.State;
        var places = new BonusPlace?[state.Plots.Length];
        var cities = _session.KnownCities().Select(c => state.Grid.TileAt(c.Position).Value).ToHashSet();
        for (int i = 0; i < places.Length; i++)
        {
            if (Snapshot.Sight[i] == Sight.Hidden || cities.Contains(i)) continue;
            var plot = _session.PerceivedPlot(new TileId(i));
            if (plot?.Bonus is not { } bonus || !_session.BonusVisible(bonus) || _modelReach(bonus) is not { } reach) continue;
            if (plot.Improvement is { } grower && _cropOf(grower, bonus) == bonus) continue;
            var stance = _stanceOf(plot.Improvement, bonus);
            if (stance.Hidden) continue;
            var (x, z) = state.Grid.HexOf(new TileId(i)).ToPixel(1);
            bool water = Snapshot.Relief[i] is ReliefClass.DeepWater or ReliefClass.ShallowWater;
            places[i] = BonusSpot.Place(Field, x, z, water, reach, built: plot.Improvement != null || plot.Route != null,
                _modelClearing(bonus), stance);
        }
        return places;
    }

    private MeshInstance3D[] Instances() => _copies.Select(offset =>
    {
        var instance = new MeshInstance3D { Position = new Vector3(offset, 0, 0), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
        AddChild(instance);
        return instance;
    }).ToArray();

    private ShaderMaterial Material(string path, Texture2D warp, Texture2D palette)
    {
        var map = _session.Sim.State.Map;
        var tuning = Field.Tuning;
        var material = new ShaderMaterial { Shader = GD.Load<Shader>(path) };
        material.SetShaderParameter("tile_a", _data.TileA);
        material.SetShaderParameter("tile_b", _data.TileB);
        material.SetShaderParameter("warp_grid", warp);
        material.SetShaderParameter("palette", palette);
        material.SetShaderParameter("sun_direction", MapRenderer.SunToward);
        material.SetShaderParameter("terrain_textures", _textures);
        material.SetShaderParameter("cliff_layer", Palette.SurfaceLayerOf(TerrainSurface.Cliff));
        material.SetShaderParameter("seabed_layer", Palette.SurfaceLayerOf(TerrainSurface.Seabed));
        material.SetShaderParameter("deep_seabed_layer", Palette.SurfaceLayerOf(TerrainSurface.DeepSeabed));
        material.SetShaderParameter("unexplored_layer", Palette.SurfaceLayerOf(TerrainSurface.Unexplored));
        material.SetShaderParameter("snow_layer", Palette.SurfaceLayerOf(TerrainSurface.Snow));
        material.SetShaderParameter("map_size", new Vector2I(map.Width, map.Height));
        material.SetShaderParameter("wrap_x", map.Wrap);
        material.SetShaderParameter("period", (float)Snapshot.Period);
        material.SetShaderParameter("sharpness", (float)tuning.MaterialSharpness);
        material.SetShaderParameter("warp_amplitude", (float)tuning.WarpAmplitude);
        material.SetShaderParameter("warp_size", new Vector2I(Field.Warp.Columns, Field.Warp.Rows));
        material.SetShaderParameter("warp_step", new Vector2((float)Field.Warp.StepX, (float)Field.Warp.StepZ));
        material.SetShaderParameter("warp_z_min", (float)Field.Warp.ZMin);
        material.SetShaderParameter("debug_mode", DebugMode);
        return material;
    }

    /// <summary>The river surface's normal map (see Water/README.md), mipmapped. It is read as a plain file, so the project
    /// needs no import step for it; without it the water is flat.</summary>
    private static Texture2D? WaterNormal() => PlainTexture.Load(ClientFiles.Path("Water/water_normal.png"), "Water normal map");

    /// <summary>Slimy water terrains tint the water surface green; other layers leave it alone.</summary>
    private static Rgb? WaterTintOf(string layerId) =>
        layerId.Contains("slimy", StringComparison.Ordinal) ? Rgb.Hex(0x5c9a1e) : null;

    // Numeric Vector/Color constructors only assign managed fields. Keep Variant packing and all engine calls in Build.
    // Water preparation only reads the captured field's snapshot and warp grid; it never reads the renderer from a worker.
    /// <summary>One surface's arrays; <see cref="Custom0"/> holds <see cref="Custom0Width"/> floats per vertex (1 to 4),
    /// read as CUSTOM0.x to .w; <see cref="Custom1"/> holds <see cref="Custom1Width"/> (1 or 2), read as CUSTOM1.x and .y.</summary>
    private sealed record SurfaceData(Vector3[] Vertices, Vector3[] Normals, Vector2[] Uv2, int[] Indices,
        Vector2[]? Uv = null, Color[]? Colors = null, float[]? Custom0 = null, int Custom0Width = 1, float[]? Custom1 = null,
        int Custom1Width = 1);

    private sealed record PreparedChunk(ChunkSunlight Sunlight, (Image Shade, Image Litter) CanopyShade, SurfaceData Ground, SurfaceData? Water, SurfaceData? River, SurfaceData? Falls,
        SurfaceData? Mist, SurfaceData? Bubbles, SurfaceData? SpringMist);

    private sealed class UploadTimings
    {
        public double PackMs, SurfaceMs;
    }

    /// <summary>The chunk's ground; UV holds the sharp cliff share in x (<see cref="TerrainField.SurfaceAt"/>), which takes
    /// the palette transition back to the hex edge, so a raised tile's top keeps its own ground, and in y how far from a
    /// river mouth's seam it lies (<see cref="MouthShore.Gap"/>), and CUSTOM0 that distance as the beach thinning into the
    /// mouth measures it (<see cref="MouthShore.Up"/>; see <see cref="TerrainField.MouthShoreAt"/>), and the sunlight the
    /// terrain lets through to it (<see cref="ChunkSunlight"/>). UV2.x holds the
    /// lattice cavity for the shader's valley shading and snow, UV2.y the crater floor share for the lava glow.</summary>
    private static SurfaceData PrepareGround(TerrainMeshData data, TerrainField field, ChunkSunlight sunlight)
    {
        int n = data.VertexCount;
        var vertices = new Vector3[n];
        var normals = new Vector3[n];
        var uv = new Vector2[n];
        var cavity = new Vector2[n];
        var custom = new float[n * 2]; // [mouth up, sunlight]
        for (int v = 0; v < n; v++)
        {
            vertices[v] = new Vector3(data.Positions[v * 3], data.Positions[v * 3 + 1], data.Positions[v * 3 + 2]);
            normals[v] = new Vector3(data.Normals[v * 3], data.Normals[v * 3 + 1], data.Normals[v * 3 + 2]);
            var (cliffFace, crater) = field.SurfaceAt(data.Positions[v * 3], data.Positions[v * 3 + 2]);
            var mouth = field.MouthShoreAt(data.Positions[v * 3], data.Positions[v * 3 + 2]);
            uv[v] = new Vector2((float)cliffFace, (float)mouth.Gap);
            custom[v * 2] = (float)mouth.Up;
            custom[v * 2 + 1] = sunlight.TerrainLight(data.Positions[v * 3], data.Positions[v * 3 + 1], data.Positions[v * 3 + 2]);
            cavity[v] = new Vector2(data.Cavity[v], (float)crater);
        }
        return new(vertices, normals, cavity, FrontFaces(data.Indices, _ => true), uv, Custom0: custom, Custom0Width: 2);
    }

    /// <summary>A flat surface at y = 0 over every lattice triangle with a vertex the sea floods
    /// (<see cref="TerrainField.Flooded"/>); UV2.x holds the depth of the sea's floor (<see cref="TerrainField.SeaFloorAt"/>)
    /// for the shader's colour and shore foam, UV2.y the cliff share (<see cref="TerrainField.CliffAt"/>) for surf at the
    /// foot of cliffs, COLOR.r how far the vertex lies in a river's own water (<see cref="RiverNetwork.Channel"/>), where
    /// the sea hands the water over to the river at a mouth, and COLOR.g 1 where a river carved the ground below the sea's
    /// floor, so the sea there ends where its floor rises out of it rather than at the triangle's edge, and COLOR.b the
    /// sunlight the terrain lets through to the surface (<see cref="ChunkSunlight"/>). River troughs that dip below 0 on
    /// land get no water, so they do not fill into pools.</summary>
    private static SurfaceData? PrepareWater(TerrainMeshData data, TerrainField field, ChunkSunlight sunlight)
    {
        // How far under the sea's floor a river must carve the drawn ground for the sea to treat it as lowered.
        const double LoweredBy = 1e-3;
        int n = data.VertexCount;
        // Which vertices the sea floods comes first: a chunk with no flooded triangle (most land chunks) has no water,
        // so it skips the cliff, channel and sunlight queries of every vertex.
        var floors = new double[n];
        var wet = new bool[n];
        for (int v = 0; v < n; v++)
        {
            double x = data.Positions[v * 3], z = data.Positions[v * 3 + 2];
            double floor = floors[v] = field.SeaFloorAt(x, z);
            wet[v] = floor < 0 && field.NearWater(x, z);
        }
        var indices = FrontFaces(data.Indices, t => wet[data.Indices[t]] || wet[data.Indices[t + 1]] || wet[data.Indices[t + 2]]);
        if (indices.Length == 0) return null;
        var vertices = new Vector3[n];
        var depths = new Vector2[n];
        var normals = new Vector3[n];
        var rivers = new Color[n];
        for (int v = 0; v < n; v++)
        {
            double x = data.Positions[v * 3], z = data.Positions[v * 3 + 2], floor = floors[v];
            vertices[v] = new Vector3((float)x, 0, (float)z);
            depths[v] = new Vector2((float)-floor, (float)field.CliffAt(x, z));
            normals[v] = Vector3.Up;
            rivers[v] = new Color((float)field.Rivers.Channel(x, z), floor > data.Positions[v * 3 + 1] + LoweredBy ? 1 : 0,
                sunlight.TerrainLight(x, 0, z));
        }
        return new(vertices, normals, depths, indices, Colors: rivers);
    }


    /// <summary>The chunk's river water, riverbeds and ponds: lanes in UV, downstream or downhill flow in UV2, and in COLOR
    /// the fade, the white water, the rock contact (<see cref="RiverMeshData.Rock"/>), which churns the water white where it
    /// runs against the rock columns of a cliff, as the sea does at the foot of one, and in alpha the water's depth over
    /// <see cref="RiverMeshData.DepthRange"/> (vertex colours are clamped 8-bit values); in CUSTOM0 how far it lies in its
    /// own water where it meets the sea (<see cref="RiverMeshData.Channel"/>) and the claim where rivers meet
    /// (<see cref="RiverMeshData.Claim"/>) and the sunlight the terrain (not the trees: see <see cref="CanopyShadeTexture"/>) lets through (<see cref="ChunkSunlight"/>); in
    /// CUSTOM1 the floor the sea lies over there (<see cref="RiverMeshData.SeaFloor"/>) and how far the drawn ground stands
    /// proud of the water (<see cref="RiverMeshData.Shore"/>).</summary>
    private static SurfaceData? PrepareRiver(RiverMeshData? data, ChunkSunlight sunlight)
    {
        if (data == null) return null;
        int n = data.VertexCount;
        var vertices = new Vector3[n];
        var normals = new Vector3[n];
        var lanes = new Vector2[n];
        var flow = new Vector2[n];
        var info = new Color[n];
        var custom = new float[n * 3]; // [channel, claim, sunlight]
        var custom1 = new float[n * 2]; // [sea floor, shore]
        for (int v = 0; v < n; v++)
        {
            custom1[v * 2] = data.SeaFloor[v];
            custom1[v * 2 + 1] = data.Shore[v];
            custom[v * 3] = data.Channel[v];
            custom[v * 3 + 1] = data.Claim[v];
            custom[v * 3 + 2] = sunlight.TerrainLight(data.Positions[v * 3], data.Positions[v * 3 + 1], data.Positions[v * 3 + 2]);
            vertices[v] = new Vector3(data.Positions[v * 3], data.Positions[v * 3 + 1], data.Positions[v * 3 + 2]);
            normals[v] = new Vector3(data.Normals[v * 3], data.Normals[v * 3 + 1], data.Normals[v * 3 + 2]);
            lanes[v] = new Vector2(data.Lanes[v * 2], data.Lanes[v * 2 + 1]);
            flow[v] = new Vector2(data.Flow[v * 2], data.Flow[v * 2 + 1]);
            info[v] = new Color(data.Info[v * 2], data.Info[v * 2 + 1], data.Rock[v], data.Depth[v] / RiverMeshData.DepthRange);
        }
        return new(vertices, normals, flow, FrontFaces(data.Indices, _ => true), lanes, info, custom, Custom0Width: 3,
            Custom1: custom1, Custom1Width: 2);
    }

    /// <summary>The chunk's waterfall water: lanes (across, down) in UV, (part, seed) in UV2 and (foam, fade) in COLOR.
    /// Part codes go in UV2 because vertex colours are stored as clamped 8-bit values. Both sides of a sheet are drawn,
    /// so the winding does not matter.</summary>
    private static SurfaceData? PrepareFalls(WaterfallMeshData? data)
    {
        if (data == null || data.WaterIndices.Length == 0) return null;
        int n = data.WaterVertexCount;
        var vertices = new Vector3[n];
        var normals = new Vector3[n];
        var lanes = new Vector2[n];
        var parts = new Vector2[n];
        var info = new Color[n];
        for (int v = 0; v < n; v++)
        {
            vertices[v] = new Vector3(data.WaterPositions[v * 3], data.WaterPositions[v * 3 + 1], data.WaterPositions[v * 3 + 2]);
            normals[v] = new Vector3(data.WaterNormals[v * 3], data.WaterNormals[v * 3 + 1], data.WaterNormals[v * 3 + 2]);
            lanes[v] = new Vector2(data.WaterLanes[v * 2], data.WaterLanes[v * 2 + 1]);
            parts[v] = new Vector2(data.WaterInfo[v * 4], data.WaterInfo[v * 4 + 1]);
            info[v] = new Color(data.WaterInfo[v * 4 + 2], data.WaterInfo[v * 4 + 3], 0);
        }
        return new(vertices, normals, parts, data.WaterIndices, lanes, info);
    }

    /// <summary>A chunk's puffs (a waterfall's mist, a spring's bubbles or mist): each puff's centre as its four vertices,
    /// the corner in UV, (size, rise) in UV2 and (phase, density) in COLOR; the shader shapes and moves each puff.</summary>
    private static SurfaceData? PreparePuffs(PuffMeshData? data)
    {
        if (data == null || data.Indices.Length == 0) return null;
        int n = data.VertexCount;
        var vertices = new Vector3[n];
        var normals = new Vector3[n];
        var corners = new Vector2[n];
        var shape = new Vector2[n];
        var info = new Color[n];
        for (int v = 0; v < n; v++)
        {
            vertices[v] = new Vector3(data.Positions[v * 3], data.Positions[v * 3 + 1], data.Positions[v * 3 + 2]);
            normals[v] = Vector3.Up;
            corners[v] = new Vector2(data.Corners[v * 2], data.Corners[v * 2 + 1]);
            shape[v] = new Vector2(data.Info[v * 4], data.Info[v * 4 + 2]);
            info[v] = new Color(data.Info[v * 4 + 1], data.Info[v * 4 + 3], 0);
        }
        return new(vertices, normals, shape, data.Indices, corners, info);
    }

    /// <summary>The mesher winds triangles counter-clockwise seen from above; Godot's front faces are clockwise.</summary>
    private static int[] FrontFaces(int[] indices, Func<int, bool> keep)
    {
        var result = new List<int>(indices.Length);
        for (int t = 0; t < indices.Length; t += 3)
        {
            if (!keep(t)) continue;
            result.Add(indices[t]); result.Add(indices[t + 2]); result.Add(indices[t + 1]);
        }
        return result.ToArray();
    }

    private static ArrayMesh? Build(SurfaceData? data, Material material, UploadTimings? timings)
    {
        if (data == null || data.Indices.Length == 0) return null;
        long start = timings != null ? Stopwatch.GetTimestamp() : 0;
        var arrays = Arrays(data);
        if (timings != null)
        {
            timings.PackMs += Stopwatch.GetElapsedTime(start).TotalMilliseconds;
            start = Stopwatch.GetTimestamp();
        }
        var mesh = new ArrayMesh();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays, flags: Format(data));
        mesh.SurfaceSetMaterial(0, material);
        if (timings != null) timings.SurfaceMs += Stopwatch.GetElapsedTime(start).TotalMilliseconds;
        return mesh;
    }

    /// <summary>Another surface on a built mesh, with its own material.</summary>
    private static void AddSurface(ArrayMesh mesh, SurfaceData data, Material material)
    {
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, Arrays(data), flags: Format(data));
        mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, material);
    }

    private static Godot.Collections.Array Arrays(SurfaceData data)
    {
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = data.Vertices;
        arrays[(int)Mesh.ArrayType.Normal] = data.Normals;
        if (data.Uv != null) arrays[(int)Mesh.ArrayType.TexUV] = data.Uv;
        arrays[(int)Mesh.ArrayType.TexUV2] = data.Uv2;
        if (data.Colors != null) arrays[(int)Mesh.ArrayType.Color] = data.Colors;
        if (data.Custom0 != null) arrays[(int)Mesh.ArrayType.Custom0] = data.Custom0;
        if (data.Custom1 != null) arrays[(int)Mesh.ArrayType.Custom1] = data.Custom1;
        arrays[(int)Mesh.ArrayType.Index] = data.Indices;
        return arrays;
    }

    /// <summary>The format flags a surface needs beyond its arrays: the custom arrays' own formats.</summary>
    private static Mesh.ArrayFormat Format(SurfaceData data)
    {
        long flags = 0;
        if (data.Custom0 != null)
            flags |= (long)(data.Custom0Width switch
            {
                4 => Mesh.ArrayCustomFormat.RgbaFloat,
                3 => Mesh.ArrayCustomFormat.RgbFloat,
                2 => Mesh.ArrayCustomFormat.RgFloat,
                _ => Mesh.ArrayCustomFormat.RFloat,
            }) << (int)Mesh.ArrayFormat.FormatCustom0Shift;
        if (data.Custom1 != null)
            flags |= (long)(data.Custom1Width == 2 ? Mesh.ArrayCustomFormat.RgFloat : Mesh.ArrayCustomFormat.RFloat)
                << (int)Mesh.ArrayFormat.FormatCustom1Shift;
        return (Mesh.ArrayFormat)flags;
    }
}
