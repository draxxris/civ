using Godot;

namespace Ariel.Client;

/// <summary>
/// The light over the map, outside the materials: what <see cref="GameView"/>'s world environment and the
/// <see cref="MapRenderer"/>'s sun share.
/// <list type="bullet">
/// <item>A warm sun; the sky lights what the sun does not, bluish from above and a little warmer off the ground, so a
/// side turned from the sun is cool rather than flat grey.</item>
/// <item>Filmic tone mapping (ACES), a touch more saturated: bright paving and snow roll off instead of clipping to
/// white.</item>
/// <item>A faint glow round the brightest highlights, and a light haze that grows with distance, so the far map sits
/// behind the near.</item>
/// </list>
/// The sun's direction is <see cref="Ariel.Client.Terrain.Sun"/>'s, which the baked terrain shadows also follow.
/// </summary>
internal static class SceneLighting
{
    /// <summary>The sun's colour: warm, as late afternoon light is.</summary>
    public static readonly Color SunColour = new(1f, 0.91f, 0.78f);

    /// <summary>The sun's energy over <see cref="Ariel.Client.Terrain.Sun.FlatEnergy"/>, which the tone mapping's
    /// roll-off takes back in the mid tones.</summary>
    public const float SunBoost = 1.4f;

    /// <summary>The background where no map is drawn.</summary>
    private static readonly Color Space = new(0.03f, 0.04f, 0.06f);

    /// <summary>The haze begins this many camera distances away and is full this many away.</summary>
    private const float HazeBegin = 1.25f, HazeEnd = 4f;

    /// <summary>The world environment over the map, its haze fitted to the camera at <paramref name="cameraDistance"/>.</summary>
    public static Godot.Environment Environment(float cameraDistance)
    {
        var environment = NewEnvironment();
        FitHaze(environment, cameraDistance);
        return environment;
    }

    /// <summary>Moves the haze with the camera: it begins past the ground the camera looks at, so zooming out never
    /// fogs the map under it.</summary>
    public static void FitHaze(Godot.Environment environment, float cameraDistance)
    {
        environment.FogDepthBegin = cameraDistance * HazeBegin;
        environment.FogDepthEnd = cameraDistance * HazeEnd;
    }

    private static Godot.Environment NewEnvironment() => new()
    {
        BackgroundMode = Godot.Environment.BGMode.Color,
        BackgroundColor = Space,
        // The sky is never drawn; it only lights the map, from above and off the ground.
        Sky = new Sky
        {
            SkyMaterial = new ProceduralSkyMaterial
            {
                SkyTopColor = new Color(0.6f, 0.66f, 0.76f),
                SkyHorizonColor = new Color(0.74f, 0.77f, 0.8f),
                GroundHorizonColor = new Color(0.66f, 0.6f, 0.5f),
                GroundBottomColor = new Color(0.36f, 0.34f, 0.28f),
                SunAngleMax = 0,
            },
            RadianceSize = Sky.RadianceSizeEnum.Size64,
        },
        AmbientLightSource = Godot.Environment.AmbientSource.Sky,
        AmbientLightSkyContribution = 1f,
        AmbientLightEnergy = 0.5f,
        ReflectedLightSource = Godot.Environment.ReflectionSource.Sky,
        TonemapMode = Godot.Environment.ToneMapper.Aces,
        TonemapExposure = 0.85f,
        TonemapWhite = 6f,
        AdjustmentEnabled = true,
        AdjustmentSaturation = 1.1f,
        AdjustmentContrast = 1.06f,
        GlowEnabled = true,
        GlowIntensity = 0.25f,
        GlowBloom = 0f,
        GlowHdrThreshold = 1.1f,
        GlowBlendMode = Godot.Environment.GlowBlendModeEnum.Softlight,
        FogEnabled = true,
        // Haze only past the ground the camera looks at (see FitHaze), so a low view fades its horizon while the map
        // under the camera keeps its full colour at any zoom.
        FogMode = Godot.Environment.FogModeEnum.Depth,
        FogDepthCurve = 1.4f,
        FogLightColor = new Color(0.72f, 0.79f, 0.88f),
        FogLightEnergy = 1f,
        FogDensity = 0.6f,
        FogSkyAffect = 0f,
        FogSunScatter = 0.1f,
    };
}
