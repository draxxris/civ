using Godot;

namespace Ariel.Client;

/// <summary>The one resource the minimap marks: a text field that filters the list by name over a radio list.</summary>
internal sealed partial class ResourcePicker : PanelContainer
{
    private const int ListHeight = 240;

    private readonly LineEdit _filter = new() { PlaceholderText = "Filter by name" };
    private readonly VBoxContainer _rows = Ui.VBox(1);
    private readonly List<(CheckBox Box, MinimapResource Resource)> _choices = [];
    private CheckBox? _none;
    private string? _shownKey;

    public event Action<string?>? Picked;

    public ResourcePicker()
    {
        AddThemeStyleboxOverride("panel", Ui.Box(Ui.PanelFill));
        CustomMinimumSize = new Vector2(220, 0);
        var column = Ui.VBox(4);
        column.AddChild(_filter);
        column.AddChild(Ui.Scroll(_rows, ListHeight));
        AddChild(column);
        _filter.TextChanged += _ => ApplyFilter();
        _filter.TextSubmitted += _ => PickFirst();
        _filter.GuiInput += e =>
        {
            if (e is not InputEventKey { Pressed: true, Keycode: Key.Escape }) return;
            Visible = false;
            _filter.AcceptEvent();
        };
    }

    public void Open(IReadOnlyList<MinimapResource> resources, string? selected)
    {
        _filter.Clear();
        _shownKey = null;
        Show(resources, selected);
        Visible = true;
        _filter.GrabFocus();
    }

    /// <summary>Lists the resources, rebuilding only when the list, a count or the choice changed.</summary>
    public void Show(IReadOnlyList<MinimapResource> resources, string? selected)
    {
        var key = selected + "|" + string.Join(",", resources.Select(r => $"{r.Id}:{r.Known}"));
        if (key == _shownKey) return;
        _shownKey = key;
        Ui.Clear(_rows);
        _choices.Clear();
        var group = new ButtonGroup();
        _none = Row(group, "None", null, selected == null);
        foreach (var resource in resources)
            _choices.Add((Row(group, resource.Known > 0 ? $"{resource.Name} ({resource.Known})" : resource.Name,
                resource.Id, resource.Id == selected), resource));
        ApplyFilter();
    }

    private CheckBox Row(ButtonGroup group, string text, string? id, bool pressed)
    {
        // A check box in a button group draws as a radio button.
        var box = new CheckBox { Text = text, ButtonGroup = group, ButtonPressed = pressed, FocusMode = FocusModeEnum.None };
        box.AddThemeFontSizeOverride("font_size", 13);
        box.Toggled += on => { if (on) Picked?.Invoke(id); };
        _rows.AddChild(box);
        return box;
    }

    private void ApplyFilter()
    {
        foreach (var (box, resource) in _choices) box.Visible = MinimapResources.Matches(resource.Name, _filter.Text);
        if (_none != null) _none.Visible = _filter.Text.Trim().Length == 0;
    }

    private void PickFirst()
    {
        foreach (var (box, _) in _choices)
            if (box.Visible) { box.ButtonPressed = true; return; }
    }
}
