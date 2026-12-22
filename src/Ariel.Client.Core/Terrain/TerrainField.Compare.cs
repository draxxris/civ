namespace Ariel.Client.Terrain;

/// <summary>
/// Tells whether two fields of one map are the same ground, so that whatever was worked out on the older one still holds.
/// A field is a pure function of its snapshot, seed, tuning, noise and warp grid. These methods compare what the field
/// reads, never a hash of it, so a true answer is certain; a false one may be too careful.
/// </summary>
public sealed partial class TerrainField
{
    /// <summary>How far from a tile's centre <see cref="SameGroundAt"/> speaks for the ground: past the tile's corners (1) by
    /// about the size of what is laid out on it, such as a field that reaches onto the next tile.</summary>
    public const double SameReach = 1.35;

    /// <summary>The steps from a tile to any whose raw data can shape its ground out to <see cref="SameReach"/>, rivers and
    /// cliff lift aside. A point there blends the tiles within <see cref="TerrainTuning.InfluenceRadius"/> (2.2 as tuned),
    /// which lie at most two steps away; a mountain or a sea stack reads its tile's neighbours, a third; and off the map's
    /// edge a tile stands in for one up to two rows beyond it, a fourth.</summary>
    private const int SameSteps = 4;

    /// <summary>Whether the ground is the same everywhere: the two snapshots agree on every tile in all that shapes it.</summary>
    public bool SameGround(TerrainField other)
    {
        if (ReferenceEquals(this, other)) return true;
        var (a, b) = (Snapshot, other.Snapshot);
        return SameMap(other) && a.Relief.AsSpan().SequenceEqual(b.Relief) && a.Rivers.AsSpan().SequenceEqual(b.Rivers)
            && a.Heights.AsSpan().SequenceEqual(b.Heights) && a.Cliffs.AsSpan().SequenceEqual(b.Cliffs)
            && a.CliffLifts.AsSpan().SequenceEqual(b.CliffLifts) && a.Crater.AsSpan().SequenceEqual(b.Crater);
    }

    /// <summary>Whether <see cref="SurfaceHeightAt"/> and <see cref="RiverNetwork.Near"/> (with no margin) are the same in both fields at every
    /// point within <see cref="SameReach"/> of a tile's centre. The tiles about it must agree, and so must what a change
    /// far away can alter there: the height of the cliffs, which depends on the whole run of raised ground they belong to,
    /// and the rivers, whose water depends on all of it upstream.</summary>
    public bool SameGroundAt(TerrainField other, TileId tile)
    {
        if (ReferenceEquals(this, other)) return true;
        if (!SameMap(other)) return false;
        var (a, b) = (Snapshot, other.Snapshot);
        foreach (var near in a.Grid.Range(tile, SameSteps))
        {
            int t = near.Value;
            if (a.Relief[t] != b.Relief[t] || a.Rivers[t] != b.Rivers[t] || a.Cliffs[t] != b.Cliffs[t] || a.CliffLifts[t] != b.CliffLifts[t]
                || a.Crater[t] != b.Crater[t] || _lifted[t] != other._lifted[t] || _liftScale[t] != other._liftScale[t]
                || !_bareEdges[t].AsSpan().SequenceEqual(other._bareEdges[t])) return false;
        }
        var (x, z) = a.Grid.HexOf(tile).ToPixel(1);
        return Rivers.SameNear(other.Rivers, x, z, SameReach);
    }

    /// <summary>Whether the fields are of one map and shaped by the same numbers, whatever their snapshots say. A field made
    /// from another (<see cref="With"/>) shares its noise and warp grid.</summary>
    private bool SameMap(TerrainField other) =>
        ReferenceEquals(_noise, other._noise) && ReferenceEquals(Warp, other.Warp) && Seed == other.Seed
            && (ReferenceEquals(Tuning, other.Tuning) || Tuning == other.Tuning) && Snapshot.Grid.Spec == other.Snapshot.Grid.Spec;
}
