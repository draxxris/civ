using Ariel.Game;
using Godot;
using Schema = Ariel.Content.Schema;

namespace Ariel.Client;

/// <summary>
/// The minimap with its view and layer controls: a small frame above the end-turn button, or a large one over the middle
/// of the screen (M). It reads the session and moves the camera through <see cref="IMapCamera"/>; what it shows is
/// remembered between launches.
/// </summary>
internal sealed partial class MinimapPanel : Control
{
    /// <summary>The small frame's outer width, for panels that keep clear of it.</summary>
    public const int FrameWidth = SmallWidth + 2 * FrameMargin;
    private const int SmallWidth = 300, SmallHeight = 180, FrameMargin = 6;
    private const int LargeWidth = 1000;
    /// <summary>Space the large frame leaves for the top bar and its own controls.</summary>
    private const int LargeReserved = (int)GameUi.TopBarHeight + 100;

    private readonly GameSession _session;
    private readonly ClientSettings _settings;
    private readonly MinimapModel _model = new();
    private readonly MinimapPings _pings = new();
    private readonly List<int> _news = [];
    private readonly MinimapSurface _surface;
    private readonly PanelContainer _frame = Ui.Panel(margin: FrameMargin);
    private readonly ResourcePicker _picker = new() { Visible = false };
    private readonly OptionButton _view = new() { FocusMode = FocusModeEnum.None };
    private readonly Button _resource;
    private readonly Button _size;
    private readonly List<(Button Button, Func<MinimapOptions, bool> Read)> _layers = [];
    private MinimapOptions _options;
    private bool _large;
    private bool _stale = true;
    private Simulation? _shownSim;
    private int _shownWorldRevision = -1;
    private int _shownRevision = -1;
    private Vector2 _shownViewSize;

    public MinimapPanel(GameSession session, IMapCamera camera, ClientSettings settings)
    {
        _session = session;
        _settings = settings;
        _options = settings.Minimap;
        _surface = new MinimapSurface(session, camera, _model);
        SetAnchorsAndOffsetsPreset(LayoutPreset.FullRect);
        MouseFilter = MouseFilterEnum.Ignore;

        var column = Ui.VBox(4);
        column.AddChild(_surface);
        var top = Ui.HBox(4);
        foreach (var view in Enum.GetValues<MinimapView>()) _view.AddItem(view.ToString(), (int)view);
        _view.AddThemeFontSizeOverride("font_size", 13);
        _view.ItemSelected += index => Change(_options with { View = (MinimapView)_view.GetItemId((int)index) });
        _view.TooltipText = "What colours the map";
        top.AddChild(_view);
        _resource = Ui.Button("", TogglePicker, "Mark one resource", size: 13);
        _resource.SizeFlagsHorizontal = SizeFlags.ExpandFill;
        _resource.ClipText = true;
        top.AddChild(_resource);
        _size = Ui.Button("", ToggleLarge, "Large map (M)", size: 13);
        top.AddChild(_size);
        column.AddChild(top);

        var layers = Ui.HBox(1);
        Layer(layers, "Cities", "Known cities; a star marks a capital", o => o.Cities, (o, on) => o with { Cities = on });
        Layer(layers, "Military", "Fighting units in sight, as dots", o => o.Military, (o, on) => o with { Military = on });
        Layer(layers, "Civilian", "Other units in sight, as rings", o => o.Civilian, (o, on) => o with { Civilian = on });
        Layer(layers, "Borders", "Cultural borders", o => o.Borders, (o, on) => o with { Borders = on });
        Layer(layers, "Routes", "Roads, railroads and other routes", o => o.Routes, (o, on) => o with { Routes = on });
        column.AddChild(layers);

        _frame.CustomMinimumSize = new Vector2(FrameWidth, 0);
        _frame.AddChild(column);
        AddChild(_frame);
        AddChild(_picker);
        _picker.Picked += id => Change(_options with { Resource = id });
        ShowOptions();
    }

    public bool Large => _large;

    public void ToggleLarge()
    {
        if (_session.City != null) return;
        _large = !_large;
        _stale = true;
        ShowOptions();
    }

    public void TogglePicker()
    {
        if (_picker.Visible) _picker.Visible = false;
        else _picker.Open(MinimapResources.List(_session, _model), _options.Resource);
    }

    /// <summary>Closes the resource list, else the large map. False when neither was open.</summary>
    public bool CloseOverlay()
    {
        if (_picker.Visible) { _picker.Visible = false; return true; }
        if (!_large) return false;
        ToggleLarge();
        return true;
    }

    /// <summary>Capture aid: show these options without remembering them.</summary>
    public void SetOptions(MinimapOptions options)
    {
        _options = options;
        _stale = true;
        ShowOptions();
    }

    /// <summary>Runs every frame: redraws what changed and allocates nothing when nothing did.</summary>
    public void Refresh(double delta)
    {
        Visible = _session.City == null;
        if (!Visible) { _picker.Visible = false; return; }
        bool world = !ReferenceEquals(_shownSim, _session.Sim) || _shownWorldRevision != _session.WorldRevision;
        var viewSize = GetViewport().GetVisibleRect().Size;
        if (world)
        {
            long start = System.Diagnostics.Stopwatch.GetTimestamp();
            if (!ReferenceEquals(_shownSim, _session.Sim)) _surface.ClearPings();
            _shownSim = _session.Sim;
            _shownWorldRevision = _session.WorldRevision;
            _model.Update(_session);
            _news.Clear();
            _pings.Collect(_session, _model, _news);
            foreach (var tile in _news) _surface.Ping(tile);
            if (_picker.Visible) _picker.Show(MinimapResources.List(_session, _model), _options.Resource);
            _stale = true;
            if (MapRenderer.LogTimings)
                GD.Print($"minimap model: {System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalMilliseconds:F2} ms");
        }
        if (_stale || (_large && viewSize != _shownViewSize))
        {
            long start = System.Diagnostics.Stopwatch.GetTimestamp();
            _surface.Fit(_model.Map, _large
                ? new Vector2I(Math.Min((int)viewSize.X - 40, LargeWidth), Math.Max(SmallHeight, (int)viewSize.Y - LargeReserved))
                : new Vector2I(SmallWidth, SmallHeight), _large);
            _surface.Repaint(_options);
            _stale = false;
            if (MapRenderer.LogTimings)
                GD.Print($"minimap paint: {System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalMilliseconds:F2} ms");
        }
        _shownViewSize = viewSize;
        if (_shownRevision != _session.Revision)
        {
            _shownRevision = _session.Revision;
            _surface.RedrawSelection();
        }
        _surface.Tick(delta);
        Place(viewSize);
    }

    private void Place(Vector2 view)
    {
        var size = _frame.GetCombinedMinimumSize();
        if (_frame.Size != size) _frame.Size = size;
        var at = _large
            ? new Vector2((view.X - size.X) / 2, GameUi.TopBarHeight + (view.Y - GameUi.TopBarHeight - size.Y) / 2)
            : new Vector2(view.X - size.X - 12, view.Y - size.Y - 68);
        at = at.Round();
        if (_frame.Position != at) _frame.Position = at;
        if (!_picker.Visible) return;
        var list = _picker.GetCombinedMinimumSize();
        if (_picker.Size != list) _picker.Size = list;
        // Beside the small map; over the large one's right edge.
        var beside = _large
            ? new Vector2(at.X + size.X - list.X - 8, at.Y + size.Y - list.Y - 70)
            : new Vector2(at.X - list.X - 4, at.Y + size.Y - list.Y);
        if (_picker.Position != beside) _picker.Position = beside;
    }

    private void Layer(Control row, string text, string tooltip, Func<MinimapOptions, bool> read,
        Func<MinimapOptions, bool, MinimapOptions> write)
    {
        var button = new Button { Text = text, ToggleMode = true, TooltipText = tooltip, FocusMode = FocusModeEnum.None,
            SizeFlagsHorizontal = SizeFlags.ExpandFill };
        button.AddThemeFontSizeOverride("font_size", 11);
        button.Toggled += on => Change(write(_options, on));
        _layers.Add((button, read));
        row.AddChild(button);
    }

    private void Change(MinimapOptions options)
    {
        if (options == _options) return;
        _options = options;
        _stale = true;
        ShowOptions();
        _settings.RememberMinimap(options);
    }

    private void ShowOptions()
    {
        _view.Select(_view.GetItemIndex((int)_options.View));
        foreach (var (button, read) in _layers) button.SetPressedNoSignal(read(_options));
        var name = _options.Resource is { } id && _session.Sim.Content.TryGet<Schema.BonusDef>(id, out var bonus) ? bonus.Name : null;
        Ui.Set(_resource, name ?? "Resources");
        Ui.Set(_size, _large ? "Small" : "Large");
    }
}
