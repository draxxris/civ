using Ariel.Game;

namespace Ariel.Client.Terrain;

/// <summary>
/// The cross-section of a ground route: how far its bed stands above the ground at each point across it, so a ribbon is
/// not a flat strip laid on the terrain. A railroad runs on a ballast bank with sloping flanks; a highway's carriageway
/// is a low crowned embankment between shoulders that run down to the grass; paved roads stand a little proud of their
/// verges. Organic looks (tracks and dirt roads) lie flat on the ground.
/// <para>
/// Positions across are in shares of the look's ribbon half width (<see cref="RouteStyle.Ribbon"/>), the road shader's
/// <c>a</c>, so each slope lies under the painted edge it belongs to: the ballast bed's ragged edge, the highway's
/// shoulder. Heights are in world units and kept low (at most <see cref="MaxHeight"/>): a ribbon raised further shifts
/// sideways on screen under the slanted camera, away from the city street and the border it meets. The bed is symmetric
/// about the centre line and falls to 0 by the ribbon's edge.
/// </para>
/// </summary>
public static class RouteBed
{
    /// <summary>The highest any bed stands.</summary>
    public const float MaxHeight = 0.009f;

    /// <summary>Where the ribbon builder places its columns across (shares of the ribbon half width, from the centre):
    /// every look's break points, so a slope begins and ends on a vertex and is lit as one face.</summary>
    public static readonly float[] Columns = [0f, 0.3f, 0.42f, 0.56f, 0.64f, 0.72f, 0.82f, 0.92f, 1f];

    /// <summary>A look's break points, (share across, height), from the centre outward; heights between are linear.</summary>
    // The rail bank runs out gently under its loose stones to the ribbon's edge: a short, steep flank is lit as a straight
    // dark or bright line along the ballast.
    private static readonly (float A, float H)[] Rail = [(0f, 0.009f), (0.42f, 0.008f), (1f, 0f)];
    private static readonly (float A, float H)[] Highway = [(0f, 0.005f), (0.64f, 0.0035f), (0.92f, 0f)];
    private static readonly (float A, float H)[] Paved = [(0f, 0.0035f), (0.56f, 0.003f), (0.72f, 0f)];
    private static readonly (float A, float H)[] Flat = [(0f, 0f)];

    private static (float A, float H)[] Section(RouteLook look) => look switch
    {
        RouteLook.Railroad or RouteLook.ElectricRailroad => Rail,
        RouteLook.Highway => Highway,
        RouteLook.Paved => Paved,
        _ => Flat,
    };

    /// <summary>The bed's height at share <paramref name="a"/> across a ribbon of <paramref name="look"/> (either side
    /// of the centre line).</summary>
    public static float Height(RouteLook look, float a)
    {
        var section = Section(look);
        a = MathF.Abs(a);
        if (a <= section[0].A) return section[0].H;
        for (int k = 1; k < section.Length; k++)
            if (a <= section[k].A)
            {
                var (a0, h0) = section[k - 1];
                var (a1, h1) = section[k];
                return h0 + (h1 - h0) * (a - a0) / (a1 - a0);
            }
        return section.Length > 1 ? 0 : section[0].H;
    }

    /// <summary>The bed where two looks blend, at <paramref name="across"/> world units from the centre line: the ribbon
    /// width eases between the looks as the road shader eases it (smoothstep of the blend), and so does the height.</summary>
    public static float Height(RouteLook own, RouteLook other, float blend, float across)
    {
        float ease = SmoothStep(blend);
        float ribbon = Lerp(RouteLooks.Style(own).Ribbon, RouteLooks.Style(other).Ribbon, ease);
        float a = across / ribbon;
        return Lerp(Height(own, a), Height(other, a), ease);
    }

    /// <summary>The bed's slope across, d height / d across (world units), at <paramref name="across"/>: what tilts a
    /// ribbon vertex's normal. Measured over a short step either side, so a vertex on a break point takes the mean of
    /// the slopes it joins.</summary>
    public static float Slope(RouteLook own, RouteLook other, float blend, float across)
    {
        const float step = 0.004f;
        return (Height(own, other, blend, across + step) - Height(own, other, blend, across - step)) / (2 * step);
    }

    private static float SmoothStep(float t)
    {
        t = Math.Clamp(t, 0, 1);
        return t * t * (3 - 2 * t);
    }

    private static float Lerp(float a, float b, float t) => a + (b - a) * t;
}
