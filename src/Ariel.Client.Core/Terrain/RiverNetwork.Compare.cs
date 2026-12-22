namespace Ariel.Client.Terrain;

/// <summary>Tells whether two networks of one map carve the ground alike about a point (<see cref="TerrainField.SameGroundAt"/>).</summary>
public sealed partial class RiverNetwork
{
    /// <summary>Whether every question about the height of the ground, or whether it lies in a river, has the same answer in both networks
    /// at every point within <paramref name="reach"/> of (x, z) along each axis. They answer from the pieces of river listed
    /// for the point's cell, the springs' pools and the levelled ponds, so those are compared, by value. Both must be of the same map
    /// and tuning.</summary>
    internal bool SameNear(RiverNetwork other, double x, double z, double reach)
    {
        // These switch whole steps on for the map.
        if (_hasUnlift != other._hasUnlift || _hasAcross != other._hasAcross) return false;
        if (!SamePools(other, x, z, reach) || !SameLevels(other, x, z, reach)) return false;
        double width = CellWidth;
        int row0 = Math.Max(0, (int)Math.Floor((z - reach - _z0) / CellSize)), row1 = Math.Min(_rows - 1, (int)Math.Floor((z + reach - _z0) / CellSize));
        int col0 = (int)Math.Floor((x - reach - _x0) / width), col1 = (int)Math.Floor((x + reach - _x0) / width);
        for (int row = row0; row <= row1; row++)
            for (int c = col0; c <= col1; c++)
            {
                int col = _wrap ? (c % _columns + _columns) % _columns : c;
                if (col >= 0 && col < _columns && !SameCell(other, row * _columns + col)) return false;
            }
        return true;
    }

    private bool SameCell(RiverNetwork other, int cell)
    {
        int from = _cellStart[cell], count = _cellStart[cell + 1] - from, there = other._cellStart[cell];
        if (count != other._cellStart[cell + 1] - there) return false;
        for (int e = 0; e < count; e++)
            if (_entryShift[from + e] != other._entryShift[there + e]
                || _segments[_entrySegment[from + e]] != other._segments[other._entrySegment[there + e]]) return false;
        return true;
    }

    /// <summary>Whether the pools that reach the ground about a point are the same, in the same order.</summary>
    private bool SamePools(RiverNetwork other, double x, double z, double reach)
    {
        if (_pools.Length == 0 && other._pools.Length == 0) return true;
        bool Counts(Pool p) => Within(p.X - x, p.Z - z, reach + Math.Max(p.Reach, p.Radius * (1 + RiverPond.Lobes)) + PoolMargin);
        return _pools.Where(Counts).SequenceEqual(other._pools.Where(Counts));
    }

    /// <summary>Whether the levelled ponds that reach the ground about a point are the same, in the same order.</summary>
    private bool SameLevels(RiverNetwork other, double x, double z, double reach)
    {
        if (_levels.Length == 0 && other._levels.Length == 0) return true;
        bool Counts((double X, double Z, double Shore, double Level) p) => Within(p.X - x, p.Z - z, reach + p.Shore + PoolMargin);
        return _levels.Where(Counts).SequenceEqual(other._levels.Where(Counts));
    }

    /// <summary>Whether an offset, the short way round a wrapping map, is at most so long along each axis.</summary>
    private bool Within(double dx, double dz, double reach)
    {
        if (_wrap) dx -= _period * Math.Round(dx / _period);
        return Math.Abs(dx) <= reach && Math.Abs(dz) <= reach;
    }
}
