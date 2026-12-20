using Ariel.Content;
using Ariel.Presentation;
using Godot;

namespace Ariel.Client;

/// <summary>A tile's yields drawn as icons, as the map's yield overlay and the city screen's work tiles show them: one
/// icon per point of food, production and commerce, each kind's icons stacked down and to the right at 45 degrees and
/// the kinds side by side, the row centred on the tile. A long stack draws its icons closer so it stays within the
/// tile.</summary>
internal static class YieldStack
{
    private const float Icon = 0.42f, Step = 0.12f, MaxReach = 0.5f, Gap = Icon * 0.15f;

    /// <summary>Adds the icons for <paramref name="yields"/> about <paramref name="centre"/>, in colour or, with
    /// <paramref name="grey"/>, greyed as yields shown but not in use. With <see cref="MeshBuilder.Ground"/> set, each
    /// icon rests on the ground under it.</summary>
    public static void Draw(MeshBuilder icons, IconAtlas atlas, Vector3 centre, YieldVector yields, bool grey)
    {
        Span<(long Count, string Key)> kinds =
            [(yields.Food, Symbols.Food), (yields.Production, Symbols.Production), (yields.Commerce, Symbols.Commerce)];
        float width = 0, depth = 0;
        foreach (var (count, _) in kinds)
        {
            if (count <= 0) continue;
            float reach = Reach(count);
            width += (width > 0 ? Gap : 0) + Icon + reach;
            depth = Mathf.Max(depth, reach);
        }
        if (width == 0) return;
        float x = centre.X - width / 2 + Icon / 2, z = centre.Z - depth / 2;
        foreach (var (count, key) in kinds)
        {
            if (count <= 0) continue;
            float reach = Reach(count), step = count > 1 ? reach / (count - 1) : 0;
            if (atlas.UvOfSymbol(key, grey) is Rect2 uv)
                for (int i = 0; i < count; i++)
                    icons.Icon(new Vector3(x + i * step, centre.Y, z + i * step), Icon, uv, Colors.White);
            x += Icon + reach + Gap;
        }
    }

    /// <summary>How far a stack of <paramref name="count"/> icons runs along its diagonal, past its first icon.</summary>
    private static float Reach(long count) => Mathf.Min((count - 1) * Step, MaxReach);
}
