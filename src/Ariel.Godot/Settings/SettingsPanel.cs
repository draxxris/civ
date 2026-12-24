using Godot;

namespace Ariel.Client;

/// <summary>The preferences of this computer as controls: unit movement, sound volumes and graphics. Shown by the setup screen and by
/// the in-game settings dialog. Built once per showing; every control writes through <see cref="ClientSettings"/>, so
/// the change is stored and applied wherever it matters, and the panel itself is never rebuilt under the pointer.</summary>
internal sealed partial class SettingsPanel : VBoxContainer
{
    private static readonly (string Label, AntiAliasing Value)[] AntiAliasingChoices =
        [("Off", AntiAliasing.Off), ("FXAA", AntiAliasing.Fxaa), ("MSAA 2×", AntiAliasing.Msaa2), ("MSAA 4×", AntiAliasing.Msaa4)];

    private readonly ClientSettings _settings;

    public SettingsPanel(ClientSettings settings)
    {
        _settings = settings;
        AddThemeConstantOverride("separation", 6);
        var current = settings.Current;
        AddChild(Ui.Text("Movement", 15, Ui.Accent, wrap: false));
        var movement = Table();
        var fast = new CheckBox { ButtonPressed = current.FastTravel, TooltipText = "Units cross the map more than twice as fast." };
        fast.Toggled += on => _settings.Set(p => p with { FastTravel = on });
        Row(movement, "Fast travel", fast);
        AddChild(movement);
        AddChild(Ui.Text("Sound", 15, Ui.Accent, wrap: false));
        var sound = Table();
        Row(sound, "Volume", Volume(current.MasterVolume, (p, v) => p with { MasterVolume = v }));
        Row(sound, "Music", Volume(current.MusicVolume, (p, v) => p with { MusicVolume = v }));
        Row(sound, "Game sounds", Volume(current.EffectsVolume, (p, v) => p with { EffectsVolume = v }));
        Row(sound, "Interface", Volume(current.InterfaceVolume, (p, v) => p with { InterfaceVolume = v }));
        AddChild(sound);

        AddChild(Ui.Text("Graphics", 15, Ui.Accent, wrap: false));
        var g = current.Graphics;
        var graphics = Table();
        Row(graphics, "Shadows", Choice(["Off", "Low", "High"], (int)g.Shadows, (p, i) => p with { Shadows = (ShadowQuality)i }));
        Row(graphics, "Scenery", Choice(["Sparse", "Normal", "Dense"], (int)g.Scenery, (p, i) => p with { Scenery = (SceneryDensity)i },
            "How many trees and props stand on the map. Changing it in a game redraws the map."));
        Row(graphics, "Fog and clouds", Check(g.Haze, (p, on) => p with { Haze = on }));
        Row(graphics, "Glow", Check(g.Glow, (p, on) => p with { Glow = on }));
        var scales = GraphicsPreferences.RenderScales;
        int scale = scales.ToList().IndexOf(g.RenderScale);
        Row(graphics, "Render scale", Choice(scales.Select(s => s + "%").ToArray(), scale < 0 ? scales.Count - 1 : scale,
            (p, i) => p with { RenderScale = scales[i] }, "Draw the map at a lower resolution and upscale it: faster on a weak graphics card."));
        Row(graphics, "Anti-aliasing", Choice(AntiAliasingChoices.Select(c => c.Label).ToArray(),
            Math.Max(0, Array.FindIndex(AntiAliasingChoices, c => c.Value == g.AntiAliasing)),
            (p, i) => p with { AntiAliasing = AntiAliasingChoices[i].Value }));
        Row(graphics, "Window", Choice(["Windowed", "Fullscreen"], (int)g.Window, (p, i) => p with { Window = (WindowMode)i }));
        Row(graphics, "VSync", Check(g.VSync, (p, on) => p with { VSync = on }));
        AddChild(graphics);
        if (settings.GraphicsFixed)
            AddChild(Ui.Text("This run draws with fixed graphics settings; changes are kept for the next normal launch.", 12, Ui.Dim));
    }

    private static GridContainer Table()
    {
        var table = new GridContainer { Columns = 2 };
        table.AddThemeConstantOverride("h_separation", 12);
        table.AddThemeConstantOverride("v_separation", 4);
        return table;
    }

    private static void Row(GridContainer table, string label, Control control)
    {
        var text = Ui.Text(label, 14, Ui.Dim, wrap: false);
        text.VerticalAlignment = VerticalAlignment.Center;
        text.CustomMinimumSize = new Vector2(140, 0);
        control.SizeFlagsHorizontal = SizeFlags.ExpandFill;
        control.CustomMinimumSize = new Vector2(200, 0);
        table.AddChild(text);
        table.AddChild(control);
    }

    private HSlider Volume(int value, Func<ClientPreferences, int, ClientPreferences> write)
    {
        var slider = new HSlider { MinValue = 0, MaxValue = 100, Step = 5, Value = value };
        slider.ValueChanged += v => _settings.Set(p => write(p, (int)v));
        return slider;
    }

    private OptionButton Choice(string[] labels, int selected, Func<GraphicsPreferences, int, GraphicsPreferences> write, string? tooltip = null)
    {
        var button = new OptionButton { TooltipText = tooltip ?? "" };
        foreach (var label in labels) button.AddItem(label);
        button.Selected = Math.Clamp(selected, 0, labels.Length - 1);
        button.ItemSelected += i => _settings.Set(p => p with { Graphics = write(p.Graphics, (int)i) });
        return button;
    }

    private CheckBox Check(bool on, Func<GraphicsPreferences, bool, GraphicsPreferences> write)
    {
        var check = new CheckBox { ButtonPressed = on };
        check.Toggled += value => _settings.Set(p => p with { Graphics = write(p.Graphics, value) });
        return check;
    }
}
