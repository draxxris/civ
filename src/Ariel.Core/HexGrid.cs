using System.Text.Json.Serialization;

namespace Ariel;

/// <summary>Row-major plot index. Valid values are in [0, Width * Height).</summary>
public readonly record struct TileId(int Value) : IComparable<TileId>
{
    public int CompareTo(TileId other) => Value.CompareTo(other.Value);
    public override string ToString() => Value.ToString();
}

/// <summary>Canonical undirected hex edge between two adjacent on-map tiles, always represented from the lower
/// <see cref="TileId"/> side in <see cref="Hex.Directions"/> order.</summary>
public readonly record struct HexEdgeId(TileId Tile, byte Direction) : IComparable<HexEdgeId>
{
    public int CompareTo(HexEdgeId other)
    {
        int cmp = Tile.CompareTo(other.Tile);
        return cmp != 0 ? cmp : Direction.CompareTo(other.Direction);
    }
    public override string ToString() => $"{Tile.Value}:{Direction}";
}

/// <summary>Rectangular pointy-top odd-row map; only east–west wrapping is supported. <see cref="NorthLatitude"/> and
/// <see cref="SouthLatitude"/> are the signed latitudes, in degrees, of the first and last rows' centres: a whole globe
/// runs from 90 to -90, and a regional map, such as one continent, spans only its own band.</summary>
public sealed record MapSpec(int Width, int Height, bool Wrap = false, int NorthLatitude = 90, int SouthLatitude = -90);

/// <summary>Coordinate conversion and bounded geometry. Enumeration is in ascending tile index,
/// except neighbors, which follow Hex.Directions (east, northeast, northwest, west, southwest, southeast).</summary>
public sealed class HexGrid
{
    /// <summary>Create a grid from a positive-sized map specification.</summary>
    public HexGrid(MapSpec spec)
    {
        if (spec.Width <= 0 || spec.Height <= 0) throw new ArgumentOutOfRangeException(nameof(spec));
        if (spec.NorthLatitude > 90 || spec.SouthLatitude < -90 || spec.SouthLatitude > spec.NorthLatitude)
            throw new ArgumentOutOfRangeException(nameof(spec), "Latitudes must run from north to south within 90 degrees of the equator");
        _ = checked(spec.Width * spec.Height);
        Spec = spec;
    }

    /// <summary>Map dimensions and wrap policy.</summary>
    public MapSpec Spec { get; }
    /// <summary>Number of plots.</summary>
    [JsonIgnore] public int Count => Spec.Width * Spec.Height;
    /// <summary>All valid tile ids, in row-major order.</summary>
    public IEnumerable<TileId> Tiles => Enumerable.Range(0, Count).Select(i => new TileId(i));
    /// <summary>Convert axial to odd-row offset coordinates; does not normalize.</summary>
    public static (int Col, int Row) ToOffset(Hex hex) => (hex.Q + (hex.R - (hex.R & 1)) / 2, hex.R);
    /// <summary>Convert odd-row offset coordinates to axial coordinates.</summary>
    public static Hex FromOffset(int col, int row) => new(col - (row - (row & 1)) / 2, row);
    /// <summary>Resolve a coordinate, normalizing the column when wrapping; false beyond bounded edges.</summary>
    public bool TryTile(int col, int row, out TileId tile)
    {
        if (Spec.Wrap) col = ((col % Spec.Width) + Spec.Width) % Spec.Width;
        tile = default;
        if (row < 0 || row >= Spec.Height || col < 0 || col >= Spec.Width) return false;
        tile = new TileId(row * Spec.Width + col);
        return true;
    }
    /// <summary>Resolve an axial coordinate under the map's wrap policy.</summary>
    public bool TryTile(Hex hex, out TileId tile)
    {
        var (col, row) = ToOffset(hex);
        return TryTile(col, row, out tile);
    }
    /// <summary>Resolve a coordinate or throw when it is off-map.</summary>
    public TileId TileAt(Hex hex) => TryTile(hex, out var id) ? id : throw new ArgumentOutOfRangeException(nameof(hex));
    /// <summary>Resolve an offset coordinate or throw when it is off-map.</summary>
    public TileId TileAt(int col, int row) => TryTile(col, row, out var id) ? id : throw new ArgumentOutOfRangeException(nameof(col));
    /// <summary>A tile's distance from the equator in whole degrees (0..90), from its row's place between the map's
    /// north and south latitudes. Climate, resources and buildings read this, so every rule agrees on where the poles
    /// and the tropics lie.</summary>
    public int Latitude(TileId tile)
    {
        int row = OffsetOf(tile).Row, span = Math.Max(1, Spec.Height - 1);
        return Math.Abs(Spec.NorthLatitude * (Spec.Height - 1) + (Spec.SouthLatitude - Spec.NorthLatitude) * row) / span;
    }
    /// <summary>Convert a valid tile index to offset coordinates.</summary>
    public (int Col, int Row) OffsetOf(TileId tile)
    {
        if (tile.Value < 0 || tile.Value >= Count) throw new ArgumentOutOfRangeException(nameof(tile));
        return (tile.Value % Spec.Width, tile.Value / Spec.Width);
    }
    /// <summary>Canonical axial coordinate for a tile.</summary>
    public Hex HexOf(TileId tile) { var (col, row) = OffsetOf(tile); return FromOffset(col, row); }
    /// <summary>Whether this is a canonical, rendered coordinate (no duplicated wrap images).</summary>
    public bool Contains(Hex hex) => TryTile(hex, out var tile) && HexOf(tile) == hex;
    /// <summary>Canonicalize a valid coordinate.</summary>
    public Hex Normalize(Hex hex) => HexOf(TileAt(hex));
    /// <summary>The opposite direction on a shared hex edge (in <see cref="Hex.Directions"/> order).</summary>
    public static int OppositeDirection(int direction) =>
        (uint)direction < 6 ? (direction + 3) % 6 : throw new ArgumentOutOfRangeException(nameof(direction));
    /// <summary>Neighbor in one direction, or null at a bounded edge.</summary>
    public TileId? Neighbor(TileId tile, int direction) => TryTile(HexOf(tile).Neighbor(direction), out var n) ? n : null;
    /// <summary>Direction from <paramref name="from"/> to adjacent tile <paramref name="to"/>, or null when they do not share an edge.</summary>
    public int? DirectionTo(TileId from, TileId to)
    {
        for (int d = 0; d < 6; d++)
            if (Neighbor(from, d) == to) return d;
        return null;
    }
    /// <summary>Canonical undirected edge id for a tile and direction, or null when the edge is off-map.
    /// Always stores the lower <see cref="TileId"/> side (or lower direction on a 1-column self-wrapping edge).</summary>
    public HexEdgeId? CanonicalEdge(TileId tile, int direction)
    {
        int mirror = OppositeDirection(direction);
        if (Neighbor(tile, direction) is not { } neighbor) return null;
        if (neighbor.Value < tile.Value) return new HexEdgeId(neighbor, (byte)mirror);
        if (neighbor.Value == tile.Value) return new HexEdgeId(tile, (byte)Math.Min(direction, mirror));
        return new HexEdgeId(tile, (byte)direction);
    }
    /// <summary>Resolve the canonical undirected edge shared by two adjacent tiles.</summary>
    public bool TryEdge(TileId a, TileId b, out HexEdgeId edge)
    {
        if (a.Value > b.Value) (a, b) = (b, a);
        if (DirectionTo(a, b) is { } d && CanonicalEdge(a, d) is { } canonical)
        {
            edge = canonical;
            return true;
        }
        edge = default;
        return false;
    }
    /// <summary>Distinct neighbors, excluding self on narrow wrapped maps. A <c>foreach</c> over the result allocates
    /// nothing; LINQ over it boxes it once, as it did the iterator it replaces.</summary>
    public NeighborTiles Neighbors(TileId tile) => new(this, tile);
    /// <summary>Neighbors expressed as canonical axial coordinates.</summary>
    public IEnumerable<Hex> Neighbors(Hex hex) => Neighbors(TileAt(hex)).Select(HexOf);
    /// <summary>Shortest hex distance across east–west wrap images.</summary>
    public int Distance(TileId a, TileId b)
    {
        var x = HexOf(a); var y = HexOf(b);
        if (!Spec.Wrap) return x.DistanceTo(y);
        // Cube distance is convex in the horizontal displacement; its minimum is near -dr/2.
        long dq = y.Q - x.Q, dr = y.R - x.R;
        long k = (-2 * dq - dr) / (2L * Spec.Width);
        long best = long.MaxValue;
        for (long shift = k - 1; shift <= k + 1; shift++)
        {
            long q = dq + shift * Spec.Width;
            best = Math.Min(best, (Math.Abs(q) + Math.Abs(dr) + Math.Abs(q + dr)) / 2);
        }
        return checked((int)best);
    }
    private int? _maximumDistance;
    /// <summary>Largest shortest hex distance on this rectangle. Derived geometry is cached, never saved.</summary>
    public int MaximumDistance => _maximumDistance ??= CalculateMaximumDistance();
    private int CalculateMaximumDistance()
    {
        int maximum = 0;
        for (int a = 0; a < Spec.Width; a++)
            for (int b = 0; b < Spec.Width; b++)
            {
                maximum = Math.Max(maximum, Distance(TileAt(a, 0), TileAt(b, Spec.Height - 1)));
                maximum = Math.Max(maximum, Distance(TileAt(a, 0), TileAt(b, 0)));
            }
        return maximum;
    }
    /// <summary>Wrapped distance for valid axial coordinates.</summary>
    public int Distance(Hex a, Hex b) => Distance(TileAt(a), TileAt(b));
    /// <summary>Clipped range, deduplicated at wrap seams, in tile order.</summary>
    public RangeTiles Range(TileId center, int radius)
    {
        if (radius < 0) throw new ArgumentOutOfRangeException(nameof(radius));
        return new(this, HexOf(center), radius);
    }

    internal (int First, int Last, int PrefixLast) RangeColumns(long first, long last)
    {
        if (!Spec.Wrap)
            return ((int)Math.Clamp(first, 0, Spec.Width), (int)Math.Clamp(last, -1, Spec.Width - 1), -1);
        if (last - first + 1 >= Spec.Width) return (0, Spec.Width - 1, -1);
        int start = (int)((first % Spec.Width + Spec.Width) % Spec.Width);
        long end = start + last - first;
        return end < Spec.Width ? (start, (int)end, -1) : (start, Spec.Width - 1, (int)(end - Spec.Width));
    }
    /// <summary>Clipped shortest-distance ring (not duplicated wrap images), in ascending TileId order.</summary>
    public IEnumerable<TileId> Ring(TileId center, int radius) => Range(center, radius).Where(t => Distance(center, t) == radius);
    /// <summary>Range expressed as canonical axial coordinates.</summary>
    public IEnumerable<Hex> Range(Hex center, int radius) => Range(TileAt(center), radius).Select(HexOf);
    /// <summary>Ring expressed as canonical axial coordinates, in the same ascending TileId order.</summary>
    public IEnumerable<Hex> Ring(Hex center, int radius) => Ring(TileAt(center), radius).Select(HexOf);
}

/// <summary>Clipped hex range in ascending <see cref="TileId"/> order (<see cref="HexGrid.Range(TileId, int)"/>).
/// A value type so <c>foreach</c> over a range allocates nothing.</summary>
public readonly struct RangeTiles : IEnumerable<TileId>
{
    private readonly HexGrid _grid;
    private readonly Hex _center;
    private readonly int _radius;

    internal RangeTiles(HexGrid grid, Hex center, int radius) { _grid = grid; _center = center; _radius = radius; }

    public Enumerator GetEnumerator() => new(_grid, _center, _radius);
    IEnumerator<TileId> IEnumerable<TileId>.GetEnumerator() => GetEnumerator();
    System.Collections.IEnumerator System.Collections.IEnumerable.GetEnumerator() => GetEnumerator();

    public struct Enumerator : IEnumerator<TileId>
    {
        private readonly HexGrid _grid;
        private readonly Hex _center;
        private readonly int _radius, _lastRow, _width;
        private int _row, _col, _colEnd, _mainFirst, _mainLast;
        private bool _inPrefix;
        private TileId _current;

        internal Enumerator(HexGrid grid, Hex center, int radius)
        {
            _grid = grid; _center = center; _radius = radius;
            _width = grid.Spec.Width;
            _row = (int)Math.Max(0, (long)center.R - radius) - 1;
            _lastRow = (int)Math.Min(grid.Spec.Height - 1, (long)center.R + radius);
            _col = 0; _colEnd = -1; _mainFirst = 0; _mainLast = -1; _inPrefix = false; _current = default;
        }

        public TileId Current => _current;
        object System.Collections.IEnumerator.Current => _current;

        public bool MoveNext()
        {
            while (true)
            {
                if (_col <= _colEnd)
                {
                    _current = new TileId(_row * _width + _col++);
                    return true;
                }
                if (_inPrefix)
                {
                    _inPrefix = false;
                    _col = _mainFirst;
                    _colEnd = _mainLast;
                    continue;
                }
                if (++_row > _lastRow) return false;
                long dr = (long)_row - _center.R;
                long offset = (long)_center.Q + (_row - (_row & 1)) / 2;
                long first = offset + Math.Max(-(long)_radius, -dr - _radius);
                long last = offset + Math.Min(_radius, -dr + _radius);
                var cols = _grid.RangeColumns(first, last);
                _mainFirst = cols.First;
                _mainLast = cols.Last;
                if (cols.PrefixLast >= 0)
                {
                    _inPrefix = true;
                    _col = 0;
                    _colEnd = cols.PrefixLast;
                }
                else
                {
                    _col = _mainFirst;
                    _colEnd = _mainLast;
                }
            }
        }

        public void Reset() => throw new NotSupportedException();
        public void Dispose() { }
    }
}

/// <summary>A tile's distinct neighbors in <see cref="Hex.Directions"/> order (<see cref="HexGrid.Neighbors(TileId)"/>):
/// directions off a bounded edge are skipped, and on a narrow wrapped map (fewer than three columns), where two
/// directions can name one tile or the tile itself, only a direction's first appearance counts and the tile itself never
/// does. A value type, so that the searches and floods that ask it for every tile they reach allocate nothing.</summary>
public readonly struct NeighborTiles : IEnumerable<TileId>
{
    private readonly HexGrid _grid;
    private readonly TileId _tile;

    internal NeighborTiles(HexGrid grid, TileId tile) { _grid = grid; _tile = tile; }

    public Enumerator GetEnumerator() => new(_grid, _tile);
    IEnumerator<TileId> IEnumerable<TileId>.GetEnumerator() => GetEnumerator();
    System.Collections.IEnumerator System.Collections.IEnumerable.GetEnumerator() => GetEnumerator();

    public struct Enumerator : IEnumerator<TileId>
    {
        private readonly HexGrid _grid;
        private readonly TileId _tile;
        private readonly bool _narrow;
        private int _direction;

        internal Enumerator(HexGrid grid, TileId tile)
        {
            _grid = grid; _tile = tile; _direction = -1; Current = default;
            // Only narrow wrapped maps can map distinct directions to the same tile (or self).
            _narrow = grid.Spec.Wrap && grid.Spec.Width < 3;
        }

        public TileId Current { get; private set; }
        readonly object System.Collections.IEnumerator.Current => Current;

        public bool MoveNext()
        {
            while (++_direction < 6)
            {
                if (_grid.Neighbor(_tile, _direction) is not { } next || _narrow && Repeats(next)) continue;
                Current = next;
                return true;
            }
            return false;
        }

        /// <summary>Whether <paramref name="next"/> is the tile itself or a neighbor an earlier direction already gave.</summary>
        private readonly bool Repeats(TileId next)
        {
            if (next == _tile) return true;
            for (int d = 0; d < _direction; d++)
                if (_grid.Neighbor(_tile, d) == next) return true;
            return false;
        }

        public void Reset() { _direction = -1; Current = default; }
        public readonly void Dispose() { }
    }
}
