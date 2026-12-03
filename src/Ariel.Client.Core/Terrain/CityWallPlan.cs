namespace Ariel.Client.Terrain;

/// <summary>The parts of a wall kit model. Each one is authored at its own origin with local +Z facing out of the
/// city and local +X running along the wall.</summary>
public enum WallPartKind
{
    /// <summary>One module of curtain wall, tiled along every wall edge.</summary>
    Curtain,
    /// <summary>A tower on every corner of the outline.</summary>
    Tower,
    /// <summary>The gate, in the middle of the gate edge.</summary>
    Gate,
    /// <summary>One module of ditch, tiled outside the curtain (a ground part).</summary>
    Ditch,
    /// <summary>The causeway over the ditch in front of the gate (a ground part).</summary>
    Bridge,
}

/// <summary>
/// The measurements of a wall kit, in world units. CurtainLength and DitchLength are the module lengths along local X;
/// TowerHalf is the tower's half width; GateHalf is the gate's half width along the wall; DitchOffset is how far out
/// of the wall line the ditch runs. A kit without a ditch has DitchLength 0. Footprints are the convex outlines of each
/// part seen from above, in part-local coordinates, for the parts the kit has.
/// </summary>
public sealed record WallKit(double CurtainLength, double TowerHalf, double GateHalf, double DitchLength, double DitchOffset,
    IReadOnlyDictionary<WallPartKind, (double X, double Z)[]> Footprints)
{
    public bool HasDitch => DitchLength > 0;
}

/// <summary>One placed kit part, relative to the city tile centre. Yaw turns about +Y as Godot's
/// <c>Basis(Vector3.Up, yaw)</c> does, so local +Z ends at (sin yaw, cos yaw). Stretch scales the part along local X,
/// so curtain and ditch modules fill each edge exactly.</summary>
public readonly record struct WallPart(WallPartKind Kind, double X, double Z, double Yaw, double Stretch);

/// <summary>The input for one wall plan. Seed makes the shape repeatable; Standable says whether a tile-local point may
/// carry wall (the renderer answers true on the city's own tile and checks the ground on its neighbours).</summary>
public sealed record CityWallInput(int Seed, WallKit Kit, Func<double, double, bool> Standable);

/// <summary>A planned wall: the parts to draw and the ring the city layout builds within.</summary>
public sealed record CityWallPlan(IReadOnlyList<WallPart> Parts, CityWalls Walls)
{
    /// <summary>Hex distance of an outline corner when the ground beyond the tile refuses wall: inside the city's own
    /// tile, where the old hexagonal ring stood.</summary>
    public const double Home = 0.75;
    /// <summary>Range of hex distance an outline corner reaches toward, when the ground allows.</summary>
    public const double MinReach = 0.86, MaxReach = 1.06;
    /// <summary>Half the angle the gate edge spans, either side of the gate direction.</summary>
    public const double GateSpread = 0.42;
    /// <summary>The gate looks front-left (toward the camera, +Z, and -X), clear of the unit standing at front-right.</summary>
    public static readonly double GateAngle = 2 * Math.PI / 3;
    /// <summary>The ground is checked this far out of the wall line too, for the towers' and the ditch's footprint.</summary>
    public const double Margin = 0.2;
    /// <summary>Spacing of ground checks along an edge.</summary>
    private const double SampleStep = 0.04;
    /// <summary>Shrink passes before a refused corner falls back to <see cref="Home"/>.</summary>
    private const int ShrinkPasses = 4;

    /// <summary>
    /// Plans a wall round a city tile. The outline is star-shaped about the tile centre: a fixed gate edge plus four to
    /// five corners at jittered angles, each reaching a random distance beyond the tile edge. Corners whose wall would
    /// cross refused ground pull back toward the tile, down to <see cref="Home"/>. Then up to three rectangular
    /// bastions jut out of the longer edges, where the ground allows. The outline depends only on the seed and the
    /// ground, never on the kit, so a city keeps its wall shape when it upgrades to a higher wall. Towers stand on every
    /// corner, curtain modules fill the edges, and the gate stands in the middle of the gate edge; a kit with a ditch
    /// runs it outside every edge, with a bridge before the gate.
    /// </summary>
    public static CityWallPlan Plan(CityWallInput input)
    {
        var outline = Outline(input.Seed, input.Standable);
        var parts = new List<WallPart>();
        var kit = input.Kit;
        int n = outline.Count;
        // Towers stand on the outward corners; at a bastion's inner corner the two curtains simply meet.
        var towered = Enumerable.Range(0, n).Select(i => !Reflex(outline, i)).ToArray();
        for (int i = 0; i < n; i++)
        {
            if (!towered[i]) continue;
            var (px, pz) = outline[i];
            var (nx, nz) = CornerNormal(outline, i);
            parts.Add(new WallPart(WallPartKind.Tower, px, pz, Math.Atan2(nx, nz), 1));
        }
        for (int i = 0; i < n; i++)
        {
            var a = outline[i];
            var b = outline[(i + 1) % n];
            bool gate = i == 0;
            double length = Distance(a, b);
            // A curtain tucks under a tower, or runs a little past a bare inner corner so the two curtains overlap.
            double start = towered[i] ? kit.TowerHalf * 0.8 : -Thickness(kit) / 2;
            double end = length - (towered[(i + 1) % n] ? kit.TowerHalf * 0.8 : -Thickness(kit) / 2);
            if (gate)
            {
                double mid = length / 2;
                Fill(parts, kit, WallPartKind.Curtain, kit.CurtainLength, a, b, start, mid - kit.GateHalf * 0.95, 0);
                Fill(parts, kit, WallPartKind.Curtain, kit.CurtainLength, a, b, mid + kit.GateHalf * 0.95, end, 0);
                parts.Add(At(WallPartKind.Gate, a, b, mid, 0, 1));
            }
            else Fill(parts, kit, WallPartKind.Curtain, kit.CurtainLength, a, b, start, end, 0);
            if (!kit.HasDitch) continue;
            // At a reflex corner (a bastion's inner corner) the ditches of the two edges would cross: trim them back.
            double trimA = kit.TowerHalf * 1.3 + (Reflex(outline, i) ? kit.DitchOffset * 1.5 : 0);
            double trimB = kit.TowerHalf * 1.3 + (Reflex(outline, (i + 1) % n) ? kit.DitchOffset * 1.5 : 0);
            if (gate)
            {
                double mid = length / 2, half = kit.Footprints.TryGetValue(WallPartKind.Bridge, out var bridge)
                    ? bridge.Max(p => Math.Abs(p.X)) : kit.GateHalf * 0.5;
                Fill(parts, kit, WallPartKind.Ditch, kit.DitchLength, a, b, trimA, mid - half - 0.005, kit.DitchOffset);
                Fill(parts, kit, WallPartKind.Ditch, kit.DitchLength, a, b, mid + half + 0.005, length - trimB, kit.DitchOffset);
                if (kit.Footprints.ContainsKey(WallPartKind.Bridge))
                    parts.Add(At(WallPartKind.Bridge, a, b, mid, kit.DitchOffset, 1));
            }
            else Fill(parts, kit, WallPartKind.Ditch, kit.DitchLength, a, b, trimA, length - trimB, kit.DitchOffset);
        }
        var obstacles = new List<(double X, double Z)[]>();
        foreach (var part in parts)
            if (kit.Footprints.TryGetValue(part.Kind, out var footprint)) obstacles.Add(Place(footprint, part));
        double outer = 0;
        foreach (var obstacle in obstacles)
            foreach (var (x, z) in obstacle) outer = Math.Max(outer, CityWalls.Beyond(outline, x, z));
        return new CityWallPlan(parts, new CityWalls(outline, obstacles, GateAngle, outer));
    }

    /// <summary>The star-shaped outline, counter-clockwise in (x, z) from the gate edge's first corner.</summary>
    public static IReadOnlyList<(double X, double Z)> Outline(int seed, Func<double, double, bool> standable)
    {
        var random = new Random(seed);
        // Corner angles: the gate edge from GateAngle - GateSpread to GateAngle + GateSpread, then the rest of the turn
        // shared among the others, each jittered by up to a third of its share.
        int others = 4 + random.Next(2);
        var angles = new List<double> { GateAngle - GateSpread, GateAngle + GateSpread };
        double span = (Math.Tau - 2 * GateSpread) / (others + 1);
        for (int k = 1; k <= others; k++)
            angles.Add(GateAngle + GateSpread + span * (k + (random.NextDouble() - 0.5) * 0.66));
        double gateReach = Lerp(MinReach, MaxReach, random.NextDouble() * 0.5);
        var reach = angles.Select((_, k) => k < 2 ? gateReach : Lerp(MinReach, MaxReach, random.NextDouble())).ToArray();
        // Bastion choices are drawn up front, so the ground never changes which random numbers a later choice gets.
        var bastions = angles.Select(_ => (Roll: random.NextDouble(), Centre: Lerp(0.38, 0.62, random.NextDouble()),
            Width: Lerp(0.36, 0.5, random.NextDouble()), Depth: Lerp(0.22, 0.34, random.NextDouble()))).ToArray();

        (double X, double Z) Corner(int k) => Toward(angles[k], reach[k]);
        int n = angles.Count;
        for (int pass = 0; pass <= ShrinkPasses; pass++)
        {
            bool moved = false;
            for (int k = 0; k < n; k++)
            {
                if (reach[k] <= Home) continue;
                var p = Corner(k);
                if (EdgeStands(Corner((k + n - 1) % n), p, standable) && EdgeStands(p, Corner((k + 1) % n), standable)) continue;
                reach[k] = pass == ShrinkPasses ? Home : Home + (reach[k] - Home) * 0.5;
                moved = true;
            }
            // The gate edge stays straight across the gate direction: its corners share the smaller reach.
            reach[0] = reach[1] = Math.Min(reach[0], reach[1]);
            if (!moved) break;
        }

        var outline = new List<(double X, double Z)>();
        int juts = 0;
        for (int k = 0; k < n; k++)
        {
            var a = Corner(k);
            var b = Corner((k + 1) % n);
            outline.Add(a);
            var bastion = bastions[k];
            if (k == 0 || juts >= 3 || bastion.Roll > 0.6) continue;
            double length = Distance(a, b);
            double width = bastion.Width * length, depth = bastion.Depth;
            if (width < 0.3) continue;
            var (ex, ez) = ((b.X - a.X) / length, (b.Z - a.Z) / length);
            var (nx, nz) = (ez, -ex);
            double t0 = bastion.Centre * length - width / 2, t1 = t0 + width;
            var p0 = (a.X + ex * t0, a.Z + ez * t0);
            var p1 = (a.X + ex * t1, a.Z + ez * t1);
            var q0 = (p0.Item1 + nx * depth, p0.Item2 + nz * depth);
            var q1 = (p1.Item1 + nx * depth, p1.Item2 + nz * depth);
            // The bastion must keep the outline star-shaped (its corners in angle order) and stand on good ground.
            if (!InOrder(a, p0, q0, q1, p1, b)) continue;
            if (!EdgeStands(p0, q0, standable) || !EdgeStands(q0, q1, standable) || !EdgeStands(q1, p1, standable)) continue;
            outline.AddRange([p0, q0, q1, p1]);
            juts++;
        }
        return outline;
    }

    /// <summary>The curtain's thickness across the wall (its footprint's extent along local Z).</summary>
    private static double Thickness(WallKit kit) => kit.Footprints.TryGetValue(WallPartKind.Curtain, out var footprint)
        ? footprint.Max(p => p.Z) - footprint.Min(p => p.Z) : 0;

    /// <summary>True when every check along the edge, on the wall line and <see cref="Margin"/> out of it, stands.</summary>
    private static bool EdgeStands((double X, double Z) a, (double X, double Z) b, Func<double, double, bool> standable)
    {
        double length = Distance(a, b);
        if (length < 1e-9) return standable(a.X, a.Z);
        var (nx, nz) = ((b.Z - a.Z) / length, -(b.X - a.X) / length);
        int steps = Math.Max(1, (int)Math.Ceiling(length / SampleStep));
        for (int s = 0; s <= steps; s++)
        {
            double t = s / (double)steps;
            double x = a.X + (b.X - a.X) * t, z = a.Z + (b.Z - a.Z) * t;
            if (!standable(x, z) || !standable(x + nx * Margin, z + nz * Margin)) return false;
        }
        return true;
    }

    /// <summary>True when the points turn steadily counter-clockwise about the centre, by less than half a turn.</summary>
    private static bool InOrder(params (double X, double Z)[] points)
    {
        for (int i = 0; i + 1 < points.Length; i++)
        {
            var (ax, az) = points[i];
            var (bx, bz) = points[i + 1];
            if (ax * bz - az * bx <= 1e-6) return false;
        }
        return true;
    }

    /// <summary>Lays modules of one kind end to end along edge a-b from <paramref name="from"/> to
    /// <paramref name="to"/> (distances from a), <paramref name="offset"/> out of the wall line, stretched to fit.</summary>
    private static void Fill(List<WallPart> parts, WallKit kit, WallPartKind kind, double module, (double X, double Z) a,
        (double X, double Z) b, double from, double to, double offset)
    {
        double length = to - from;
        if (length < module * 0.35) return;
        int count = Math.Max(1, (int)Math.Round(length / module));
        double each = length / count;
        for (int k = 0; k < count; k++) parts.Add(At(kind, a, b, from + each * (k + 0.5), offset, each / module));
    }

    /// <summary>A part at distance <paramref name="along"/> from a on edge a-b, <paramref name="offset"/> out of it,
    /// facing out.</summary>
    private static WallPart At(WallPartKind kind, (double X, double Z) a, (double X, double Z) b, double along, double offset,
        double stretch)
    {
        double length = Distance(a, b);
        var (ex, ez) = ((b.X - a.X) / length, (b.Z - a.Z) / length);
        var (nx, nz) = (ez, -ex);
        return new WallPart(kind, a.X + ex * along + nx * offset, a.Z + ez * along + nz * offset, Math.Atan2(nx, nz), stretch);
    }

    /// <summary>A footprint moved to a placed part: stretched along X, turned by yaw and moved.</summary>
    private static (double X, double Z)[] Place((double X, double Z)[] footprint, WallPart part)
    {
        double c = Math.Cos(part.Yaw), s = Math.Sin(part.Yaw);
        // Basis(Up, yaw): local +X goes to (cos, -sin), local +Z to (sin, cos).
        return footprint.Select(p => (part.X + p.X * part.Stretch * c + p.Z * s, part.Z - p.X * part.Stretch * s + p.Z * c)).ToArray();
    }

    /// <summary>The outward direction at a corner: the mean of its two edges' outward normals.</summary>
    private static (double X, double Z) CornerNormal(IReadOnlyList<(double X, double Z)> outline, int i)
    {
        int n = outline.Count;
        var (ax, az) = EdgeNormal(outline[(i + n - 1) % n], outline[i]);
        var (bx, bz) = EdgeNormal(outline[i], outline[(i + 1) % n]);
        double x = ax + bx, z = az + bz, length = Math.Sqrt(x * x + z * z);
        return length < 1e-9 ? (bx, bz) : (x / length, z / length);
    }

    private static (double X, double Z) EdgeNormal((double X, double Z) a, (double X, double Z) b)
    {
        double length = Distance(a, b);
        return ((b.Z - a.Z) / length, -(b.X - a.X) / length);
    }

    /// <summary>True when the outline turns clockwise at corner i (an inner corner of a bastion).</summary>
    private static bool Reflex(IReadOnlyList<(double X, double Z)> outline, int i)
    {
        int n = outline.Count;
        var (px, pz) = outline[(i + n - 1) % n];
        var (cx, cz) = outline[i];
        var (qx, qz) = outline[(i + 1) % n];
        return (cx - px) * (qz - cz) - (cz - pz) * (qx - cx) < 0;
    }

    /// <summary>The point at hex distance <paramref name="hexDistance"/> in direction <paramref name="angle"/>.</summary>
    private static (double X, double Z) Toward(double angle, double hexDistance)
    {
        double x = Math.Cos(angle), z = Math.Sin(angle);
        double r = hexDistance / CityLayout.HexDistance(x, z);
        return (x * r, z * r);
    }

    private static double Distance((double X, double Z) a, (double X, double Z) b) =>
        Math.Sqrt((b.X - a.X) * (b.X - a.X) + (b.Z - a.Z) * (b.Z - a.Z));

    private static double Lerp(double a, double b, double t) => a + (b - a) * t;
}
