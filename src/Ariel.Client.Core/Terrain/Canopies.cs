using System.Collections.Concurrent;
using System.Text.Json;

namespace Ariel.Client.Terrain;

/// <summary>A tree's crown, as the shade it casts (<see cref="ChunkSunlight"/>): an upright ellipsoid over (X, Z) from
/// <see cref="Bottom"/> to <see cref="Top"/>, <see cref="Radius"/> across, standing on ground at <see cref="Base"/>, that
/// stops <see cref="Opacity"/> of the light through its middle.</summary>
public readonly record struct Canopy(double X, double Z, double Base, double Bottom, double Top, double Radius, double Opacity);

/// <summary>The crowns of the trees among a chunk's props (<see cref="ScatterInstance"/>), sized from each model's own
/// bounds, read from its file once and cached. Safe to use from several chunk workers at once.</summary>
public sealed class Canopies(GameCatalog catalog)
{
    /// <summary>The prop sets that are trees, and how much light the middle of a crown's shade stops: leafy woods most, bare
    /// winter trees least.</summary>
    private static readonly Dictionary<string, double> Opacities = new(StringComparer.Ordinal)
    {
        ["forest"] = 0.65, ["jungle"] = 0.75, ["forest_snow"] = 0.3,
    };

    /// <summary>How far a crown's shade spreads past the crown, as a share of its radius. The terrain carries sunlight only
    /// at its lattice points, a little apart for a single crown's shadow, so the trees of a wood lay a soft shade over its
    /// floor rather than one sharp shadow each.</summary>
    private const double Spread = 2.2;

    /// <summary>Share of a tree's height below its crown: the bare trunk.</summary>
    private const double Trunk = 0.35;

    private readonly ConcurrentDictionary<string, Bounds?> _bounds = new(StringComparer.Ordinal);

    /// <summary>The crowns of the trees among <paramref name="props"/>.</summary>
    public List<Canopy> Of(IEnumerable<ScatterInstance> props)
    {
        var result = new List<Canopy>();
        foreach (var prop in props)
        {
            if (!Opacities.TryGetValue(prop.Set, out double opacity)) continue;
            var paths = catalog.ScatterModels(prop.Set);
            if (prop.ModelIndex >= paths.Count || _bounds.GetOrAdd(paths[prop.ModelIndex], Read) is not { } bounds) continue;
            double scale = prop.Scale, height = bounds.Top * scale * prop.Stretch;
            result.Add(new(prop.X, prop.Z, prop.Y, prop.Y + height * Trunk, prop.Y + height, bounds.Radius * scale * Spread, opacity));
        }
        return result;
    }

    /// <summary>A model's height above its origin and its reach from its upright axis.</summary>
    private readonly record struct Bounds(double Top, double Radius);

    /// <summary>The bounds of a binary glTF model's meshes, from the minimum and maximum its POSITION accessors must state;
    /// null when the file cannot be read as one.</summary>
    private static Bounds? Read(string path)
    {
        try
        {
            using var stream = File.OpenRead(path);
            Span<byte> header = stackalloc byte[20];
            if (stream.Read(header) != 20 || header[0] != 'g' || header[1] != 'l' || header[2] != 'T' || header[3] != 'F') return null;
            int length = BitConverter.ToInt32(header[12..16]);
            var json = new byte[length];
            stream.ReadExactly(json);
            using var document = JsonDocument.Parse(json);
            var accessors = document.RootElement.GetProperty("accessors");
            double top = 0, radius = 0;
            foreach (var mesh in document.RootElement.GetProperty("meshes").EnumerateArray())
                foreach (var primitive in mesh.GetProperty("primitives").EnumerateArray())
                {
                    var accessor = accessors[primitive.GetProperty("attributes").GetProperty("POSITION").GetInt32()];
                    var min = accessor.GetProperty("min");
                    var max = accessor.GetProperty("max");
                    top = Math.Max(top, max[1].GetDouble());
                    foreach (int axis in new[] { 0, 2 })
                        radius = Math.Max(radius, Math.Max(-min[axis].GetDouble(), max[axis].GetDouble()));
                }
            return top > 0 ? new Bounds(top, radius) : null;
        }
        catch (Exception e) when (e is IOException or JsonException or KeyNotFoundException or InvalidOperationException or IndexOutOfRangeException)
        {
            return null;
        }
    }
}
