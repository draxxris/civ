using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>
/// The map picture from <see cref="MinimapRaster"/>, with the camera's view outlined over it. The picture hangs on a node
/// that slides to scroll a wrapping map, so moving the camera redraws only the outline.
/// Left click or drag sends the camera there; right click orders the selected unit there.
/// </summary>
internal sealed partial class MinimapSurface : Control
{
    private const double PingSeconds = 3;

    private sealed partial class Layer : Node2D
    {
        public Action<CanvasItem>? Paint;
        public override void _Draw() => Paint?.Invoke(this);
    }

    private readonly GameSession _session;
    private readonly IMapCamera _camera;
    private readonly MinimapModel _model;
    private readonly MinimapRaster _raster = new();
    private readonly Layer _content = new();
    private readonly Layer _overlay = new();
    private readonly List<(int Tile, double Left)> _pings = [];
    private readonly Vector2[] _footprint = new Vector2[4];
    private MinimapGeometry? _geometry;
    private MinimapOptions _options = new();
    private Image? _image;
    private ImageTexture? _texture;
    private byte[] _pixels = [];
    private float _markerScale = 1;
    private (CameraRig.Pose Pose, Vector2 View) _shownView;
    private bool _dragging;

    public MinimapSurface(GameSession session, IMapCamera camera, MinimapModel model)
    {
        _session = session; _camera = camera; _model = model;
        ClipContents = true;
        SizeFlagsHorizontal = SizeFlags.ShrinkCenter;
        _content.Paint = PaintContent;
        _overlay.Paint = PaintOverlay;
        AddChild(_content);
        AddChild(_overlay);
    }

    /// <summary>Fit the map into a box. Cheap when neither the map nor the box changed.</summary>
    public void Fit(MapSpec map, Vector2I box, bool large)
    {
        _markerScale = large ? 1.8f : 1;
        int samples = large ? 1 : 2;
        if (_geometry is { } g && g.Map == map && _box == box && g.Samples == samples) return;
        _box = box;
        _geometry = new MinimapGeometry(map, box.X, box.Y, samples);
        _pixels = new byte[_geometry.Tiles.Length * 4];
        _image = null;
        CustomMinimumSize = new Vector2(_geometry.Width, _geometry.Height);
    }

    private Vector2I _box;

    /// <summary>Repaint after the model or the options changed. Call <see cref="Fit"/> first.</summary>
    public void Repaint(MinimapOptions options)
    {
        if (_geometry is not { } geometry) return;
        _options = options;
        _raster.Paint(_model, options, geometry, _pixels, _markerScale);
        if (_image is null)
        {
            _image = Image.CreateFromData(geometry.PixelWidth, geometry.PixelHeight, false, Image.Format.Rgba8, _pixels);
            _texture = ImageTexture.CreateFromImage(_image);
        }
        else
        {
            _image.SetData(geometry.PixelWidth, geometry.PixelHeight, false, Image.Format.Rgba8, _pixels);
            _texture!.Update(_image);
        }
        _content.QueueRedraw();
        _overlay.QueueRedraw();
    }

    public void Ping(int tile)
    {
        _pings.Add((tile, PingSeconds));
        _overlay.QueueRedraw();
    }

    public void ClearPings() => _pings.Clear();

    public void RedrawSelection() => _overlay.QueueRedraw();

    /// <summary>Follow the camera and run down the pings; allocates nothing while neither moves.</summary>
    public void Tick(double delta)
    {
        if (_geometry is not { } geometry) return;
        var view = (_camera.CurrentPose, GetViewport().GetVisibleRect().Size);
        if (view != _shownView)
        {
            _shownView = view;
            // Dragging holds the picture still: scrolling it under the pointer would run away from it.
            if (!_dragging) _content.Position = new Vector2(-(float)Math.Round(geometry.ScrollFor(view.CurrentPose.Focus.X)), 0);
            _overlay.QueueRedraw();
        }
        if (_pings.Count == 0) return;
        for (int i = _pings.Count - 1; i >= 0; i--)
        {
            double left = _pings[i].Left - delta;
            if (left <= 0) _pings.RemoveAt(i);
            else _pings[i] = (_pings[i].Tile, left);
        }
        _overlay.QueueRedraw();
    }

    // --- drawing -----------------------------------------------------------------------------------

    private Vector2 CentreOf(int tile)
    {
        var (x, y) = _geometry!.CentreOf(tile);
        return new Vector2((float)x, (float)y) / _geometry.Samples;
    }

    private void PaintContent(CanvasItem canvas)
    {
        if (_geometry is not { } geometry || _texture is null) return;
        var size = new Vector2(geometry.Width, geometry.Height);
        // A wrapping map is drawn twice side by side.
        int copies = geometry.Map.Wrap ? 2 : 1;
        for (int copy = 0; copy < copies; copy++)
            canvas.DrawTextureRect(_texture, new Rect2(new Vector2(copy * size.X, 0), size), false);
    }

    private void PaintOverlay(CanvasItem canvas)
    {
        if (_geometry is not { } geometry) return;
        float scroll = -_content.Position.X;
        float OnScreen(float x) => geometry.Map.Wrap ? (float)geometry.Wrapped(x - scroll) : x - scroll;

        if (_session.Unit is { } unit && _session.Sim.State.Grid.TryTile(unit.Position, out var selected))
        {
            var at = CentreOf(selected.Value);
            canvas.DrawArc(new Vector2(OnScreen(at.X), at.Y), 5 * _markerScale, 0, Mathf.Tau, 16, Colors.White, 1.5f);
        }
        foreach (var (tile, left) in _pings)
        {
            var at = CentreOf(tile);
            float beat = (float)(left % 0.75 / 0.75);
            canvas.DrawArc(new Vector2(OnScreen(at.X), at.Y), (3 + 9 * (1 - beat)) * _markerScale, 0, Mathf.Tau, 20,
                new Color(1f, 0.95f, 0.4f, beat), 2);
        }

        _camera.GroundFootprint(_footprint);
        var focus = _camera.CurrentPose.Focus;
        var (focusX, _) = geometry.FromWorld(focus.X, focus.Z);
        // The outline is laid out around the focus, so it stays in one piece; where it crosses the seam of a wrapping
        // map a second copy shows the other part.
        float shift = OnScreen((float)focusX) - (float)((focus.X + Math.Sqrt(3) / 2) * geometry.ScaleX);
        var points = new Vector2[5];
        for (int i = 0; i < 4; i++)
        {
            var corner = _footprint[i];
            points[i] = new Vector2((float)((corner.X + Math.Sqrt(3) / 2) * geometry.ScaleX) + shift, (float)((corner.Y + 1) * geometry.ScaleY));
        }
        points[4] = points[0];
        for (int copy = geometry.Map.Wrap ? -1 : 0; copy <= (geometry.Map.Wrap ? 1 : 0); copy++)
        {
            canvas.DrawSetTransform(new Vector2(copy * geometry.Width, 0));
            canvas.DrawPolyline(points, new Color(0, 0, 0, 0.8f), 3);
            canvas.DrawPolyline(points, Colors.White, 1);
        }
        canvas.DrawSetTransform(Vector2.Zero);
    }

    // --- input -------------------------------------------------------------------------------------

    private (double X, double Z) WorldAt(Vector2 local) => _geometry!.ToWorld(local.X - _content.Position.X, local.Y);

    private void Jump(Vector2 local)
    {
        var (x, z) = WorldAt(local);
        _camera.FocusOn(new Vector3((float)x, 0, (float)z));
    }

    public override void _GuiInput(InputEvent e)
    {
        if (_geometry is null) return;
        switch (e)
        {
            case InputEventMouseButton { ButtonIndex: MouseButton.Left } button:
                _dragging = button.Pressed;
                if (button.Pressed) Jump(button.Position);
                else _shownView = default; // Scroll to wherever the drag left the camera.
                break;
            case InputEventMouseButton { ButtonIndex: MouseButton.Right, Pressed: true } button:
                var (x, z) = WorldAt(button.Position);
                if (_session.Pick(x, z) is { } hex) _session.RightClick(hex);
                break;
            case InputEventMouseMotion motion when _dragging:
                Jump(motion.Position);
                break;
            default: return;
        }
        AcceptEvent();
    }

    public override string _GetTooltip(Vector2 atPosition)
    {
        if (_geometry is not { } geometry || !_options.Cities) return "";
        var picture = atPosition - _content.Position;
        if (geometry.Map.Wrap) picture.X = (float)geometry.Wrapped(picture.X);
        float best = 7 * _markerScale;
        MinimapCity? near = null;
        foreach (var city in _model.Cities)
        {
            float distance = CentreOf(city.Tile).DistanceTo(picture);
            if (distance < best) (best, near) = (distance, city);
        }
        if (near is not { } found) return "";
        var owner = _session.Sim.State.PlayerById(found.Owner).Name;
        return $"{found.Name} (size {found.Population}){(found.Capital ? ", capital" : "")}\n{owner}";
    }
}
