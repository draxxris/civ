namespace Ariel.Client.Terrain;

/// <summary>The sun's fixed place in the sky. It never moves, so the shadows the terrain casts are worked out once, when a
/// chunk is built (<see cref="ChunkSunlight"/>), not every frame. The renderers set the shaders' <c>sun_direction</c>
/// uniforms from it.</summary>
public static class Sun
{
    /// <summary>The sun's height above the horizon, in degrees.</summary>
    public const double ElevationDegrees = 32;

    /// <summary>The sun's bearing as a turn about the up axis, in degrees (Godot's yaw: 0 shines toward -z): from the
    /// north-east.</summary>
    public const double YawDegrees = -135;

    private static readonly double Elevation = ElevationDegrees * Math.PI / 180, Yaw = YawDegrees * Math.PI / 180;

    /// <summary>The unit direction toward the sun.</summary>
    public static readonly (double X, double Y, double Z) Toward =
        (Math.Cos(Elevation) * Math.Sin(Yaw), Math.Sin(Elevation), Math.Cos(Elevation) * Math.Cos(Yaw));

    /// <summary>The sun's energy that lights flat ground as brightly as the 40-degree sun the palettes were tuned under did
    /// at energy 1: a lower sun lights flat ground less (by the sine of its height), not the map less.</summary>
    public static readonly double FlatEnergy = Math.Sin(40 * Math.PI / 180) / Math.Sin(Elevation);

    /// <summary>How far a ray toward the sun rises for each world unit it runs over the ground.</summary>
    public static readonly double Rise = Math.Tan(Elevation);

    /// <summary>The unit direction over the ground that shadows fall in, away from the sun.</summary>
    public static readonly (double X, double Z) Away = (-Toward.X / Math.Cos(Elevation), -Toward.Z / Math.Cos(Elevation));

    /// <summary>The unit direction over the ground across a shadow: <see cref="Away"/> turned a quarter.</summary>
    public static readonly (double X, double Z) Across = (-Away.Z, Away.X);
}

/// <summary>How much sunlight reaches the ground of one chunk past what stands between it and the sun: 1 in full sun, 0
/// in a mountain's cast shadow, soft between, the edge widening with the shadow's length as a real penumbra does. Built
/// once per chunk build. The terrain's shadow (<see cref="TerrainLight"/>) is broad, so it comes from a coarse grid of
/// heights over the chunk and the ground on its sunward side, as far as the highest ground could cast, and the meshes
/// carry it at their vertices. Trees (<see cref="Canopy"/>) cast shadows far smaller than the mesh lattice, so they
/// are drawn into fine images over the chunk (<see cref="CanopyShade"/>) that the shaders sample per pixel; each is
/// its model's own shadow (<see cref="TreeShadow"/>), trunk, boughs and leaves. Shading of the ground's
/// own slope away from the sun is the shader's; this is only what other ground and the trees cast.</summary>
public sealed class ChunkSunlight
{
    /// <summary>Spacing of the height grid shadows are cast from, in world units: coarse, as mountain shadows are broad.</summary>
    private const double Spacing = 0.35;
    /// <summary>Step of the march toward the sun, in world units.</summary>
    private const double March = 0.12;
    /// <summary>Distance the march starts at, so a point's own lattice cell does not shade it.</summary>
    private const double Start = 0.15;
    /// <summary>Half-width of the shadow's soft edge at its caster, and its growth per world unit of shadow length.</summary>
    private const double Edge = 0.015, Penumbra = 0.04;
    /// <summary>Longest shadow worked out, in world units.</summary>
    private const double MaxReach = 8;

    /// <summary>Size of the cells trees are filed in, in world units.</summary>
    private const double CanopyCell = 0.25;

    /// <summary>Texels across and down the canopy shade image of a chunk (<see cref="CanopyShade"/>), which spans a whole
    /// chunk's nominal <see cref="TerrainChunks.TileColumns"/> by <see cref="TerrainChunks.TileRows"/> tiles: about 0.027
    /// world units a texel, several across a tree's crown.</summary>
    public const int ShadeColumns = 256, ShadeRows = 222;

    /// <summary>World size of a chunk's canopy shade image, which every chunk's has even where the map cuts it short.</summary>
    public static readonly double ShadeWidth = TerrainChunks.TileColumns * Math.Sqrt(3), ShadeDepth = TerrainChunks.TileRows * 1.5;

    /// <summary>How much farther than on level ground, in world units, a tree's shadow is looked for, where the ground falls
    /// away from its foot and the shadow runs on.</summary>
    private const double Downhill = 0.3;

    private readonly double _x0, _z0, _maxHeight, _reach;
    private readonly int _columns, _rows;
    private readonly float[] _heights;
    private readonly TerrainChunk _chunk;
    private readonly IReadOnlyList<Canopy> _crowns;
    private readonly Dictionary<(int, int), List<Canopy>> _canopies;

    private ChunkSunlight(TerrainChunk chunk, double x0, double z0, int columns, int rows, float[] heights, double maxHeight,
        double reach, IReadOnlyList<Canopy> crowns)
    {
        (_chunk, _x0, _z0, _columns, _rows, _heights, _maxHeight, _reach) = (chunk, x0, z0, columns, rows, heights, maxHeight, reach);
        _crowns = crowns;
        _canopies = File(crowns);
    }

    /// <summary>The sunlight over a chunk, with the margin around it that its meshes and props reach into, under the given
    /// trees (those of the chunk and of its neighbours on the sunward side, in the chunk's own copy of the map).</summary>
    public static ChunkSunlight Build(TerrainChunk chunk, TerrainField field, IReadOnlyList<Canopy>? canopies = null)
    {
        const double margin = 0.5;
        double reach = Math.Min(MaxReach, Math.Max(0, field.MaxHeight - field.MinHeight) / Sun.Rise);
        double horizontal = Math.Sqrt(Sun.Toward.X * Sun.Toward.X + Sun.Toward.Z * Sun.Toward.Z);
        double dx = Sun.Toward.X / horizontal * reach, dz = Sun.Toward.Z / horizontal * reach;
        double x0 = chunk.X0 - margin + Math.Min(0, dx), x1 = chunk.X1 + margin + Math.Max(0, dx);
        double z0 = chunk.Z0 - margin + Math.Min(0, dz), z1 = chunk.Z1 + margin + Math.Max(0, dz);
        int columns = (int)Math.Ceiling((x1 - x0) / Spacing) + 1, rows = (int)Math.Ceiling((z1 - z0) / Spacing) + 1;
        var heights = new float[columns * rows];
        for (int r = 0; r < rows; r++)
            for (int c = 0; c < columns; c++)
                heights[r * columns + c] = (float)field.HeightAt(x0 + c * Spacing, z0 + r * Spacing);
        return new(chunk, x0, z0, columns, rows, heights, field.MaxHeight, reach, canopies ?? []);
    }

    /// <summary>Trees filed by every cell their shadows can fall on.</summary>
    private static Dictionary<(int, int), List<Canopy>> File(IReadOnlyList<Canopy> canopies)
    {
        var cells = new Dictionary<(int, int), List<Canopy>>();
        foreach (var canopy in canopies)
        {
            var (x0, z0, x1, z1) = Footprint(canopy);
            int c0 = Cell(x0), c1 = Cell(x1), r0 = Cell(z0), r1 = Cell(z1);
            for (int row = r0; row <= r1; row++)
                for (int col = c0; col <= c1; col++)
                {
                    if (!cells.TryGetValue((col, row), out var list)) cells[(col, row)] = list = [];
                    list.Add(canopy);
                }
        }
        return cells;
    }

    /// <summary>The ground a tree darkens: its shadow's extent, grown by its scale from its foot, and run on a little where
    /// the ground falls away, together with the ground its crown roofs over.</summary>
    private static (double X0, double Z0, double X1, double Z1) Footprint(in Canopy canopy)
    {
        var (ax, az) = Sun.Away;
        var (bx, bz) = Sun.Across;
        var shadow = canopy.Shadow;
        double x0 = double.MaxValue, z0 = double.MaxValue, x1 = double.MinValue, z1 = double.MinValue;
        foreach (double a in new[] { shadow.A0 * canopy.Scale, shadow.A1 * canopy.Scale + Downhill })
            foreach (double b in new[] { shadow.B0 * canopy.Scale, shadow.B1 * canopy.Scale })
            {
                double x = canopy.X + ax * a + bx * b, z = canopy.Z + az * a + bz * b;
                (x0, z0, x1, z1) = (Math.Min(x0, x), Math.Min(z0, z), Math.Max(x1, x), Math.Max(z1, z));
            }
        double roof = shadow.Crown * canopy.Scale * LitterReach;
        return (Math.Min(x0, canopy.X - roof), Math.Min(z0, canopy.Z - roof), Math.Max(x1, canopy.X + roof),
            Math.Max(z1, canopy.Z + roof));
    }

    private static int Cell(double at) => (int)Math.Floor(at / CanopyCell);

    /// <summary>The sunlight reaching a prop standing at a point past both the terrain and the trees, in [0, 1]. A tree's
    /// own shadow is left out: it starts at its foot.</summary>
    public float At(double x, double y, double z)
    {
        double light = TerrainLight(x, y, z);
        if (light > 0 && _canopies.TryGetValue((Cell(x), Cell(z)), out var crowns))
            foreach (var crown in crowns)
                if (Math.Abs(crown.X - x) > 1e-4 || Math.Abs(crown.Z - z) > 1e-4)
                    light *= Through(crown, x, y, z);
        return (float)light;
    }

    /// <summary>The light the terrain between a point and the sun lets through, in [0, 1].</summary>
    public float TerrainLight(double x, double y, double z)
    {
        var (ux, uz) = (-Sun.Away.X, -Sun.Away.Z);
        double light = 1;
        for (double t = Start; t <= _reach; t += March)
        {
            double above = y + t * Sun.Rise;
            if (above > _maxHeight) break;
            double width = Edge + Penumbra * t;
            double clear = (above - Height(x + ux * t, z + uz * t)) / width;
            if (clear >= 1) continue;
            light = Math.Min(light, SmoothStep(clear));
            if (light <= 0) return 0;
        }
        return (float)light;
    }

    /// <summary>Bytes per texel of <see cref="CanopyImages.Shade"/>: the sunlight, the open sky, then the litter's needles
    /// and fronds.</summary>
    public const int ShadeChannels = 4;

    /// <summary>Bytes per texel of <see cref="CanopyImages.Litter"/>: the litter codes (<see cref="LitterCode"/>) of the
    /// two trees whose litter lies thickest there, the first's share of the blend between them, and a spare byte.</summary>
    public const int LitterChannels = 4;

    /// <summary>The byte that names a tree's litter in <see cref="CanopyImages.Litter"/>: its <see cref="Litter"/> kind in
    /// the low two bits and its turn (0 to <see cref="Canopies.Turns"/> - 1) above them, from which the terrain shader
    /// turns, mirrors and shifts the litter texture under it, so each tree's patch differs from its neighbours'.</summary>
    public static byte LitterCode(in Canopy tree) => (byte)((int)tree.Litter | (tree.Turn & (Canopies.Turns - 1)) << 2);

    /// <summary>What the trees do to the ground (or the water over it) across the chunk, as two images, each row by row
    /// from the chunk's north-west corner, <see cref="ShadeColumns"/> by <see cref="ShadeRows"/> texels, each at the
    /// middle of its texel. In <see cref="CanopyImages.Shade"/>, of <see cref="ShadeChannels"/> bytes a texel, the first byte is the sunlight the trees let through (255 for full light), the second the
    /// sky left open above the ground: 0 under a crown, where no grass grows and the ground is leaf litter, and 255 in
    /// the open; the third and fourth how much of that litter is needles and fronds (<see cref="Litter"/>), the rest
    /// being broad leaves: 255 under conifers (or palms) only, 0 under broadleaf trees and in the open. These all blend
    /// smoothly between texels, for the shaders' filtering. <see cref="CanopyImages.Litter"/>, of
    /// <see cref="LitterChannels"/> bytes a texel, names the trees whose own patches of litter meet there, which do not
    /// blend between texels: the litter codes of the two trees whose litter lies thickest (by <see cref="Thickness"/>),
    /// the first's share of the blend between their two patches (255 where it lies alone, at least 128), and a spare
    /// zero; all zero where no tree's litter reaches. The share fades each tree out as a third overtakes it, so the
    /// patches meet without a seam where the two thickest change. The images cover the chunk's whole nominal size
    /// (<see cref="ShadeWidth"/>, <see cref="ShadeDepth"/>) from its north-west corner. Each tree is drawn only over the
    /// texels it can reach.</summary>
    public CanopyImages CanopyShade()
    {
        double dx = ShadeWidth / ShadeColumns, dz = ShadeDepth / ShadeRows;
        double x0 = _chunk.X0, z0 = _chunk.Z0;
        var light = new float[ShadeColumns * ShadeRows];
        Array.Fill(light, 1f);
        var sky = new float[light.Length];
        Array.Fill(sky, 1f);
        // The litter each texel gets from all trees, from conifers alone and from palms alone.
        var cover = new float[light.Length];
        var needles = new float[light.Length];
        var fronds = new float[light.Length];
        // The three thickest litters at each texel, thickest first, and the codes of the first two.
        var thick = new float[light.Length * 3];
        var codes = new byte[light.Length * 2];
        var ground = new float[light.Length];
        Array.Fill(ground, float.NaN);
        foreach (var crown in _crowns)
        {
            var (fx0, fz0, fx1, fz1) = Footprint(crown);
            int c0 = Math.Max(0, (int)Math.Floor((fx0 - x0) / dx)), c1 = Math.Min(ShadeColumns - 1, (int)Math.Ceiling((fx1 - x0) / dx));
            int r0 = Math.Max(0, (int)Math.Floor((fz0 - z0) / dz)), r1 = Math.Min(ShadeRows - 1, (int)Math.Ceiling((fz1 - z0) / dz));
            for (int r = r0; r <= r1; r++)
                for (int c = c0; c <= c1; c++)
                {
                    int i = r * ShadeColumns + c;
                    double x = x0 + (c + 0.5) * dx, z = z0 + (r + 0.5) * dz;
                    // Water lies at the sea's level over ground below it.
                    if (float.IsNaN(ground[i])) ground[i] = (float)Math.Max(0, Height(x, z));
                    light[i] *= (float)Through(crown, x, ground[i], z);
                    float open = (float)Open(crown, x, z);
                    sky[i] *= open;
                    cover[i] += 1 - open;
                    if (crown.Litter == Litter.Needles) needles[i] += 1 - open;
                    else if (crown.Litter == Litter.Fronds) fronds[i] += 1 - open;
                    Rank(thick, codes, i, (float)Thickness(crown, x, z), LitterCode(crown));
                }
        }
        var bytes = new byte[light.Length * ShadeChannels];
        for (int i = 0; i < light.Length; i++)
        {
            bytes[i * ShadeChannels] = (byte)Math.Round(Math.Clamp(light[i], 0, 1) * 255);
            bytes[i * ShadeChannels + 1] = (byte)Math.Round(Math.Clamp(sky[i], 0, 1) * 255);
            if (cover[i] <= 0) continue;
            bytes[i * ShadeChannels + 2] = (byte)Math.Round(Math.Clamp(needles[i] / cover[i], 0, 1) * 255);
            bytes[i * ShadeChannels + 3] = (byte)Math.Round(Math.Clamp(fronds[i] / cover[i], 0, 1) * 255);
        }
        var litter = new byte[light.Length * LitterChannels];
        for (int i = 0; i < light.Length; i++)
        {
            float first = thick[i * 3] - thick[i * 3 + 2], second = thick[i * 3 + 1] - thick[i * 3 + 2];
            if (first <= 0) continue;
            litter[i * LitterChannels] = codes[i * 2];
            litter[i * LitterChannels + 1] = second > 0 ? codes[i * 2 + 1] : codes[i * 2];
            litter[i * LitterChannels + 2] = (byte)Math.Round(first / (first + Math.Max(0, second)) * 255);
        }
        return new(bytes, litter);
    }

    /// <summary>Files a tree's litter at texel i among the three thickest there, keeping the codes of the first two.</summary>
    private static void Rank(float[] thick, byte[] codes, int i, float thickness, byte code)
    {
        if (thickness <= thick[i * 3 + 2]) return;
        if (thickness <= thick[i * 3 + 1])
        {
            thick[i * 3 + 2] = thickness;
            return;
        }
        thick[i * 3 + 2] = thick[i * 3 + 1];
        if (thickness <= thick[i * 3])
        {
            (thick[i * 3 + 1], codes[i * 2 + 1]) = (thickness, code);
            return;
        }
        (thick[i * 3 + 1], codes[i * 2 + 1]) = (thick[i * 3], codes[i * 2]);
        (thick[i * 3], codes[i * 2]) = (thickness, code);
    }

    /// <summary>How thick one tree's litter lies at a point, to rank the trees whose litter meets there: falling
    /// steadily from its trunk to nothing at <see cref="LitterReach"/> crown radii, so two overlapping crowns' litters
    /// part about midway between them rather than tying where both are unbroken (as <see cref="Open"/> is).</summary>
    private static double Thickness(in Canopy tree, double x, double z)
    {
        double roof = tree.Shadow.Crown * tree.Scale;
        if (roof <= 0) return 0;
        double d = Math.Sqrt((x - tree.X) * (x - tree.X) + (z - tree.Z) * (z - tree.Z)) / roof;
        double t = Math.Clamp(d / LitterReach, 0, 1);
        return tree.Opacity * (1 - t * t * (3 - 2 * t));
    }

    /// <summary>How far, in crown radii, a tree's litter spreads: past its drip line, so that in a grove the litter of
    /// neighbouring trees meets and covers the floor between them, while a glade keeps its grass.</summary>
    private const double LitterReach = 1.23;

    /// <summary>How far, in crown radii, a tree's litter lies unbroken before it starts to thin.</summary>
    private const double LitterFull = 0.54;

    /// <summary>The sky one tree leaves open above a point: none within <see cref="LitterFull"/> crown radii of its
    /// trunk, opening out to <see cref="LitterReach"/>.</summary>
    private static double Open(in Canopy tree, double x, double z)
    {
        double roof = tree.Shadow.Crown * tree.Scale;
        if (roof <= 0) return 1;
        double d = Math.Sqrt((x - tree.X) * (x - tree.X) + (z - tree.Z) * (z - tree.Z)) / roof;
        double t = Math.Clamp((d - LitterFull) / (LitterReach - LitterFull), 0, 1);
        return 1 - tree.Opacity * (1 - t * t * (3 - 2 * t));
    }

    /// <summary>The light one tree lets through to a point on the way to the sun. Its shadow is drawn for level ground at
    /// its foot; a point higher than that meets the rays that reach level ground farther on, and one lower nearer.</summary>
    private static double Through(in Canopy tree, double x, double y, double z)
    {
        double rx = x - tree.X, rz = z - tree.Z;
        double a = (rx * Sun.Away.X + rz * Sun.Away.Z + (y - tree.Base) / Sun.Rise) / tree.Scale;
        double b = (rx * Sun.Across.X + rz * Sun.Across.Z) / tree.Scale;
        return 1 - tree.Opacity * (1 - tree.Shadow.Light(a, b));
    }

    /// <summary>The grid's height at a point, bilinear; the nearest edge beyond it.</summary>
    private double Height(double x, double z)
    {
        double fc = Math.Clamp((x - _x0) / Spacing, 0, _columns - 1.001), fr = Math.Clamp((z - _z0) / Spacing, 0, _rows - 1.001);
        int c = (int)fc, r = (int)fr;
        double u = fc - c, v = fr - r;
        int i = r * _columns + c;
        double top = _heights[i] + (_heights[i + 1] - _heights[i]) * u;
        double bottom = _heights[i + _columns] + (_heights[i + _columns + 1] - _heights[i + _columns]) * u;
        return top + (bottom - top) * v;
    }

    /// <summary>0 at -1 and below, 1 at 1 and above, smooth between.</summary>
    private static double SmoothStep(double clear)
    {
        double t = Math.Clamp((clear + 1) / 2, 0, 1);
        return t * t * (3 - 2 * t);
    }
}

/// <summary>A chunk's canopy images (<see cref="ChunkSunlight.CanopyShade"/>): the shade and open sky the trees leave,
/// which blends between texels, and the trees whose litter patches meet at each texel, which does not.</summary>
public readonly record struct CanopyImages(byte[] Shade, byte[] Litter);
