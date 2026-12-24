using Godot;
using Ariel.Client.Terrain;

namespace Ariel.Client;

/// <summary>Three copies of one mesh, one world-width apart, so the east-west seam of a wrapping map never shows a gap.</summary>
internal sealed partial class WrapMesh : Node3D
{
    private readonly MeshInstance3D[] _copies = new MeshInstance3D[3];

    public WrapMesh(float period)
    {
        for (int i = 0; i < 3; i++)
        {
            _copies[i] = new MeshInstance3D { Position = new Vector3((i - 1) * period, 0, 0), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off };
            AddChild(_copies[i]);
        }
    }

    /// <summary>Makes every copy cast the sun's shadow (<see cref="SunShadows.MakeCaster"/>).</summary>
    public WrapMesh CastingSunShadow()
    {
        foreach (var copy in _copies) SunShadows.MakeCaster(copy);
        return this;
    }

    /// <summary>Triangles in the current mesh (one world copy).</summary>
    public int Triangles { get; private set; }

    public Mesh? Mesh
    {
        set
        {
            foreach (var copy in _copies) copy.Mesh = value;
            Triangles = value is ArrayMesh { } m && m.GetSurfaceCount() > 0 ? m.SurfaceGetArrayIndexLen(0) / 3 : 0;
        }
    }
}

/// <summary>
/// Draws the map: the 3D terrain and water (<see cref="TerrainRenderer"/>, which also shades fog, borders, rivers, hover and
/// the city-screen overlay), feature marks, routes (draped ribbons plus 3D decks and masts) and icons as baked meshes
/// (rebuilt when the simulation changes), plus a cheap token layer for cities and units.
/// </summary>
internal sealed partial class MapRenderer : Node3D
{
    public const float YRelief = 0.012f, YIcons = 0.036f, YOverlay = 0.048f, YTokens = 0.06f, YPath = 0.075f;

    private readonly GameSession _session;
    private readonly IconCache _icons;
    private readonly IconAtlas _atlas;
    private readonly WrapMesh _land, _roads, _routeGround, _routeParts, _landIcons, _mapYields, _cityYields, _tokens, _tokenIcons, _selection, _path, _destination;
    private readonly TerrainRenderer _terrain;
    private readonly StandardMaterial3D _opaque, _landIconMaterial, _tokenIconMaterial, _tokenMaterial, _yieldIconMaterial;
    private readonly ShaderMaterial _pathMaterial, _selectionMaterial, _destinationMaterial;
    private readonly List<(Label3D Label, Vector3 Base)> _labels = new();
    private readonly List<Label3D> _labelPool = new();
    private readonly List<CityNameplate> _plates = new();
    private readonly Dictionary<int, CityNameplate> _stalePlates = new();
    private readonly ModelCache _models;
    private readonly SeaEffects _sea;
    private readonly ImprovementRenderer _improvements;
    private readonly CityRenderer _cities;
    private int _worldRevision = -1, _revision = -1, _yieldRevision = -1;
    private MapOverlays? _shownOverlays;
    private float? _wrappedFocusX;

    /// <summary>Print rebuild timings during captures or with --trace-performance.</summary>
    public static bool LogTimings { get; set; }

    /// <summary>Capture aid: draw no units, cities or labels, only the world.</summary>
    public bool Clean { get; set; }

    /// <summary>Triangles per baked layer and in all terrain chunks (one world copy each).</summary>
    public Dictionary<string, int> TriangleCounts() => new()
    {
        ["terrain"] = RenderStats.TerrainTriangles.Values.Sum(), ["land_marks_roads"] = _land.Triangles + _roads.Triangles, ["roads"] = _roads.Triangles,
        ["route_parts"] = _routeParts.Triangles,
        ["land_icons"] = _landIcons.Triangles, ["improvements"] = _improvements.Triangles,
        ["improvement_ground"] = _improvements.DecalTriangles,
        ["improvement_covers"] = _improvements.CoverTriangles, ["crops"] = _improvements.CropTriangles,
        ["city_buildings"] = _cities.Triangles, ["city_ground"] = _cities.GroundTriangles,
        ["tokens"] = _tokens.Triangles + _tokenIcons.Triangles,
    };

    public TerrainRenderer Terrain => _terrain;

    public float Period { get; }
    public float MapDepth => 1.5f * (_session.Sim.State.Map.Height - 1);

    private readonly ISoundBoard _sounds;

    public MapRenderer(GameSession session, IconCache icons, ViewAssets assets, ISoundBoard sounds)
    {
        _session = session;
        _sounds = sounds;
        _icons = icons;
        _atlas = new IconAtlas(icons);
        _models = new ModelCache(icons.Catalog);
        _sea = new SeaEffects { Water = GroundAt };
        Period = (float)session.WrapPeriod;
        _opaque = Material(null, false, 0);
        _landIconMaterial = Material(_atlas.Texture, true, DrawOrder.LandIcons);
        _tokenMaterial = Material(null, true, DrawOrder.Tokens);
        _tokenIconMaterial = Material(_atlas.Texture, true, DrawOrder.TokenIcons);
        // Yield icons, on the map's overlay and the city screen's work tiles, read over trees, resource models and units.
        _yieldIconMaterial = Material(_atlas.Texture, true, DrawOrder.Labels);
        _yieldIconMaterial.NoDepthTest = true;
        _pathMaterial = new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/path.gdshader"), RenderPriority = DrawOrder.Path };
        _selectionMaterial = new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/selection.gdshader"), RenderPriority = DrawOrder.Selection };
        _destinationMaterial = new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/destination.gdshader"), RenderPriority = DrawOrder.Destination };
        _improvements = new ImprovementRenderer(icons.Catalog, Period > 0 ? [-Period, 0f, Period] : [0f], GroundAt, DrawnAt, assets.CloudNoise);
        _workedGround = new WorkedGround(_improvements);
        _terrain = new TerrainRenderer(session, icons.Catalog, assets, _improvements.ClearsTile, _improvements.ReachOf,
            _improvements.ClearingOf, _improvements.ClearDiscOf, _improvements.StanceOf, _improvements.CropOf);
        _cities = new CityRenderer(Period > 0 ? [-Period, 0f, Period] : [0f], GroundAt, DrawnGroundAt);
        AddChild(_terrain);
        AddChild(_improvements);
        AddChild(_cities);
        AddChild(_sea);
        _land = Layer();
        _roads = Layer();
        // Sand about the supports' feet: flat on the ground, so it shades nothing.
        _routeGround = Layer();
        // Decks, columns and bridges stand over the ground, so they shade it.
        _routeParts = Layer().CastingSunShadow();
        _landIcons = Layer();
        _mapYields = Layer();
        _cityYields = Layer();
        _tokens = Layer();
        _tokenIcons = Layer();
        _selection = Layer();
        _path = Layer();
        _destination = Layer();
        _sun = new DirectionalLight3D
        {
            RotationDegrees = SunRotationDegrees, LightEnergy = (float)Sun.FlatEnergy * SceneLighting.SunBoost,
            LightColor = SceneLighting.SunColour,
        };
        SunShadows.Configure(_sun, ShadowQuality.High, 18f);
        AddChild(_sun);
    }

    private readonly DirectionalLight3D _sun;

    /// <summary>Fits the sun's shadow range to the camera's distance from its focus (<see cref="SunShadows.Fit"/>).</summary>
    public void FitShadows(float cameraDistance) => SunShadows.Fit(_sun, cameraDistance);

    /// <summary>Switches and sizes the sun's shadows for a quality preference, live.</summary>
    public void SetShadows(ShadowQuality quality, float cameraDistance) => SunShadows.Configure(_sun, quality, cameraDistance);

    /// <summary>The sun's rotation, in degrees (<see cref="Sun"/>).</summary>
    public static readonly Vector3 SunRotationDegrees = new(-(float)Sun.ElevationDegrees, (float)Sun.YawDegrees, 0);

    /// <summary>The unit direction toward the sun, for the shaders' <c>sun_direction</c>.</summary>
    public static Vector3 SunToward => new((float)Sun.Toward.X, (float)Sun.Toward.Y, (float)Sun.Toward.Z);

    /// <summary>The way the sun's light travels.</summary>
    public static Vector3 SunDirection =>
        Basis.FromEuler(SunRotationDegrees * (MathF.PI / 180)) * Vector3.Forward;

    private WrapMesh Layer()
    {
        var layer = new WrapMesh(Period);
        AddChild(layer);
        return layer;
    }

    private static StandardMaterial3D Material(Texture2D? texture, bool transparent, int priority) => new()
    {
        RenderPriority = priority,
        ShadingMode = BaseMaterial3D.ShadingModeEnum.Unshaded, VertexColorUseAsAlbedo = true, AlbedoTexture = texture,
        Transparency = transparent ? BaseMaterial3D.TransparencyEnum.Alpha : BaseMaterial3D.TransparencyEnum.Disabled,
        CullMode = BaseMaterial3D.CullModeEnum.Disabled, TextureFilter = BaseMaterial3D.TextureFilterEnum.Linear,
    };

    /// <summary>The same field used by the rendered chunks, including local fog knowledge.</summary>
    public TerrainField TerrainField => _terrain.Field;

    public float GroundAt(float x, float z) => (float)TerrainField.SurfaceHeightAt(x, z);

    /// <summary>The higher of <see cref="GroundAt"/> and the terrain as drawn (<see cref="TerrainRenderer.Drawn"/>), for
    /// ground draped over the terrain: in a hollow the drawn lattice rises above the field and would show through.</summary>
    public float DrawnGroundAt(float x, float z) =>
        _terrain.Drawn is { } drawn ? Mathf.Max(GroundAt(x, z), (float)drawn.Sample(x, z).Height) : GroundAt(x, z);

    /// <summary>The terrain exactly as drawn (<see cref="TerrainRenderer.Drawn"/>), or <see cref="GroundAt"/> before it is
    /// built: for meshes bent over the ground vertex by vertex, which must neither float over its facets on a brow nor
    /// let its lattice show through in a hollow.</summary>
    public float DrawnAt(float x, float z) =>
        _terrain.Drawn is { } drawn ? (float)drawn.Sample(x, z).Height : GroundAt(x, z);

    /// <summary>A tile centre seated on the visible surface, plus a clearance offset.</summary>
    public Vector3 WorldOf(Hex hex, float yOffset = 0)
    {
        var p = PositionOf(hex, yOffset);
        p.Y += GroundAt(p.X, p.Z);
        return p;
    }

    /// <summary>Flat map coordinates for camera focus and input to a draped mesh.</summary>
    public static Vector3 PositionOf(Hex hex, float y = 0)
    {
        var (x, z) = hex.ToPixel(1);
        return new Vector3((float)x, y, (float)z);
    }

    /// <summary>Rebuild whatever the session changed since the last call.</summary>
    public void Refresh()
    {
        bool world = _worldRevision != _session.WorldRevision;
        // Runs every frame: read the timestamp counter instead of allocating a Stopwatch.
        long start = System.Diagnostics.Stopwatch.GetTimestamp();
        // Heights must be current before seating tokens, marks or a newly queued battle.
        _terrain.RefreshWorld();
        double terrain = Elapsed(start);
        DrainPlayback();
        StartNextBattle();
        bool dynamic = world || _revision != _session.Revision;
        if (world) { BuildLand(); _worldRevision = _session.WorldRevision; }
        RefreshMapOverlays();
        double land = Elapsed(start) - terrain;
        if (dynamic) { BuildDynamic(); _revision = _session.Revision; }
        double tokens = Elapsed(start) - terrain - land;
        // BuildOverlay writes marks after the height refresh. Upload only the finished overlay.
        if (dynamic) _terrain.RefreshOverlay();
        double overlay = Elapsed(start) - terrain - land - tokens;
        if (LogTimings && dynamic) GD.Print($"map refresh: land {land:F2} ms, tokens {tokens:F2} ms, terrain {terrain:F2} ms, overlay {overlay:F2} ms");
    }

    private static double Elapsed(long start) =>
        System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalMilliseconds;

    private void RefreshMapOverlays()
    {
        var overlays = _session.Overlays;
        if (_shownOverlays != overlays)
        {
            _terrain.SetMapOverlays(overlays);
            _shownOverlays = overlays;
        }
        // The city screen draws its own work tiles' yields (worked or not); the map's would draw a second stack on them.
        _mapYields.Visible = overlays.Yields && _session.City == null;
        if (!_mapYields.Visible || _yieldRevision == _session.WorldRevision) return;
        BuildMapYields();
        _yieldRevision = _session.WorldRevision;
    }

    private void BuildDynamic()
    {
        _wrappedFocusX = null;
        foreach (var (label, _) in _labels) label.Visible = false;
        _labels.Clear();
        // Keep plates whose content is unchanged: recreating them rebuilds their meshes and labels for nothing. They are
        // filed by city, so looking one up never scans the previous refresh's plates.
        _stalePlates.Clear();
        foreach (var plate in _plates) _stalePlates[plate.CityId] = plate;
        _plates.Clear();
        if (!Clean) BuildTokens();
        foreach (var plate in _stalePlates.Values) plate.QueueFree();
        _stalePlates.Clear();
        BuildOverlay();
        _atlas.Flush();
    }

    /// <summary>Keep each label on the world copy nearest the camera so text never sits a map-width away.</summary>
    public void WrapLabels(float focusX)
    {
        // Battles and walks move anchors between refreshes; stationary actors only need wrapping after a camera move or rebuild.
        if (_wrappedFocusX == focusX && !Replaying) return;
        _wrappedFocusX = focusX;
        PlaceActors(focusX);
        if (Period <= 0) return;
        foreach (var plate in _plates)
            plate.Position = plate.Anchor + new Vector3(Mathf.Round((focusX - plate.Anchor.X) / Period) * Period, 0, 0);
        foreach (var (label, basePos) in _labels)
            label.Position = basePos + new Vector3(Mathf.Round((focusX - basePos.X) / Period) * Period, 0, 0);
    }

    private Label3D AddLabel(string text, Vector3 position, int size, Color color)
    {
        var label = _labels.Count < _labelPool.Count ? _labelPool[_labels.Count] : NewLabel();
        label.Text = text; label.FontSize = size; label.Modulate = color; label.Visible = true;
        _labels.Add((label, position));
        label.Position = position;
        return label;
    }

    private Label3D NewLabel()
    {
        var label = new Label3D
        {
            Billboard = BaseMaterial3D.BillboardModeEnum.Enabled, NoDepthTest = true, PixelSize = 0.0009f, OutlineSize = 10,
            OutlineModulate = new Color(0, 0, 0, 0.9f), FixedSize = true, RenderPriority = DrawOrder.Labels,
        };
        AddChild(label);
        _labelPool.Add(label);
        return label;
    }

    /// <summary>Outline the hovered tile in the terrain shader.</summary>
    public void ShowHover(Hex? hex) => _terrain.SetHover(hex);
}
