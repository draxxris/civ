using Godot;

namespace Ariel.Client;

/// <summary>
/// One production-queue entry drawn as a single line whose progress bar is the row's own fill. The entry being built
/// (the first) is taller and shows its progress figures on a second line. Each row reorders by dragging it onto
/// another row; a click (left or right) asks <see cref="OpenMenu"/> for the same moves as menu items, so a player who
/// cannot drag loses nothing. The remove cross appears only while the pointer is over the row.
/// <para>Rows belong to positions, not entries: the city screen rewrites them in place on every refresh, so each one
/// carries the <see cref="OrderId"/> it currently shows and every action names that order, never the row.</para>
/// </summary>
internal sealed partial class QueueRowView : PanelContainer
{
    private const int CurrentHeight = 40, RowHeight = 28, CurrentIcon = 34, Icon = 22;
    private const string PayloadKey = "ariel_queue_order";

    private readonly QueueDropMarker _marker;
    // A progress bar shrinks to its own height by default; the row's fill has to take the whole row.
    private readonly ProgressBar _fill = new() { ShowPercentage = false, MouseFilter = MouseFilterEnum.Ignore, SizeFlagsVertical = SizeFlags.Fill };
    private readonly TextureRect _icon = Ui.Icon(null, Icon);
    private readonly Label _handle = Ui.Text("⋮", 14, Ui.Dim, wrap: false);
    private readonly Label _title = Outlined(13, BrassSkin.Text, clip: true), _detail = Outlined(11, Ui.Dim, clip: true);
    private readonly Label _turns = Outlined(12, BrassSkin.Text, clip: false);
    private readonly Button _remove;
    private readonly ColorRect _dropBefore = DropLine(top: true), _dropAfter = DropLine(top: false);
    private bool _dragged;

    public int CityId { get; private set; }
    public int OrderId { get; private set; }
    public int Index { get; private set; }
    /// <summary>A puppet's queue is the governor's: no drag, no menu, no remove.</summary>
    public bool Locked { get; private set; }

    /// <summary>Moves the order to a queue position: (order id, target index).</summary>
    public Action<int, int>? MoveTo;
    /// <summary>Removes the order with this id.</summary>
    public Action<int>? Remove;
    /// <summary>Opens the row's menu at a screen position.</summary>
    public Action<QueueRowView, Vector2>? OpenMenu;

    public QueueRowView(QueueDropMarker marker)
    {
        _marker = marker;
        Theme = Ui.Theme;
        SizeFlagsHorizontal = SizeFlags.ExpandFill;
        MouseDefaultCursorShape = CursorShape.PointingHand;
        TooltipText = "Drag to reorder, or click for options";
        AddThemeStyleboxOverride("panel", new StyleBoxEmpty());
        _fill.AddThemeStyleboxOverride("fill", BrassSkin.BarFill(Ui.Accent));
        AddChild(_fill);

        _remove = Ui.Button("✕", () => { if (!Locked) Remove?.Invoke(OrderId); }, "Remove", size: 11);
        _remove.Flat = true;
        _remove.CustomMinimumSize = new Vector2(20, 0);
        _remove.MouseExited += ShowRemoveIfHovered;
        _handle.SizeFlagsHorizontal = SizeFlags.ShrinkBegin;
        _icon.SizeFlagsVertical = SizeFlags.ShrinkCenter;
        _title.SizeFlagsHorizontal = _detail.SizeFlagsHorizontal = SizeFlags.ExpandFill;
        _turns.SizeFlagsHorizontal = SizeFlags.ShrinkEnd;
        var text = Ui.VBox(0);
        text.Alignment = BoxContainer.AlignmentMode.Center;
        text.MouseFilter = MouseFilterEnum.Ignore;
        text.AddChild(_title);
        text.AddChild(_detail);
        var line = Ui.HBox(6);
        line.MouseFilter = MouseFilterEnum.Ignore;
        line.AddChild(_handle);
        line.AddChild(_icon);
        line.AddChild(text);
        line.AddChild(_turns);
        line.AddChild(_remove);
        var margin = new MarginContainer { MouseFilter = MouseFilterEnum.Ignore };
        margin.AddThemeConstantOverride("margin_left", 6);
        margin.AddThemeConstantOverride("margin_right", 4);
        margin.AddChild(line);
        AddChild(margin);

        // The drop lines sit on a layer above the content, at the row's top or bottom edge.
        var overlay = new Control { MouseFilter = MouseFilterEnum.Ignore };
        overlay.AddChild(_dropBefore);
        overlay.AddChild(_dropAfter);
        AddChild(overlay);

        MouseEntered += ShowRemoveIfHovered;
        MouseExited += ShowRemoveIfHovered;
        ShowRemoveIfHovered();
    }

    /// <summary>Writes the row for the entry at <see cref="QueueRow.Index"/>. The first entry is the current build.</summary>
    public void Show(int cityId, QueueRow row, Texture2D? icon, bool locked)
    {
        CityId = cityId;
        OrderId = row.OrderId;
        Index = row.Index;
        Locked = locked;
        bool current = row.Index == 0;
        CustomMinimumSize = new Vector2(0, current ? CurrentHeight : RowHeight);
        float iconSize = current ? CurrentIcon : Icon;
        if (_icon.CustomMinimumSize.X != iconSize) _icon.CustomMinimumSize = new Vector2(iconSize, iconSize);
        if (_icon.Texture != icon) _icon.Texture = icon;
        _title.AddThemeFontSizeOverride("font_size", current ? 14 : 13);
        Ui.Set(_title, row.Name);
        string detail = current && !row.IsContinuous ? $"{row.Progress} / {row.Cost}" : "";
        Ui.Set(_detail, detail);
        _detail.Visible = detail.Length > 0;
        Ui.Set(_turns, row.IsContinuous ? "process" : row.Turns is int t ? (t == 1 ? "1 turn" : $"{t} turns") : "");
        // A process converts production and never finishes, so it has no progress to fill.
        _fill.MaxValue = Math.Max(1, row.Cost);
        double value = row.IsContinuous ? 0 : Math.Min(row.Progress, row.Cost);
        if (_fill.Value != value) _fill.Value = value;
        _handle.Visible = !locked;
        MouseDefaultCursorShape = locked ? CursorShape.Arrow : CursorShape.PointingHand;
        TooltipText = locked ? "A puppet city chooses its own production" : "Drag to reorder, or click for options";
        ShowRemoveIfHovered();
    }

    public override void _GuiInput(InputEvent e)
    {
        if (Locked || e is not InputEventMouseButton mouse) return;
        if (mouse.Pressed && mouse.ButtonIndex == MouseButton.Left) _dragged = false;
        // The menu opens on release, so a press that turns into a drag never opens it.
        if (!mouse.Pressed && mouse.ButtonIndex is MouseButton.Left or MouseButton.Right && !_dragged)
        {
            OpenMenu?.Invoke(this, mouse.GlobalPosition);
            AcceptEvent();
        }
    }

    public override Variant _GetDragData(Vector2 atPosition)
    {
        if (Locked) return default;
        _dragged = true;
        var preview = Ui.Text(_title.Text, 13, BrassSkin.Text, wrap: false);
        preview.AddThemeColorOverride("font_outline_color", Colors.Black);
        preview.AddThemeConstantOverride("outline_size", 4);
        SetDragPreview(preview);
        Modulate = new Color(1f, 1f, 1f, 0.45f);
        return new Godot.Collections.Dictionary { [PayloadKey] = OrderId, ["city"] = CityId, ["index"] = Index };
    }

    public override bool _CanDropData(Vector2 atPosition, Variant data)
    {
        if (Locked || Payload(data) is not { } from || from.City != CityId) return false;
        bool before = atPosition.Y < Size.Y / 2;
        // Dropping next to its own place moves nothing, so no line promises a move.
        bool moves = from.Index != Index && !(before && from.Index == Index - 1) && !(!before && from.Index == Index + 1);
        _marker.Set(moves ? this : null, before);
        return moves;
    }

    public override void _DropData(Vector2 atPosition, Variant data)
    {
        _marker.Set(null, false);
        if (Payload(data) is not { } from) return;
        bool before = atPosition.Y < Size.Y / 2;
        // The target is where the entry ends up once it has left its old place.
        int target = from.Index < Index ? (before ? Index - 1 : Index) : (before ? Index : Index + 1);
        MoveTo?.Invoke(from.Order, target);
    }

    public override void _Notification(int what)
    {
        if (what != NotificationDragEnd) return;
        _marker.Set(null, false);
        Modulate = Colors.White;
    }

    /// <summary>Shows the drop line on the given side; the marker calls this so only one row shows a line.</summary>
    internal void ShowDropLine(bool on, bool before)
    {
        _dropBefore.Visible = on && before;
        _dropAfter.Visible = on && !before;
    }

    /// <summary>The cross is faded out rather than hidden, so the row's layout never moves under the pointer. Moving
    /// from the row onto the cross fires the row's exit, so both ask whether the pointer is still inside the row.</summary>
    private void ShowRemoveIfHovered()
    {
        bool show = !Locked && IsInsideTree() && GetGlobalRect().HasPoint(GetGlobalMousePosition());
        _remove.Modulate = show ? Colors.White : Colors.Transparent;
        _remove.MouseFilter = show ? MouseFilterEnum.Stop : MouseFilterEnum.Ignore;
    }

    private static (int Order, int City, int Index)? Payload(Variant data)
    {
        if (data.VariantType != Variant.Type.Dictionary) return null;
        var payload = data.AsGodotDictionary();
        if (!payload.ContainsKey(PayloadKey)) return null;
        return (payload[PayloadKey].AsInt32(), payload["city"].AsInt32(), payload["index"].AsInt32());
    }

    private static Label Outlined(int size, Color colour, bool clip)
    {
        var label = Ui.Text("", size, colour, wrap: false);
        label.AddThemeColorOverride("font_outline_color", new Color(0f, 0f, 0f, 0.6f));
        label.AddThemeConstantOverride("outline_size", 3);
        if (clip)
        {
            label.ClipText = true;
            label.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
        }
        return label;
    }

    private static ColorRect DropLine(bool top)
    {
        var line = new ColorRect { Color = Ui.Accent, Visible = false, MouseFilter = MouseFilterEnum.Ignore };
        line.SetAnchorsPreset(top ? LayoutPreset.TopWide : LayoutPreset.BottomWide);
        if (top) line.OffsetBottom = 2;
        else line.OffsetTop = -2;
        return line;
    }
}

/// <summary>The one queue row showing a drop line during a drag. Rows are told when a drag hovers them but not when it
/// leaves, so the marker clears the previous row as the next one takes the line.</summary>
internal sealed class QueueDropMarker
{
    private QueueRowView? _row;

    public void Set(QueueRowView? row, bool before)
    {
        if (_row != null && _row != row && GodotObject.IsInstanceValid(_row)) _row.ShowDropLine(false, false);
        _row = row;
        row?.ShowDropLine(true, before);
    }
}
