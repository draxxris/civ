using Ariel.Game;

namespace Ariel.Client.Terrain;

/// <summary>A point where one bank of a river meets the coast it runs into: just out past the river's waterline, at the
/// first place inland from the mouth where the sea no longer covers that bank (<see cref="TerrainField.Flooded"/>).
/// <see cref="OutX"/>/<see cref="OutZ"/> is the unit direction away from the river across its bank, <see cref="UpX"/>/
/// <see cref="UpZ"/> the unit direction upstream along it. <see cref="Seam"/> is the line where the river's bank meets the
/// coast's beach, as x, z pairs: the waterline of that bank from the corner down to the river's open end, under the sea.
/// <see cref="Key"/> tells the corners apart for deterministic hashes.</summary>
public readonly record struct MouthCorner(double X, double Z, int Tile, double OutX, double OutZ, double UpX, double UpZ,
    double[] Seam, int Key)
{
    /// <summary>Length of the <see cref="Seam"/>, in world units.</summary>
    public double SeamLength
    {
        get
        {
            double length = 0;
            for (int i = 2; i < Seam.Length; i += 2) length += Math.Sqrt(Math.Pow(Seam[i] - Seam[i - 2], 2) + Math.Pow(Seam[i + 1] - Seam[i - 1], 2));
            return length;
        }
    }

    /// <summary>The point the given share of the way along the <see cref="Seam"/>, from the corner.</summary>
    public (double X, double Z) AlongSeam(double share)
    {
        double left = Math.Clamp(share, 0, 1) * SeamLength;
        for (int i = 2; i < Seam.Length; i += 2)
        {
            double dx = Seam[i] - Seam[i - 2], dz = Seam[i + 1] - Seam[i - 1], step = Math.Sqrt(dx * dx + dz * dz);
            if (left <= step && step > 0) return (Seam[i - 2] + dx * left / step, Seam[i - 1] + dz * left / step);
            left -= step;
        }
        return (Seam[^2], Seam[^1]);
    }
}

/// <summary>Where a point lies against the nearest river mouth's seam (<see cref="MouthCorner.Seam"/>): <see cref="Gap"/>
/// its distance from the seam, and <see cref="Up"/> that distance stretched by how far the beach has thinned there (see
/// <see cref="RiverMouths.ShoreAt"/>), so a beach drawn out to a set <see cref="Up"/> narrows to nothing at the corner.
/// Both are at most <see cref="RiverMouths.ShoreReach"/>.</summary>
public readonly record struct MouthShore(double Gap, double Up)
{
    /// <summary>A point far from any mouth.</summary>
    public static readonly MouthShore None = new(RiverMouths.ShoreReach, RiverMouths.ShoreReach);
}

/// <summary>Finds the corners where rivers meet the coast (see <see cref="MouthCorner"/>), where the river's bank and the
/// coast's beach meet and the renderer sets a clump of boulders and reeds over the join (see
/// <see cref="ScatterPlanner"/>).</summary>
public static class RiverMouths
{
    /// <summary>How far out past the waterline a corner lies, in world units: on the bank, clear of the water.</summary>
    private const double PastWaterline = 0.03;

    /// <summary>Every mouth corner of the field's rivers: two for each river end that opens into the sea or a lake, except a
    /// mouth that falls off a sea cliff, which is nothing but its waterfall.</summary>
    public static IReadOnlyList<MouthCorner> Find(TerrainField field)
    {
        var rivers = field.Rivers;
        var result = new List<MouthCorner>();
        for (int l = 0; l < rivers.Curves.Count; l++)
        {
            var c = rivers.Curves[l];
            if (c.Fall is { Course: FallCourse.Sea }) continue;
            foreach (bool atStart in new[] { true, false })
            {
                if (!rivers.Graph.IsOpen(atStart ? c.Link.A : c.Link.B)) continue;
                foreach (int side in new[] { -1, 1 })
                    if (Corner(field, l, atStart, side, (l * 2 + (atStart ? 0 : 1)) * 2 + (side > 0 ? 1 : 0)) is { } corner)
                        result.Add(corner);
            }
        }
        return result;
    }

    /// <summary>The corner on one side of a curve's open end: walking inland from the end, on up the river through each
    /// node where it simply runs on into the next curve, the first sample whose bank point the sea does not cover; null if
    /// the sea covers the bank up to a junction or a few curves in. The bank points walked past under the sea make its
    /// seam.</summary>
    private static MouthCorner? Corner(TerrainField field, int curve, bool atStart, int side, int key)
    {
        var rivers = field.Rivers;
        var under = new List<double>();
        for (int hop = 0; hop < MaxCurves; hop++)
        {
            var c = rivers.Curves[curve];
            int step = atStart ? 1 : -1;
            for (int k = 0, i = atStart ? 0 : c.Count - 1; k < c.Count; k++, i += step)
            {
                // The side keeps to one bank whichever way each curve runs.
                double outX = -c.TZ[i] * side * step, outZ = c.TX[i] * side * step, reach = c.Width[i] + PastWaterline;
                double x = c.X[i] + outX * reach, z = c.Z[i] + outZ * reach;
                if (field.Flooded(x, z))
                {
                    under.Add(x);
                    under.Add(z);
                    continue;
                }
                double shift = field.Snapshot.Grid.Spec.Wrap ? -field.Period * Math.Floor(x / field.Period) : 0;
                if (!field.Snapshot.TryTile(Hex.FromPixel(x + shift, z, 1), out int tile)) return null;
                var seam = new double[under.Count + 2];
                seam[0] = x + shift;
                seam[1] = z;
                for (int p = 0; p < under.Count; p += 2)
                {
                    seam[seam.Length - 2 - p] = under[p] + shift;
                    seam[seam.Length - 1 - p] = under[p + 1];
                }
                return new MouthCorner(x + shift, z, tile, outX, outZ, c.TX[i] * step, c.TZ[i] * step, seam, key);
            }
            int node = atStart ? c.Link.B : c.Link.A;
            var links = rivers.Graph.LinksAt(node);
            if (links.Count != 2) return null;
            curve = links[0] == curve ? links[1] : links[0];
            atStart = rivers.Curves[curve].Link.A == node;
        }
        return null;
    }

    /// <summary>Farthest from a seam, in world units, that <see cref="ShoreAt"/> tells apart.</summary>
    public const double ShoreReach = 1;

    /// <summary>Share of a seam's length, from the corner, over which the beach along it grows from nothing to its full
    /// width.</summary>
    private const double TaperShare = 0.6;

    /// <summary>Where a point lies against the corners' seams (<see cref="MouthShore"/>): the beach along a seam keeps its
    /// full width from <see cref="TaperShare"/> of the way down it toward the sea and thins to nothing at the corner.
    /// <paramref name="period"/> is the map's width where it wraps, else 0.</summary>
    public static MouthShore ShoreAt(IReadOnlyList<MouthCorner> corners, double x, double z, double period)
    {
        double gap = ShoreReach, up = ShoreReach;
        foreach (var corner in corners)
        {
            double length = corner.SeamLength, dx = corner.X - x;
            if (period > 0) dx -= period * Math.Round(dx / period);
            if (Math.Abs(dx) > length + ShoreReach || Math.Abs(corner.Z - z) > length + ShoreReach) continue;
            // The point as seen from the seam's own copy of the map.
            double px = corner.X - dx, along = 0, full = TaperShare * length;
            var seam = corner.Seam;
            for (int i = 2; i < seam.Length; i += 2)
            {
                double ax = seam[i - 2], az = seam[i - 1], sx = seam[i] - ax, sz = seam[i + 1] - az;
                double step = Math.Sqrt(sx * sx + sz * sz);
                double t = step > 0 ? Math.Clamp(((px - ax) * sx + (z - az) * sz) / (step * step), 0, 1) : 0;
                double ox = ax + sx * t - px, oz = az + sz * t - z, distance = Math.Sqrt(ox * ox + oz * oz);
                double taper = full > 0 ? SmoothStep((along + t * step) / full) : 1;
                gap = Math.Min(gap, distance);
                if (taper > 1e-3) up = Math.Min(up, distance / taper);
                along += step;
            }
        }
        return new(gap, up);
    }

    private static double SmoothStep(double t)
    {
        t = Math.Clamp(t, 0, 1);
        return t * t * (3 - 2 * t);
    }

    /// <summary>Most curves a corner is looked for along, from the mouth.</summary>
    private const int MaxCurves = 3;
}
