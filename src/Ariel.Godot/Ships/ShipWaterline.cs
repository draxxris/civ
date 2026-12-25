using Godot;

namespace Ariel.Client;

/// <summary>
/// The outline a ship's hull cuts in the water at rest, in the ship's frame: from where the stem meets the sea
/// (<see cref="Bow"/>) to where the stern leaves it (<see cref="Stern"/>), with the hull's half-breadth along the way.
/// Measured from the model's own triangles, so figureheads, bowsprits, overhangs, sails and oars play no part.
/// </summary>
internal sealed class ShipWaterline
{
    private const int Stations = 12;
    private const float Slack = 0.004f;
    /// <summary>How far above its lowest point a hull that does not reach the water is cut instead.</summary>
    private const float ShoalCut = 0.03f;

    /// <summary>Instances of one model share their meshes, so each model is measured once.</summary>
    private static readonly Dictionary<ulong, ShipWaterline> Measured = new();

    private readonly float[] _z = new float[Stations], _half = new float[Stations];

    public int Count => Stations;
    public float Bow => _z[0];
    public float Stern => _z[Stations - 1];
    public float Length => Bow - Stern;
    /// <summary>The widest half-breadth on the water.</summary>
    public float HalfBeam { get; private set; }
    public float SternHalf => _half[Stations - 1];

    /// <summary>A station from the bow (0) aft: how far forward it is and how wide the hull is there.</summary>
    public (float Z, float Half) At(int station) => (_z[station], _half[station]);

    /// <summary>The waterline of <paramref name="model"/>, as it hangs at rest, at <paramref name="height"/>.</summary>
    public static ShipWaterline Of(Node3D model, float height)
    {
        ulong key = FirstMesh(model)?.GetInstanceId() ?? 0;
        if (key != 0 && Measured.TryGetValue(key, out var known)) return known;
        var triangles = Hull(model);
        var line = new ShipWaterline();
        line.Cut(triangles, height);
        if (key != 0) Measured[key] = line;
        return line;
    }

    /// <summary>The lines in which the hull's sides meet the level <paramref name="height"/>, whatever their shape: unlike
    /// the stations, they follow pods and outriggers.</summary>
    public static List<(Vector3, Vector3)> Outline(Node3D model, float height)
    {
        var triangles = Hull(model);
        var segments = Slice(triangles, height);
        if (segments.Count > 0) return segments;
        float lowest = float.MaxValue;
        foreach (var point in triangles) lowest = Mathf.Min(lowest, point.Y);
        return Slice(triangles, lowest + ShoalCut);
    }

    /// <summary>The hull's triangles in the ship's frame, as it hangs at rest, three points each.</summary>
    public static List<Vector3> Hull(Node3D model)
    {
        var triangles = new List<Vector3>();
        Gather(model, model.Transform, triangles);
        return triangles;
    }

    /// <summary>Parts that are not the hull: they may reach the water, but do not part it.</summary>
    private static bool Fitting(string name) =>
        name.StartsWith("oar_", StringComparison.Ordinal) || name.StartsWith("sail", StringComparison.Ordinal)
        || name.StartsWith("flag", StringComparison.Ordinal) || name.StartsWith("propeller", StringComparison.Ordinal);

    private static Mesh? FirstMesh(Node node)
    {
        if (node is MeshInstance3D { Mesh: { } mesh }) return mesh;
        foreach (var child in node.GetChildren())
            if (FirstMesh(child) is { } found) return found;
        return null;
    }

    private static void Gather(Node node, Transform3D toShip, List<Vector3> triangles)
    {
        if (node is MeshInstance3D { Mesh: { } mesh })
            for (int surface = 0; surface < mesh.GetSurfaceCount(); surface++)
            {
                var arrays = mesh.SurfaceGetArrays(surface);
                var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
                int count = indices.Length > 0 ? indices.Length : vertices.Length;
                for (int i = 0; i < count; i++) triangles.Add(toShip * vertices[indices.Length > 0 ? indices[i] : i]);
            }
        foreach (var child in node.GetChildren())
            if (child is Node3D spatial && !Fitting(spatial.Name))
                Gather(spatial, toShip * spatial.Transform, triangles);
    }

    private void Cut(List<Vector3> triangles, float height)
    {
        float lowest = float.MaxValue;
        foreach (var point in triangles) lowest = Mathf.Min(lowest, point.Y);
        var segments = Slice(triangles, height);
        if (segments.Count == 0) segments = Slice(triangles, lowest + ShoalCut);
        if (segments.Count == 0) return;
        float bow = float.MinValue, stern = float.MaxValue;
        foreach (var (a, b) in segments)
        {
            bow = Mathf.Max(bow, Mathf.Max(a.Z, b.Z));
            stern = Mathf.Min(stern, Mathf.Min(a.Z, b.Z));
        }
        for (int i = 0; i < Stations; i++)
        {
            // Closer together towards the bow, where the outline turns fastest.
            float z = Mathf.Lerp(bow, stern, Mathf.Pow(i / (Stations - 1f), 1.4f));
            float half = 0;
            foreach (var (a, b) in segments)
            {
                if (z < Mathf.Min(a.Z, b.Z) - Slack || z > Mathf.Max(a.Z, b.Z) + Slack) continue;
                float run = b.Z - a.Z;
                float x = Mathf.Abs(run) < Slack
                    ? Mathf.Max(Mathf.Abs(a.X), Mathf.Abs(b.X))
                    : Mathf.Abs(Mathf.Lerp(a.X, b.X, Mathf.Clamp((z - a.Z) / run, 0, 1)));
                half = Mathf.Max(half, x);
            }
            _z[i] = z;
            _half[i] = half;
            HalfBeam = Mathf.Max(HalfBeam, half);
        }
    }

    /// <summary>The lines the level plane at <paramref name="height"/> cuts across the triangles.</summary>
    private static List<(Vector3, Vector3)> Slice(List<Vector3> triangles, float height)
    {
        var segments = new List<(Vector3, Vector3)>();
        Span<Vector3> crossing = stackalloc Vector3[3];
        for (int t = 0; t + 2 < triangles.Count; t += 3)
        {
            int found = 0;
            for (int edge = 0; edge < 3; edge++)
            {
                Vector3 a = triangles[t + edge], b = triangles[t + (edge + 1) % 3];
                if (a.Y > height != b.Y > height) crossing[found++] = a.Lerp(b, (height - a.Y) / (b.Y - a.Y));
            }
            if (found == 2) segments.Add((crossing[0], crossing[1]));
        }
        return segments;
    }
}
