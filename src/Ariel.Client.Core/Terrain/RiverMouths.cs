using Ariel.Game;

namespace Ariel.Client.Terrain;

/// <summary>A point where one bank of a river meets the coast it runs into: just out past the river's waterline, at the
/// first place inland from the mouth where the sea no longer covers that bank (<see cref="TerrainField.Flooded"/>).
/// <see cref="OutX"/>/<see cref="OutZ"/> is the unit direction away from the river across its bank, <see cref="UpX"/>/
/// <see cref="UpZ"/> the unit direction upstream along it. <see cref="Key"/> tells the corners apart
/// for deterministic hashes.</summary>
public readonly record struct MouthCorner(double X, double Z, int Tile, double OutX, double OutZ, double UpX, double UpZ, int Key);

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
    /// the sea covers the bank up to a junction or a few curves in.</summary>
    private static MouthCorner? Corner(TerrainField field, int curve, bool atStart, int side, int key)
    {
        var rivers = field.Rivers;
        for (int hop = 0; hop < MaxCurves; hop++)
        {
            var c = rivers.Curves[curve];
            int step = atStart ? 1 : -1;
            for (int k = 0, i = atStart ? 0 : c.Count - 1; k < c.Count; k++, i += step)
            {
                // The side keeps to one bank whichever way each curve runs.
                double outX = -c.TZ[i] * side * step, outZ = c.TX[i] * side * step, reach = c.Width[i] + PastWaterline;
                double x = c.X[i] + outX * reach, z = c.Z[i] + outZ * reach;
                if (field.Flooded(x, z)) continue;
                if (field.Snapshot.Grid.Spec.Wrap) x -= field.Period * Math.Floor(x / field.Period);
                if (!field.Snapshot.TryTile(Hex.FromPixel(x, z, 1), out int tile)) return null;
                return new MouthCorner(x, z, tile, outX, outZ, c.TX[i] * step, c.TZ[i] * step, key);
            }
            int node = atStart ? c.Link.B : c.Link.A;
            var links = rivers.Graph.LinksAt(node);
            if (links.Count != 2) return null;
            curve = links[0] == curve ? links[1] : links[0];
            atStart = rivers.Curves[curve].Link.A == node;
        }
        return null;
    }

    /// <summary>Most curves a corner is looked for along, from the mouth.</summary>
    private const int MaxCurves = 3;
}
