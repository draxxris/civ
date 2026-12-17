namespace Ariel.Client.Terrain;

/// <summary>
/// Where three or more river curves meet at one node, their strips run on to the node at full width with their banks, so
/// they overlap there. As at a road junction (<see cref="RouteJunction"/>), every point belongs to the curve whose water is
/// nearest, and each strip draws only the points it owns (<see cref="RiverMeshData.Claim"/>), so together they draw the
/// union of the rivers: one body of water inside one shoreline and one bank, never two translucent layers. Nearness is
/// counted in lanes (<see cref="RiverMeshData.Lanes"/>) from each curve's centre line, so where curves differ in width the
/// shoreline is still the union of their waters. Near a seam a strip takes the junction's lane, flow, white water, bank lean
/// and water level instead of its own; they are measured the same way for every curve, so on the seam both strips draw the
/// same surface and nothing shows where one gives way to the other.
/// </summary>
/// <remarks>The water of each curve runs level with the rest at the node, at the lowest of the levels the curves have on
/// their own a little way out, so it never stands over the banks of any of them, and slopes from there to its own level at
/// that reach (<see cref="LevelAlong"/>). Closer to the node a curve's own waterline would lie in a neighbour's carved
/// channel and sink its water.</remarks>
public sealed class RiverJunction
{
    /// <summary>The claim of a point no other curve comes near: the strip draws it as its own.</summary>
    public const float Unclaimed = 9;
    /// <summary>How much nearer (in lanes) another curve's water must be before a strip gives a point up. The claims are
    /// interpolated between vertices that the strips do not share, so each strip draws a sliver past the seam rather than
    /// leave a gap; there both draw the same surface.</summary>
    private const double Yield = 0.04;
    /// <summary>Lanes off a seam over which a strip's own lane, flow and white water take over again from the
    /// junction's.</summary>
    private const double Band = 1.5;
    /// <summary>Step of the finite differences that find which way the union's lane falls.</summary>
    private const double Probe = 0.004;
    /// <summary>Lanes over which the junction's lane rounds off the corners where one river's bank meets another's: the
    /// shoreline and the bank sweep round each point of land between two rivers, and round the bend where one river turns
    /// into the next, instead of meeting in a crease. Less than <see cref="Band"/>, so a strip's own lane takes over only
    /// where the rounding has died away.</summary>
    private const double Round = 1.2;

    /// <summary>One curve at the junction, moved into the frame of the strip being built by <see cref="Shift"/>, with its
    /// flow (downstream direction times speed) and white water at each sample, whether the node is at its start
    /// (<see cref="FromStart"/>), and the level of its water on its own (<see cref="ReachLevel"/>) at
    /// <see cref="Reach"/> along it from the node.</summary>
    public sealed record Arm(RiverCurve Curve, double Shift, double[] FlowX, double[] FlowZ, double[] Foam, bool FromStart,
        double Reach, double ReachLevel);

    /// <summary>What the junction makes of a point of a strip: its <see cref="Claim"/> (negative where another curve owns
    /// it), how far (<see cref="Ease"/>, 0 to 1) the junction's lane, flow, white water and way toward the water replace the
    /// strip's own, and those values. (<see cref="InX"/>, <see cref="InZ"/>) is the unit direction in which the union's lane
    /// falls fastest: toward the nearest water, the way the banks lean. <see cref="Level"/> is the level of the water
    /// there.</summary>
    public readonly record struct Blend(double Claim, double Ease, double Across, double FlowX, double FlowZ, double Foam,
        double InX, double InZ, double Level);

    private readonly Arm[] _arms;
    private readonly TerrainTuning _tuning;
    private readonly double[] _lanes, _flowX, _flowZ, _foam, _level;
    private readonly double _nodeLevel;

    /// <param name="arms">Every curve at the node that draws a strip.</param>
    /// <param name="tuning">Terrain height and river width tuning.</param>
    public RiverJunction(Arm[] arms, TerrainTuning tuning)
    {
        _arms = arms;
        _tuning = tuning;
        _nodeLevel = arms.Min(a => a.ReachLevel);
        _lanes = new double[arms.Length];
        _flowX = new double[arms.Length];
        _flowZ = new double[arms.Length];
        _foam = new double[arms.Length];
        _level = new double[arms.Length];
    }

    /// <summary>The level of <paramref name="own"/>'s water at arc length <paramref name="arc"/> along it, as far as the
    /// junction sets it, and how far (0 to 1) it does: wholly up to the arm's reach, easing back to the curve's own level
    /// over <paramref name="easeOut"/> beyond it.</summary>
    public (double Settle, double Level) LevelAlong(RiverCurve own, double arc, double easeOut)
    {
        var arm = _arms.First(a => ReferenceEquals(a.Curve, own));
        double s = FromNode(arm, arc);
        return (SmoothStep(arm.Reach + easeOut, arm.Reach, s), Profile(arm, s));
    }

    /// <summary>Whether (x, z) lies in the water of another curve at the junction than <paramref name="own"/>.</summary>
    public bool InOtherWater(RiverCurve own, double x, double z)
    {
        for (int k = 0; k < _arms.Length; k++)
        {
            if (ReferenceEquals(_arms[k].Curve, own)) continue;
            Measure(k, x, z);
            if (_lanes[k] < 1) return true;
        }
        return false;
    }

    /// <summary>The level of an arm's water at distance s along it from the node: from the node's level, sloping evenly to
    /// its own level at its reach, and on at that.</summary>
    private double Profile(Arm arm, double s) => _nodeLevel + (arm.ReachLevel - _nodeLevel) * Math.Clamp(s / arm.Reach, 0, 1);

    private static double FromNode(Arm arm, double arc) => arm.FromStart ? arc - arm.Curve.Arc[0] : arm.Curve.Arc[^1] - arc;

    /// <summary>Whether the node at one end of a curve is a junction: three or more curves meet there, inland, and none of
    /// them falls or ends in a pond there (those ends are built as their falls and ponds ask).</summary>
    public static bool Joins(RiverNetwork rivers, RiverCurve c, bool atStart)
    {
        int node = atStart ? c.Link.A : c.Link.B;
        var graph = rivers.Graph;
        var links = graph.LinksAt(node);
        if (links.Count < 3 || graph.IsOpen(node)) return false;
        foreach (int l in links)
        {
            var other = rivers.Curves[l];
            bool start = other.Link.A == node;
            if (other.Fall is { } fall && fall.AtStart == start) return false;
            if (other.Feeds != null && other.FeedsAtStart == start) return false;
            if ((start ? other.StartPond : other.EndPond) != null) return false;
        }
        return true;
    }

    /// <summary>The curves at the node at one end of <paramref name="c"/>, in its frame (moved by
    /// <paramref name="shift"/>), leaving out any that draws no strip.</summary>
    public static IEnumerable<(RiverCurve Curve, double Shift)> Curves(TerrainField field, RiverCurve c, bool atStart, double shift)
    {
        int node = atStart ? c.Link.A : c.Link.B;
        double x = (atStart ? c.X[0] : c.X[^1]) + shift;
        foreach (int l in field.Rivers.Graph.LinksAt(node))
        {
            var other = field.Rivers.Curves[l];
            if (other.Fall is { Course: FallCourse.Sea }) continue;
            double end = other.Link.A == node ? other.X[0] : other.X[^1];
            yield return (other, field.Snapshot.Nearest(end, x) - end);
        }
    }

    /// <summary>The junction's say over the point (x, z) of the strip along <paramref name="own"/>. Where no other curve comes near enough to matter its ease is 0, so the strip draws the
    /// point as it is, and its claim still rises steadily (up to <see cref="Unclaimed"/>), so the claims interpolated over a
    /// triangle that reaches across a seam stay close to the truth.</summary>
    public Blend At(RiverCurve own, double x, double z)
    {
        double mine = double.MaxValue, rival = double.MaxValue;
        for (int k = 0; k < _arms.Length; k++)
        {
            Measure(k, x, z);
            if (ReferenceEquals(_arms[k].Curve, own)) mine = _lanes[k];
            else rival = Math.Min(rival, _lanes[k]);
        }
        double margin = rival - mine;
        if (margin >= Band) return new Blend(Math.Min(Unclaimed, margin + Yield), 0, mine, 0, 0, 0, 0, 0, 0);
        // Every curve whose water is about as near as the nearest has a say in the flow and the white water, fading out as
        // it falls behind, so they change smoothly across a seam.
        double nearest = Math.Min(mine, rival), weight = 0, fx = 0, fz = 0, foam = 0, level = 0;
        for (int k = 0; k < _arms.Length; k++)
        {
            double w = SmoothStep(Band, 0, _lanes[k] - nearest);
            weight += w;
            fx += w * _flowX[k];
            fz += w * _flowZ[k];
            foam += w * _foam[k];
            level += w * _level[k];
        }
        double union = Union();
        // The rounded union falls smoothly across a seam, so the banks of both strips lean the same way there.
        double gx = UnionAt(x + Probe, z) - UnionAt(x - Probe, z), gz = UnionAt(x, z + Probe) - UnionAt(x, z - Probe);
        double g = Math.Sqrt(gx * gx + gz * gz);
        var (inX, inZ) = g > 1e-12 ? (-gx / g, -gz / g) : (0.0, 0.0);
        return new Blend(margin + Yield, SmoothStep(Band, 0, margin), union, fx / weight, fz / weight, foam / weight, inX, inZ,
            level / weight);
    }

    private double UnionAt(double x, double z)
    {
        for (int k = 0; k < _arms.Length; k++) Measure(k, x, z);
        return Union();
    }

    /// <summary>The lane of the rivers' union at the point last measured: the nearest water, rounded off (a polynomial smooth
    /// minimum over <see cref="Round"/>) where two are about as near. The arms come in the same order for every strip at the
    /// junction, so all of them find the same value.</summary>
    private double Union()
    {
        double union = _lanes[0];
        for (int k = 1; k < _lanes.Length; k++)
        {
            double h = Math.Max(Round - Math.Abs(union - _lanes[k]), 0) / Round;
            union = Math.Min(union, _lanes[k]) - h * h * Round / 4;
        }
        return Math.Max(union, 0);
    }

    /// <summary>Lanes from arm k's centre line to (x, z), as <see cref="RiverMeshData.Lanes"/> counts them (water half
    /// widths to the waterline, bank widths beyond), and its flow, white water and water level at the nearest point of its
    /// centre line.</summary>
    private void Measure(int k, double x, double z)
    {
        var arm = _arms[k];
        var c = arm.Curve;
        double best = double.MaxValue, t = 0;
        int segment = 0;
        for (int i = 0; i < c.Count - 1; i++)
        {
            double ax = c.X[i] + arm.Shift, az = c.Z[i], ux = c.X[i + 1] - c.X[i], uz = c.Z[i + 1] - c.Z[i];
            double length = ux * ux + uz * uz;
            double s = length > 0 ? Math.Clamp(((x - ax) * ux + (z - az) * uz) / length, 0, 1) : 0;
            double dx = ax + ux * s - x, dz = az + uz * s - z, d = dx * dx + dz * dz;
            if (d < best) (best, segment, t) = (d, i, s);
        }
        double distance = Math.Sqrt(best);
        double width = Lerp(c.Width[segment], c.Width[segment + 1], t);
        _lanes[k] = distance <= width ? distance / width : 1 + (distance - width) / RiverMesher.BankUnit(width, _tuning);
        _flowX[k] = Lerp(arm.FlowX[segment], arm.FlowX[segment + 1], t);
        _flowZ[k] = Lerp(arm.FlowZ[segment], arm.FlowZ[segment + 1], t);
        _foam[k] = Lerp(arm.Foam[segment], arm.Foam[segment + 1], t);
        _level[k] = Profile(arm, FromNode(arm, Lerp(c.Arc[segment], c.Arc[segment + 1], t)));
    }

    private static double Lerp(double a, double b, double t) => a + (b - a) * t;

    private static double SmoothStep(double edge0, double edge1, double x)
    {
        double t = Math.Clamp((x - edge0) / (edge1 - edge0), 0, 1);
        return t * t * (3 - 2 * t);
    }
}
