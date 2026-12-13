namespace Ariel.Client.Terrain;

/// <summary>One sampled river curve: centre points, unit tangents, water half widths, arc lengths and carve depths, in the
/// unwrapped frame of its <see cref="RiverLink"/>. Tangents are exact, so curves meeting at a node share one.
/// <see cref="Downstream"/> is +1 when water flows from the first sample to the last and -1 for the reverse (see
/// <see cref="RiverFlow"/>); it is 0 only while the network is still being built, where the link alone does not say.</summary>
public sealed record RiverCurve(RiverLink Link, double[] X, double[] Z, double[] TX, double[] TZ, double[] Width, double[] Arc,
    double[] Depth, int Downstream)
{
    /// <summary>Number of samples.</summary>
    public int Count => X.Length;
    /// <summary>Whether the first sample is a dead end (a source or the tip of a tributary) where the water fades out.</summary>
    public bool StartsDry { get; init; }
    /// <summary>Whether the last sample is a dead end.</summary>
    public bool EndsDry { get; init; }
    /// <summary>The cliff foot this curve runs along, or null. A foot river may also pour over the brink at one end
    /// (<see cref="Fall"/>), or come to the foot already and run along it without falling.</summary>
    public RiverFoot? Foot { get; init; }
    /// <summary>The waterfall where this curve pours over a cliff, or null.</summary>
    public RiverFall? Fall { get; init; }
    /// <summary>The waterfall another curve pours over at an end of this one, or null: this curve brings the water to its
    /// lip, gathered to the lip's width, and runs on onto the ledge rock there.</summary>
    public RiverFall? Feeds { get; init; }
    /// <summary>Whether <see cref="Feeds"/> is at the first sample (otherwise at the last).</summary>
    public bool FeedsAtStart { get; init; }
    /// <summary>The pond the first sample ends in, or null. The curve flares out into it (see
    /// <see cref="RiverNetwork.PondFlare"/>), so its water and its banks run on into the pond's.</summary>
    public RiverPond? StartPond { get; init; }
    /// <summary>The pond the last sample ends in, or null.</summary>
    public RiverPond? EndPond { get; init; }
    /// <summary>The height of the water at each sample, as <see cref="RiverNetwork"/> lays it: it never rises downstream,
    /// and it lies at the waterline of the channel it carves (empty until the network has set it).</summary>
    public double[] Water { get; init; } = [];
    /// <summary>How much further than <see cref="RiverNetwork.FootOffset"/> each sample of a river along a wall's foot
    /// stands out from the drawn face, where it leads out to its spring (zero elsewhere, and empty until the network has
    /// set it). Its carve reaches the wall's columns over that gap (see <see cref="RiverNetwork.Carve"/>), and so does
    /// its water.</summary>
    public double[] OffFoot { get; init; } = [];

    /// <summary>The height of the water at arc length <paramref name="arc"/> along the curve, between its samples.</summary>
    public double WaterAt(double arc)
    {
        if (Water.Length == 0) return double.PositiveInfinity;
        int i = Array.BinarySearch(Arc, arc);
        if (i >= 0) return Water[i];
        i = ~i;
        if (i == 0) return Water[0];
        if (i >= Count) return Water[^1];
        double t = (arc - Arc[i - 1]) / (Arc[i] - Arc[i - 1]);
        return Water[i - 1] + (Water[i] - Water[i - 1]) * t;
    }
}

/// <summary>A small pond where a river ends on land in plain sight: centre (the end of its curve), water radius (the mean
/// of its lobed shoreline, see <see cref="RadiusAt"/>) and a hash that varies its outline. It is no separate body of water:
/// the river widens into it and its far shore rounds off the river's end.</summary>
/// <remarks>A <see cref="Spring"/> is the pond a river rises in at the foot of a cliff, where the ground is cramped: a
/// small, shallow pool, little wider than its river, where the water wells up from under the wall, with bubbles on it
/// and mist over it (see <see cref="SpringMesher"/>).</remarks>
public sealed record RiverPond(double X, double Z, double Radius, uint Hash)
{
    /// <summary>Whether this is a spring at the foot of a cliff rather than a pond in the open.</summary>
    public bool Spring { get; init; }

    /// <summary>Largest share by which the lobed shoreline strays from <see cref="Radius"/>.</summary>
    public const double Lobes = 0.14;

    /// <summary>Water radius toward angle <paramref name="angle"/> (radians from +x toward +z): three soft lobes.</summary>
    public double RadiusAt(double angle)
    {
        double p1 = (Hash & 0xff) / 255.0 * 2 * Math.PI, p2 = ((Hash >> 8) & 0xff) / 255.0 * 2 * Math.PI;
        double p3 = ((Hash >> 16) & 0xff) / 255.0 * 2 * Math.PI;
        return Radius * (1 + Lobes * (0.45 * Math.Cos(angle + p1) + 0.35 * Math.Cos(2 * angle + p2) + 0.2 * Math.Cos(3 * angle + p3)));
    }
}

/// <summary>Where the drawn cliffs stand, for laying rivers along them. <see cref="Face"/> snaps a point onto the nearest
/// drawn cliff face and gives the face's outward normal (zero when there is none); <see cref="Lift"/> is how far the
/// cliffs raise the ground at a point (0 at the foot of every cliff); <see cref="Ramps"/> says whether a raised tile's
/// ground runs down over its edge to an adjacent tile in a slope rather than a wall (the shoulder where a wall ends).</summary>
public sealed record CliffShape(
    Func<double, double, (double X, double Z, double NX, double NZ)> Face,
    Func<double, double, double> Lift,
    Func<int, int, bool> Ramps);

/// <summary>A point on a river's waterline and the unit direction (<see cref="AcrossX"/>, <see cref="AcrossZ"/>) straight
/// across the water from it, perpendicular to the river's course there.</summary>
public readonly record struct RiverBank(double X, double Z, double AcrossX, double AcrossZ);

/// <summary>Smooth river curves through a <see cref="RiverGraph"/>, with organic width, plus a spatial index for the
/// height field's carve. Links are cubic Hermite curves whose tangents agree at shared corners, so connected links form
/// one smooth river. The river only follows its rules edges loosely: every free corner node is drawn onto a smoothed
/// course through the corners along its river (which straightens the zigzag around hex corners) and wanders with a slow
/// noise, so the course sweeps across the hex grid instead of tracing it. Nodes
/// on cliffs and shores stay put. Widths narrow on hills and peaks and flare at mouths. A river that ends on land in plain
/// sight ends in a small pond. Everything is a pure function of the snapshot and seed.</summary>
public sealed class RiverNetwork
{
    /// <summary>Distance between curve samples, in world units.</summary>
    public const double SampleStep = 0.08;
    /// <summary>Widest water half width relative to <see cref="TerrainTuning.RiverWidth"/> (a mouth with the widest noise).</summary>
    public const double MaxWidthScale = PondScale * (1 + RiverPond.Lobes) > MouthFlare * NoiseMax
        ? PondScale * (1 + RiverPond.Lobes) : MouthFlare * NoiseMax;
    private const double MouthFlare = 1.8, ShoreWiden = 1.3, SourceTaper = 0.3, NoiseMax = 1.2;
    /// <summary>Farthest a corner node moves from its hex corner (see <see cref="NodeShift"/>).</summary>
    public const double MaxNodeShift = 0.55;
    /// <summary>Upper bound on the distance from any sample of a curve to either end of its link, as drawn (both ends may
    /// have moved by up to <see cref="MaxNodeShift"/>).</summary>
    public const double MaxLinkSpan = 2.3 + 2 * MaxNodeShift;
    /// <summary>How many links along a river on each side a corner node's smoothing reads (see <see cref="NodeShift"/>).</summary>
    public const int SmoothHops = 2;
    /// <summary>Longest link between two hex corners as the rules lay it: a bridge across a tile, corner to opposite corner.</summary>
    public const double MaxRulesLink = 2;
    /// <summary>Least distance a corner node keeps from the centre of each tile at its corner, so a river that crosses a
    /// tile between its runs of river edges skirts the middle, where its city or improvement stands, rather than run
    /// through it.</summary>
    private const double CentreClear = 0.6;
    /// <summary>Most river edges the map generator lays round one tile; hand-made maps may ring one with more.</summary>
    private const int CrowdedEdges = 3;
    /// <summary>A node's own weight against each neighbour's one link from a confluence, a pinned node or an end: it moves
    /// 1 / (2 + this) of the way toward the middle of its two neighbours.</summary>
    private const double EndWeight = 4.25;
    /// <summary>Pond water radius in <see cref="TerrainTuning.RiverWidth"/> units; with its lobes it is part of
    /// <see cref="MaxWidthScale"/>.</summary>
    public const double PondScale = 2.2;
    /// <summary>Least distance between two ponds: two of the widest ponds side by side, lobes and all, with a little ground
    /// between their shores. Every dead end on land in plain sight ends in a pond; one nearer than this to a pond already
    /// placed tapers out instead, so two never run into each other.</summary>
    public const double PondSpacing = 0.9;
    /// <summary>A spring's radius, in half widths of the river it feeds: a pool little wider than the river, which fits in
    /// the cramped corner at the foot of a wall. It is never larger than a pond would be.</summary>
    public const double SpringWidths = 1.4;
    /// <summary>Share of the river's depth a spring's pond is carved to (see <see cref="Shallow"/>).</summary>
    private const double SpringDepthShare = 0.8;
    /// <summary>Width, in world units, of the margin round a spring's pool past its lobed shore over which the cliff lift
    /// it takes away comes back (see <see cref="Pool"/>).</summary>
    private const double PoolMargin = 0.15;
    /// <summary>Clearance, in world units, a spring's pond keeps from the faces of the walls it rises under: past the
    /// wall's columns (<see cref="TerrainField.FaceOut"/> and their feet), so its water and shore stay clear of the
    /// rocks.</summary>
    private const double SpringClear = 0.16;
    /// <summary>How far out from both drawn faces, in world units, the shore of the pond of a river that rises in the
    /// corner of two walls lies: the columns of both walls crowd into the corner and stand further out there, so a little
    /// more than <see cref="SpringShore"/> seats it against them (see <see cref="SpringStandOff"/>).</summary>
    private const double ElbowSpringClear = 0.04;
    /// <summary>The least distance, in world units, from both drawn faces at which the centre of a pond in the corner of
    /// two walls stands, so the corner's columns, which round it off, never reach the middle of a small pond.</summary>
    private const double ElbowSpringMin = 0.19;

    /// <summary>How far out from the drawn face, in world units, the shore of a spring's pond at the foot of a wall lies on
    /// the wall's side: about where the fronts of the wall's columns stand, so the pond meets the rocks and they touch
    /// its edge, without the pond tucking in under them.</summary>
    private const double SpringShore = 0.01;

    /// <summary>How far out from the drawn face a spring's pond at the foot of a wall stands its centre: its lobed radius
    /// and <see cref="SpringShore"/>. In the corner of two walls its shore keeps <see cref="ElbowSpringClear"/> from
    /// both instead, and its centre at least <see cref="ElbowSpringMin"/>.</summary>
    private static double SpringStandOff(TerrainSnapshot snapshot, RiverCurve c, RiverFoot foot, RiverPond pond) =>
        BeyondCorner(snapshot, c, foot, ReferenceEquals(pond, c.StartPond)).Walled
            ? Math.Max(pond.Radius * (1 + RiverPond.Lobes) + ElbowSpringClear, ElbowSpringMin)
            : pond.Radius * (1 + RiverPond.Lobes) + SpringShore;

    /// <summary>Length of a river along a wall's foot, from the pond it rises in, over which it bends out from the foot to
    /// the pond (see <see cref="LeadOut"/>). Long, so the river eases out to the pond in a gentle bend instead of hooking
    /// out to it; its channel takes the lift away out to the wall meanwhile (see <see cref="OffTheFoot"/>), so no bank
    /// stands between the water and the wall.</summary>
    private const double LeadOutReach = 0.8;
    /// <summary>Distance along a wall's foot from the corner a river rises at to where <see cref="LeadOut"/> reads how far
    /// out the face stands.</summary>
    private const double FaceReach = 0.3;
    /// <summary>Length, in pond radii back from its end, over which a river widens into its pond.</summary>
    public const double PondFlare = 1.8;
    /// <summary>Distance, in pond radii back from its end, inside which a river's water lies fully still in its pond (see
    /// <see cref="RiverMesher"/>).</summary>
    public const double StillFrom = 0.6;
    private const double CellSize = 0.5;
    /// <summary>Share of the carve band, from the centre line, over which the channel bed stays at its full depth.</summary>
    private const double BedShare = 0.3;
    // Share of the way a two-link node moves toward the middle of its neighbours, and the reach and frequency of its wander.
    private const double NodePull = 0.32, NodeWander = 0.3, WanderFrequency = 0.22;
    /// <summary>How far out from the face a river along the foot of a cliff runs its centre line, in world units: just past
    /// the line the wall's columns stand on (<see cref="TerrainField.FaceOut"/>), so their broad feet stand in the water,
    /// the wall hides the inner half of the channel and the outer half runs on clear of the rocks.</summary>
    public const double FootOffset = 0.12;
    /// <summary>Distance along a river, in world units, over which it bends out to meet a foot river's far end where
    /// that end has moved off their shared corner (see <see cref="Rejoin"/>).</summary>
    private const double RejoinReach = 0.4;
    /// <summary>Length of a river over which it eases down to the river it joins, where that one runs lower.</summary>
    private const double JoinReach = 0.5;
    /// <summary>Distance along a river, in world units, over which it turns to run straight out over a fall it feeds.</summary>
    private const double AimReach = 0.35;
    /// <summary>Smoothing passes that round the turn where a foot river joins the river it runs on into.</summary>
    private const int RoundPasses = 24;
    /// <summary>Smoothing passes over a turn round the outside corner of a raised tile once it is laid (see
    /// <see cref="Turn"/>): few, since rounding there draws the course in toward the wall.</summary>
    private const int OutsidePasses = 6;
    /// <summary>Length along each river from the outside corner over which that rounding reaches: past the relaid
    /// course, so it also eases the join onto the samples kept beyond it.</summary>
    private const double OutsideReach = 0.6;
    /// <summary>Smoothing passes over a foot river's course along the drawn face.</summary>
    private const int FootSmoothing = 3;
    /// <summary>Passes of <see cref="Fair"/> over a foot river's course along the drawn face, after that smoothing: they
    /// take out the bends left where the face snap hands over from one stretch of the wall to the next, which plain
    /// smoothing only spreads.</summary>
    private const int FootFairing = 30;
    /// <summary>How far before the near side of its fall a foot river's head turns straight along the lip, in world units.</summary>
    private const double HeadIn = 0.08;
    /// <summary>How much faster the carve of a foot river runs out on the cliff's side of its centre line, so the trough
    /// stops at the face and leaves the brink above it whole.</summary>
    private const double WallSteep = 4;

    /// <summary>The distance <paramref name="d"/> from a foot river's centre line on the wall's side, as its carve band
    /// reads it. Along the foot the band runs out <see cref="WallSteep"/> times faster than on the open side. Where the
    /// river stands <paramref name="off"/> further out from the face than <see cref="FootOffset"/>, leading out to its
    /// spring and widening into the pond, the carve reaches the wall's columns (<see cref="TerrainField.FaceOut"/>) instead,
    /// so its water reaches them: a narrow band is stretched out to them, and a wide one stays round out to
    /// <see cref="PondWall"/> short of them and drops away under them there, so it does not cut into the face.</summary>
    private static double WallDistance(double d, double band, double off)
    {
        double steep = d * WallSteep;
        if (off <= 0) return steep;
        double reach = FootOffset + off - TerrainField.FaceOut, round = Math.Max(0, reach - PondWall);
        // A band narrower than the gap to the columns is stretched out to them, so no strip of ground stands between the
        // water and the rocks where the river leads out from the foot; a wider one stays round and drops away under them.
        double open = band <= reach ? d * band / reach : d <= round ? d : round + (d - round) * (band - round) / (reach - round);
        return Lerp(steep, open, SmoothStep(0, OffEase, off));
    }

    /// <summary>How far, in world units, a river leads out from <see cref="FootOffset"/> before its carve on the wall's
    /// side reaches the columns in full (see <see cref="WallDistance"/>).</summary>
    private const double OffEase = 0.04;

    /// <summary>How far short of the wall's columns, in world units, a spring's bowl stays round before it drops away
    /// under them (see <see cref="WallDistance"/>).</summary>
    private const double PondWall = 0.04;

    /// <summary>Distance along a river, in world units, from the end of a river along a foot that it runs on from, over
    /// which its channel still takes the cliff lift away (see <see cref="Unlift"/>).</summary>
    private const double UnliftOn = 1.2;
    /// <summary>How far short of the drawn face, in world units, a foot river's channel stops taking the cliff lift away
    /// on the wall's side (see <see cref="Unlift"/>), easing it back in over <see cref="FaceFade"/> before that: the lift
    /// rises to the brink over about this much either side of the face, so the brink keeps its edge.</summary>
    private const double FaceKeep = 0.02, FaceFade = 0.04;
    /// <summary>How far past the end of a wall, in world units along the wall's line, a channel near that end takes the
    /// lift of the shoulder away as gently as <see cref="ShoulderEase"/> allows (see <see cref="Shoulder"/>).</summary>
    private const double ShoulderIn = 0.3;
    /// <summary>How much further from its centre line, in world units, a channel past the end of a wall eases the lift of
    /// the shoulder back in than its carve band reaches (see <see cref="Shoulder"/>). Within the reach
    /// <see cref="Index"/> lists every segment for (the drawdown's), so no cell misses a segment that lowers it.</summary>
    private const double ShoulderEase = 0.5;
    /// <summary>Distance from the end of a wall, in world units, out to which a channel eases the shoulder down (see
    /// <see cref="Shoulder"/>), fading over the last <see cref="ShoulderFade"/> of it. The shoulder's own slope lies within
    /// it; further along the river a wall of another tile may stand within the eased reach (a sea cliff 0.93 from the end
    /// of one in a generated world), and its bluff keeps its lift.</summary>
    private const double ShoulderReach = 0.9, ShoulderFade = 0.5;
    /// <summary>Distance along a curve, in world units, over which its water narrows to a fall it runs into.</summary>
    private const double PinchReach = 0.5;
    /// <summary>Distance along a curve, in world units, over which its channel rises to the brink of a fall it runs into,
    /// so the water runs brim-full, level with the ground beside it, onto the ledge.</summary>
    private const double ShallowReach = 2.0;
    /// <summary>Distance scale over which <see cref="Level"/> blends the floors of nearby segments.</summary>
    private const double FloorBlend = 0.04;
    /// <summary>Difference in cliff lift, in world units, between a point and the centre line of the river beside it, from
    /// which <see cref="Across"/> starts to leave it be, and at which it no longer touches it: the slope of a cliff's apron
    /// across a channel is levelled, the step of a face is not.</summary>
    private const double AcrossFrom = 0.04, AcrossTo = 0.08;
    /// <summary>Distance scale over which <see cref="Across"/> blends the centre-line lifts of nearby segments.</summary>
    private const double AcrossBlend = 0.01;

    private readonly TerrainTuning _tuning;
    private readonly TerrainSnapshot _snapshot;
    private readonly bool _wrap;
    private readonly double _period, _x0, _z0;
    private readonly int _columns, _rows;
    private readonly int[] _cellStart;
    private readonly int[] _entrySegment;
    private readonly double[] _entryShift;
    private readonly Segment[] _segments;
    private readonly Pool[] _pools;
    /// <summary>The ponds levelled on uneven lift (see <see cref="Levelled"/>): centre, shore radius and the lift they lie at.</summary>
    private readonly (double X, double Z, double Shore, double Level)[] _levels;
    private readonly bool _hasUnlift, _hasAcross;

    /// <summary>The ground a spring's pond at the foot of a wall lies in: a disc round the pond, drawn out toward the wall
    /// (<see cref="WX"/>, <see cref="WZ"/>, the unit direction to it), whose face stands <see cref="Reach"/> from the
    /// pond's centre. The cliff lift there is taken
    /// away, so no apron of it stands as a ridge between the pool and the rocks (see <see cref="Unlift"/>). In the corner
    /// of two walls (<see cref="VX"/>, <see cref="VZ"/>) is the unit direction to the other, whose face stands as far
    /// away; zero where there is none.</summary>
    private readonly record struct Pool(double X, double Z, double Radius, double WX, double WZ, double Reach, double VX = 0,
        double VZ = 0);

    /// <summary>A straight piece between two samples; carve band, depth and valley floor interpolate along it.</summary>
    /// <remarks>(<see cref="WX"/>, <see cref="WZ"/>) is the unit direction to the cliff a foot river runs along, zero for
    /// any other river. <see cref="UA"/> and <see cref="UB"/> are the share of the cliff lift its channel takes away at A
    /// and B (see <see cref="Unlift"/>): all of it along a foot, fading out along a river that runs on from one.
    /// <see cref="End"/> is the end of the wall a piece near one runs off past, where the raised ground runs out
    /// in a shoulder (see <see cref="Shoulder"/>), with its point measured from A; zero direction when there is none.
    /// <see cref="OA"/> and <see cref="OB"/> are how much further than <see cref="FootOffset"/> a foot river stands out
    /// from the drawn face at A and B (less where it runs nearer): its channel takes the lift away out to just short of
    /// the face, so the ground between the water and the wall lies low and the face keeps its step.</remarks>
    private readonly record struct Segment(double AX, double AZ, double BX, double BZ, double WA, double WB, double DA, double DB,
        double FA, double FB, double WX = 0, double WZ = 0, double UA = 0, double UB = 0,
        double LA = 0, double LB = 0, bool Across = false, WallEnd End = default, double OA = 0, double OB = 0);

    /// <summary>Where a wall ends in a shoulder, the raised tile's ground ramping down past it instead of stepping: the end
    /// of the river along its foot (<see cref="X"/>, <see cref="Z"/>), and the unit direction (<see cref="OX"/>,
    /// <see cref="OZ"/>) along the wall's line, out past its end.</summary>
    private readonly record struct WallEnd(double X, double Z, double OX, double OZ)
    {
        public bool Any => OX != 0 || OZ != 0;
    }

    /// <summary>The network for a snapshot. <paramref name="noise"/> supplies the wrap-safe width variation, and
    /// <paramref name="ground"/> the uncarved terrain height below any cliff's lift, which sets each sample's valley
    /// floor. <paramref name="cliffs"/> says where the drawn cliffs stand, so a river along the foot of a cliff runs
    /// against the face wherever the warp has put it.</summary>
    public RiverNetwork(TerrainSnapshot snapshot, TerrainTuning tuning, PeriodicNoise noise, Func<double, double, double> ground,
        CliffShape? cliffs = null)
    {
        _tuning = tuning;
        _snapshot = snapshot;
        _wrap = snapshot.Grid.Spec.Wrap;
        _period = snapshot.Period;
        Graph = RiverGraph.Build(snapshot);
        var shifts = Enumerable.Range(0, Graph.NodeCount).Select(n => NodeShift(n, noise)).ToArray();
        _links = Graph.Links.Select(l => l with
        {
            AX = l.AX + shifts[l.A].X, AZ = l.AZ + shifts[l.A].Z, BX = l.BX + shifts[l.B].X, BZ = l.BZ + shifts[l.B].Z,
        }).ToArray();
        _ponds = PlacePonds();
        var curves = Aim(Gather(Rejoin(BuildCurves(noise).Select(c => Settle(snapshot, c, cliffs)).ToArray(), cliffs)));
        Flow = RiverFlow.Of(Graph, curves.Select(c => c.Downstream).ToArray(), node => NodeGround(node, ground));
        Curves = curves.Select((c, k) => c with { Downstream = Flow.Downstream[k] }).ToArray();
        Falls = Curves.Where(c => c.Fall != null).Select(c => c.Fall!).ToArray();
        Ponds = [.. Curves.SelectMany(c => new[] { c.StartPond, c.EndPond }).OfType<RiverPond>()];
        _columns = _wrap ? Math.Max(1, (int)Math.Round(_period / CellSize)) : (int)Math.Ceiling((_period + 8) / CellSize);
        _x0 = _wrap ? 0 : -4;
        _z0 = -6;
        _rows = (int)Math.Ceiling((1.5 * (snapshot.Height - 1) + 12) / CellSize);
        var levelled = Levelled(cliffs);
        _levels = [.. levelled.Select(p => (p.Key.X, p.Key.Z, p.Key.Radius * (1 + RiverPond.Lobes), p.Value))];
        var footEnds = FootEnds();
        var floors = Curves.Select(c => Floors(c, ground)).ToArray();
        var unlifts = Curves.Select(c => Unlifts(c, footEnds)).ToArray();
        var outs = Curves.Select(c => OffTheFoot(c, cliffs)).ToArray();
        var (curveEnds, nodeEnds) = WallEnds(cliffs, footEnds);
        // The cliff lift each sample's centre line stands on, less what the channel takes away; Across levels the ground
        // across the channel to it.
        var rises = Curves.Select((c, k) => Enumerable.Range(0, c.Count)
            .Select(i => cliffs == null ? 0 : cliffs.Lift(c.X[i], c.Z[i]) * (1 - unlifts[k][i])).ToArray()).ToArray();
        // The water is measured on the lift the ground is drawn with (see Lifted), so the channel it carves is the one drawn.
        double Lift(int k, int i) => AtPonds(Curves[k].X[i], Curves[k].Z[i], rises[k][i]);
        Descend(floors, Lift);
        Curves = Curves.Select((c, k) => c with
        {
            Water = Enumerable.Range(0, c.Count).Select(i => floors[k][i] + Lift(k, i) - Sink * c.Depth[i]).ToArray(),
            OffFoot = outs[k],
        }).ToArray();
        _segments = Curves.SelectMany((c, k) =>
        {
            var floor = floors[k];
            var unlift = unlifts[k];
            var rise = rises[k];
            var off = outs[k];
            bool across = c.Foot == null && c.Fall == null;
            return Enumerable.Range(0, c.Count - 1).Select(i =>
            {
                var (wx, wz) = WallSide(c);
                // The end of a wall the piece runs off past: its own curve's, along a foot, or the one at the node it runs
                // on from, along a river that leaves a foot; whichever end of the curve the piece lies nearer.
                bool atA = c.Arc[i] + c.Arc[i + 1] <= c.Arc[^1];
                var end = c.Foot != null ? curveEnds[k][atA ? 0 : 1] : nodeEnds.GetValueOrDefault(atA ? c.Link.A : c.Link.B);
                if (end.Any) end = end with { X = Dx(end.X - c.X[i]), Z = end.Z - c.Z[i] };
                return new Segment(c.X[i], c.Z[i], c.X[i + 1], c.Z[i + 1], c.Width[i], c.Width[i + 1], c.Depth[i], c.Depth[i + 1],
                    floor[i], floor[i + 1], wx, wz, unlift[i], unlift[i + 1], rise[i], rise[i + 1], across, end, off[i], off[i + 1]);
            });
        }).ToArray();
        (_cellStart, _entrySegment, _entryShift) = Index();
        _pools = Pools();
        _hasUnlift = _pools.Length > 0 || _segments.Any(s => s.UA > 0 || s.UB > 0);
        _hasAcross = _segments.Any(s => s.Across && (s.LA > 0 || s.LB > 0));
    }

    /// <summary>The topology the curves follow.</summary>
    public RiverGraph Graph { get; }
    /// <summary>Which way the water runs along each link, and the order to walk them from the sources down.</summary>
    public RiverFlow Flow { get; }
    /// <summary>One curve per graph link, in link order, each with its <see cref="RiverCurve.Downstream"/> from
    /// <see cref="Flow"/>.</summary>
    public IReadOnlyList<RiverCurve> Curves { get; }
    /// <summary>Every waterfall, one per curve that pours over a cliff.</summary>
    public IReadOnlyList<RiverFall> Falls { get; }
    /// <summary>The ponds at the river ends, one per dead-end node in plain sight.</summary>
    public IReadOnlyList<RiverPond> Ponds { get; }

    private readonly RiverLink[] _links;
    private readonly bool[] _ponds;

    /// <summary>Carve depth (≥ 0) at a world point: a flat-bottomed channel of half width
    /// <see cref="TerrainTuning.RiverBankRatio"/> times the water half width around every curve. The bed under the water
    /// keeps nearly its full depth and the banks rise steeply just beyond the waterline, so the river sits down in the ground
    /// rather than in a shallow dip. Along the foot of a cliff
    /// the trough runs out <see cref="WallSteep"/> times faster on the cliff's side, so it does not cut into the brink; past
    /// the end of a wall that ends in a shoulder there is no brink, and it runs out alike on both sides (see
    /// <see cref="Shoulder"/>).</summary>
    public double Carve(double x, double z)
    {
        double best = 0;
        var (from, to) = Entries(ref x, z);
        for (int e = from; e < to; e++)
        {
            var (s, t, distance, dx, dz) = Closest(e, x, z);
            double band = Lerp(s.WA, s.WB, t) * _tuning.RiverBankRatio;
            if (dx * s.WX + dz * s.WZ > 0)
                distance = Lerp(WallDistance(distance, band, Lerp(s.OA, s.OB, t)), distance, Shoulder(s, t, dx, dz));
            if (distance >= band) continue;
            best = Math.Max(best, Lerp(s.DA, s.DB, t) * (1 - SmoothStep(BedShare, 1, distance / band)));
        }
        return best;
    }

    /// <summary>The cliff lift <paramref name="rise"/> at a world point as the rivers leave it: less the share springs and
    /// channels along a wall's foot take away (<see cref="Unlift"/>), level across a river's channel with its centre line
    /// (<see cref="Across"/>), and no higher than the level of a pond on uneven lift
    /// (see <see cref="Levelled"/>) inside its shore, easing back to the full lift over <see cref="PoolMargin"/> past it.</summary>
    public double Lifted(double x, double z, double rise) =>
        rise <= 0 ? rise : AtPonds(x, z, Across(x, z, _hasUnlift ? rise * (1 - Unlift(x, z)) : rise));

    /// <summary>A lift at a world point, levelled across the channel of a river beside it to the lift under the river's
    /// centre line. A river crossing the sloped apron at a cliff's foot would otherwise have one bank standing higher than
    /// its water, which is level from bank to bank, and the ground there would rise through it. The lift is levelled out
    /// to the open waterline and eases back over the bank, as the carve does. Where the lift differs by more than
    /// <see cref="AcrossFrom"/> it is left more and more alone, so a cliff face beside a river keeps its step. Rivers along
    /// a cliff's foot (<see cref="Unlift"/> clears their lift) and rivers over a fall, whose centre line steps, are left
    /// out. The point takes the lift of the nearest centre line: the lift changes along a river, and a segment further
    /// along has its own. Segments about as near are blended (over <see cref="AcrossBlend"/>), so the lift stays
    /// continuous where one hands on to the next.</summary>
    private double Across(double x, double z, double lift)
    {
        if (!_hasAcross) return lift;
        // One pass: the weights are kept relative to the nearest centre line so far, and scaled down when a nearer one turns up.
        double nearest = double.MaxValue, strength = 0, weight = 0, sum = 0;
        var (from, to) = Entries(ref x, z);
        for (int e = from; e < to; e++)
        {
            var (s, t, distance, _, _) = Closest(e, x, z);
            if (!s.Across || distance - nearest > 6 * AcrossBlend) continue;
            double width = Lerp(s.WA, s.WB, t), centre = Lerp(s.LA, s.LB, t);
            double share = (1 - SmoothStep(width, width * _tuning.RiverBankRatio, distance))
                * (1 - SmoothStep(AcrossFrom, AcrossTo, Math.Abs(centre - lift)));
            if (share <= 0) continue;
            if (distance < nearest)
            {
                double fade = nearest == double.MaxValue ? 0 : Math.Exp(-(nearest - distance) / AcrossBlend);
                (strength, weight, sum, nearest) = (strength * fade, weight * fade, sum * fade, distance);
            }
            double near = share * Math.Exp(-(distance - nearest) / AcrossBlend);
            strength = Math.Max(strength, near);
            weight += near;
            sum += near * centre;
        }
        return weight > 0 ? lift + strength * (sum / weight - lift) : lift;
    }

    /// <summary>A lift at a world point, no higher than the level of a pond on uneven lift (see <see cref="Levelled"/>)
    /// inside its shore, easing back to the lift over <see cref="PoolMargin"/> past it.</summary>
    private double AtPonds(double x, double z, double lift)
    {
        foreach (var (px, pz, shore, level) in _levels)
        {
            if (lift <= level) continue;
            double dx = x - px, dz = z - pz;
            if (_wrap) dx -= _period * Math.Round(dx / _period);
            if (Math.Abs(dx) > shore + PoolMargin || Math.Abs(dz) > shore + PoolMargin) continue;
            lift -= (lift - level) * (1 - SmoothStep(shore, shore + PoolMargin, Math.Sqrt(dx * dx + dz * dz)));
        }
        return lift;
    }

    /// <summary>The share (0..1) of the cliff lift at a world point that the pool of a spring at the foot of a cliff takes
    /// away (see <see cref="Pool"/>), or that the channel of a river along the foot of a cliff
    /// takes away. The low side climbs towards a wall over an apron of lift (<see cref="TerrainTuning.CliffRamp"/>), which
    /// reaches well out near the end of a run of wall; the river would lie on it and it would rise through the level
    /// water. So the channel takes all of it away from its centre line out to its open waterline, fading to none at the
    /// edge of its carve band; on the cliff's side it runs out <see cref="WallSteep"/> times faster, as the carve does,
    /// so the face keeps its step. Along a foot it also takes all the lift away out to <see cref="FaceKeep"/> short of
    /// the drawn face, wherever that lies: near the end of a run the apron reaches out past the face, and a shelf of it
    /// left between the water and the wall would stand round the wall's columns and bury their feet. Past the end of the
    /// wall the river runs on round the raised tile's shoulder, with no
    /// rocks to hide water running in under the ground; the river it runs on into takes the lift away too, on both sides
    /// of its centre line, fading out over <see cref="UnliftOn"/> along it. Where a wall ends in a shoulder, the raised
    /// ground past its end has no face to keep: there the channels take the shoulder's lift away on the wall's side as on
    /// the other, and ease it back in over <see cref="ShoulderEase"/> more than the carve band, so the shoulder slopes
    /// down to the water instead of standing over it in a bank the channel cut (see <see cref="Shoulder"/>). Zero away
    /// from those rivers.</summary>
    private double Unlift(double x, double z)
    {
        if (!_hasUnlift) return 0;
        double best = 0;
        foreach (var pool in _pools)
        {
            // The short way round a wrapping map.
            double dx = x - pool.X, dz = z - pool.Z;
            if (_wrap) dx -= _period * Math.Round(dx / _period);
            double shore = pool.Radius * (1 + RiverPond.Lobes), outer = Math.Max(pool.Reach, shore) + PoolMargin;
            if (Math.Abs(dx) > outer || Math.Abs(dz) > outer) continue;
            // Distance to the stretch from the pond's centre to where its shore would meet the wall. Past that, on the
            // wall's side, it runs out WallSteep times faster, as the channels do, so the face keeps its step. In the
            // corner of two walls it does so towards each in turn.
            double ax = dx, az = dz, end = Math.Max(pool.Reach - shore, 0);
            Towards(pool.WX, pool.WZ);
            if (pool.VX != 0 || pool.VZ != 0) Towards(pool.VX, pool.VZ);
            best = Math.Max(best, 1 - SmoothStep(shore, shore + PoolMargin, Math.Sqrt(ax * ax + az * az)));

            void Towards(double wx, double wz)
            {
                double toward = ax * wx + az * wz;
                double along = Math.Clamp(toward, 0, end), past = Math.Max(toward - end, 0) * (WallSteep - 1);
                ax += wx * (past - along);
                az += wz * (past - along);
            }
        }
        var (from, to) = Entries(ref x, z);
        for (int e = from; e < to; e++)
        {
            var (s, t, distance, dx, dz) = Closest(e, x, z);
            if (s.UA == 0 && s.UB == 0) continue;
            double past = Shoulder(s, t, dx, dz);
            double width = Lerp(s.WA, s.WB, t), off = Lerp(s.OA, s.OB, t), face = 0;
            if (dx * s.WX + dz * s.WZ > 0)
            {
                double clear = FootOffset + off - FaceKeep;
                face = 1 - SmoothStep(clear - FaceFade, clear, distance);
                distance = Math.Max(0, distance - Math.Max(off, 0)) * Lerp(WallSteep, 1, past);
            }
            double share = Math.Max(face, 1 - SmoothStep(width, width * _tuning.RiverBankRatio + ShoulderEase * past, distance));
            best = Math.Max(best, share * Lerp(s.UA, s.UB, t));
        }
        return best;
    }

    /// <summary>The terrain drawn down into every river valley. Within <see cref="TerrainTuning.RiverDrawdown"/> beyond a
    /// curve's banks, the ground's height above the curve's valley floor (the lowest ground at its two banks) shrinks towards the
    /// river: to nothing at the bank, so the water is level from bank to bank, easing back to full height at the reach.
    /// A mountain beside a river thus stands lower and slopes more steeply all the way from its summit, rather than
    /// ending in a sheer drop. Low ground beside the river rises slightly to the floor; ground below sea level never rises.</summary>
    public double Level(double x, double z, double ground)
    {
        // The floor is a soft nearest-point lookup (floors weighted by how much further than the nearest centre line they
        // lie), and the drawdown follows the nearest bank, so both banks of a river get the same height and the result stays
        // continuous where rivers meet. The floors are weighed by distance from the centre lines, not from the banks: inside
        // a channel every nearby segment of the same river lies inside its bank, and weighing them alike would blur the
        // floor along the river, where it steps to make up for a change in the lift under it (see AtPonds).
        // The drawdown is measured beyond each segment's bank, which stays continuous where the nearest segment changes.
        double reach = _tuning.RiverDrawdown, nearest = double.MaxValue, centre = double.MaxValue;
        var (from, to) = Entries(ref x, z);
        for (int e = from; e < to; e++)
        {
            var (s, t, distance, _, _) = Closest(e, x, z);
            nearest = Math.Min(nearest, Math.Max(0, distance - Lerp(s.WA, s.WB, t) * _tuning.RiverBankRatio));
            centre = Math.Min(centre, distance);
        }
        if (nearest >= reach) return ground;
        double weights = 0, floors = 0;
        for (int e = from; e < to; e++)
        {
            var (s, t, distance, _, _) = Closest(e, x, z);
            double beyond = Math.Max(0, distance - Lerp(s.WA, s.WB, t) * _tuning.RiverBankRatio), excess = distance - centre;
            if (beyond >= reach || excess >= 4 * FloorBlend) continue;
            double r = beyond / reach, w = Math.Exp(-excess / FloorBlend) * (1 - r * r) * (1 - r * r);
            weights += w;
            floors += w * Lerp(s.FA, s.FB, t);
        }
        if (weights <= 0) return ground;
        double floor = floors / weights;
        double g = 1 - Math.Pow(1 - nearest / reach, 2.5);
        double level = floor + (ground - floor) * g;
        // Lowland a little under the floor rises to it, so both banks match; ground below sea level keeps its height.
        return level >= ground ? ground + (level - ground) * Math.Clamp(1 + ground / 0.05, 0, 1) : level;
    }

    /// <summary>Valley floor at each sample of a curve: the lowest uncarved ground at its centre and its two banks.</summary>
    private double[] Floors(RiverCurve c, Func<double, double, double> ground)
    {
        var floor = new double[c.Count];
        for (int i = 0; i < c.Count; i++)
        {
            double valley = c.Width[i] * _tuning.RiverBankRatio;
            double nx = -c.TZ[i] * valley, nz = c.TX[i] * valley;
            floor[i] = Math.Min(ground(c.X[i], c.Z[i]), Math.Min(ground(c.X[i] + nx, c.Z[i] + nz), ground(c.X[i] - nx, c.Z[i] - nz)));
        }
        if (c.StartPond is { } a) LevelPool(c, floor, a, atStart: true);
        if (c.EndPond is { } b) LevelPool(c, floor, b, atStart: false);
        return floor;
    }

    /// <summary>Lower the valley floors so that water only ever runs downhill: walking every river from its sources down
    /// (<see cref="Flow"/>), the water nowhere stands above the water upstream of it, through each curve and on across
    /// the nodes. The floors follow the ground beside the river, and along a line of peaks each mountain's foot pushes that
    /// ground up where it meets the water and each saddle lets it down again; the river now cuts through those humps
    /// instead of climbing over them. The water lies at the waterline, a share of the channel's depth under the floor
    /// (<see cref="Sink"/>), so a stretch where the river narrows and shallows is lowered too, and on whatever cliff lift
    /// its channel leaves (<paramref name="lift"/>, per curve and sample), so a river passing a wall's apron cuts through
    /// it rather than riding up it. Where two rivers meet, the
    /// higher one eases down over <see cref="JoinReach"/> to the lower, so it runs into it rather than stepping down; a
    /// waterfall's drop needs no easing.</summary>
    private void Descend(double[][] floors, Func<int, int, double> lift)
    {
        double sink = Sink;
        var level = new double[Graph.NodeCount];
        Array.Fill(level, double.PositiveInfinity);
        var met = new bool[Graph.NodeCount];
        foreach (int k in Flow.Order)
        {
            var c = Curves[k];
            int up = Flow.Upstream(c.Link, k);
            if (!met[up])
            {
                met[up] = true;
                Meet(up, level[up], floors, lift);
            }
            var floor = floors[k];
            double run = level[up];
            for (int j = 0; j < c.Count; j++)
            {
                int i = c.Downstream > 0 ? j : c.Count - 1 - j;
                double above = lift(k, i) - sink * c.Depth[i];
                double water = Math.Min(floor[i] + above, run);
                floor[i] = water - above;
                run = water;
            }
            int down = Flow.Downhill(c.Link, k);
            level[down] = Math.Min(level[down], run);
        }
    }

    /// <summary>Share of a channel's depth its water lies under the valley floor: the carve at the waterline (see
    /// <see cref="Carve"/>), one water half width out in a band of <see cref="TerrainTuning.RiverBankRatio"/> of them.</summary>
    private double Sink => 1 - SmoothStep(BedShare, 1, 1 / _tuning.RiverBankRatio);

    /// <summary>Ease the water of every river that runs into a junction down to the lowest of them,
    /// <paramref name="level"/>, over its last <see cref="JoinReach"/>. The water is measured on the cliff lift
    /// (<paramref name="lift"/>) the ground is drawn with, as <see cref="Descend"/> measures it: a river that runs in over
    /// the apron of a wall stands far higher than its floor says, and without the lift it would reach the node high and dry
    /// over the lower rivers' water, with its ground standing through the fork.</summary>
    private void Meet(int node, double level, double[][] floors, Func<int, int, double> lift)
    {
        var links = Graph.LinksAt(node);
        if (links.Any(l => Curves[l].Fall != null || Curves[l].Feeds != null)) return;
        var into = links.Where(l => Flow.Downhill(Curves[l].Link, l) == node).ToArray();
        if (into.Length < 2) return;
        double sink = Sink;
        foreach (int l in into)
        {
            var c = Curves[l];
            var floor = floors[l];
            for (int i = 0; i < c.Count; i++)
            {
                double fromEnd = c.Downstream > 0 ? c.Arc[^1] - c.Arc[i] : c.Arc[i];
                double above = floor[i] + lift(l, i) - sink * c.Depth[i] - level;
                if (above > 0) floor[i] -= above * SmoothStep(JoinReach, 0, fromEnd);
            }
        }
    }

    /// <summary>The uncarved ground at a node.</summary>
    private double NodeGround(int node, Func<double, double, double> ground)
    {
        int l = Graph.LinksAt(node)[0];
        var link = _links[l];
        return link.A == node ? ground(link.AX, link.AZ) : ground(link.BX, link.BZ);
    }

    /// <summary>Lay the valley floor level under a pond's still water. A pond lies on sloping ground (a spring on cramped
    /// ground at a wall's foot, a source pond at the foot of a mountain), and its bowl would otherwise follow the slope: the
    /// still water lies at the lowest ground on the shore (see <see cref="RiverMesher"/>), so the head of the pond would
    /// stand above it, dry. Over the reach where the river stills into the pond, the floor eases down to the lowest floor
    /// on that reach, all of it where the water is still (as <see cref="RiverMesher"/> stills it).</summary>
    private static void LevelPool(RiverCurve c, double[] floor, RiverPond pond, bool atStart)
    {
        double reach = PondFlare * pond.Radius, lowest = double.MaxValue;
        for (int i = 0; i < c.Count; i++)
            if (FromEnd(i) <= reach) lowest = Math.Min(lowest, floor[i]);
        for (int i = 0; i < c.Count; i++)
            if (FromEnd(i) <= reach) floor[i] += (lowest - floor[i]) * SmoothStep(reach, StillFrom * pond.Radius, FromEnd(i));

        double FromEnd(int i) => atStart ? c.Arc[i] : c.Arc[^1] - c.Arc[i];
    }

    /// <summary>The near bank of the river whose centre line passes closest to (x, z): the waterline point between (x, z)
    /// and that centre line, with the across direction pointing away from (x, z). Positions are in the frame of (x, z).
    /// Null when no river reaches (x, z) through its banks and valley drawdown (more than a tile with the default tuning).</summary>
    public RiverBank? NearBank(double x, double z)
    {
        double shift = x;
        var (from, to) = Entries(ref shift, z);
        shift -= x;
        double best = double.MaxValue, px = 0, pz = 0, tx = 0, tz = 0, width = 0;
        for (int e = from; e < to; e++)
        {
            var (s, t, distance, _, _) = Closest(e, x + shift, z);
            if (distance >= best) continue;
            double ax = s.AX + _entryShift[e] - shift, bx = s.BX + _entryShift[e] - shift;
            (best, px, pz, width) = (distance, Lerp(ax, bx, t), Lerp(s.AZ, s.BZ, t), Lerp(s.WA, s.WB, t));
            (tx, tz) = Normalize(bx - ax, s.BZ - s.AZ);
        }
        if (best == double.MaxValue) return null;
        double nx = -tz, nz = tx;
        if (nx * (px - x) + nz * (pz - z) < 0) (nx, nz) = (-nx, -nz);
        return new RiverBank(px - nx * width, pz - nz * width, nx, nz);
    }

    /// <summary>Whether a point lies in a river channel or within <paramref name="margin"/> (at most 0.1) of its banks.</summary>
    public bool Near(double x, double z, double margin = 0)
    {
        var (from, to) = Entries(ref x, z);
        for (int e = from; e < to; e++)
        {
            var (s, t, distance, _, _) = Closest(e, x, z);
            if (distance < Lerp(s.WA, s.WB, t) * _tuning.RiverBankRatio + margin) return true;
        }
        return false;
    }

    /// <summary>How far a point lies in a river's water: 1 within <paramref name="inner"/> times the water half width of the
    /// nearest centre line, falling smoothly to 0 at <paramref name="outer"/> times it (at most
    /// <see cref="TerrainTuning.RiverBankRatio"/>, the reach of the channel).</summary>
    public double Wetted(double x, double z, double inner, double outer)
    {
        double best = 0;
        var (from, to) = Entries(ref x, z);
        for (int e = from; e < to; e++)
        {
            var (s, t, distance, _, _) = Closest(e, x, z);
            double width = Lerp(s.WA, s.WB, t);
            best = Math.Max(best, 1 - SmoothStep(inner * width, outer * width, distance));
        }
        return best;
    }

    /// <summary>World units from a point out past the nearest river's waterline (its water half width from the centre line):
    /// negative in the water, <paramref name="none"/> where no river's reach (the indexed cells) holds it.</summary>
    public double BeyondWater(double x, double z, double none)
    {
        double best = none;
        var (from, to) = Entries(ref x, z);
        for (int e = from; e < to; e++)
        {
            var (s, t, distance, _, _) = Closest(e, x, z);
            best = Math.Min(best, distance - Lerp(s.WA, s.WB, t));
        }
        return best;
    }

    /// <summary>How far a point lies in a river's own water where it meets the sea or a lake: 1 out past the banks of its
    /// channel at a mouth (which rise to the shore within about 1.5 water half widths, see TerrainField.Coasted), 0 a
    /// little further out. There the sea draws only its share of the water and breaks into no surf, and the river makes up
    /// the rest (sea.gdshaderinc); the sea's mesh and the river's carry it per vertex, so both read the same value.</summary>
    public double Channel(double x, double z) => Wetted(x, z, ChannelInner, ChannelOuter);

    /// <summary>Water half widths from the centre line over which <see cref="Channel"/> falls from 1 to 0. The river's strip
    /// reaches further (<see cref="RiverMesher.BankExtent"/> lanes), so it covers all of it.</summary>
    private const double ChannelInner = 1.6, ChannelOuter = 2.2;

    /// <summary>Whether the straight step from (x0, z0) to (x1, z1) crosses the centre line of a river. The step must be
    /// short (well under 0.1), as only the cell of its midpoint is searched.</summary>
    public bool Crosses(double x0, double z0, double x1, double z1)
    {
        double mx = (x0 + x1) / 2, shifted = mx;
        var (from, to) = Entries(ref shifted, (z0 + z1) / 2);
        double wrap = shifted - mx;
        (x0, x1) = (x0 + wrap, x1 + wrap);
        for (int e = from; e < to; e++)
        {
            var s = _segments[_entrySegment[e]];
            double ax = s.AX + _entryShift[e], bx = s.BX + _entryShift[e];
            if (Side(ax, s.AZ, bx, s.BZ, x0, z0) * Side(ax, s.AZ, bx, s.BZ, x1, z1) <= 0
                && Side(x0, z0, x1, z1, ax, s.AZ) * Side(x0, z0, x1, z1, bx, s.BZ) <= 0
                && (ax != bx || s.AZ != s.BZ))
                return true;
        }
        return false;

        static double Side(double ax, double az, double bx, double bz, double px, double pz) =>
            Math.Sign((bx - ax) * (pz - az) - (bz - az) * (px - ax));
    }

    /// <summary>The index entries of the cell holding a point; wraps x into the canonical period.</summary>
    private (int From, int To) Entries(ref double x, double z)
    {
        if (_segments.Length == 0) return (0, 0);
        if (_wrap) x -= _period * Math.Floor(x / _period);
        int col = (int)Math.Floor((x - _x0) / CellWidth), row = (int)Math.Floor((z - _z0) / CellSize);
        if (_wrap) col = Math.Clamp(col, 0, _columns - 1);
        if (col < 0 || col >= _columns || row < 0 || row >= _rows) return (0, 0);
        int cell = row * _columns + col;
        return (_cellStart[cell], _cellStart[cell + 1]);
    }

    /// <summary>An entry's segment, the parameter of its closest point to (x, z) and the distance to that point.</summary>
    /// <summary>The nearest point of an entry's segment to (x, z): the segment, the share along it, the distance and the
    /// offset from that point to (x, z).</summary>
    private (Segment Segment, double T, double Distance, double DX, double DZ) Closest(int entry, double x, double z)
    {
        var s = _segments[_entrySegment[entry]];
        double ax = s.AX + _entryShift[entry], bx = s.BX + _entryShift[entry];
        double vx = bx - ax, vz = s.BZ - s.AZ, len2 = vx * vx + vz * vz;
        double t = len2 > 0 ? Math.Clamp(((x - ax) * vx + (z - s.AZ) * vz) / len2, 0, 1) : 0;
        double dx = x - ax - t * vx, dz = z - s.AZ - t * vz;
        return (s, t, Math.Sqrt(dx * dx + dz * dz), dx, dz);
    }

    private double CellWidth => _wrap ? _period / _columns : CellSize;

    /// <summary>Compressed cell lists: every segment is listed in each cell its band (plus a margin for
    /// <see cref="Near"/>) can reach, with the whole-period shift that brings it next to that cell on a wrapping map.</summary>
    private (int[] Start, int[] Segment, double[] Shift) Index()
    {
        var cells = new List<(int Segment, double Shift)>[_columns * _rows];
        for (int i = 0; i < _segments.Length; i++) IndexSegment(cells, i);
        return Compress(cells);
    }

    /// <summary>Add a segment to each spatial cell its channel or bank can reach.</summary>
    private void IndexSegment(List<(int Segment, double Shift)>[] cells, int index)
    {
        var s = _segments[index];
        double width = CellWidth;
        double reach = Math.Max(s.WA, s.WB) * _tuning.RiverBankRatio + Math.Max(0.1, _tuning.RiverDrawdown);
        int c0 = (int)Math.Floor((Math.Min(s.AX, s.BX) - reach - _x0) / width);
        int c1 = (int)Math.Floor((Math.Max(s.AX, s.BX) + reach - _x0) / width);
        int r0 = Math.Max(0, (int)Math.Floor((Math.Min(s.AZ, s.BZ) - reach - _z0) / CellSize));
        int r1 = Math.Min(_rows - 1, (int)Math.Floor((Math.Max(s.AZ, s.BZ) + reach - _z0) / CellSize));
        for (int c = c0; c <= c1; c++)
        {
            int col = c, wraps = 0;
            if (_wrap)
            {
                wraps = (int)Math.Floor((double)c / _columns);
                col = c - wraps * _columns;
            }
            else if (c < 0 || c >= _columns) continue;
            for (int r = r0; r <= r1; r++)
                (cells[r * _columns + col] ??= []).Add((index, -wraps * _period));
        }
    }

    /// <summary>Store cell lists as contiguous segment and shift arrays with per-cell offsets.</summary>
    private static (int[] Start, int[] Segment, double[] Shift) Compress(List<(int Segment, double Shift)>[] cells)
    {
        var start = new int[cells.Length + 1];
        for (int i = 0; i < cells.Length; i++) start[i + 1] = start[i] + (cells[i]?.Count ?? 0);
        var segment = new int[start[^1]];
        var shift = new double[start[^1]];
        for (int i = 0; i < cells.Length; i++)
            for (int k = 0; k < (cells[i]?.Count ?? 0); k++)
                (segment[start[i] + k], shift[start[i] + k]) = cells[i]![k];
        return (start, segment, shift);
    }

    private IReadOnlyList<RiverCurve> BuildCurves(PeriodicNoise noise)
    {
        var tangents = NodeTangents();
        var widths = Enumerable.Range(0, Graph.NodeCount).Select(NodeWidth).ToArray();
        var fromJunction = JunctionDistances();
        var curves = new RiverCurve[Graph.Links.Count];
        for (int i = 0; i < curves.Length; i++) curves[i] = Curve(i, tangents, widths, fromJunction, noise);
        return curves;
    }

    /// <summary>Distance along the rivers from each node to the nearest junction of three or more curves, by the drawn
    /// links' chords, out to <see cref="RiverNarrowing.JunctionHoldReach"/> (infinity beyond): how firmly the water there is
    /// held toward the junction's full width (see <see cref="NarrowAlong"/>).</summary>
    private double[] JunctionDistances()
    {
        var distance = new double[Graph.NodeCount];
        Array.Fill(distance, double.PositiveInfinity);
        var queue = new PriorityQueue<int, double>();
        for (int node = 0; node < Graph.NodeCount; node++)
            if (Joins(node)) { distance[node] = 0; queue.Enqueue(node, 0); }
        while (queue.TryDequeue(out int at, out double d))
        {
            if (d > distance[at]) continue;
            foreach (int l in Graph.LinksAt(at))
            {
                var link = _links[l];
                int other = link.A == at ? link.B : link.A;
                double next = d + link.Length;
                if (next < distance[other] && next < RiverNarrowing.JunctionHoldReach) { distance[other] = next; queue.Enqueue(other, next); }
            }
        }
        return distance;
    }

    /// <summary>Unit tangent leaving each node along each of its links: the direction to the link's far end, bent away from
    /// the straightest other link at the node, so two links through a corner share one tangent line.</summary>
    private Dictionary<(int Node, int Link), (double X, double Z)> NodeTangents()
    {
        var tangents = new Dictionary<(int, int), (double, double)>();
        for (int node = 0; node < Graph.NodeCount; node++)
        {
            var links = Graph.LinksAt(node);
            foreach (int link in links)
            {
                var (dx, dz) = Away(node, link);
                (double X, double Z)? partner = null;
                double straightest = 2;
                foreach (int other in links)
                {
                    if (other == link) continue;
                    var o = Away(node, other);
                    double dot = dx * o.X + dz * o.Z;
                    if (dot < straightest) (straightest, partner) = (dot, o);
                }
                tangents[(node, link)] = partner is { } p ? Normalize(dx - p.X, dz - p.Z) : (dx, dz);
            }
        }
        return tangents;
    }

    /// <summary>How far a corner node moves from its hex corner: onto a smoothed course through its river's corners, plus
    /// a slow wander that is the same for every frame of a wrapping map. A node a river runs through takes the binomial
    /// mean of the corners up to <see cref="SmoothHops"/> links along each side (fewer, the same on both sides, where the
    /// river meets a junction, a pinned node or an end sooner), which straightens the zigzag that a river along hex edges
    /// makes even where its course runs straight, and keeps its broad bends. A confluence and the nodes beside it pull
    /// only gently toward the middle of their neighbours, so the rivers meet at the wide angles between hex edges; pinned nodes (cliffs, shores, open ends) and the inland ends of creeks, which are no hex corners,
    /// stay put.</summary>
    private (double X, double Z) NodeShift(int node, PeriodicNoise noise)
    {
        var links = Graph.LinksAt(node);
        if (Graph.IsPinned(node) || links.Count == 0 || links.Any(l => Graph.Links[l].Kind == RiverLinkKind.Creek))
            return (0, 0);
        var first = Graph.Links[links[0]];
        var (x, z) = first.A == node ? (first.AX, first.AZ) : (first.BX, first.BZ);
        double sx = NodeWander * noise.Value(x, z, WanderFrequency, salt: 31);
        double sz = NodeWander * noise.Value(x, z, WanderFrequency, salt: 32);
        if (links.Count == 2)
        {
            var (before, joinsBefore) = Along(node, links[0]);
            var (after, joinsAfter) = Along(node, links[1]);
            // Near a confluence, only the gentle pull: the rivers there keep the shape they meet in.
            int hops = joinsBefore || joinsAfter ? 1 : Math.Min(before.Count, after.Count);
            // Binomial weights 1 4 6 4 1, the middle one the node itself at 0. Within two links of a confluence and one of
            // a pinned node or an end, only a gentle pull toward the middle of its two neighbours, so the rivers meeting at
            // a confluence keep the wide angles between hex edges and the river keeps the line it meets the others along.
            double[] weights = hops >= 2 ? [6, 4, 1] : [EndWeight, 1];
            double total = weights[0], mx = 0, mz = 0;
            for (int k = 1; k <= Math.Min(hops, weights.Length - 1); k++)
            {
                mx += weights[k] * (before[k - 1].X + after[k - 1].X);
                mz += weights[k] * (before[k - 1].Z + after[k - 1].Z);
                total += 2 * weights[k];
            }
            sx += mx / total;
            sz += mz / total;
        }
        else if (links.Count > 2)
        {
            double mx = 0, mz = 0;
            foreach (int link in links)
            {
                var (dx, dz) = Rules(node, link);
                (mx, mz) = (mx + dx, mz + dz);
            }
            double pull = NodePull / links.Count * 0.5;
            sx += mx * pull;
            sz += mz * pull;
        }
        (sx, sz) = Clear(x, z, sx, sz);
        double length = Math.Sqrt(sx * sx + sz * sz);
        return length > MaxNodeShift ? (sx / length * MaxNodeShift, sz / length * MaxNodeShift) : (sx, sz);
    }

    /// <summary>A shift of the hex corner at (x, z) cut back so the node stays <see cref="CentreClear"/> from the centre of
    /// each of the three tiles there, and moves no nearer at all to a tile ringed by more river edges than the map
    /// generator ever gives one (<see cref="CrowdedEdges"/>), where the rivers round it would otherwise squeeze their banks
    /// together. A corner with a tile centre one unit south of it (z + 1) has the other two north-west and north-east of
    /// it; the other kind of corner is the mirror image.</summary>
    private (double X, double Z) Clear(double x, double z, double sx, double sz)
    {
        double rows = (z + 1) / 1.5;
        double side = Math.Abs(rows - Math.Round(rows)) < 0.1 ? 1 : -1;
        double half = Math.Sqrt(3) / 2;
        foreach (var (ux, uz) in new[] { (0.0, side), (half, -side / 2), (-half, -side / 2) })
        {
            bool crowded = _snapshot.TryTile(Hex.FromPixel(x + ux, z + uz, 1), out int tile)
                && System.Numerics.BitOperations.PopCount((uint)_snapshot.Rivers[tile]) > CrowdedEdges;
            double limit = crowded ? 0 : 1 - CentreClear;
            double toward = sx * ux + sz * uz;
            if (toward > limit) (sx, sz) = (sx - (toward - limit) * ux, sz - (toward - limit) * uz);
        }
        return (sx, sz);
    }

    /// <summary>The rules link's run from a node to its far end.</summary>
    private (double X, double Z) Rules(int node, int link)
    {
        var l = Graph.Links[link];
        return l.A == node ? (l.BX - l.AX, l.BZ - l.AZ) : (l.AX - l.BX, l.AZ - l.BZ);
    }

    /// <summary>The hex corners along the river from <paramref name="node"/> out along <paramref name="link"/>, relative to
    /// the node, as the rules lay them: up to <see cref="SmoothHops"/>, stopping after the first that is pinned, joins
    /// other rivers or ends the river; and whether one of them joins other rivers.</summary>
    private (List<(double X, double Z)> Corners, bool Joins) Along(int node, int link)
    {
        var corners = new List<(double X, double Z)>();
        double x = 0, z = 0;
        for (int hop = 0; hop < SmoothHops; hop++)
        {
            var l = Graph.Links[link];
            bool fromA = l.A == node;
            (x, z) = fromA ? (x + l.BX - l.AX, z + l.BZ - l.AZ) : (x + l.AX - l.BX, z + l.AZ - l.BZ);
            corners.Add((x, z));
            node = fromA ? l.B : l.A;
            var next = Graph.LinksAt(node);
            if (next.Count > 2) return (corners, true);
            if (Graph.IsPinned(node) || next.Count != 2) break;
            link = next[0] == link ? next[1] : next[0];
        }
        return (corners, false);
    }

    /// <summary>Unit direction from a node along a link's chord, as drawn.</summary>
    private (double X, double Z) Away(int node, int link)
    {
        var l = _links[link];
        return l.A == node ? Normalize(l.BX - l.AX, l.BZ - l.AZ) : Normalize(l.AX - l.BX, l.AZ - l.BZ);
    }

    /// <summary>Water half width at a node, before noise: the mean relief scale of its links, tapered at a source, widened
    /// where a mouth leaves the shore and flared at the open end in the water.</summary>
    private double NodeWidth(int node)
    {
        var links = Graph.LinksAt(node);
        double width = _tuning.RiverWidth * links.Average(l => Graph.Links[l].Relief);
        if (Graph.IsOpen(node)) return _tuning.RiverWidth * MouthFlare;
        // A river that ends in a pond widens into it (see Curve); one that runs on out of sight tapers.
        if (links.Count == 1) return Pond(node) ? width : width * SourceTaper;
        if (links.Any(l => Graph.Links[l].Kind == RiverLinkKind.Mouth)) return width * ShoreWiden;
        return width;
    }

    private RiverCurve Curve(int index, Dictionary<(int, int), (double X, double Z)> tangents, double[] widths,
        double[] fromJunction, PeriodicNoise noise)
    {
        // The course runs between the link's drawn ends; the curve keeps the rules link, whose corners the waterfall and
        // cliff-foot code read (those corners are pinned, so the two agree wherever it matters).
        var link = _links[index];
        double length = link.Length;
        var (t0x, t0z) = tangents[(link.A, index)];
        var (t1x, t1z) = tangents[(link.B, index)];
        // Shorter handles where a tangent turns hard against the chord keep the curve from looping.
        double cx = (link.BX - link.AX) / length, cz = (link.BZ - link.AZ) / length;
        double m0 = length * Math.Clamp(0.5 + t0x * cx + t0z * cz, 0.4, 1);
        double m1 = length * Math.Clamp(0.5 - (t1x * cx + t1z * cz), 0.4, 1);
        int n = Math.Max(6, (int)Math.Ceiling(length * 1.3 / SampleStep)) + 1;
        double[] xs = new double[n], zs = new double[n], ws = new double[n], arc = new double[n], depth = new double[n];
        double[] txs = new double[n], tzs = new double[n];
        for (int i = 0; i < n; i++)
        {
            double t = (double)i / (n - 1), t2 = t * t, t3 = t2 * t;
            double h00 = 2 * t3 - 3 * t2 + 1, h10 = t3 - 2 * t2 + t, h01 = -2 * t3 + 3 * t2, h11 = t3 - t2;
            xs[i] = h00 * link.AX + h10 * m0 * t0x + h01 * link.BX - h11 * m1 * t1x;
            zs[i] = h00 * link.AZ + h10 * m0 * t0z + h01 * link.BZ - h11 * m1 * t1z;
            double d00 = 6 * t2 - 6 * t, d10 = 3 * t2 - 4 * t + 1, d01 = 6 * t - 6 * t2, d11 = 3 * t2 - 2 * t;
            (txs[i], tzs[i]) = Normalize(d00 * link.AX + d10 * m0 * t0x + d01 * link.BX - d11 * m1 * t1x,
                d00 * link.AZ + d10 * m0 * t0z + d01 * link.BZ - d11 * m1 * t1z);
            double ease = t * t * (3 - 2 * t);
            double variation = 1 + (NoiseMax - 1) * noise.Value(xs[i], zs[i], 0.9, salt: 21);
            ws[i] = (widths[link.A] + (widths[link.B] - widths[link.A]) * ease) * variation;
            if (i > 0) arc[i] = arc[i - 1] + Math.Sqrt((xs[i] - xs[i - 1]) * (xs[i] - xs[i - 1]) + (zs[i] - zs[i - 1]) * (zs[i] - zs[i - 1]));
        }
        // A river widens into the pond it ends in, so the pond's shore runs on from its banks: over PondFlare radii
        // back from the end its width eases out to the pond's radius.
        var rules = Graph.Links[index];
        // A spring's pond would cut into the walls at the corner it rises in. A river that runs away from the walls
        // stops short of the corner, where its pond clears both faces; one that runs along a wall's foot is led out
        // from the wall to its pond instead (see Settle).
        bool alongWall = RiverFoot.Of(_snapshot, rules) != null;
        bool springA = Pond(rules.A) && Spring(rules.A), springB = Pond(rules.B) && Spring(rules.B);
        double radiusA = springA ? Math.Min(SpringWidths * ws[0], PondRadius(rules)) : PondRadius(rules);
        double radiusB = springB ? Math.Min(SpringWidths * ws[^1], PondRadius(rules)) : PondRadius(rules);
        int first = 0, last = n - 1;
        if (springA && !alongWall)
            while (first < n / 2 && arc[first] < SpringSetBack(radiusA)) first++;
        if (springB && !alongWall)
            while (last > n / 2 && arc[^1] - arc[last] < SpringSetBack(radiusB)) last--;
        if (first > 0 || last < n - 1)
        {
            (xs, zs, txs, tzs, ws) = (xs[first..(last + 1)], zs[first..(last + 1)], txs[first..(last + 1)], tzs[first..(last + 1)], ws[first..(last + 1)]);
            arc = [.. arc[first..(last + 1)].Select(a => a - arc[first])];
            depth = new double[xs.Length];
            n = xs.Length;
        }
        var startPond = Pond(rules.A) ? new RiverPond(xs[0], zs[0], radiusA, Hash32.Mix(rules.Hash ^ 0x5bd1e995u)) { Spring = springA } : null;
        var endPond = Pond(rules.B) ? new RiverPond(xs[^1], zs[^1], radiusB, Hash32.Mix(rules.Hash ^ 0x1b873593u)) { Spring = springB } : null;
        for (int i = 0; i < n; i++)
        {
            if (startPond is { } a) ws[i] += (a.Radius - ws[i]) * SmoothStep(PondFlare * a.Radius, 0, arc[i]);
            if (endPond is { } b) ws[i] += (b.Radius - ws[i]) * SmoothStep(PondFlare * b.Radius, 0, arc[^1] - arc[i]);
            depth[i] = _tuning.RiverDepth * Math.Clamp(ws[i] / _tuning.RiverWidth, 0.35, 1);
            // A spring wells up near the level of the ground round it: its pond is a shallow pool, not a hole, and the
            // river deepens to its own bed as it runs away from it.
            if (startPond is { Spring: true } sa) depth[i] *= Shallow(sa, arc[i]);
            if (endPond is { Spring: true } sb) depth[i] *= Shallow(sb, arc[^1] - arc[i]);
        }
        // The bed keeps the depth of the full width, so the water surface still runs downhill where the water narrows.
        NarrowAlong(link, index, xs, zs, arc, ws, fromJunction, noise);
        // A dead end at the foot of a cliff is a spring: the water comes out from under the wall at full width.
        return new(rules, xs, zs, txs, tzs, ws, arc, depth, Downstream(rules))
        {
            StartsDry = DeadEnd(rules.A) && !RiverFall.AtFoot(_snapshot, rules, start: true),
            EndsDry = DeadEnd(rules.B) && !RiverFall.AtFoot(_snapshot, rules, start: false),
            StartPond = startPond, EndPond = endPond,
        };
    }

    /// <summary>Narrows a curve's water by the slow swell of <see cref="RiverNarrowing"/>. Whole mouth links and links along a
    /// cliff foot keep their width, and so do the ends at a node fixed to the rules (a shore, a cliff corner where a fall
    /// stands), at the open end in the water and at a source or pond, which ease back to full width over
    /// <see cref="RiverNarrowing.EaseReach"/> so the ledge, mouth and pond flare read as before. Near a junction of three or
    /// more curves, whose strips share out the water by its width, the water keeps the junction's full width and eases
    /// into the narrowing by its distance along the rivers from it (<paramref name="fromJunction"/>, per node), on through
    /// the nodes beyond, so a short curve off the junction does not squeeze the whole ease into its own length.</summary>
    private void NarrowAlong(RiverLink link, int index, double[] xs, double[] zs, double[] arc, double[] ws,
        double[] fromJunction, PeriodicNoise noise)
    {
        bool whole = KeepsWholeWidth(index);
        double? keepA = KeptWidth(link.A), keepB = KeptWidth(link.B);
        for (int i = 0; i < ws.Length; i++)
        {
            double junction = Math.Min(fromJunction[link.A] + arc[i], fromJunction[link.B] + arc[^1] - arc[i]);
            double hold = whole ? 1 : Math.Max(RiverNarrowing.Hold(keepA, keepB, arc[i], arc[^1] - arc[i]),
                RiverNarrowing.JunctionHold(junction));
            ws[i] *= RiverNarrowing.Apply(RiverNarrowing.Share(noise, xs[i], zs[i]), hold);
        }
    }

    /// <summary>How far along from a node a river keeps its full width, or null where it narrows freely: at the node itself
    /// where the node is fixed, open or an end, or where another curve that keeps its whole width meets it, so the water
    /// runs on through the node at one width. A junction of three or more curves holds its width by distance instead (see
    /// <see cref="NarrowAlong"/>).</summary>
    private double? KeptWidth(int node)
    {
        var links = Graph.LinksAt(node);
        if (Graph.IsPinned(node) || Graph.IsOpen(node) || links.Count == 1) return 0;
        foreach (int l in links)
            if (KeepsWholeWidth(l)) return 0;
        return null;
    }

    /// <summary>Whether three or more curves meet at a node on land.</summary>
    private bool Joins(int node) => Graph.LinksAt(node).Count >= 3 && !Graph.IsOpen(node);

    /// <summary>Whether a link keeps its full width all along: a mouth, and a run along a cliff foot.</summary>
    private bool KeepsWholeWidth(int link) =>
        Graph.Links[link].Kind == RiverLinkKind.Mouth || RiverFoot.Of(_snapshot, Graph.Links[link]) != null;

    /// <summary>A curve with the cliff foot it runs along and its waterfall, if it has them. A mouth that falls off a sea
    /// cliff carves nothing, so the cliff keeps its brink and the water leaves over the ledge. A river edge along a cliff
    /// runs along the foot, so its course moves onto the foot of the face, where the wall's columns stand in its water.
    /// Where it also falls at one corner, it starts under its fall and its flow leads away from it.</summary>
    private RiverCurve Settle(TerrainSnapshot snapshot, RiverCurve c, CliffShape? cliffs)
    {
        var foot = RiverFoot.Of(snapshot, c.Link);
        var fall = RiverFall.Of(snapshot, Graph, c, foot);
        // Nothing falls where a river rises in a pond: there is no river above it to pour over the wall.
        if (fall != null && (fall.AtStart ? c.StartPond : c.EndPond) != null) fall = null;
        if (fall is { Course: FallCourse.Sea }) return c with { Fall = fall, Depth = new double[c.Count] };
        if (foot == null) return c;
        double[] xs = (double[])c.X.Clone(), zs = (double[])c.Z.Clone(), txs = (double[])c.TX.Clone(), tzs = (double[])c.TZ.Clone();
        for (int i = 0; i < c.Count; i++)
        {
            // Hold the whole course at the foot: from a fall, so the river starts under it instead of on the brink
            // above it (the water falls there; it need not meet the river above with the same tangent), to each corner
            // it runs on from, which the rivers it meets there follow it out to (see Rejoin).
            // The low side of the curve: its across direction, turned towards the low tile.
            double nx = -c.TZ[i], nz = c.TX[i];
            if (nx * foot.DirectionX + nz * foot.DirectionZ < 0) (nx, nz) = (-nx, -nz);
            double tx = c.X[i] + nx * FootOffset, tz = c.Z[i] + nz * FootOffset;
            // The drawn face wanders off the rules edge; follow it where it can be found.
            if (cliffs?.Face(c.X[i], c.Z[i]) is var (fx, fz, fnx, fnz) && (fnx != 0 || fnz != 0))
                (tx, tz) = (fx + fnx * FootOffset, fz + fnz * FootOffset);
            (xs[i], zs[i]) = (tx, tz);
        }
        // Samples by the fall that still stand on the brink (the drawn face can lie well ahead of the corner the link
        // starts from) are dropped, so the river starts at the foot, under its fall, instead of running down the face.
        int drop = 0;
        if (fall != null && cliffs != null)
        {
            double cut = 0.5 * cliffs.Lift(fall.X, fall.Z);
            while (drop < c.Count - 2 && cliffs.Lift(xs[fall.AtStart ? drop : c.Count - 1 - drop], zs[fall.AtStart ? drop : c.Count - 1 - drop]) > cut)
                drop++;
        }
        int first = fall?.AtStart == true ? drop : 0, count = c.Count - drop;
        var ws = c.Width[first..(first + count)];
        var depth = c.Depth[first..(first + count)];
        xs = xs[first..(first + count)]; zs = zs[first..(first + count)];
        // The head lies straight along the lip under the sheet, so the river's water lies under the whole sheet.
        if (fall != null) (xs, zs, ws, depth) = Head(xs, zs, ws, depth, fall);
        count = xs.Length;
        var (startPond, endPond) = (c.StartPond, c.EndPond);
        if (startPond != null) startPond = LeadOut(snapshot, c, xs, zs, startPond, foot, atStart: true);
        if (endPond != null) endPond = LeadOut(snapshot, c, xs, zs, endPond, foot, atStart: false);
        // The drawn face wanders a little from sample to sample; smooth the course along it, so the river does not
        // zig-zag, and round the turn onto the head.
        for (int pass = 0; pass < FootSmoothing; pass++)
        {
            double px = xs[0], pz = zs[0];
            for (int i = 1; i < count - 1; i++)
            {
                double x = xs[i], z = zs[i];
                xs[i] += ((px + xs[i + 1]) / 2 - x) * 0.5;
                zs[i] += ((pz + zs[i + 1]) / 2 - z) * 0.5;
                (px, pz) = (x, z);
            }
        }
        Fair(xs, zs, FootFairing);
        (xs, zs, ws, depth) = Spaced(xs, zs, ws, depth);
        count = xs.Length;
        txs = new double[count]; tzs = new double[count];
        for (int i = 0; i < count; i++)
            (txs[i], tzs[i]) = Normalize(xs[Math.Min(i + 1, count - 1)] - xs[Math.Max(i - 1, 0)], zs[Math.Min(i + 1, count - 1)] - zs[Math.Max(i - 1, 0)]);
        // Each corner it runs on from keeps the tangent it meets the next river with.
        if (fall?.AtStart != true && startPond == null) (txs[0], tzs[0]) = (c.TX[0], c.TZ[0]);
        if (fall?.AtStart != false && endPond == null) (txs[count - 1], tzs[count - 1]) = (c.TX[^1], c.TZ[^1]);
        var arc = new double[count];
        for (int i = 1; i < count; i++)
            arc[i] = arc[i - 1] + Math.Sqrt((xs[i] - xs[i - 1]) * (xs[i] - xs[i - 1]) + (zs[i] - zs[i - 1]) * (zs[i] - zs[i - 1]));
        return c with
        {
            X = xs, Z = zs, TX = txs, TZ = tzs, Arc = arc, Width = ws, Depth = depth, Foot = foot, Fall = fall,
            Downstream = fall == null ? c.Downstream : fall.AtStart ? 1 : -1, StartPond = startPond, EndPond = endPond,
        };
    }

    /// <summary>A settled course without the samples that crowd onto their neighbours. The lead-out holds the samples near
    /// a pond back where they would pass it (see <see cref="LeadOut"/>), so they can bunch up on its centre, a hair apart;
    /// the direction from one such sample to the next is noise, and the tangents read from it would twist the strip's last
    /// sections and its pond's cap. Both ends stay, and every sample kept stands at least <see cref="MinSampleGap"/> from
    /// the one before it and from the last.</summary>
    private static (double[] X, double[] Z, double[] Width, double[] Depth) Spaced(double[] xs, double[] zs, double[] ws,
        double[] depth)
    {
        int n = xs.Length;
        double Gap(int a, int b) => Math.Sqrt((xs[a] - xs[b]) * (xs[a] - xs[b]) + (zs[a] - zs[b]) * (zs[a] - zs[b]));
        var keep = new List<int>(n) { 0 };
        for (int i = 1; i < n - 1; i++)
            if (Gap(keep[^1], i) >= MinSampleGap) keep.Add(i);
        while (keep.Count > 1 && Gap(keep[^1], n - 1) < MinSampleGap) keep.RemoveAt(keep.Count - 1);
        keep.Add(n - 1);
        if (keep.Count == n) return (xs, zs, ws, depth);
        return ([.. keep.Select(i => xs[i])], [.. keep.Select(i => zs[i])], [.. keep.Select(i => ws[i])], [.. keep.Select(i => depth[i])]);
    }

    /// <summary>Least distance between neighbouring samples of a settled course (see <see cref="Spaced"/>).</summary>
    private const double MinSampleGap = SampleStep / 4;

    /// <summary>Lead the head of a river along a wall's foot out to the pond it rises in, and return the pond moved there.
    /// The head already runs <see cref="FootOffset"/> out from the drawn face; the pond stands <see cref="SpringStandOff"/>
    /// from that face, its shore on the wall's side running on from the river's, so the wall's columns stand in its edge
    /// as they stand in the river's (or, in the corner of two walls, clear of both). Where the tile beyond the corner
    /// stands high too, walled or sloping, it also stands back along the wall from the corner, as far out from that tile's
    /// edge as from this wall, so its bowl does not cut into that tile's ground. The course bends from the foot out to it
    /// over <see cref="LeadOutReach"/>.</summary>
    private static RiverPond LeadOut(TerrainSnapshot snapshot, RiverCurve c, double[] xs, double[] zs, RiverPond pond,
        RiverFoot foot, bool atStart)
    {
        int n = xs.Length, end = atStart ? 0 : n - 1;
        // Along the wall's edge away from the corner, and straight out from it into the low tile.
        var link = c.Link;
        double ax = (link.BX - link.AX) / link.Length * (atStart ? 1 : -1), az = (link.BZ - link.AZ) / link.Length * (atStart ? 1 : -1);
        double nx = foot.DirectionX, nz = foot.DirectionZ;
        // The next edge leaves the corner at 120 degrees to this one; a point this far back along the wall stands as far
        // out from that edge as from this wall.
        double cornerX = atStart ? link.AX : link.BX, cornerZ = atStart ? link.AZ : link.BZ;
        double outward = SpringStandOff(snapshot, c, foot, pond);
        double aside = BeyondCorner(snapshot, c, foot, atStart).Rising ? outward * Math.Tan(Math.PI / 6) : 0;
        // Out from the face as the course found it at the corner and a little way along the wall, whichever stands further
        // out: at the corner itself the face can turn onto the next edge, or round the end of the wall.
        int reference = end;
        for (double run = 0; run < FaceReach && reference != (atStart ? n - 1 : 0);)
        {
            int next = atStart ? reference + 1 : reference - 1;
            run += Math.Sqrt((xs[next] - xs[reference]) * (xs[next] - xs[reference]) + (zs[next] - zs[reference]) * (zs[next] - zs[reference]));
            reference = next;
        }
        double face = Math.Max((xs[end] - cornerX) * nx + (zs[end] - cornerZ) * nz,
            (xs[reference] - cornerX) * nx + (zs[reference] - cornerZ) * nz) - FootOffset;
        double px = cornerX + ax * aside + nx * (face + outward), pz = cornerZ + az * aside + nz * (face + outward);
        // The course moves with its head, but out from the wall no point ends up further out than the pond: the course can
        // swing out where it rounds the corner, and moved as one piece it would carry that swing out past the pond and hook
        // back in to it, towards the wall. Points that would pass it are held back to it, less so further from the head.
        double shift = (px - xs[end]) * ax + (pz - zs[end]) * az, lift = (px - xs[end]) * nx + (pz - zs[end]) * nz;
        double pondOut = (px - cornerX) * nx + (pz - cornerZ) * nz;
        double along = 0, lastX = xs[end], lastZ = zs[end];
        for (int k = 0; k < n; k++)
        {
            int i = atStart ? k : n - 1 - k;
            // Distance along the course as it lay, before any of it moved.
            along += Math.Sqrt((xs[i] - lastX) * (xs[i] - lastX) + (zs[i] - lastZ) * (zs[i] - lastZ));
            (lastX, lastZ) = (xs[i], zs[i]);
            double share = 1 - SmoothStep(0, LeadOutReach, along);
            if (share <= 0) break;
            double out0 = (xs[i] - cornerX) * nx + (zs[i] - cornerZ) * nz, target = out0 + lift * share;
            double moved = (target <= pondOut ? target : pondOut + (target - pondOut) * Math.Pow(1 - share, 3)) - out0;
            xs[i] += ax * shift * share + nx * moved;
            zs[i] += az * shift * share + nz * moved;
        }
        return pond with { X = px, Z = pz };
    }

    /// <summary>Whether the tile beyond the corner a foot river rises at, past the end of its wall, stands higher than the
    /// low tile (<paramref name="Rising"/>), whether it is walled there too (<paramref name="Walled"/>), and that tile
    /// (<paramref name="Third"/>, -1 when the corner is off the map).</summary>
    private static (bool Rising, bool Walled, int Third) BeyondCorner(TerrainSnapshot snapshot, RiverCurve c, RiverFoot foot,
        bool atStart)
    {
        var link = c.Link;
        double ax = (link.BX - link.AX) / link.Length * (atStart ? 1 : -1), az = (link.BZ - link.AZ) / link.Length * (atStart ? 1 : -1);
        double cornerX = atStart ? link.AX : link.BX, cornerZ = atStart ? link.AZ : link.BZ;
        if (!snapshot.TryTile(Hex.FromPixel(cornerX - ax * 0.3, cornerZ - az * 0.3, 1), out int third)) return (false, false, -1);
        bool rising = third != foot.Low && third != foot.High && snapshot.Heights[third] > snapshot.Heights[foot.Low];
        return (rising, rising && RiverFoot.HighSide(snapshot, third, foot.Low) == third, third);
    }

    /// <summary>A foot river with its head laid under its fall. Along the face the course follows the foot, but where the
    /// fall pours off a corner the foot turns with the wall, which would turn the river's head into the corner, askew to
    /// the sheet landing in it. So, from <see cref="HeadIn"/> before the near side of the lip, the head runs straight
    /// along the lip, at the distance out from the brink the course had there, to the lip's far side. Its channel runs
    /// out toward the far side, so it does not notch the wall beside the fall.</summary>
    private static (double[] X, double[] Z, double[] Width, double[] Depth) Head(double[] xs, double[] zs, double[] ws,
        double[] depth, RiverFall fall)
    {
        int n = xs.Length;
        // Samples in order from the far end (0) to the fall end.
        int At(int k) => fall.AtStart ? n - 1 - k : k;
        // Across the lip, turned so the river comes from the negative side.
        double ax = -fall.DirectionZ, az = fall.DirectionX;
        if ((xs[At(0)] - fall.X) * ax + (zs[At(0)] - fall.Z) * az > 0) (ax, az) = (-ax, -az);
        double Across(int i) => (xs[i] - fall.X) * ax + (zs[i] - fall.Z) * az;
        int keep = 1;
        while (keep < n - 1 && Across(At(keep)) < -fall.HalfWidth - HeadIn) keep++;
        int s = At(keep - 1);
        double u0 = Across(s), v = (xs[s] - fall.X) * fall.DirectionX + (zs[s] - fall.Z) * fall.DirectionZ;
        int m = Math.Max(1, (int)Math.Ceiling((fall.HalfWidth - u0) / SampleStep));
        double step = (fall.HalfWidth - u0) / m;
        var hx = new double[m];
        var hz = new double[m];
        var hw = new double[m];
        var hd = new double[m];
        for (int i = 0; i < m; i++)
        {
            double u = u0 + step * (i + 1);
            (hx[i], hz[i]) = (fall.X + ax * u + fall.DirectionX * v, fall.Z + az * u + fall.DirectionZ * v);
            hw[i] = ws[s];
            hd[i] = depth[s] * Math.Clamp((fall.HalfWidth - u) / (fall.HalfWidth - u0), 0, 1);
        }
        var kept = Enumerable.Range(0, keep).Select(At).ToArray();
        double[] Body(double[] a) => [.. kept.Select(i => a[i])];
        double[] Join(double[] body, double[] head) => fall.AtStart ? [.. head.Reverse(), .. body.Reverse()] : [.. body, .. head];
        return (Join(Body(xs), hx), Join(Body(zs), hz), Join(Body(ws), hw), Join(Body(depth), hd));
    }

    /// <summary>Every curve, with each foot river joined smoothly to the river it runs on into at each corner it does not
    /// fall at. The foot river's end lies along the foot of the face, off the corner of the rules edge under the wall, so the other
    /// river is first bent out to it (the bend fading over <see cref="RejoinReach"/>). The turn between the two is then
    /// rounded across both: their samples near the corner are smoothed as one chain, and both end at the same point with
    /// the same tangent, so their strips meet in one section instead of crossing at an angle. Where the river it runs on
    /// into runs along the foot of the next wall, the two turn round the corner of the walls together (see
    /// <see cref="Turn"/>).</summary>
    private RiverCurve[] Rejoin(RiverCurve[] curves, CliffShape? cliffs)
    {
        for (int k = 0; k < curves.Length; k++)
            foreach (bool farAtB in new[] { true, false })
            {
                if (curves[k].Foot == null || curves[k].Fall is { } fall && fall.AtStart != farAtB) continue;
                Join(curves, k, farAtB, cliffs);
            }
        return curves;
    }

    /// <summary>Joins foot river k to the river it runs on into at its end (B when <paramref name="farAtB"/>, else A); see
    /// <see cref="Rejoin"/>.</summary>
    private void Join(RiverCurve[] curves, int k, bool farAtB, CliffShape? cliffs)
    {
        var foot = curves[k];
        int node = farAtB ? foot.Link.B : foot.Link.A;
        var others = Enumerable.Range(0, curves.Length)
            .Where(o => o != k && (curves[o].Link.A == node || curves[o].Link.B == node)).ToArray();
        // Only a plain continuation is rounded; where more rivers meet, or the next one runs along a foot or falls
        // too, the foot river keeps to the corner's own course instead.
        if (others.Length != 1) return;
        int o = others[0];
        var other = curves[o];
        // Two foot rivers that meet at a corner of their walls, neither falling there, turn round it together, once.
        if (other.Foot != null)
        {
            if (k < o && !(other.Fall is { } fall && (fall.AtStart ? other.Link.A : other.Link.B) == node)) Turn(curves, k, o, node, cliffs);
            return;
        }
        if (other.Fall != null) return;
        bool otherAtA = other.Link.A == node;
        double nx = farAtB ? foot.Link.BX : foot.Link.AX, nz = farAtB ? foot.Link.BZ : foot.Link.AZ;
        int fe = farAtB ? foot.Count - 1 : 0;
        other = Bend(other, otherAtA, foot.X[fe] - nx, foot.Z[fe] - nz);
        // Each curve lies in its own link's frame; the other is rounded in the foot river's, then put back in its own.
        double shift = _snapshot.Nearest(other.X[otherAtA ? 0 : other.Count - 1], foot.X[fe]) - other.X[otherAtA ? 0 : other.Count - 1];
        var (rounded, back) = Round(foot, !farAtB, Shifted(other, shift), otherAtA);
        (curves[k], curves[o]) = (rounded, Shifted(back, -shift));
    }

    /// <summary>Turns foot rivers k and o round the corner of their walls at the node they share. Each lays its course
    /// along the drawn face of its own wall, a sample at a time, and near the corner a sample finds the other wall's face
    /// nearer, or none at all past the end of the low ground's view of it, so the two run on past the corner and double
    /// back, or bulge and pinch round it. At the inside corner of a low tile between two raised ones, each keeps only the
    /// samples that draw nearer the corner (see <see cref="Advancing"/>), and the turn there is rounded across both (see
    /// <see cref="Round"/>), which only draws it further from the walls. Round the outside corner of a raised tile, each
    /// course is laid anew within <see cref="TurnReach"/> of the corner where the walls run straight enough to read:
    /// on along the line it runs along its wall, then round an arc about the corner of the walls, no tighter than the
    /// water's half width, which both lines touch (see <see cref="Outside"/>); where they wind too much for that, each keeps only the samples
    /// that draw nearer the corner, as at an inside one, but unrounded, which would draw it into the corner. Both end at
    /// the same point with the same tangent. A pond at the corner keeps the courses as they are.</summary>
    private void Turn(RiverCurve[] curves, int k, int o, int node, CliffShape? cliffs)
    {
        var a = curves[k];
        bool aAtA = a.Link.A == node, bAtA = curves[o].Link.A == node;
        int ae = aAtA ? 0 : a.Count - 1, be = bAtA ? 0 : curves[o].Count - 1;
        double shift = _snapshot.Nearest(curves[o].X[be], a.X[ae]) - curves[o].X[be];
        var b = Shifted(curves[o], shift);
        if ((aAtA ? a.StartPond : a.EndPond) != null || (bAtA ? b.StartPond : b.EndPond) != null) return;
        bool inside = a.Foot!.Low == b.Foot!.Low;
        if (!inside && a.Foot.High != b.Foot.High) return;
        if (!inside && Outside(a, aAtA, b, bAtA) is { } turned)
            // The relaid course meets the samples it keeps at a slight angle where the wall it follows curves round
            // its corner; a light rounding takes the kinks out without drawing the course in toward the wall.
            (a, b) = Round(turned.A, aAtA, turned.B, bAtA, OutsidePasses, OutsideReach);
        else
        {
            (a, b) = Cleared(a, aAtA, b, bAtA, cliffs);
            (a, b) = Round(Advancing(a, aAtA), aAtA, Advancing(b, bAtA), bAtA);
        }
        (curves[k], curves[o]) = (a, Shifted(b, -shift));
    }

    /// <summary>Two curves that share an end (a's start when <paramref name="aAtA"/>, likewise b), with that end moved
    /// <see cref="FootOffset"/> out from the drawn face nearest it while it lies closer than that, a few times over: at
    /// the inside corner of two walls, out from one moves it toward the other, and it settles where it clears both.</summary>
    private static (RiverCurve A, RiverCurve B) Cleared(RiverCurve a, bool aAtA, RiverCurve b, bool bAtA, CliffShape? cliffs)
    {
        if (cliffs == null) return (a, b);
        int ae = aAtA ? 0 : a.Count - 1, be = bAtA ? 0 : b.Count - 1;
        double x = a.X[ae], z = a.Z[ae];
        for (int pass = 0; pass < ClearPasses; pass++)
        {
            var (fx, fz, nx, nz) = cliffs.Face(x, z);
            if (nx == 0 && nz == 0 || (x - fx) * nx + (z - fz) * nz >= FootOffset - 1e-6) break;
            (x, z) = (fx + nx * FootOffset, fz + nz * FootOffset);
        }
        if (x == a.X[ae] && z == a.Z[ae]) return (a, b);
        double[] ax = (double[])a.X.Clone(), az = (double[])a.Z.Clone(), bx = (double[])b.X.Clone(), bz = (double[])b.Z.Clone();
        (ax[ae], az[ae]) = (x, z);
        (bx[be], bz[be]) = (x, z);
        return (Resampled(a, ax, az), Resampled(b, bx, bz));
    }

    /// <summary>Most times <see cref="Cleared"/> moves a shared end out from a face.</summary>
    private const int ClearPasses = 4;

    /// <summary>A curve with the samples within <see cref="TurnReach"/> of its end at a corner (its start when
    /// <paramref name="atA"/>) that do not draw at least <see cref="TurnStep"/> nearer the end than the last one kept left
    /// out: a course that runs on past the corner and back keeps only its way in.</summary>
    private static RiverCurve Advancing(RiverCurve c, bool atA)
    {
        int e = atA ? 0 : c.Count - 1;
        double Gap(int i) => Math.Sqrt((c.X[i] - c.X[e]) * (c.X[i] - c.X[e]) + (c.Z[i] - c.Z[e]) * (c.Z[i] - c.Z[e]));
        var kept = new List<int>();
        double last = double.PositiveInfinity;
        // From the far end toward the corner.
        for (int n = c.Count - 1; n > 0; n--)
        {
            int i = atA ? n : c.Count - 1 - n;
            double gap = Gap(i);
            if (gap >= TurnReach) { kept.Add(i); last = gap; continue; }
            if (gap > last - TurnStep) continue;
            kept.Add(i);
            last = gap;
        }
        kept.Add(e);
        if (kept.Count == c.Count) return c;
        if (atA) kept.Reverse();
        double[] Pick(double[] values) => [.. kept.Select(i => values[i])];
        var xs = Pick(c.X);
        var zs = Pick(c.Z);
        return Resampled(c with { X = xs, Z = zs, TX = Pick(c.TX), TZ = Pick(c.TZ), Width = Pick(c.Width), Depth = Pick(c.Depth), Arc = Pick(c.Arc) },
            xs, zs);
    }

    /// <summary>Foot rivers a and b turned round the outside corner of a raised tile at their shared end (a's start when
    /// <paramref name="aAtA"/>, likewise b): each laid anew within <see cref="TurnReach"/> of the corner, on along the
    /// line it runs along its wall to where an arc touches it, and round the arc to its middle, where both end with the
    /// arc's tangent. The arc is as wide as the lines leave room for, up to the drawn corner's own rounding
    /// (<see cref="TerrainTuning.CliffFillet"/>) plus <see cref="FootOffset"/>, so the river sweeps round the corner as the
    /// wall does instead of running straight and then turning short; it is never narrower than
    /// <see cref="TurnWidths"/> of the water's half width, so its inner bank never folds over. Null where the lines cannot
    /// be read or do not reach the arc ahead of the samples they keep.</summary>
    private (RiverCurve A, RiverCurve B)? Outside(RiverCurve a, bool aAtA, RiverCurve b, bool bAtA)
    {
        if (Approach(a, aAtA) is not { } la || Approach(b, bAtA) is not { } lb) return null;
        double cross = la.UX * lb.UZ - la.UZ * lb.UX;
        if (Math.Abs(cross) < TurnSine) return null;
        // Where the two lines meet, how far each line's sample stands back from there, and how much the course turns.
        double s = ((lb.X - la.X) * lb.UZ - (lb.Z - la.Z) * lb.UX) / cross;
        double mx = la.X + la.UX * s, mz = la.Z + la.UZ * s;
        double dot = la.NX * lb.NX + la.NZ * lb.NZ;
        double from = Math.Atan2(la.NZ, la.NX), sweep = Math.Atan2(lb.NZ, lb.NX) - from;
        sweep -= Math.Tau * Math.Round(sweep / Math.Tau);
        double room = Math.Min((mx - la.X) * la.UX + (mz - la.Z) * la.UZ, (mx - lb.X) * lb.UX + (mz - lb.Z) * lb.UZ);
        // The arc touches each line its radius times tan(sweep / 2) from where they meet; it takes the widest radius whose
        // touching points stay ahead of both samples, within the drawn corner's rounding and no narrower than the water.
        double narrowest = Math.Max(FootOffset, TurnWidths * Math.Max(a.Width[aAtA ? 0 : a.Count - 1], b.Width[bAtA ? 0 : b.Count - 1]));
        double fits = TurnRoom * room / Math.Tan(Math.Abs(sweep) / 2);
        double radius = Math.Max(narrowest, Math.Min(fits, FootOffset + _tuning.CliffFillet));
        double cx = mx - radius * (la.NX + lb.NX) / (1 + dot), cz = mz - radius * (la.NZ + lb.NZ) / (1 + dot);
        int n = 2 * Math.Max(1, (int)Math.Ceiling(Math.Abs(sweep) * radius / (2 * SampleStep)));
        var arc = new (double X, double Z)[n + 1];
        for (int i = 0; i <= n; i++)
        {
            double angle = from + sweep * i / n;
            arc[i] = (cx + radius * Math.Cos(angle), cz + radius * Math.Sin(angle));
        }
        // Each line must reach its end of the arc ahead of the samples it keeps.
        if ((arc[0].X - la.X) * la.UX + (arc[0].Z - la.Z) * la.UZ <= 0 || (arc[^1].X - lb.X) * lb.UX + (arc[^1].Z - lb.Z) * lb.UZ <= 0)
            return null;
        int mid = n / 2;
        a = Relaid(a, aAtA, la, [.. arc.Take(mid + 1).Reverse()]);
        b = Relaid(b, bAtA, lb, [.. arc.Skip(mid)]);
        // The tangent along the arc at the shared point, from a into b; each curve's runs from its first sample to its last.
        var (tx, tz) = Normalize(arc[mid + 1].X - arc[mid - 1].X, arc[mid + 1].Z - arc[mid - 1].Z);
        int ae = aAtA ? 0 : a.Count - 1, be = bAtA ? 0 : b.Count - 1;
        (a.TX[ae], a.TZ[ae]) = aAtA ? (-tx, -tz) : (tx, tz);
        (b.TX[be], b.TZ[be]) = bAtA ? (tx, tz) : (-tx, -tz);
        return (a, b);
    }

    /// <summary>How far from a corner of two walls <see cref="Turn"/> lays the courses of the foot rivers there anew, and
    /// how far beyond that it reads the line each runs along its wall.</summary>
    private const double TurnReach = 0.22, TurnLine = 0.25;
    /// <summary>Least a sample within <see cref="TurnReach"/> of an inside corner must draw nearer it than the last to be
    /// kept (see <see cref="Advancing"/>).</summary>
    private const double TurnStep = 0.02;
    /// <summary>Least radius of the arc round the outside corner of two walls, in the water's half widths there (see
    /// <see cref="Outside"/>): a little over one, so the inner bank keeps clear of folding over between the samples.</summary>
    private const double TurnWidths = 1.1;
    /// <summary>Share of the room between a line's sample and the corner that the arc round an outside corner may take, so
    /// a short straight still leads from the sample onto it (see <see cref="Outside"/>).</summary>
    private const double TurnRoom = 0.8;
    /// <summary>Least sine of the angle between two walls' lines at a corner for <see cref="Turn"/> to turn round it.</summary>
    private const double TurnSine = 0.2;

    /// <summary>The line a foot river runs along its wall up to a corner at one end (its start when
    /// <paramref name="atA"/>): its first sample <see cref="TurnReach"/> from its end there, the unit direction on toward the
    /// corner (read from the first sample <see cref="TurnLine"/> further out) and the unit normal out across it toward the
    /// low tile. Distances are straight from the end, not along the curve, which may wind about near the corner. Null on a
    /// curve too short to read it from.</summary>
    private static (double X, double Z, double UX, double UZ, double NX, double NZ)? Approach(RiverCurve c, bool atA)
    {
        int near = Reach(c, atA, TurnReach), far = Reach(c, atA, TurnReach + TurnLine);
        if (near < 0 || far < 0 || near == far) return null;
        var (ux, uz) = Normalize(c.X[near] - c.X[far], c.Z[near] - c.Z[far]);
        double nx = -uz, nz = ux;
        if (nx * c.Foot!.DirectionX + nz * c.Foot.DirectionZ < 0) (nx, nz) = (-nx, -nz);
        return (c.X[near], c.Z[near], ux, uz, nx, nz);

        // The first sample at least `distance` from the end at the corner, or -1.
        static int Reach(RiverCurve c, bool atA, double distance)
        {
            int e = atA ? 0 : c.Count - 1;
            for (int n = 0; n < c.Count; n++)
            {
                int i = atA ? n : c.Count - 1 - n;
                double dx = c.X[i] - c.X[e], dz = c.Z[i] - c.Z[e];
                if (dx * dx + dz * dz >= distance * distance) return i;
            }
            return -1;
        }
    }

    /// <summary>A foot river with its course from the corner at one end (its start when <paramref name="atA"/>) laid anew:
    /// <paramref name="turn"/>, listed from the corner out, then straight on along <paramref name="line"/> back to the
    /// sample it is read from, in steps of no more than <see cref="SampleStep"/>, then the samples beyond. Widths and
    /// depths ease from the corner's to that sample's; the tangent at the corner is left for the caller to set.</summary>
    private static RiverCurve Relaid(RiverCurve c, bool atA,
        (double X, double Z, double UX, double UZ, double NX, double NZ) line, (double X, double Z)[] turn)
    {
        // The samples kept, from the line's sample on, in order away from the corner.
        int start = Enumerable.Range(0, c.Count).Select(n => atA ? n : c.Count - 1 - n)
            .First(i => Math.Abs(c.X[i] - line.X) < 1e-12 && Math.Abs(c.Z[i] - line.Z) < 1e-12);
        var kept = atA ? Enumerable.Range(start, c.Count - start).ToArray() : Enumerable.Range(0, start + 1).Reverse().ToArray();
        var (ex, ez) = turn[^1];
        double gap = Math.Sqrt((line.X - ex) * (line.X - ex) + (line.Z - ez) * (line.Z - ez));
        int steps = Math.Max(1, (int)Math.Ceiling(gap / SampleStep));
        var points = new List<(double X, double Z)>(turn);
        for (int j = 1; j < steps; j++) points.Add((ex + (line.X - ex) * j / steps, ez + (line.Z - ez) * j / steps));
        int added = points.Count;
        // Listed from the corner out; a curve that ends at the corner runs the other way.
        var xs = points.Select(p => p.X).Concat(kept.Select(i => c.X[i])).ToArray();
        var zs = points.Select(p => p.Z).Concat(kept.Select(i => c.Z[i])).ToArray();
        // Widths and depths run from the corner's, which the river on round it shares, to the line's sample's.
        int end = atA ? 0 : c.Count - 1;
        double Ease(double[] values, int j) => values[end] + (values[kept[0]] - values[end]) * j / added;
        var ws = Enumerable.Range(0, added).Select(j => Ease(c.Width, j)).Concat(kept.Select(i => c.Width[i])).ToArray();
        var ds = Enumerable.Range(0, added).Select(j => Ease(c.Depth, j)).Concat(kept.Select(i => c.Depth[i])).ToArray();
        var txs = new double[xs.Length];
        var tzs = new double[xs.Length];
        // The far end keeps its tangent; the inner ones are read from the samples (see Resampled).
        int farEnd = atA ? c.Count - 1 : 0;
        (txs[^1], tzs[^1]) = (c.TX[farEnd], c.TZ[farEnd]);
        if (!atA) { Array.Reverse(xs); Array.Reverse(zs); Array.Reverse(ws); Array.Reverse(ds); Array.Reverse(txs); Array.Reverse(tzs); }
        return Resampled(c with { X = xs, Z = zs, TX = txs, TZ = tzs, Width = ws, Depth = ds, Arc = new double[xs.Length] }, xs, zs);
    }

    /// <summary>A curve moved east by <paramref name="dx"/>, a whole number of periods.</summary>
    private static RiverCurve Shifted(RiverCurve c, double dx) => dx == 0 ? c : c with { X = [.. c.X.Select(x => x + dx)] };

    /// <summary>A curve with its samples near one end moved by (dx, dz), fully at the end and not at all from
    /// <see cref="RejoinReach"/> along it on. The move eases in and out with a quintic, which ends unbent: the cubic
    /// ease crowds its bend into the end of the stretch and leaves a kink there.</summary>
    private static RiverCurve Bend(RiverCurve c, bool atA, double dx, double dz)
    {
        double[] xs = (double[])c.X.Clone(), zs = (double[])c.Z.Clone();
        double length = c.Arc[^1];
        for (int i = 0; i < c.Count; i++)
        {
            double w = 1 - SmootherStep(0, RejoinReach, atA ? c.Arc[i] : length - c.Arc[i]);
            xs[i] += dx * w; zs[i] += dz * w;
        }
        return Resampled(c, xs, zs);
    }

    /// <summary>Two curves that share an end (at a's start when <paramref name="aAtA"/>, else its end; likewise b),
    /// with the samples within <paramref name="reach"/> of it smoothed as one chain through it, so the turn between them
    /// is a round arc, then faired (see <see cref="Fair"/>) so the arc meets the course beyond it at the course's own
    /// heading. Both keep the shared end point, and take the chain's tangent there.</summary>
    private static (RiverCurve A, RiverCurve B) Round(RiverCurve a, bool aAtA, RiverCurve b, bool bAtA,
        int passes = RoundPasses, double reach = RejoinReach)
    {
        // The chain runs from inside a, through the shared end, into b. It reaches FairHold samples further each way than
        // the rounding, so the samples fairing holds still are the course's own, beyond it.
        var nearA = Near(a, aAtA, reach, FairHold).ToArray();
        var nearB = Near(b, bAtA, reach, FairHold).ToArray();
        int heldA = nearA.Length - Near(a, aAtA, reach, 0).Count(), heldB = nearB.Length - Near(b, bAtA, reach, 0).Count();
        var chain = new List<(bool InA, int Index)>();
        foreach (int i in nearA.Reverse()) chain.Add((true, i));
        foreach (int i in nearB.Skip(1)) chain.Add((false, i));
        int joint = nearA.Length - 1;
        var px = chain.Select(p => p.InA ? a.X[p.Index] : b.X[p.Index]).ToArray();
        var pz = chain.Select(p => p.InA ? a.Z[p.Index] : b.Z[p.Index]).ToArray();
        for (int pass = 0; pass < passes; pass++)
            for (int j = heldA + 1; j < px.Length - 1 - heldB; j++)
            {
                px[j] += ((px[j - 1] + px[j + 1]) / 2 - px[j]) * 0.5;
                pz[j] += ((pz[j - 1] + pz[j + 1]) / 2 - pz[j]) * 0.5;
            }
        // Averaging pulls the chain straight toward its fixed ends and leaves a kink where it meets the course there;
        // fairing then turns the rounded stretch smoothly onto the course on either side.
        Fair(px, pz, FairPasses);
        double[] ax = (double[])a.X.Clone(), az = (double[])a.Z.Clone(), bx = (double[])b.X.Clone(), bz = (double[])b.Z.Clone();
        for (int j = 0; j < chain.Count; j++)
            if (chain[j].InA) (ax[chain[j].Index], az[chain[j].Index]) = (px[j], pz[j]);
            else (bx[chain[j].Index], bz[chain[j].Index]) = (px[j], pz[j]);
        int be = bAtA ? 0 : b.Count - 1;
        (bx[be], bz[be]) = (px[joint], pz[joint]);
        // The tangent through the joint, along the chain (from a into b).
        var (tx, tz) = Normalize(px[joint + 1] - px[joint - 1], pz[joint + 1] - pz[joint - 1]);
        var ra = Resampled(a, ax, az);
        var rb = Resampled(b, bx, bz);
        // Each curve's tangent runs from its first sample to its last.
        int ae = aAtA ? 0 : a.Count - 1;
        double sa = aAtA ? -1 : 1, sb = bAtA ? 1 : -1;
        ra.TX[ae] = tx * sa; ra.TZ[ae] = tz * sa;
        rb.TX[be] = tx * sb; rb.TZ[be] = tz * sb;
        return (ra, rb);

        // Indices of a curve's samples within reach of its shared end, and the given number past them, from that end
        // inward.
        static IEnumerable<int> Near(RiverCurve c, bool atA, double reach, int more)
        {
            double length = c.Arc[^1];
            for (int n = 0; n < c.Count; n++)
            {
                int i = atA ? n : c.Count - 1 - n;
                if ((atA ? c.Arc[i] : length - c.Arc[i]) > reach && n > 1 && more-- <= 0) yield break;
                yield return i;
            }
        }
    }

    /// <summary>Fairs a chain of points: each pass moves every point but the two at either end against the change in
    /// the chain's bend through it, so the chain settles toward the curve of least bend that leaves its ends where they
    /// lie and heading as they head. Plain averaging with the neighbours would pull the chain straight between its end
    /// points and leave a kink at each where it meets the course beyond.</summary>
    private static void Fair(double[] px, double[] pz, int passes)
    {
        int n = px.Length;
        if (n < 5) return;
        double[] lx = new double[n], lz = new double[n];
        for (int pass = 0; pass < passes; pass++)
        {
            for (int j = 1; j < n - 1; j++)
            {
                lx[j] = (px[j - 1] + px[j + 1]) / 2 - px[j];
                lz[j] = (pz[j - 1] + pz[j + 1]) / 2 - pz[j];
            }
            for (int j = 2; j < n - 2; j++)
            {
                px[j] -= FairRate * (lx[j - 1] + lx[j + 1] - 2 * lx[j]);
                pz[j] -= FairRate * (lz[j - 1] + lz[j + 1] - 2 * lz[j]);
            }
        }
    }

    /// <summary>Share of the change in bend through a point that each pass of <see cref="Fair"/> moves it by: below the
    /// quarter at which the passes overshoot and ring.</summary>
    private const double FairRate = 0.12;
    /// <summary>Passes of <see cref="Fair"/> after a turn is rounded.</summary>
    private const int FairPasses = 200;
    /// <summary>Samples of the course past the rounded stretch, each way, that <see cref="Round"/> holds still while it
    /// fairs, so the faired stretch takes the course's heading there.</summary>
    private const int FairHold = 2;

    /// <summary>A curve moved to new sample positions, with its inner tangents and arc lengths recomputed from them; the
    /// tangents at its ends are kept.</summary>
    private static RiverCurve Resampled(RiverCurve c, double[] xs, double[] zs)
    {
        double[] txs = (double[])c.TX.Clone(), tzs = (double[])c.TZ.Clone();
        for (int i = 1; i < c.Count - 1; i++) (txs[i], tzs[i]) = Normalize(xs[i + 1] - xs[i - 1], zs[i + 1] - zs[i - 1]);
        var arc = new double[c.Count];
        for (int i = 1; i < c.Count; i++)
            arc[i] = arc[i - 1] + Math.Sqrt((xs[i] - xs[i - 1]) * (xs[i] - xs[i - 1]) + (zs[i] - zs[i - 1]) * (zs[i] - zs[i - 1]));
        return c with { X = xs, Z = zs, TX = txs, TZ = tzs, Arc = arc };
    }

    /// <summary>Every curve with its water narrowed and its channel made shallow towards each fall it runs into, so a river
    /// gathers into a stream no wider than the ledge it pours over and runs onto it level with its banks, instead of
    /// down a trench cut into the plateau.</summary>
    private RiverCurve[] Gather(RiverCurve[] curves)
    {
        var lips = new Dictionary<int, RiverFall>();
        foreach (var c in curves)
            if (c.Fall is { } f) lips[f.AtStart ? c.Link.A : c.Link.B] = f;
        if (lips.Count == 0) return curves;
        for (int k = 0; k < curves.Length; k++)
        {
            var c = curves[k];
            // A fall's own curve leaves it and keeps its width: the foot river comes out of the plunge pool, and a mouth
            // draws no channel.
            bool atA = lips.TryGetValue(c.Link.A, out var fa) && !Leaves(c, atStart: true);
            bool atB = lips.TryGetValue(c.Link.B, out var fb) && !Leaves(c, atStart: false);
            if (!atA && !atB) continue;
            double a = fa?.HalfWidth ?? 0, b = fb?.HalfWidth ?? 0;
            var ws = (double[])c.Width.Clone();
            var depth = (double[])c.Depth.Clone();
            double length = c.Arc[^1];
            for (int i = 0; i < c.Count; i++)
            {
                if (atA) (ws[i], depth[i]) = (Narrow(ws[i], a, c.Arc[i]), depth[i] * SmoothStep(0, ShallowReach, c.Arc[i]));
                if (atB)
                    (ws[i], depth[i]) = (Narrow(ws[i], b, length - c.Arc[i]), depth[i] * SmoothStep(0, ShallowReach, length - c.Arc[i]));
            }
            curves[k] = c with { Width = ws, Depth = depth, Feeds = atA ? fa : fb, FeedsAtStart = atA };
        }
        return curves;

        static bool Leaves(RiverCurve c, bool atStart) => c.Fall is { } f && f.AtStart == atStart;

        static double Narrow(double width, double lip, double distance) =>
            width <= lip ? width : lip + (width - lip) * SmoothStep(0, PinchReach, distance);
    }

    /// <summary>Every curve that feeds a fall turned, over its last <see cref="AimReach"/>, onto the line the fall pours
    /// along, so it reaches the brink running straight out over the ledge. A link meets its corner from the side, so
    /// otherwise the water turns sharply where it runs on onto the ledge, and both banks kink there.</summary>
    private RiverCurve[] Aim(RiverCurve[] curves)
    {
        for (int k = 0; k < curves.Length; k++)
        {
            if (curves[k].Feeds is not { } fall) continue;
            var c = curves[k];
            bool atA = c.FeedsAtStart;
            double length = c.Arc[^1];
            // The fall is in its own curve's frame, which may lie a period away from this one's.
            double fx = _snapshot.Nearest(fall.X, atA ? c.X[0] : c.X[^1]);
            double[] xs = (double[])c.X.Clone(), zs = (double[])c.Z.Clone();
            for (int i = 0; i < c.Count; i++)
            {
                double from = atA ? c.Arc[i] : length - c.Arc[i];
                double share = SmoothStep(0, 1, 1 - from / AimReach);
                if (share <= 0) continue;
                // The nearest point on the fall's line, through its corner along the way it pours.
                double along = (xs[i] - fx) * fall.DirectionX + (zs[i] - fall.Z) * fall.DirectionZ;
                xs[i] += (fx + fall.DirectionX * along - xs[i]) * share;
                zs[i] += (fall.Z + fall.DirectionZ * along - zs[i]) * share;
            }
            var aimed = Resampled(c, xs, zs);
            // The end runs along the fall: towards it at B, away from it at A, as the curve is oriented.
            int end = atA ? 0 : c.Count - 1;
            double sign = atA ? -1 : 1;
            aimed.TX[end] = sign * fall.DirectionX;
            aimed.TZ[end] = sign * fall.DirectionZ;
            curves[k] = aimed;
        }
        return curves;
    }

    /// <summary>The ponds other than springs whose ground the cliffs raise unevenly: on the apron a wall raises beside it,
    /// or the slope up onto a raised tile, the ground would rise through the water on the pond's uphill side. Each is
    /// levelled at the least lift round its shore (<see cref="Lifted(double, double, double)"/>): the uphill side is cut
    /// down to it, the downhill side already stands there, and the water lies on it, as high as the raised ground lets it.
    /// A pond on evenly raised ground keeps its lift and is left out.</summary>
    private Dictionary<RiverPond, double> Levelled(CliffShape? cliffs)
    {
        var levelled = new Dictionary<RiverPond, double>(ReferenceEqualityComparer.Instance);
        if (cliffs == null) return levelled;
        foreach (var pond in Curves.SelectMany(c => new[] { c.StartPond, c.EndPond }))
        {
            if (pond is not { Spring: false }) continue;
            double reach = pond.Radius * (1 + RiverPond.Lobes) + PoolMargin;
            double low = cliffs.Lift(pond.X, pond.Z), high = low;
            for (int k = 0; k < 8; k++)
            {
                double lift = cliffs.Lift(pond.X + reach * Math.Cos(k * Math.PI / 4), pond.Z + reach * Math.Sin(k * Math.PI / 4));
                (low, high) = (Math.Min(low, lift), Math.Max(high, lift));
            }
            if (high - low > 1e-4) levelled[pond] = low;
        }
        return levelled;
    }

    /// <summary>The pools of the springs that rise along the foot of a wall: each reaches from its pond back to the face,
    /// <see cref="SpringStandOff"/> away, and in the corner of two walls back to the other's face too.</summary>
    private Pool[] Pools()
    {
        var pools = new List<Pool>();
        var grid = _snapshot.Grid;
        foreach (var c in Curves)
        {
            if (c.Foot is not { } foot) continue;
            foreach (var pond in new[] { c.StartPond, c.EndPond })
            {
                if (pond is not { Spring: true }) continue;
                double vx = 0, vz = 0;
                if (BeyondCorner(_snapshot, c, foot, ReferenceEquals(pond, c.StartPond)) is { Walled: true, Third: var third })
                {
                    // Straight across the other wall's edge, from the low tile to the tile it raises.
                    var (lx, lz) = grid.HexOf(new TileId(foot.Low)).ToPixel(1);
                    var (tx, tz) = grid.HexOf(new TileId(third)).ToPixel(1);
                    (vx, vz) = (Dx(tx - lx), tz - lz);
                    double length = Math.Sqrt(vx * vx + vz * vz);
                    (vx, vz) = (vx / length, vz / length);
                }
                pools.Add(new Pool(pond.X, pond.Z, pond.Radius, -foot.DirectionX, -foot.DirectionZ,
                    SpringStandOff(_snapshot, c, foot, pond), vx, vz));
            }
        }
        return [.. pools];
    }

    /// <summary>The graph nodes a river runs away from the foot of a wall at, so its channel takes the cliff lift away
    /// near them (see <see cref="Unlifts"/>): either end of a river along a foot where it runs on into another river,
    /// except the one under its fall, and a spring whose pond lies in the corner the walls leave.</summary>
    private HashSet<int> FootEnds()
    {
        var ends = new HashSet<int>();
        foreach (var c in Curves)
        {
            if (c.Foot != null)
            {
                if (c.Fall?.AtStart != true) ends.Add(c.Link.A);
                if (c.Fall?.AtStart != false) ends.Add(c.Link.B);
            }
            if (c.StartPond is { Spring: true }) ends.Add(c.Link.A);
            if (c.EndPond is { Spring: true }) ends.Add(c.Link.B);
        }
        return ends;
    }

    /// <summary>The ends of walls the rivers along their feet run off past where the raised tile's ground runs out in a
    /// shoulder (<see cref="CliffShape.Ramps"/>) rather than turning into another wall: per curve along a foot, at its
    /// first and last sample, and per graph node, for the river that runs on from there. Only ends in
    /// <paramref name="footEnds"/> count: a river that falls at a corner does not run past it.</summary>
    private (WallEnd[][] Curves, Dictionary<int, WallEnd> Nodes) WallEnds(CliffShape? cliffs, HashSet<int> footEnds)
    {
        var curves = Curves.Select(_ => new WallEnd[2]).ToArray();
        var nodes = new Dictionary<int, WallEnd>();
        if (cliffs == null) return (curves, nodes);
        var grid = _snapshot.Grid;
        for (int k = 0; k < Curves.Count; k++)
        {
            var c = Curves[k];
            if (c.Foot is not { } foot) continue;
            int d = Enumerable.Range(0, 6).FirstOrDefault(n => grid.Neighbor(new TileId(foot.High), n)?.Value == foot.Low, -1);
            if (d < 0) continue;
            var high = grid.HexOf(new TileId(foot.High));
            var (ex, ez) = Hex.Directions[d].ToPixel(1);
            for (int end = 0; end < 2; end++)
            {
                if (!footEnds.Contains(end == 0 ? c.Link.A : c.Link.B)) continue;
                int i = end == 0 ? 0 : c.Count - 1, j = c.Count - 1 - i;
                double runX = Dx(c.X[i] - c.X[j]), runZ = c.Z[i] - c.Z[j];
                foreach (int turn in new[] { -1, 1 })
                {
                    // The corner the edge ends at, from the edge's midpoint: a third of the way to the side tile's centre
                    // less a sixth of the way across the edge. The end this river reaches lies the way it runs.
                    var (sx, sz) = Hex.Directions[(d + turn + 6) % 6].ToPixel(1);
                    double ox = sx / 3 - ex / 6, oz = sz / 3 - ez / 6, length = Math.Sqrt(ox * ox + oz * oz);
                    if (ox * runX + oz * runZ <= 0) continue;
                    if (!_snapshot.TryTile(high.Neighbor(d + turn), out int side) || !cliffs.Ramps(foot.High, side)) continue;
                    var wallEnd = new WallEnd(c.X[i], c.Z[i], ox / length, oz / length);
                    curves[k][end] = wallEnd;
                    nodes.TryAdd(end == 0 ? c.Link.A : c.Link.B, wallEnd);
                }
            }
        }
        return (curves, nodes);
    }

    /// <summary>How far (0..1) a point lies past the end of the wall a segment runs off past (<see cref="Segment.End"/>):
    /// 0 alongside the wall and at its end, 1 from <see cref="ShoulderIn"/> on along its line, back to 0 out at
    /// <see cref="ShoulderReach"/> from the end. (dx, dz) is the point
    /// from the segment's closest point at t, as <see cref="Closest"/> gives them. There the raised ground has no face,
    /// only the shoulder it ramps down over, so a channel has no brink to spare and takes that lift away gently instead
    /// of cutting a trough into it (see <see cref="Unlift"/>, <see cref="Carve"/>).</summary>
    private static double Shoulder(in Segment s, double t, double dx, double dz)
    {
        if (!s.End.Any) return 0;
        double px = dx + t * (s.BX - s.AX) - s.End.X, pz = dz + t * (s.BZ - s.AZ) - s.End.Z;
        return SmoothStep(0, ShoulderIn, px * s.End.OX + pz * s.End.OZ)
            * (1 - SmoothStep(ShoulderReach - ShoulderFade, ShoulderReach, Math.Sqrt(px * px + pz * pz)));
    }

    /// <summary>An x difference taken the short way round a wrapping map.</summary>
    private double Dx(double dx) => _wrap ? dx - _period * Math.Round(dx / _period) : dx;

    /// <summary>The share of the cliff lift a curve's channel takes away at each sample: all of it along a foot; from 1
    /// at an end where it runs away from the foot of a wall, fading to none over <see cref="UnliftOn"/>; none elsewhere.
    /// A river that runs on from a foot rounds the end of the wall over the raised tile's shoulder, with no rocks beside
    /// it, so its water would otherwise run in under the shoulder there; a spring's pond lies on the apron of lift the
    /// walls leave in their corner, which would otherwise rise through its water.</summary>
    private static double[] Unlifts(RiverCurve c, HashSet<int> footEnds)
    {
        var share = new double[c.Count];
        if (c.Foot != null) Array.Fill(share, 1.0);
        else if (c.Fall == null)
            for (int i = 0; i < c.Count; i++)
                share[i] = Math.Max(
                    footEnds.Contains(c.Link.A) ? 1 - SmoothStep(0, UnliftOn, c.Arc[i]) : 0,
                    footEnds.Contains(c.Link.B) ? 1 - SmoothStep(0, UnliftOn, c.Arc[^1] - c.Arc[i]) : 0);
        return share;
    }

    /// <summary>How much further than <see cref="FootOffset"/> each sample of a foot river stands out from the drawn face
    /// (zero for any other river): more where it leads out to its spring (see <see cref="LeadOut"/>), less where its
    /// course was faired in nearer the face.</summary>
    private static double[] OffTheFoot(RiverCurve c, CliffShape? cliffs)
    {
        var off = new double[c.Count];
        if (c.Foot == null || cliffs == null) return off;
        for (int i = 0; i < c.Count; i++)
            if (cliffs.Face(c.X[i], c.Z[i]) is var (fx, fz, nx, nz) && (nx != 0 || nz != 0))
                off[i] = (c.X[i] - fx) * nx + (c.Z[i] - fz) * nz - FootOffset;
        return off;
    }

    /// <summary>The unit direction to the cliff a curve's river runs along the foot of, or zero: straight back across the
    /// edge from the low tile, whichever way the curve's own segments turn (a river led out from the wall to its spring
    /// turns away from it).</summary>
    private static (double X, double Z) WallSide(RiverCurve c) => c.Foot is { } foot ? (-foot.DirectionX, -foot.DirectionZ) : (0, 0);

    private static double SmoothStep(double edge0, double edge1, double x)
    {
        double t = Math.Clamp((x - edge0) / (edge1 - edge0), 0, 1);
        return t * t * (3 - 2 * t);
    }

    /// <summary>The quintic ease from 0 at <paramref name="edge0"/> to 1 at <paramref name="edge1"/>: flat and unbent at
    /// both, so a course moved by it turns in and out of the move without a kink.</summary>
    private static double SmootherStep(double edge0, double edge1, double x)
    {
        double t = Math.Clamp((x - edge0) / (edge1 - edge0), 0, 1);
        return t * t * t * (t * (6 * t - 15) + 10);
    }

    private bool DeadEnd(int node) => Graph.LinksAt(node).Count == 1 && !Graph.IsOpen(node);

    /// <summary>Whether a node is a spring: a dead end at the foot of a cliff, where the river rises along the wall it
    /// runs beside, or from under the walls of the raised tile beyond the corner (see <see cref="RiverFall.AtFoot"/>).</summary>
    private bool Spring(int node)
    {
        if (!DeadEnd(node) || !Graph.IsOnCliff(node)) return false;
        var link = Graph.Links[Graph.LinksAt(node)[0]];
        return RiverFoot.Of(_snapshot, link) != null || RiverFall.AtFoot(_snapshot, link, start: link.A == node);
    }

    /// <summary>How far back along its river from the corner a spring's pond of a radius lies, so its lobed shore stays
    /// <see cref="SpringClear"/> from both walls. They leave the corner at 120 degrees to the river's edge, so a point that
    /// far back stands sin 120 of it off each.</summary>
    /// <summary>The share of its depth a river keeps at a distance along it from the spring pond it rises in: <see
    /// cref="SpringDepthShare"/> in the pond, easing back to all of it over the reach where the river widens into it.</summary>
    private static double Shallow(RiverPond pond, double fromEnd) =>
        1 - (1 - SpringDepthShare) * SmoothStep(PondFlare * pond.Radius, 0, fromEnd);

    private static double SpringSetBack(double radius) => (radius * (1 + RiverPond.Lobes) + SpringClear) / Math.Sin(Math.PI * 2 / 3);

    /// <summary>Whether a river ends at a node in a pond (see <see cref="PlacePonds"/>).</summary>
    private bool Pond(int node) => _ponds[node];

    /// <summary>The nodes that end in a pond: dead ends whose surroundings are all explored, except where another such dead
    /// end that comes first in an order fixed by their links' hashes lies within <see cref="PondSpacing"/>. The rule reads
    /// only dead ends within that distance, so a pond stays a local function of the snapshot (see
    /// <see cref="TerrainTuning.RiverReach"/>). A dead end on a cliff or the shore, or one link from a cliff, tapers out
    /// instead: a pond's bowl there would cut into the cliff's lip, the channel along its foot or the beach. A spring at
    /// the foot of a wall is the exception: its smaller pond lies clear of the walls there, the river stopping short of
    /// the corner (see <see cref="SpringSetBack"/>) or, along a wall, bending out to it (see <see cref="LeadOut"/>).</summary>
    private bool[] PlacePonds()
    {
        var ponds = new bool[Graph.NodeCount];
        var candidates = new List<(uint Order, int Node, double X, double Z)>();
        for (int node = 0; node < Graph.NodeCount; node++)
        {
            if (!DeadEnd(node) || Graph.IsVeiled(node) || Graph.IsPinned(node) && !Spring(node)) continue;
            var link = _links[Graph.LinksAt(node)[0]];
            bool a = link.A == node;
            // A pond's bowl reaches past the far end of its one link, so one link from a cliff it would sink the lip of the
            // fall or the channel along the foot; such a river tapers out instead. A spring's pond lies clear of the walls.
            if (!Spring(node) && Graph.IsOnCliff(a ? link.B : link.A)) continue;
            candidates.Add((Hash32.Mix(link.Hash ^ (a ? 0x68e31da4u : 0xb5297a4du)), node, a ? link.AX : link.BX, a ? link.AZ : link.BZ));
        }
        candidates.Sort((p, q) => p.Order != q.Order ? p.Order.CompareTo(q.Order) : p.X != q.X ? p.X.CompareTo(q.X) : p.Z.CompareTo(q.Z));
        for (int i = 0; i < candidates.Count; i++)
        {
            var (_, node, x, z) = candidates[i];
            bool first = true;
            for (int j = 0; j < i && first; j++)
                if (Distance(candidates[j].X, candidates[j].Z, x, z) < PondSpacing) first = false;
            ponds[node] = first;
        }
        return ponds;
    }

    /// <summary>Distance between two points, across the seam on a wrapping map.</summary>
    private double Distance(double ax, double az, double bx, double bz)
    {
        double dx = Math.Abs(ax - bx);
        if (_wrap) { dx %= _period; dx = Math.Min(dx, _period - dx); }
        return Math.Sqrt(dx * dx + (az - bz) * (az - bz));
    }

    /// <summary>Water radius of a pond at the end of a link: smaller up in the hills and mountains.</summary>
    private double PondRadius(RiverLink link) => _tuning.RiverWidth * PondScale * Math.Max(link.Relief, 0.6);

    /// <summary>Water leaves sources and runs into the open water; elsewhere <see cref="RiverFlow"/> decides.</summary>
    private int Downstream(RiverLink link)
    {
        if (Graph.IsOpen(link.B) || Graph.LinksAt(link.A).Count == 1) return 1;
        if (Graph.IsOpen(link.A) || Graph.LinksAt(link.B).Count == 1) return -1;
        return 0;
    }

    private static double Lerp(double a, double b, double t) => a + (b - a) * t;

    private static (double X, double Z) Normalize(double x, double z)
    {
        double len = Math.Sqrt(x * x + z * z);
        return len > 1e-12 ? (x / len, z / len) : (1, 0);
    }
}
