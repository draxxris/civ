using Godot;

namespace Ariel.Client;

/// <summary>
/// A list row that is one button: an icon inside it at the left, a title over an optional dim second line, and two
/// right-aligned figures (a main one over a dim one). The whole row is the click target, and the second line uses
/// the height the icon needs anyway, instead of leaving it empty beside a one-line button.
/// <para>The texts are labels laid over the button rather than its own text, so they ignore the mouse and the button
/// keeps every press. A disabled button does not dim labels it does not own, so <see cref="Set"/> dims them.</para>
/// </summary>
internal sealed partial class ListRowButton : Button
{
    public const int RowHeight = 36, IconSize = 30;

    private readonly TextureRect _icon = Ui.Icon(null, IconSize);
    private readonly Label _title = Line(13, BrassSkin.Text);
    // The second line names quantities by their symbols (food, happiness), so it draws icons inline.
    private readonly SymbolLabel _detail = new(11, Ui.Dim);
    // The figures keep their full width; only the title and its second line give way to a narrow panel.
    private readonly Label _figure = Line(12, BrassSkin.Text, clip: false), _subFigure = Line(11, Ui.Dim, clip: false);
    private readonly HBoxContainer _content = Ui.HBox(6);

    public ListRowButton()
    {
        FocusMode = FocusModeEnum.None;
        Theme = Ui.Theme;
        CustomMinimumSize = new Vector2(0, RowHeight);
        SizeFlagsHorizontal = SizeFlags.ExpandFill;
        var margin = new MarginContainer { MouseFilter = MouseFilterEnum.Ignore };
        margin.SetAnchorsPreset(LayoutPreset.FullRect);
        margin.AddThemeConstantOverride("margin_left", 3);
        margin.AddThemeConstantOverride("margin_right", 8);
        _content.MouseFilter = MouseFilterEnum.Ignore;
        _figure.HorizontalAlignment = _subFigure.HorizontalAlignment = HorizontalAlignment.Right;
        _title.SizeFlagsHorizontal = SizeFlags.ExpandFill;
        _icon.SizeFlagsVertical = SizeFlags.ShrinkCenter;
        _content.AddChild(_icon);
        _content.AddChild(Stack(_title, _detail, SizeFlags.ExpandFill));
        _content.AddChild(Stack(_figure, _subFigure, SizeFlags.ShrinkEnd));
        margin.AddChild(_content);
        AddChild(margin);
    }

    /// <summary>Writes the row in place. An empty <paramref name="detail"/> or <paramref name="subFigure"/> hides its
    /// line, so the line above it centres in the row.</summary>
    public void Set(Texture2D? icon, string title, string detail, string figure, string subFigure, bool enabled)
    {
        if (_icon.Texture != icon) _icon.Texture = icon;
        Ui.Set(_title, title);
        _detail.Write(detail);
        _detail.Visible = detail.Length > 0;
        Ui.Set(_figure, figure);
        Ui.Set(_subFigure, subFigure);
        _subFigure.Visible = subFigure.Length > 0;
        Disabled = !enabled;
        _content.Modulate = enabled ? Colors.White : new Color(1f, 1f, 1f, 0.55f);
    }

    private static Label Line(int size, Color colour, bool clip = true)
    {
        var label = Ui.Text("", size, colour, wrap: false);
        if (!clip) return label;
        label.ClipText = true;
        label.TextOverrunBehavior = TextServer.OverrunBehavior.TrimEllipsis;
        return label;
    }

    private static VBoxContainer Stack(Control top, Control bottom, SizeFlags horizontal)
    {
        var stack = Ui.VBox(0);
        stack.SizeFlagsHorizontal = horizontal;
        stack.Alignment = BoxContainer.AlignmentMode.Center;
        stack.MouseFilter = MouseFilterEnum.Ignore;
        stack.AddChild(top);
        stack.AddChild(bottom);
        return stack;
    }
}
