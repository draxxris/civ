using Godot;

namespace Ariel.Client;

/// <summary>
/// The map sun's real-time shadows, in one place. Terrain receives them; it and everything else is a receiver only. A
/// node casts a shadow only after <see cref="MakeCaster"/> (a render layer the sun's caster mask lists), so adding a
/// mesh to the scene never makes it cast by accident, which Godot's default of every mesh casting would. Buildings opt
/// in (CityRenderer); city walls, trees and units may do the same by calling <see cref="MakeCaster"/> on their
/// MultiMeshInstance3D or MeshInstance3D. The terrain's own mountain and canopy shadows are baked at chunk build
/// (ChunkSunlight) and stay as they are.
///
/// Houses are about 0.1 world units wide and the strategy camera stands 6 to 44 units out, so the shadow range follows the
/// camera's distance (<see cref="Fit"/>): the closer it is, the finer the shadow map. Set <see cref="Enabled"/> false
/// to run without any of it. The player's quality (<see cref="ShadowQuality"/>) only switches and sizes the sun's shadow
/// map, live: casters stay marked, so shadows turned off and on again come back without rebuilding the map.
/// </summary>
internal static class SunShadows
{
    /// <summary>Master switch (read when the sun is configured, and by every opt-in caster). Set ARIEL_NO_SHADOWS=1 to start without shadows, to compare cost.</summary>
    public static bool Enabled { get; set; } = OS.GetEnvironment("ARIEL_NO_SHADOWS") != "1";

    /// <summary>The render layer (20, in 1-based numbering) shadow casters sit on, besides the default layer 1.</summary>
    private const uint CasterLayer = 1u << 19;

    /// <summary>Shadow range as a multiple of the camera distance, plus a margin, in world units.</summary>
    private const float RangePerDistance = 2.6f, RangeMargin = 6f, MinRange = 10f, MaxRange = 90f;

    /// <summary>Shadow blur at a camera this close or nearer, and at this far or further, eased between.</summary>
    private const float SharpBlur = 0.55f, FarBlur = 1.2f, SharpDistance = 4f, FarDistance = 18f;

    /// <summary>The directional shadow atlas size at each quality; High is the engine's default the shadows were tuned at.</summary>
    private const int LowAtlas = 2048, HighAtlas = 4096;

    public static void Configure(DirectionalLight3D sun, ShadowQuality quality, float cameraDistance)
    {
        sun.ShadowEnabled = Enabled && quality != ShadowQuality.Off;
        if (!sun.ShadowEnabled) return;
        RenderingServer.DirectionalShadowAtlasSetSize(quality == ShadowQuality.Low ? LowAtlas : HighAtlas, true);
        // Low draws one shadow map over the whole range instead of a fine near split and a coarse far one.
        sun.DirectionalShadowMode = quality == ShadowQuality.Low
            ? DirectionalLight3D.ShadowMode.Orthogonal : DirectionalLight3D.ShadowMode.Parallel2Splits;
        sun.DirectionalShadowSplit1 = 0.22f;
        sun.DirectionalShadowBlendSplits = true;
        sun.DirectionalShadowFadeStart = 0.85f;
        // Houses are about 0.1 wide, so the default biases (sized for metres) would detach the shadow from the wall's foot.
        sun.ShadowBias = 0.03f;
        sun.ShadowNormalBias = 0.6f;
        sun.ShadowOpacity = 0.8f;
        sun.ShadowCasterMask = CasterLayer;
        Fit(sun, cameraDistance);
    }

    /// <summary>Sets the shadow range for a camera that stands <paramref name="cameraDistance"/> from its focus.</summary>
    public static void Fit(DirectionalLight3D sun, float cameraDistance)
    {
        if (!sun.ShadowEnabled) return;
        sun.DirectionalShadowMaxDistance = Mathf.Clamp(cameraDistance * RangePerDistance + RangeMargin, MinRange, MaxRange);
        // Up close the shadow map is fine enough for crisp edges, and a building's shadow should read as sharp as the
        // building; far out the blur hides the coarser texels.
        sun.ShadowBlur = Mathf.Lerp(SharpBlur, FarBlur, Mathf.SmoothStep(SharpDistance, FarDistance, cameraDistance));
    }

    /// <summary>Makes a mesh or multimesh cast the sun's shadow (and keeps it visible on layer 1).</summary>
    public static void MakeCaster(GeometryInstance3D node)
    {
        if (!Enabled) return;
        node.Layers |= CasterLayer;
        node.CastShadow = GeometryInstance3D.ShadowCastingSetting.On;
    }
}
