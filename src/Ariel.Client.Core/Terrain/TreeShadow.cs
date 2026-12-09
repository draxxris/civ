namespace Ariel.Client.Terrain;

/// <summary>
/// The shadow one tree model casts under the fixed sun (<see cref="Sun"/>) at one turn about its upright axis, as the
/// share of light that gets through, at the model's own size on level ground at its foot. It is laid out along the
/// shadow (<c>a</c>, away from the sun along <see cref="Sun.Away"/>) and across it (<c>b</c>, along
/// <see cref="Sun.Across"/>), in model units from the foot of its upright axis. Every triangle of the model is projected
/// along the sun's rays onto the ground: bark stops nearly all the light, and a leaf card part of it, as its cut-out
/// texture lets light through its gaps, so where cards overlap the shadow deepens and at the crown's ragged rim it
/// breaks up. Drawn finely, then averaged down to <see cref="Texel"/>.
/// </summary>
public sealed class TreeShadow
{
    /// <summary>Texel size, in model units, and the finer samples drawn across each texel's side.</summary>
    private const double Texel = 0.012;
    private const int Fine = 4;

    /// <summary>Share of the light a leaf card and a bark triangle stop.</summary>
    private const double LeafOpacity = 0.45, BarkOpacity = 0.95;

    private readonly double _a0, _b0;
    private readonly int _columns, _rows;
    private readonly float[] _light;

    private TreeShadow(double a0, double b0, int columns, int rows, float[] light, double crown)
    {
        (_a0, _b0, _columns, _rows, _light) = (a0, b0, columns, rows, light);
        (A0, B0, A1, B1) = (a0, b0, a0 + columns * Texel, b0 + rows * Texel);
        Crown = crown;
    }

    /// <summary>How far the model's foliage spreads from its upright axis, in model units: the radius of the ground its
    /// crown roofs over, which is in shade whatever the sun's bearing. 0 for a bare tree.</summary>
    public double Crown { get; }

    /// <summary>Extent of the shadow, in model units along and across it.</summary>
    public double A0 { get; }
    public double B0 { get; }
    public double A1 { get; }
    public double B1 { get; }

    /// <summary>The shadow of a model's triangles, turned by <paramref name="yaw"/> radians as the scatter turns its
    /// props (Godot's turn about the up axis), standing with its lowest point at the ground.</summary>
    public static TreeShadow Of(GlbTriangles model, double yaw)
    {
        double cos = Math.Cos(yaw), sin = Math.Sin(yaw);
        var (dx, dz) = Sun.Away;
        var (px, pz) = Sun.Across;
        var c = model.Corners;
        int n = c.Length / 3;
        double bottom = double.MaxValue;
        for (int i = 0; i < n; i++) bottom = Math.Min(bottom, c[i * 3 + 1]);
        var a = new double[n];
        var b = new double[n];
        double a0 = double.MaxValue, a1 = double.MinValue, b0 = double.MaxValue, b1 = double.MinValue;
        double crown = 0;
        for (int i = 0; i < n; i++)
        {
            double x = c[i * 3], y = c[i * 3 + 1] - bottom, z = c[i * 3 + 2];
            if (model.Masked[i / 3]) crown = Math.Max(crown, Math.Sqrt(x * x + z * z));
            double xr = x * cos + z * sin, zr = -x * sin + z * cos;
            a[i] = xr * dx + zr * dz + y / Sun.Rise;
            b[i] = xr * px + zr * pz;
            (a0, a1, b0, b1) = (Math.Min(a0, a[i]), Math.Max(a1, a[i]), Math.Min(b0, b[i]), Math.Max(b1, b[i]));
        }
        a0 -= Texel; b0 -= Texel;
        int columns = (int)Math.Ceiling((a1 + Texel - a0) / Texel), rows = (int)Math.Ceiling((b1 + Texel - b0) / Texel);
        int fineColumns = columns * Fine, fineRows = rows * Fine;
        const double step = Texel / Fine;
        var fine = new float[fineColumns * fineRows];
        Array.Fill(fine, 1f);
        for (int t = 0; t < n / 3; t++)
        {
            int i = t * 3;
            double ax = (a[i] - a0) / step, ay = (b[i] - b0) / step;
            double bx = (a[i + 1] - a0) / step, by = (b[i + 1] - b0) / step;
            double cx = (a[i + 2] - a0) / step, cy = (b[i + 2] - b0) / step;
            double area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
            if (Math.Abs(area) < 1e-9) continue;
            float keep = (float)(1 - (model.Masked[t] ? LeafOpacity : BarkOpacity));
            int x0 = Math.Max(0, (int)Math.Floor(Math.Min(ax, Math.Min(bx, cx)))), x1 = Math.Min(fineColumns - 1, (int)Math.Ceiling(Math.Max(ax, Math.Max(bx, cx))));
            int y0 = Math.Max(0, (int)Math.Floor(Math.Min(ay, Math.Min(by, cy)))), y1 = Math.Min(fineRows - 1, (int)Math.Ceiling(Math.Max(ay, Math.Max(by, cy))));
            for (int y = y0; y <= y1; y++)
                for (int x = x0; x <= x1; x++)
                {
                    double sx = x + 0.5, sy = y + 0.5;
                    double w0 = ((bx - sx) * (cy - sy) - (by - sy) * (cx - sx)) / area;
                    double w1 = ((cx - sx) * (ay - sy) - (cy - sy) * (ax - sx)) / area;
                    if (w0 < 0 || w1 < 0 || w0 + w1 > 1) continue;
                    fine[y * fineColumns + x] *= keep;
                }
        }
        var light = new float[columns * rows];
        for (int r = 0; r < rows; r++)
            for (int col = 0; col < columns; col++)
            {
                float sum = 0;
                for (int y = 0; y < Fine; y++)
                    for (int x = 0; x < Fine; x++) sum += fine[(r * Fine + y) * fineColumns + col * Fine + x];
                light[r * columns + col] = sum / (Fine * Fine);
            }
        return new(a0, b0, columns, rows, light, crown);
    }

    /// <summary>The light let through at a point along and across the shadow, bilinear between texel middles; 1 beyond.</summary>
    public double Light(double a, double b)
    {
        double fx = (a - _a0) / Texel - 0.5, fy = (b - _b0) / Texel - 0.5;
        int x = (int)Math.Floor(fx), y = (int)Math.Floor(fy);
        if (x < -1 || y < -1 || x >= _columns || y >= _rows) return 1;
        double u = fx - x, v = fy - y;
        double top = At(x, y) + (At(x + 1, y) - At(x, y)) * u;
        double bottom = At(x, y + 1) + (At(x + 1, y + 1) - At(x, y + 1)) * u;
        return top + (bottom - top) * v;
    }

    private double At(int x, int y) => x < 0 || y < 0 || x >= _columns || y >= _rows ? 1 : _light[y * _columns + x];
}
