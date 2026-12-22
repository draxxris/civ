using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>
/// Where the plants of a crop stand in the ground. Each has a small patch of worked earth right round its stalk, draped with
/// the improvement parts' own patches (ImprovementRenderer.Decals.cs), and a plant that stands by itself also has a contact
/// shadow under its crown (ImprovementRenderer.Shadows.cs). Without them the plants read as floating over the terrain.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    /// <summary>The radius of a stalk's earth as a share of its plant's half width, and its least and most (world units):
    /// enough to show round a stalk from above, never enough to join its neighbour's into a bed.</summary>
    private const float StalkShare = 0.5f, LeastStalk = 0.05f, MostStalk = 0.1f;
    /// <summary>Worked earth: damper and darker than the worn earth round a building, and drawn nearly solid, since a
    /// patch this small would otherwise be lost under the leaves.</summary>
    private static readonly Color CropEarth = new(0.13f, 0.075f, 0.035f);
    private const float CropEarthStrength = 0.8f;
    /// <summary>The width of a plant's contact shadow as a share of its crown's: leaf tips reach the ground at the rim, and need it dark there.</summary>
    private const float CrownShade = 1.05f;

    /// <summary>One plant or length of row a cell may hold: its mesh, the earth it stands in (null for none), and the
    /// box its contact shadow is sized to (null for a length of row, which lies along the ground).</summary>
    private sealed record CropPart(ArrayMesh Mesh, Footprint? Earth, Aabb? Shade);

    /// <summary>One plant's place in the ground, as <see cref="AddCrops"/> set it.</summary>
    private readonly record struct CropFoot(CropPart Part, Transform3D At, float Fog, uint Seed);

    /// <summary>The feet of the crops laid out by the current rebuild; kept to reuse its storage.</summary>
    private readonly List<CropFoot> _cropFeet = new();

    /// <summary>A cell's part and how it meets the ground; a wet one (a paddy, scene extra <c>wet</c>) has water there, not
    /// earth.</summary>
    private static CropPart PartOf(ArrayMesh mesh, CropRows rows, bool wet)
    {
        if (rows.Joined) return new CropPart(mesh, !wet && BaseOf(mesh) is { } strip ? Shorten(strip, rows.Step) : null, null);
        var bounds = mesh.GetAabb();
        float half = (bounds.Size.X + bounds.Size.Z) / 4;
        var shade = new Vector3(bounds.Size.X * CrownShade, bounds.Size.Y, bounds.Size.Z * CrownShade);
        // The stalk stands at the cell's origin; its patch is a disc there (a hull of one point).
        return new CropPart(mesh, new Footprint([Vector2.Zero], Vector2.Zero, Mathf.Clamp(half * StalkShare, LeastStalk, MostStalk)),
            new Aabb(new Vector3(-shade.X / 2, bounds.Position.Y, -shade.Z / 2), shade));
    }

    /// <summary>The earth under a length of row, drawn in at both ends so that its soft rim fades out as the next one's fades
    /// in: two full patches overlapping would show a dark band at every join.</summary>
    private static Footprint Shorten(Footprint strip, float step)
    {
        float reach = Mathf.Max(0.01f, step / 2 - PatchMargin(strip.Radius) - PatchFeather(strip.Radius) / 2);
        return strip with { Hull = strip.Hull.Select(p => new Vector2(Mathf.Clamp(p.X, -reach, reach), p.Y)).Distinct().ToArray() };
    }

    /// <summary>The contact shadow under each plant that stands by itself.</summary>
    private void AddCropShadows(List<(Transform3D Box, float Strength)> shadows)
    {
        foreach (var foot in _cropFeet)
            if (foot.Part.Shade is { } shade)
                shadows.Add((ContactShadows.Box(foot.At.Origin, shade, 1, TallPartShadow), foot.Fog * TallPartShadow.Strength));
    }
}
