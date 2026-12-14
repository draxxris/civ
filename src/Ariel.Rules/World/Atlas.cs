namespace Ariel.Rules.World;

/// <summary>One region's baked geography as <c>tools/atlas/bake.py</c> writes it (<c>mise run world:atlas</c>), from
/// Natural Earth: a raster of cells over the region's window, a run-length row of text per cell row ('.' water,
/// 'l' land, 'm' land in a named mountain range), and each famous river as a course from source to mouth in tenths of a
/// cell from the window's north-west corner, where each people in the window comes from (by civilization id, a point
/// in tenths of a cell), and a second raster of the named biomes ('.' none, 'p' plains, 'g' grassland, 't' tundra,
/// 'd' desert, 'w' wetland, 'j' rainforest). <see cref="Source"/> credits the data. A warped region (Earth) draws its
/// oceans narrower and its land wider, by longitude alone: <see cref="Columns"/> says where each whole degree of
/// longitude lies across the columns, in tenths of a cell from the west edge; null spaces them evenly.</summary>
internal sealed record AtlasFile(string Id, string Source, AtlasMapDef Map, int West, int East, int North, int South, int CellsPerDegree,
    int Width, int Height, AtlasShift? Shift, int[]? Columns, string[] Land, string[] Biomes, AtlasRiver[] Rivers,
    IReadOnlyDictionary<string, int[]> Homelands);

/// <summary>How the game draws a map from an atlas (<see cref="AtlasMap"/>): its name in setup, whether it wraps east to
/// west, its poles ("globe", "open", or "capped" with ice within <see cref="CapDegrees"/> of latitude of the edge), its
/// width in percent of its height, and the fewest tiles it keeps its landmarks on.</summary>
internal sealed record AtlasMapDef(string Name, bool Wrap, string Poles, int CapDegrees, int AspectPercent, int MinimumTiles);

/// <summary>The land the bake moved north: whatever lies between <see cref="LonMin"/> and <see cref="LonMax"/> (the
/// Americas on Earth), by <see cref="NorthDegrees"/>, apart from land south of <see cref="LatMin"/> (Antarctica), and the
/// <see cref="Slide"/> that moved part of it sideways.</summary>
internal sealed record AtlasShift(int LonMin, int LonMax, int? LatMin, int NorthDegrees, AtlasSlide? Slide);

/// <summary>The part of a shift's land inside <see cref="Area"/> (real degrees) moved east by <see cref="EastDegrees"/>
/// (west when negative): on Earth, South America cut at the Panama border and slid west under North America.</summary>
internal sealed record AtlasSlide(int EastDegrees, double[][] Area);

/// <summary>A river's course from its source to its mouth, as points in tenths of a cell. A <see cref="Tributary"/> ends
/// in another river (the Missouri in the Mississippi), not at open water.</summary>
internal sealed record AtlasRiver(string Name, bool Tributary, int[][] Points);

/// <summary>A region's geography laid over a map. A map drawn from it spans the region's latitudes, north edge to south
/// edge, and its longitudes, west edge to east edge; each tile covers the cells under its hexagon's box, and odd rows
/// sit half a tile east as the grid's do. All arithmetic is on integers, so every machine reads the same world.</summary>
internal sealed class Atlas
{
    private const byte Water = 0, Land = 1, Range = 2;
    private readonly byte[] _cells;
    private readonly AtlasShift? _shift;
    /// <summary>Where each whole degree of longitude lies, in tenths of a cell (<see cref="AtlasFile.Columns"/>).</summary>
    private readonly int[] _columns;
    /// <summary>Each cell's <see cref="Biome"/>.</summary>
    private readonly byte[] _biomes;
    /// <summary>The raster's landmasses and reaches, found once, the first time a map is drawn from it.</summary>
    private readonly Lazy<RasterShape> _shape;

    internal Atlas(AtlasFile file)
    {
        (Id, West, East, North, South) = (file.Id, file.West, file.East, file.North, file.South);
        (Width, Height, Rivers, Homelands, _shift) = (file.Width, file.Height, file.Rivers, file.Homelands, file.Shift);
        _columns = file.Columns ?? Enumerable.Range(0, East - West + 1).Select(d => d * file.CellsPerDegree * 10).ToArray();
        if (_columns.Length != East - West + 1 || _columns[0] != 0 || _columns[^1] != Width * 10)
            throw new InvalidDataException($"Atlas '{Id}' places its {_columns.Length} degrees of longitude off its {Width} columns.");
        if (file.Land.Length != Height) throw new InvalidDataException($"Atlas '{Id}' has {file.Land.Length} rows, not {Height}.");
        _cells = new byte[Width * Height];
        _biomes = new byte[Width * Height];
        if (file.Biomes.Length != Height) throw new InvalidDataException($"Atlas '{Id}' has {file.Biomes.Length} biome rows, not {Height}.");
        for (int y = 0; y < Height; y++)
        {
            Decode(file.Land[y], y, _cells, c => c switch { '.' => Water, 'l' => Land, 'm' => Range, _ => null });
            Decode(file.Biomes[y], y, _biomes, c => c switch
            {
                '.' => (byte)Biome.None, 'p' => (byte)Biome.Plains, 'g' => (byte)Biome.Grassland, 't' => (byte)Biome.Tundra,
                'd' => (byte)Biome.Desert, 'w' => (byte)Biome.Wetland, 'j' => (byte)Biome.Rainforest, _ => null,
            });
        }
        _shape = new(() => RasterShape.Of(_cells, Width, Height, Wraps), LazyThreadSafetyMode.ExecutionAndPublication);
    }

    /// <summary>Whether the window runs all the way round the globe, so its east edge meets its west edge.</summary>
    internal bool Wraps => East - West == 360;

    internal string Id { get; }
    /// <summary>Window edges in whole degrees: longitudes west and east, latitudes north and south.</summary>
    internal int West { get; }
    internal int East { get; }
    internal int North { get; }
    internal int South { get; }
    /// <summary>Raster size in cells.</summary>
    internal int Width { get; }
    internal int Height { get; }
    internal IReadOnlyList<AtlasRiver> Rivers { get; }
    /// <summary>Where each people in the region comes from, by civilization id, as a point in tenths of a cell.</summary>
    internal IReadOnlyDictionary<string, int[]> Homelands { get; }

    /// <summary>What lies under each tile (<see cref="AtlasSurvey"/>).</summary>
    internal AtlasSurvey Survey(HexGrid grid)
    {
        var shape = _shape.Value;
        var survey = new AtlasSurvey(grid.Count);
        var masses = new Dictionary<int, int>();
        var seas = new Dictionary<int, int>();
        foreach (var tile in grid.Tiles)
        {
            var (x0, x1, y0, y1) = Footprint(grid, tile);
            int cells = 0, dry = 0, high = 0, landSpine = 0, waterSpine = 0;
            masses.Clear();
            seas.Clear();
            for (int y = y0; y < y1; y++)
                for (int x = x0; x < x1; x++)
                {
                    int i = y * Width + Column(x);
                    byte cell = _cells[i];
                    cells++;
                    if (cell == Water)
                    {
                        waterSpine = Math.Max(waterSpine, shape.Reach[i]);
                        seas[shape.Mass[i]] = seas.GetValueOrDefault(shape.Mass[i]) + 1;
                        continue;
                    }
                    dry++;
                    if (cell == Range) high++;
                    landSpine = Math.Max(landSpine, shape.Reach[i]);
                    masses[shape.Mass[i]] = masses.GetValueOrDefault(shape.Mass[i]) + 1;
                }
            int t = tile.Value;
            survey.Land[t] = dry * 1000 / Math.Max(1, cells);
            survey.Ranges[t] = high * 1000 / Math.Max(1, cells);
            survey.LandSpine[t] = landSpine;
            survey.WaterSpine[t] = waterSpine;
            survey.Mass[t] = Most(masses);
            survey.Sea[t] = Most(seas);
        }
        return survey;
    }

    /// <summary>The id counted most often, ties going to the lower id, or -1 when none was counted.</summary>
    private static int Most(Dictionary<int, int> counts)
    {
        int best = -1, most = 0;
        foreach (var (id, count) in counts)
            if (count > most || (count == most && id < best)) (best, most) = (id, count);
        return best;
    }

    /// <summary>How many cells wide a tile is, east to west, on this map.</summary>
    internal int CellsAcross(HexGrid grid) => Math.Max(1, Width / grid.Spec.Width);

    /// <summary>The tiles a river's course crosses, from its source to its mouth, each once in a row.</summary>
    internal List<TileId> Course(HexGrid grid, AtlasRiver river)
    {
        var tiles = new List<TileId>();
        // Steps of a tenth of a tile or less, so no tile along the course is skipped.
        int step = Math.Max(1, Math.Min(Width * 10 / grid.Spec.Width, Height * 10 / Math.Max(1, grid.Spec.Height)) / 10);
        for (int i = 0; i + 1 < river.Points.Length; i++)
        {
            int[] a = river.Points[i], b = river.Points[i + 1];
            int span = Math.Max(Math.Abs(b[0] - a[0]), Math.Abs(b[1] - a[1]));
            int steps = Math.Max(1, span / step);
            for (int s = i == 0 ? 0 : 1; s <= steps; s++)
            {
                var tile = TileAt(grid, a[0] + (b[0] - a[0]) * s / steps, a[1] + (b[1] - a[1]) * s / steps);
                if (tiles.Count == 0 || tiles[^1] != tile) tiles.Add(tile);
            }
        }
        return tiles;
    }

    /// <summary>The tile under a raster point given in tenths of a cell.</summary>
    internal TileId TileAt(HexGrid grid, int x10, int y10)
    {
        int columns = grid.Spec.Width, rows = grid.Spec.Height;
        // Row centres run from the north edge (row 0) to the south edge (the last row).
        int row = Math.Clamp((int)((2L * y10 * (rows - 1) + 10L * Height) / (20L * Height)), 0, rows - 1);
        // Column c of a row covers 2c + odd .. 2c + odd + 2 in half-tiles.
        long halves = 2L * x10 * columns / (10L * Width) - (row & 1);
        int col = (int)(halves >= 0 ? halves / 2 : (halves - 1) / 2);
        if (grid.Spec.Wrap) col = ((col % columns) + columns) % columns;
        return grid.TileAt(Math.Clamp(col, 0, columns - 1), row);
    }

    /// <summary>The cells under a tile: columns x0..x1 (which may run past the raster's east or west edge on a wrapping
    /// map) and rows y0..y1, at least one of each.</summary>
    private (int X0, int X1, int Y0, int Y1) Footprint(HexGrid grid, TileId tile)
    {
        var (col, row) = grid.OffsetOf(tile);
        int columns = grid.Spec.Width, rows = grid.Spec.Height, odd = row & 1;
        long left = (2L * col + odd) * Width, right = (2L * col + odd + 2) * Width;
        int x0 = (int)(left / (2 * columns)), x1 = (int)(right / (2 * columns));
        if (!grid.Spec.Wrap) (x0, x1) = (Math.Clamp(x0, 0, Width - 1), Math.Clamp(x1, 1, Width));
        int span = Math.Max(1, rows - 1);
        int y0 = Math.Clamp((int)((2L * row - 1) * Height / (2 * span)), 0, Height - 1);
        int y1 = Math.Clamp((int)((2L * row + 1) * Height / (2 * span)), y0 + 1, Height);
        return (x0, Math.Max(x1, x0 + 1), y0, y1);
    }

    private int Column(int x) => ((x % Width) + Width) % Width;

    /// <summary>How much of each tile lies in each named biome (<see cref="BiomeLeans"/>).</summary>
    internal BiomeLeans Biomes(HexGrid grid)
    {
        var leans = new BiomeLeans(grid.Count);
        var counts = new int[Enum.GetValues<Biome>().Length];
        foreach (var tile in grid.Tiles)
        {
            var (x0, x1, y0, y1) = Footprint(grid, tile);
            Array.Clear(counts);
            for (int y = y0; y < y1; y++)
                for (int x = x0; x < x1; x++)
                    counts[_biomes[y * Width + Column(x)]]++;
            int cells = (x1 - x0) * (y1 - y0);
            for (int kind = 1; kind < counts.Length; kind++)
                leans[(Biome)kind][tile.Value] = counts[kind] * 1000 / cells;
            leans.ClimateDegrees[tile.Value] = Unshift(grid, tile);
        }
        return leans;
    }

    /// <summary>Degrees to add to a tile's distance from the equator so land the bake moved north has the climate of
    /// where it really lies: the Great Plains stay plains though the map draws them ten degrees nearer the pole.</summary>
    private int Unshift(HexGrid grid, TileId tile)
    {
        if (_shift is not { } shift) return 0;
        var (col, row) = grid.OffsetOf(tile);
        int columns = grid.Spec.Width, rows = grid.Spec.Height;
        // The tile's centre in whole degrees: longitude from its column (odd rows half a tile east), latitude signed.
        int lon = Longitude((2L * col + 1 + (row & 1)) * Width * 10 / (2L * columns));
        if (lon < shift.LonMin || lon > shift.LonMax) return 0;
        int lat = North - (int)((long)row * (North - South) / Math.Max(1, rows - 1));
        return Math.Abs(lat - shift.NorthDegrees) - Math.Abs(lat);
    }

    /// <summary>The whole degree of longitude a point lies in, from its place across the raster in tenths of a cell.</summary>
    private int Longitude(long x10)
    {
        x10 %= Width * 10L;
        int degree = Array.BinarySearch(_columns, (int)x10);
        return West + (degree >= 0 ? degree : ~degree - 1);
    }

    private void Decode(string row, int y, byte[] into, Func<char, byte?> code)
    {
        int x = 0, count = 0;
        foreach (char c in row)
        {
            if (char.IsAsciiDigit(c)) { count = count * 10 + (c - '0'); continue; }
            byte cell = code(c) ?? throw new InvalidDataException($"Atlas '{Id}' row {y} holds an unknown cell '{c}'.");
            if (x + count > Width) throw new InvalidDataException($"Atlas '{Id}' row {y} runs past {Width} cells.");
            for (int i = 0; i < count; i++) into[y * Width + x++] = cell;
            count = 0;
        }
        if (x != Width) throw new InvalidDataException($"Atlas '{Id}' row {y} has {x} cells, not {Width}.");
    }
}

/// <summary>What lies under each tile of a map drawn from an atlas, by tile index.</summary>
internal sealed class AtlasSurvey(int count)
{
    /// <summary>Share of the tile's cells that are land, 0..1000.</summary>
    internal int[] Land { get; } = new int[count];
    /// <summary>Share of the tile's cells inside a named mountain range, 0..1000.</summary>
    internal int[] Ranges { get; } = new int[count];
    /// <summary>The farthest any of the tile's land cells lies from water, in cells: half the width of the widest strip of
    /// land through the tile.</summary>
    internal int[] LandSpine { get; } = new int[count];
    /// <summary>The farthest any of the tile's water cells lies from land, in cells.</summary>
    internal int[] WaterSpine { get; } = new int[count];
    /// <summary>The real landmass most of the tile's land belongs to, or -1 for a tile with none.</summary>
    internal int[] Mass { get; } = new int[count];
    /// <summary>The real body of water (sea, ocean or lake) most of the tile's water belongs to, or -1 for a tile with
    /// none.</summary>
    internal int[] Sea { get; } = new int[count];
}

/// <summary>A raster's separate landmasses and bodies of water (cells of one kind joined edge to edge, numbered apart:
/// <see cref="Mass"/> holds a land cell's landmass and a water cell's body of water) and each cell's reach: how far it
/// lies, in cells counting diagonal steps as one, from the nearest cell of the other kind, capped at 255.</summary>
internal sealed class RasterShape
{
    private RasterShape(int[] mass, byte[] reach) => (Mass, Reach) = (mass, reach);

    internal int[] Mass { get; }
    internal byte[] Reach { get; }

    internal static RasterShape Of(byte[] cells, int width, int height, bool wraps)
    {
        int count = cells.Length;
        var mass = Enumerable.Repeat(-1, count).ToArray();
        var queue = new Queue<int>();
        int next = 0;
        for (int start = 0; start < count; start++)
        {
            if (mass[start] >= 0) continue;
            bool dry = cells[start] != 0;
            mass[start] = next;
            queue.Enqueue(start);
            while (queue.TryDequeue(out int i))
                foreach (int j in Around(i, width, height, wraps, diagonal: false))
                    if ((cells[j] != 0) == dry && mass[j] < 0) { mass[j] = next; queue.Enqueue(j); }
            next++;
        }
        var reach = new byte[count];
        var seen = new bool[count];
        // Cells next to the other kind lie one step from it.
        for (int i = 0; i < count; i++)
            foreach (int j in Around(i, width, height, wraps, diagonal: true))
                if ((cells[i] == 0) != (cells[j] == 0)) { reach[i] = 1; seen[i] = true; queue.Enqueue(i); break; }
        while (queue.TryDequeue(out int i))
            foreach (int j in Around(i, width, height, wraps, diagonal: true))
                if (!seen[j] && (cells[i] == 0) == (cells[j] == 0))
                {
                    seen[j] = true;
                    reach[j] = (byte)Math.Min(255, reach[i] + 1);
                    queue.Enqueue(j);
                }
        for (int i = 0; i < count; i++) if (!seen[i]) reach[i] = 255;
        return new(mass, reach);
    }

    private static IEnumerable<int> Around(int i, int width, int height, bool wraps, bool diagonal)
    {
        int x = i % width, y = i / width;
        for (int dy = -1; dy <= 1; dy++)
            for (int dx = -1; dx <= 1; dx++)
            {
                if ((dx == 0 && dy == 0) || (!diagonal && dx != 0 && dy != 0)) continue;
                int nx = x + dx, ny = y + dy;
                if (ny < 0 || ny >= height) continue;
                if (wraps) nx = (nx + width) % width;
                else if (nx < 0 || nx >= width) continue;
                yield return ny * width + nx;
            }
    }
}
