using Ariel.Content;
using Ariel.Game;

namespace Ariel.Client;

/// <summary>An engine-free colour with components in 0..1.</summary>
public readonly record struct Rgb(float R, float G, float B)
{
    public Rgb Scale(float f) => new(R * f, G * f, B * f);
    public Rgb Lerp(Rgb to, float t) => new(R + (to.R - R) * t, G + (to.G - G) * t, B + (to.B - B) * t);
    public static Rgb Hex(int rgb) => new(((rgb >> 16) & 255) / 255f, ((rgb >> 8) & 255) / 255f, (rgb & 255) / 255f);
}

public enum Sight { Hidden, Fogged, Visible }

/// <summary>How a feature is drawn on top of its terrain: a tint over the tile, a number of small marks, and its ground
/// pattern, haze and prop layout.</summary>
public sealed record FeatureStyle(Rgb Tint, float TintStrength, int Marks, FeatureLook Look);

/// <summary>Mod-supplied terrain and feature appearance, with generic route and player colours.</summary>
public static class MapStyle
{


    private static readonly Rgb[] Players =
    [
        Rgb.Hex(0xe8c33a), Rgb.Hex(0xd9453d), Rgb.Hex(0x4a86e8), Rgb.Hex(0x8a4fd0), Rgb.Hex(0xee8a2e), Rgb.Hex(0x30b8a6), Rgb.Hex(0xe86fb0), Rgb.Hex(0xe8e8e8),
        // Further colours, so a crowded game does not give two players one colour.
        Rgb.Hex(0x8fce3c), Rgb.Hex(0x8c2f39), Rgb.Hex(0x2a3f9e), Rgb.Hex(0x7a5230), Rgb.Hex(0x66d9ff), Rgb.Hex(0xc23bd1),
        Rgb.Hex(0x2f7d32), Rgb.Hex(0xffa6a0), Rgb.Hex(0x7d7f2a), Rgb.Hex(0xb9a6ff), Rgb.Hex(0x1d6f7a), Rgb.Hex(0x4d5560),
    ];

    public static Rgb TerrainColor(ContentDb content, string id) => Rgb.Hex(
        content.Services.Get<ITileAppearanceService>().Select(s => s.Terrain(id)).FirstOrDefault(a => a != null)?.Rgb ?? 0x777777);

    public static Rgb? ReliefColor(ContentDb content, PlotKind kind) =>
        content.Services.Get<ITileAppearanceService>().Select(s => s.Relief(kind)).FirstOrDefault(c => c != null) is int rgb
            ? Rgb.Hex(rgb) : null;

    public static FeatureStyle? FeatureOf(ContentDb content, string id)
    {
        var appearance = content.Services.Get<ITileAppearanceService>().Select(s => s.Feature(id)).FirstOrDefault(a => a != null);
        return appearance == null ? null : new(Rgb.Hex(appearance.Rgb), appearance.TintPercent / 100f, appearance.Marks,
            appearance.Look ?? new FeatureLook());
    }

    public static Rgb PlayerColor(int player) => Players[player % Players.Length];

}
