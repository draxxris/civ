using Ariel.Content;
using Godot;

namespace Ariel.Client;

/// <summary>The settings a map generator declares (<see cref="IMapGenerator.Options"/>) as a two-column grid, a label
/// and its editor on each row: a whole-number range as a spin box, a list of choices as a drop-down. The label column
/// is as wide as its longest label (at least <c>labelWidth</c>), so every editor lines up whatever an option is called.
/// It knows no generator, only the descriptors it is built from, and raises <see cref="Changed"/> with every value,
/// resolved, after each edit.</summary>
internal sealed partial class MapOptionsPanel : GridContainer
{
    private readonly SortedDictionary<string, string> _values;

    /// <summary>A value changed; the argument is a fresh copy of every value, safe to keep or hand to a worker.</summary>
    public event Action<IReadOnlyDictionary<string, string>>? Changed;

    /// <param name="values">Current values; a missing one shows its default.</param>
    /// <param name="labelWidth">Width of the label column, to line the rows up with the screen's own.</param>
    /// <param name="labelColor">Label colour; null keeps the theme's.</param>
    public MapOptionsPanel(IReadOnlyList<MapOptionDef> options, IReadOnlyDictionary<string, string>? values,
        float labelWidth = 140, float controlWidth = 220, int fontSize = 15, Color? labelColor = null)
    {
        _values = MapOptions.Resolve(options, values);
        Columns = 2;
        SizeFlagsHorizontal = SizeFlags.ExpandFill;
        AddThemeConstantOverride("h_separation", 10);
        AddThemeConstantOverride("v_separation", 2);
        foreach (var option in options)
        {
            var label = Ui.Text(option.Name, fontSize, labelColor, wrap: false);
            label.VerticalAlignment = VerticalAlignment.Center;
            label.CustomMinimumSize = new Vector2(labelWidth, 0);
            label.SizeFlagsHorizontal = SizeFlags.Fill;
            label.TooltipText = option.Help;
            label.MouseFilter = MouseFilterEnum.Stop;
            AddChild(label);
            var control = Editor(option);
            control.TooltipText = option.Help;
            control.CustomMinimumSize = new Vector2(controlWidth, 0);
            AddChild(control);
        }
    }

    private Control Editor(MapOptionDef option) => option switch
    {
        IntegerMapOption range => Spin(range),
        ChoiceMapOption list => Choices(list),
        _ => throw new NotSupportedException($"Map option '{option.Id}' is of a kind the setup screens cannot show."),
    };

    private SpinBox Spin(IntegerMapOption option)
    {
        var box = new SpinBox { MinValue = option.Min, MaxValue = option.Max, Step = option.Step, Rounded = true, Theme = Ui.Theme };
        box.SetValueNoSignal(int.Parse(_values[option.Id], System.Globalization.CultureInfo.InvariantCulture));
        box.ValueChanged += value => Set(option.Id, IntegerMapOption.Format((int)Math.Round(value)));
        return box;
    }

    private OptionButton Choices(ChoiceMapOption option)
    {
        var button = new OptionButton { Theme = Ui.Theme, FitToLongestItem = false, ClipText = true };
        for (int i = 0; i < option.Choices.Count; i++)
        {
            button.AddItem(option.Choices[i].Name, i);
            if (option.Choices[i].Id == _values[option.Id]) button.Selected = i;
        }
        button.ItemSelected += index => Set(option.Id, option.Choices[(int)index].Id);
        return button;
    }

    private void Set(string id, string value)
    {
        if (_values[id] == value) return;
        _values[id] = value;
        Changed?.Invoke(new SortedDictionary<string, string>(_values, StringComparer.Ordinal));
    }
}
