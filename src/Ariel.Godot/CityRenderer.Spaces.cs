using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>The open blocks of a modern city's grid (<see cref="CitySpace"/>): trees scattered over a park's lawn, and a
/// fountain with a tree at each corner on a plaza. The lawn and paving under them are ground (CityRenderer.Ground.cs);
/// the props are models of the modern kit, drawn with the city_tower shader.</summary>
internal sealed partial class CityRenderer
{
    private static readonly Color Water = new(0.3f, 0.5f, 0.62f), Stone = new(0.8f, 0.77f, 0.7f);

    private void AddSpaces(Dictionary<string, Batch> batches, int siteIndex, CitySite site)
    {
        foreach (var space in site.Plan.Spaces)
        {
            uint seed = (uint)space.Variant;
            if (space.Kind == CitySpaceKind.Plaza)
            {
                AddProp(batches, siteIndex, site, "prop_fountain", space.X, space.Z, 0, Stone, Water, seed, 1.7f);
                double inset = space.Half * 0.75;
                for (int k = 0; k < 4; k++)
                    AddProp(batches, siteIndex, site, "prop_tree", space.X + (k % 2 == 0 ? -inset : inset),
                        space.Z + (k < 2 ? -inset : inset), k, Stone, Water, seed + (uint)k);
                continue;
            }
            // A park: a jittered 3 x 3 grid of trees, a few left out, broadleaf and conifer mixed.
            double step = space.Half * 2 / 3;
            for (int i = 0; i < 3; i++)
                for (int j = 0; j < 3; j++)
                {
                    uint h = Hash(seed, 10 + i * 3 + j);
                    if (h % 5 == 0) continue;
                    double x = space.X - space.Half + step * (i + 0.5) + ((h >> 8) % 100 / 100.0 - 0.5) * step * 0.5;
                    double z = space.Z - space.Half + step * (j + 0.5) + ((h >> 16) % 100 / 100.0 - 0.5) * step * 0.5;
                    AddProp(batches, siteIndex, site, (h >> 4) % 3 == 0 ? "prop_conifer" : "prop_tree", x, z, h % 628 / 100f,
                        Stone, Water, h);
                }
        }
    }

    /// <summary>Adds kit prop <paramref name="name"/> standing on the ground at tile-local (x, z), turned by yaw.</summary>
    private void AddProp(Dictionary<string, Batch> batches, int siteIndex, CitySite site, string name, double x, double z, float yaw,
        Color tint, Color accent, uint seed, float size = 1f)
    {
        var models = _modernModels ??= LotModels.Load(LotModels.ModernPath);
        float scale = size * (0.85f + 0.3f * (seed % 100) / 100f);
        float y = ground(site.Centre.X + (float)x, site.Centre.Z + (float)z) - site.Centre.Y;
        var at = new Transform3D(new Basis(Vector3.Up, yaw).Scaled(new Vector3(scale, scale, scale)), new Vector3((float)x, y, (float)z));
        Put(batches, siteIndex, site, models, ModernMaterial(), name, at, tint, accent, seed);
    }
}
