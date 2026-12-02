namespace Ariel.Client.Terrain;

/// <summary>The sun's fixed place in the sky. It never moves, so the shadows the terrain casts are worked out once, when a
/// chunk is built (<see cref="ChunkSunlight"/>), not every frame. The renderers set the shaders' <c>sun_direction</c>
/// uniforms from it.</summary>
public static class Sun
{
    /// <summary>The sun's height above the horizon, in degrees.</summary>
    public const double ElevationDegrees = 30;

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
}

/// <summary>How much sunlight reaches the ground of one chunk past the terrain between it and the sun: 1 in full sun, 0
/// in a mountain's cast shadow, soft between, the edge widening with the shadow's length as a real penumbra does. Built
/// once per chunk build from a coarse grid of heights over the chunk and the ground on its sunward side, as far as the
/// highest ground could cast. Tree crowns (<see cref="Canopy"/>) cast too: each stops part of the light through it, so
/// the floor of a wood lies in dappled shade and trees deep in it darker than those at its sunlit edge. Shading of the
/// ground's own slope away from the sun is the shader's; this is only what other ground and the trees cast.</summary>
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

    /// <summary>Size of the cells crowns are filed in, in world units.</summary>
    private const double CanopyCell = 0.25;

    private readonly double _x0, _z0, _maxHeight, _reach;
    private readonly int _columns, _rows;
    private readonly float[] _heights;
    private readonly Dictionary<(int, int), List<Canopy>> _canopies;

    private ChunkSunlight(double x0, double z0, int columns, int rows, float[] heights, double maxHeight, double reach,
        Dictionary<(int, int), List<Canopy>> canopies)
    {
        (_x0, _z0, _columns, _rows, _heights, _maxHeight, _reach) = (x0, z0, columns, rows, heights, maxHeight, reach);
        _canopies = canopies;
    }

    /// <summary>The sunlight over a chunk, with the margin around it that its meshes and props reach into, under the given
    /// tree crowns (those of the chunk and of its neighbours on the sunward side, in the chunk's own copy of the map).</summary>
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
        return new(x0, z0, columns, rows, heights, field.MaxHeight, reach, File(canopies ?? []));
    }

    /// <summary>Crowns filed by every cell the shadow of each can fall on: from under it out to where a ray from its
    /// ground toward the sun clears its top, widened by its radius.</summary>
    private static Dictionary<(int, int), List<Canopy>> File(IReadOnlyList<Canopy> canopies)
    {
        var cells = new Dictionary<(int, int), List<Canopy>>();
        double horizontal = Math.Sqrt(Sun.Toward.X * Sun.Toward.X + Sun.Toward.Z * Sun.Toward.Z);
        double ux = Sun.Toward.X / horizontal, uz = Sun.Toward.Z / horizontal;
        foreach (var canopy in canopies)
        {
            // The shadow falls away from the sun, as far as the top over the sun's rise.
            double length = (canopy.Top - canopy.Base) / Sun.Rise, r = canopy.Radius;
            double ex = canopy.X - ux * length, ez = canopy.Z - uz * length;
            int c0 = Cell(Math.Min(canopy.X, ex) - r), c1 = Cell(Math.Max(canopy.X, ex) + r);
            int r0 = Cell(Math.Min(canopy.Z, ez) - r), r1 = Cell(Math.Max(canopy.Z, ez) + r);
            for (int row = r0; row <= r1; row++)
                for (int col = c0; col <= c1; col++)
                {
                    if (!cells.TryGetValue((col, row), out var list)) cells[(col, row)] = list = [];
                    list.Add(canopy);
                }
        }
        return cells;
    }

    private static int Cell(double at) => (int)Math.Floor(at / CanopyCell);

    /// <summary>The sunlight reaching a point on or just above the ground, in [0, 1].</summary>
    public float At(double x, double y, double z) => (float)(Terrain(x, y, z) * Leaves(x, y, z));

    /// <summary>The light the tree crowns between a point and the sun let through.</summary>
    private double Leaves(double x, double y, double z)
    {
        if (!_canopies.TryGetValue((Cell(x), Cell(z)), out var crowns)) return 1;
        double light = 1;
        foreach (var crown in crowns)
        {
            // Squash the crown into a sphere of its radius, then find how near the ray to the sun passes its middle.
            double half = Math.Max((crown.Top - crown.Bottom) / 2, 1e-6), k = crown.Radius / half;
            double dx = Sun.Toward.X, dy = Sun.Toward.Y * k, dz = Sun.Toward.Z, dl = Math.Sqrt(dx * dx + dy * dy + dz * dz);
            dx /= dl; dy /= dl; dz /= dl;
            double vx = crown.X - x, vy = ((crown.Bottom + crown.Top) / 2 - y) * k, vz = crown.Z - z;
            double t = vx * dx + vy * dy + vz * dz;
            if (t <= 0) continue;
            double miss = Math.Sqrt(Math.Max(0, vx * vx + vy * vy + vz * vz - t * t)) / crown.Radius;
            if (miss >= 1) continue;
            // Leaves thin out toward the crown's rim.
            double through = 1 - SmoothStep((miss - 0.5) / 0.5 * 2 - 1);
            light *= 1 - crown.Opacity * through;
        }
        return light;
    }

    /// <summary>The light the terrain between a point and the sun lets through.</summary>
    private double Terrain(double x, double y, double z)
    {
        double horizontal = Math.Sqrt(Sun.Toward.X * Sun.Toward.X + Sun.Toward.Z * Sun.Toward.Z);
        double ux = Sun.Toward.X / horizontal, uz = Sun.Toward.Z / horizontal;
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
        return light;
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
