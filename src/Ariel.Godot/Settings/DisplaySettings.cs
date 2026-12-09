using Godot;

namespace Ariel.Client;

/// <summary>The graphics preferences that belong to the window rather than the map: render scale, anti-aliasing,
/// window mode and VSync. Applied at start and on every change, never per frame.</summary>
internal static class DisplaySettings
{
    public static void Apply(Window window, GraphicsPreferences graphics)
    {
        float scale = Math.Clamp(graphics.RenderScale, 25, 100) / 100f;
        window.Scaling3DScale = scale;
        // Below full size the 3D view is upscaled with FSR, which keeps edges sharper than plain bilinear filtering.
        window.Scaling3DMode = scale < 1f ? Viewport.Scaling3DModeEnum.Fsr : Viewport.Scaling3DModeEnum.Bilinear;
        window.Msaa3D = graphics.AntiAliasing switch
        {
            AntiAliasing.Msaa2 => Viewport.Msaa.Msaa2X,
            AntiAliasing.Msaa4 => Viewport.Msaa.Msaa4X,
            _ => Viewport.Msaa.Disabled,
        };
        window.ScreenSpaceAA = graphics.AntiAliasing == AntiAliasing.Fxaa ? Viewport.ScreenSpaceAAEnum.Fxaa : Viewport.ScreenSpaceAAEnum.Disabled;
        var mode = graphics.Window == WindowMode.Fullscreen ? DisplayServer.WindowMode.Fullscreen : DisplayServer.WindowMode.Windowed;
        if (DisplayServer.WindowGetMode() != mode && !(mode == DisplayServer.WindowMode.Windowed
            && DisplayServer.WindowGetMode() is DisplayServer.WindowMode.Maximized or DisplayServer.WindowMode.Minimized))
            DisplayServer.WindowSetMode(mode);
        DisplayServer.WindowSetVsyncMode(graphics.VSync ? DisplayServer.VSyncMode.Enabled : DisplayServer.VSyncMode.Disabled);
    }
}
