using Godot;

namespace Ariel.Client;

/// <summary>How far a turret may be moved without its guns passing into anything, in radians: how high its barrels rise,
/// and the least and most it trains from rest (below and above zero) <em>with them raised that high</em>.</summary>
internal readonly record struct ShipTurretArc(float Least, float Most, float Raise);

/// <summary>
/// The room each turret of a ship's model has, measured from the model: its barrels, as lines from their roots to the
/// muzzles, are raised, then swung out from rest until they meet the triangles of the hull and its fittings, or the gun
/// house of another turret (taken as a drum, since that one turns too). Rigging too thin to be seen at this scale does not
/// count.
/// </summary>
internal static class ShipTurretArcs
{
    private const float Step = 0.05f, Furthest = 2.1f, Margin = 0.08f;
    /// <summary>Half the thickness a barrel is given, with its clearance.</summary>
    private const float Thick = 0.009f;
    /// <summary>A triangle narrower than this is a face of a stay or a halyard.</summary>
    private const float Wire = 0.0024f;
    private static readonly float[] Raises = [0.45f, 0.35f, 0.25f, 0.15f];
    private static readonly Vector3[] Around =
        [Vector3.Zero, new(Thick, 0, 0), new(-Thick, 0, 0), new(0, Thick, 0), new(0, -Thick, 0)];

    private readonly record struct Triangle(Vector3 A, Vector3 B, Vector3 C)
    {
        /// <summary>The box round it, to pass over one that no barrel comes near without the finer test.</summary>
        public Aabb Box { get; } = new Aabb(A, Vector3.Zero).Expand(B).Expand(C);
    }
    private readonly record struct Drum(Vector3 At, float Radius, float Top);
    private readonly record struct Line(Vector3 From, Vector3 To);

    /// <summary>Instances of one model share their meshes, so each model is measured once.</summary>
    private static readonly Dictionary<ulong, ShipTurretArc[]> Measured = new();

    public static ShipTurretArc[] Of(Node3D model, IReadOnlyList<ShipTurret> turrets)
    {
        ulong key = turrets[0].Node is MeshInstance3D { Mesh: { } mesh } ? mesh.GetInstanceId() : 0;
        if (key != 0 && Measured.TryGetValue(key, out var known) && known.Length == turrets.Count) return known;
        var arcs = Measure(model, turrets);
        if (key != 0) Measured[key] = arcs;
        return arcs;
    }

    private static ShipTurretArc[] Measure(Node3D model, IReadOnlyList<ShipTurret> turrets)
    {
        var fixedParts = new List<Triangle>();
        var houses = new List<Vector3>[turrets.Count];
        var places = new Transform3D[turrets.Count];
        for (int i = 0; i < houses.Length; i++) houses[i] = new();
        Visit(model, Transform3D.Identity, -1);

        var arcs = new ShipTurretArc[turrets.Count];
        for (int i = 0; i < turrets.Count; i++)
        {
            var drums = new List<Drum>();
            for (int other = 0; other < turrets.Count; other++)
                if (other != i) drums.Add(DrumOf(places[other].Origin, houses[other]));
            arcs[i] = ArcOf(turrets[i], places[i].Origin, fixedParts, drums);
        }
        return arcs;

        // turret: the turret a node rides, or -1 for the rest of the ship.
        void Visit(Node node, Transform3D toModel, int turret)
        {
            for (int i = 0; i < turrets.Count; i++)
                if (turrets[i].Node == node)
                {
                    turret = i;
                    places[i] = toModel;
                }
            bool barrels = turret >= 0 && turrets[turret].Elevation == node;
            if (node is MeshInstance3D { Mesh: { } mesh } && !barrels)
                for (int surface = 0; surface < mesh.GetSurfaceCount(); surface++)
                {
                    var arrays = mesh.SurfaceGetArrays(surface);
                    var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                    var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
                    if (turret >= 0)
                        foreach (var point in points) houses[turret].Add(toModel * point);
                    else
                        for (int i = 0; i + 2 < indices.Length; i += 3)
                        {
                            var t = new Triangle(toModel * points[indices[i]], toModel * points[indices[i + 1]],
                                toModel * points[indices[i + 2]]);
                            if (!Thin(t)) fixedParts.Add(t);
                        }
                }
            foreach (var child in node.GetChildren())
                Visit(child, child is Node3D spatial ? toModel * spatial.Transform : toModel, turret);
        }
    }

    private static bool Thin(Triangle t)
    {
        float longest = Mathf.Max(t.A.DistanceTo(t.B), Mathf.Max(t.B.DistanceTo(t.C), t.C.DistanceTo(t.A)));
        return (t.B - t.A).Cross(t.C - t.A).Length() < Wire * longest;
    }

    private static Drum DrumOf(Vector3 at, List<Vector3> points)
    {
        float radius = 0, top = at.Y;
        foreach (var point in points)
        {
            radius = Mathf.Max(radius, new Vector2(point.X - at.X, point.Z - at.Z).Length());
            top = Mathf.Max(top, point.Y);
        }
        return new(at, radius, top);
    }

    private static ShipTurretArc ArcOf(ShipTurret turret, Vector3 pivot, List<Triangle> fixedParts, List<Drum> drums)
    {
        // The barrels in the turret's frame: from level with their roots out to each muzzle.
        var root = turret.Elevation?.Position ?? Vector3.Zero;
        var lines = new List<Line>();
        float reach = 0;
        foreach (var child in turret.Node.GetChildren())
        {
            if (child is not Node3D muzzle || !((string)muzzle.Name).StartsWith("muzzle", StringComparison.Ordinal)) continue;
            var tip = muzzle.Position;
            var from = turret.Elevation != null ? new Vector3(tip.X, root.Y, root.Z) : new Vector3(tip.X, tip.Y, 0);
            lines.Add(new(from, tip));
            reach = Mathf.Max(reach, tip.Length() + tip.Y);
        }
        if (lines.Count == 0) return default;

        var near = new List<Triangle>();
        foreach (var t in fixedParts)
        {
            var centre = (t.A + t.B + t.C) / 3;
            float size = Mathf.Max(centre.DistanceTo(t.A), Mathf.Max(centre.DistanceTo(t.B), centre.DistanceTo(t.C)));
            if (new Vector2(centre.X - pivot.X, centre.Z - pivot.Z).Length() <= reach + size) near.Add(t);
        }
        // What the guns already touch at rest is how the ship was built, not something in their way.
        var placedLines = new Line[lines.Count * Around.Length];
        var swept = Sweep(0, 0);
        near.RemoveAll(t => Meets(swept, t));

        // Guns built to fire over another turret clear all of it that lies under them.
        for (int i = 0; i < drums.Count; i++)
            foreach (var line in lines)
                if (Under(Placed(line, Vector3.Zero, Basis.Identity, Basis.Identity), drums[i]) is { } height)
                    drums[i] = drums[i] with { Top = Mathf.Min(drums[i].Top, height - 1.5f * Thick) };

        float raise = 0;
        if (turret.Elevation != null)
            foreach (float most in Raises)
                if (Clear(0, most / 2) && Clear(0, most))
                {
                    raise = most;
                    break;
                }
        return new(Reach(-1), Reach(1), raise);

        float Reach(float way)
        {
            float clear = 0;
            while (clear < Furthest)
            {
                float next = way * (clear + Step);
                if (!Clear(next, raise)) break;
                clear += Step;
            }
            return way * Mathf.Max(clear - Margin, 0);
        }

        Line Placed(Line line, Vector3 offset, Basis lift, Basis turn) =>
            new(pivot + turn * (root + lift * (line.From + offset - root)),
                pivot + turn * (root + lift * (line.To + offset - root)));

        Basis Lift(float raised) => new(Vector3.Right, turret.RestYaw == 0 ? -raised : raised);

        // Every line the barrels fill with the turret posed so, into placedLines; returns the box round them.
        Aabb Sweep(float angle, float raised)
        {
            Basis lift = Lift(raised), turn = new(Vector3.Up, angle);
            var box = new Aabb();
            int n = 0;
            foreach (var line in lines)
                foreach (var offset in Around)
                {
                    var placed = Placed(line, offset, lift, turn);
                    box = n == 0 ? new Aabb(placed.From, Vector3.Zero).Expand(placed.To) : box.Expand(placed.From).Expand(placed.To);
                    placedLines[n++] = placed;
                }
            return box;
        }

        bool Meets(Aabb box, Triangle t)
        {
            if (!box.Intersects(t.Box)) return false;
            foreach (var line in placedLines)
                if (Crosses(line, t)) return true;
            return false;
        }

        bool Clear(float angle, float raised)
        {
            var box = Sweep(angle, raised);
            foreach (var t in near)
                if (Meets(box, t)) return false;
            Basis lift = Lift(raised), turn = new(Vector3.Up, angle);
            foreach (var line in lines)
            {
                var placed = Placed(line, Vector3.Zero, lift, turn);
                foreach (var drum in drums)
                    if (Under(placed, drum) is { } height && height < drum.Top + Thick) return false;
            }
            return true;
        }
    }

    /// <summary>The lowest a line passes over (or through) a drum's plan, or null where it misses it.</summary>
    private static float? Under(Line line, Drum drum)
    {
        float? lowest = null;
        for (int i = 1; i <= 8; i++)
        {
            var point = line.From.Lerp(line.To, i / 8f);
            if (new Vector2(point.X - drum.At.X, point.Z - drum.At.Z).Length() < drum.Radius + Thick)
                lowest = Mathf.Min(lowest ?? point.Y, point.Y);
        }
        return lowest;
    }

    /// <summary>Whether a line passes through a triangle (Möller and Trumbore).</summary>
    private static bool Crosses(Line line, Triangle t)
    {
        Vector3 way = line.To - line.From, one = t.B - t.A, two = t.C - t.A;
        var across = way.Cross(two);
        float det = one.Dot(across);
        if (Mathf.Abs(det) < 1e-12f) return false;
        var from = line.From - t.A;
        float u = from.Dot(across) / det;
        if (u < 0 || u > 1) return false;
        var up = from.Cross(one);
        float v = way.Dot(up) / det;
        if (v < 0 || u + v > 1) return false;
        float along = two.Dot(up) / det;
        return along >= 0 && along <= 1;
    }
}
