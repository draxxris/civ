using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>A city to draw: its tile centre on the flat map, the planned buildings, the ground under them and the fog shade.
/// Mouths holds, per direction (<c>Hex.Directions</c> order), the surface half width of the route that comes in there
/// (<see cref="RouteStyle.Surface"/>), 0 where none does or it is not drawn on the ground.</summary>
internal readonly record struct CitySite(Vector3 Centre, CityPlan Plan, CityStyle Style, CityGround Ground, bool Walled, float Fog,
    IReadOnlyList<float> Mouths);

/// <summary>
/// 3D city buildings from <see cref="CityLayout"/> plans, batched per mesh into MultiMeshes (one per wrap copy). Instance
/// colour is the albedo times fog, with fog in alpha. Residences (huts, timber houses, brick houses and terraces, the
/// church) are models Blender built (<see cref="LotModels"/>, CityRenderer.Lots.cs) with real inset windows and doors,
/// painted by the city_house shader; modern towers, slabs and blocks are stacks of storey-high Blender kit pieces
/// (<see cref="TowerStack"/>, CityRenderer.Modern.cs), painted by city_tower. A building stands at the lowest ground under
/// its corners, or on a slope at the highest, on a stone foundation with a stair flight (CityRenderer.Foundations.cs).
/// Buildings cast the sun's shadow (<see cref="SunShadows"/>). The ground underlay (dirt, cobblestone or concrete) is in
/// CityRenderer.Ground.cs.
/// </summary>
internal sealed partial class CityRenderer(float[] copies, Func<float, float, float> ground, Func<float, float, float> drapeGround) : Node3D
{
    private readonly record struct Instance(Transform3D At, Color Colour, Color Custom);

    /// <summary>Which distances a batch is drawn at: always, only within <see cref="NearRange"/> of the camera, or only beyond it.</summary>
    private enum Lod { Always, Near, Far }

    /// <summary>One mesh, its material and every instance of it. Instances are relative to <paramref name="Anchor"/>, which is where
    /// the node sits (a city's centre for the houses, so a visibility range measures from the city).</summary>
    private sealed record Batch(Mesh Mesh, ShaderMaterial Material, List<Instance> Instances, Vector3 Anchor, Lod Lod);

    /// <summary>Camera distance to a city centre within which houses draw their full models (inset windows and doors) and
    /// beyond which they draw the far shell, a fraction of the triangles. A window is two pixels wide at about this distance.</summary>
    private const float NearRange = 10f, RangeMargin = 1f;

    private static readonly Color[] MudTints = [new(0.55f, 0.42f, 0.28f), new(0.66f, 0.52f, 0.34f), new(0.5f, 0.36f, 0.26f), new(0.72f, 0.6f, 0.42f)];
    private static readonly Color[] ThatchTints = [new(0.52f, 0.37f, 0.16f), new(0.44f, 0.31f, 0.15f), new(0.58f, 0.44f, 0.22f), new(0.36f, 0.28f, 0.17f)];
    private static readonly Color[] PlasterTints = [new(0.84f, 0.76f, 0.58f), new(0.9f, 0.84f, 0.7f), new(0.82f, 0.66f, 0.42f), new(0.86f, 0.72f, 0.58f), new(0.76f, 0.74f, 0.66f)];
    private static readonly Color[] ClayTints = [new(0.7f, 0.31f, 0.18f), new(0.78f, 0.4f, 0.2f), new(0.6f, 0.24f, 0.16f), new(0.82f, 0.48f, 0.26f), new(0.5f, 0.3f, 0.22f)];
    private static readonly Color[] BrickTints = [new(0.62f, 0.27f, 0.19f), new(0.7f, 0.34f, 0.22f), new(0.5f, 0.3f, 0.24f), new(0.66f, 0.3f, 0.2f), new(0.72f, 0.45f, 0.3f), new(0.78f, 0.62f, 0.4f)];
    private static readonly Color[] SlateTints = [new(0.27f, 0.29f, 0.33f), new(0.36f, 0.27f, 0.26f), new(0.3f, 0.32f, 0.3f), new(0.32f, 0.34f, 0.4f)];

    private LotModels? _lotModels, _modernModels, _propModels;
    private ShaderMaterial? _houseMaterial, _modernMaterial, _propMaterial;
    /// <summary>Contact shadow boxes (<see cref="ContactShadows"/>) and their instance colours, one per building.</summary>
    private readonly List<(Transform3D Box, Color Colour)> _shadows = new();

    /// <summary>How dark a building's footprint shadow is, as a share of the shader's darkness: the ground right at its
    /// walls, where no sky reaches. Darker without the sun's shadows, when nothing else grounds a building.</summary>
    private static float FootStrength => SunShadows.Enabled ? 0.55f : 0.9f;

    /// <summary>Building instances drawn by the last rebuild (one world copy).</summary>
    public int Buildings { get; private set; }

    /// <summary>Triangles drawn by the last rebuild (one world copy).</summary>
    public int Triangles { get; private set; }

    public void Rebuild(IReadOnlyList<CitySite> sites)
    {
        foreach (var child in GetChildren()) child.QueueFree();
        var batches = new Dictionary<string, Batch>();
        Buildings = 0;
        _shadows.Clear();
        for (int i = 0; i < sites.Count; i++)
        {
            var site = sites[i];
            foreach (var lot in site.Plan.Lots)
            {
                if (lot.Kind is CityLotKind.ElevatedStation or CityLotKind.RailStation) AddStation(batches, i, site, lot);
                else
                {
                    AddFoundation(batches, i, site, lot);
                    if (lot.Kind is CityLotKind.Block or CityLotKind.Tower or CityLotKind.Slab) AddModern(batches, i, site, lot);
                    else AddResidence(batches, i, site, lot);
                }
                Buildings++;
            }
            AddSpaces(batches, i, site);
            AddStreetProps(batches, i, site);
        }
        Triangles = 0;
        foreach (var batch in batches.Values)
        {
            var multi = new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true, UseCustomData = true,
                Mesh = batch.Mesh, InstanceCount = batch.Instances.Count,
            };
            for (int i = 0; i < batch.Instances.Count; i++)
            {
                multi.SetInstanceTransform(i, batch.Instances[i].At);
                multi.SetInstanceColor(i, batch.Instances[i].Colour);
                multi.SetInstanceCustomData(i, batch.Instances[i].Custom);
            }
            // The far shells are what a city draws from a distance; they stand for the full models in the count.
            if (batch.Lod != Lod.Near) Triangles += batch.Instances.Count * TrianglesOf(batch.Mesh);
            foreach (float offset in copies)
            {
                var node = new MultiMeshInstance3D { Multimesh = multi, Position = batch.Anchor + new Vector3(offset, 0, 0), MaterialOverride = batch.Material };
                if (batch.Lod == Lod.Near) { node.VisibilityRangeEnd = NearRange; node.VisibilityRangeEndMargin = RangeMargin; }
                if (batch.Lod == Lod.Far) { node.VisibilityRangeBegin = NearRange; node.VisibilityRangeBeginMargin = RangeMargin; }
                SunShadows.MakeCaster(node);
                AddChild(node);
            }
        }
        AddContactShadows();
        AddGround(sites);
    }

    private static int TrianglesOf(Mesh mesh) => mesh.GetFaces().Length / 3;

    private static Batch BatchOf(Dictionary<string, Batch> batches, string key, Mesh mesh, ShaderMaterial material, Vector3 anchor, Lod lod)
    {
        if (!batches.TryGetValue(key, out var batch)) batches[key] = batch = new Batch(mesh, material, new(), anchor, lod);
        return batch;
    }

    /// <summary>The lowest and highest ground under a lot's corners and centre.</summary>
    private (float Low, float High) GroundSpan(CitySite site, CityLot lot)
    {
        float low = float.MaxValue, high = float.MinValue;
        foreach (var (cx, cz) in lot.Corners().Append((lot.X, lot.Z)))
        {
            float y = ground(site.Centre.X + (float)cx, site.Centre.Z + (float)cz);
            low = Mathf.Min(low, y);
            high = Mathf.Max(high, y);
        }
        return (low, high);
    }

    /// <summary>Draws the contact shadows AddLot collected, one batch in each wrap copy.</summary>
    private void AddContactShadows()
    {
        if (_shadows.Count == 0) return;
        var multi = new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true,
            Mesh = ContactShadows.Mesh, InstanceCount = _shadows.Count,
        };
        for (int i = 0; i < _shadows.Count; i++)
        {
            multi.SetInstanceTransform(i, _shadows[i].Box);
            multi.SetInstanceColor(i, _shadows[i].Colour);
        }
        foreach (float offset in copies)
            AddChild(new MultiMeshInstance3D
            {
                Multimesh = multi, Position = new Vector3(offset, 0, 0), MaterialOverride = ContactShadows.OverGround,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            });
    }

    /// <summary>A soft shadow on the ground round a building's foot, the shape of its footprint: the ground at a wall's
    /// foot sees less sky. Without the sun's shadows it is darker, and all that grounds the building.</summary>
    private void AddFootShadow(CitySite site, CityLot lot, float low, float height)
    {
        float up = Mathf.Min(height, 0.04f * (float)CityLayout.BuildingScale);
        var foot = new Vector3(site.Centre.X + (float)lot.X, low, site.Centre.Z + (float)lot.Z);
        _shadows.Add((ContactShadows.Footprint(foot, (float)lot.Yaw, (float)lot.Width, (float)lot.Depth, up),
            ContactShadows.FootprintColour(FootStrength * site.Fog)));
    }

    /// <summary>A repeatable pseudo-random number from a lot's seed and a salt for each choice.</summary>
    private static uint Hash(uint seed, int salt)
    {
        uint x = seed * 0x9E3779B9u ^ (uint)salt * 0xC2B2AE35u;
        x ^= x >> 15; x *= 0x2C1B3C6Du; x ^= x >> 12; x *= 0x297A2D39u; x ^= x >> 15;
        return x;
    }

    private static Color Pick(Color[] palette, uint seed, int salt) => palette[(int)(Hash(seed, salt) % (uint)palette.Length)];

    /// <summary>A small, repeatable shift in brightness and hue, so neighbours of the same kind differ.</summary>
    private static Color Shade(Color colour, uint seed, int salt)
    {
        uint x = seed * 0x9E3779B9u ^ (uint)salt * 0x85EBCA6Bu;
        x ^= x >> 15; x *= 0x2C1B3C6Du; x ^= x >> 12;
        float bright = 0.88f + 0.24f * (x & 0xff) / 255f;
        float warm = ((x >> 8) & 0xff) / 255f - 0.5f;
        return new Color(colour.R * bright * (1 + 0.06f * warm), colour.G * bright, colour.B * bright * (1 - 0.06f * warm));
    }
}
