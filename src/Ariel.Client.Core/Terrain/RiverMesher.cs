namespace Ariel.Client.Terrain;

/// <summary>Engine-free river surface arrays for one chunk, wound like <see cref="TerrainMeshData"/>. Per vertex:
/// <see cref="Lanes"/> = (across, along): across is ±1 at the waterline and ±<see cref="RiverMesher.BankExtent"/> at the
/// outer edge of the riverbed band (past the waterline it counts bank widths, see <see cref="RiverMesher.BankUnit"/>), along
/// is arc length (round the far shore of a pond: on past the end by angle times radius); normals on the banks lean
/// toward the water, so the light picks out the channel walls; <see cref="Flow"/> = downstream direction (x, z) times speed;
/// <see cref="Info"/> = (fade, white water): fade drops to 0 toward dead ends and where a river along a cliff's foot
/// starts (at a mouth the shader hands the water over to the sea instead, see sea.gdshaderinc); white water rises on
/// steep reaches. <see cref="Rock"/> is how close the water is to a cliff wall's rock columns, 1 at a column's side and
/// 0 a short way out from it, where it churns white against the rock. <see cref="Depth"/> is how
/// deep the water stands over the ground under it (0 on the banks), so the bed shows through the shallows.
/// <see cref="Channel"/> is <see cref="RiverNetwork.Channel"/>, where the river hands its water over to the sea.
/// <see cref="SeaFloor"/> is the ground the sea lies over
/// (<see cref="TerrainField.SeaFloorAt"/>), as the sea's own mesh has it, so at a mouth the strip stands in for the sea's
/// water exactly where the sea has water and not over banks the river carved under sea level. <see cref="Shore"/> is how
/// far the drawn ground stands over the flat water at a water vertex where that is only the coarse lattice standing
/// proud of the carved ground (see <see cref="RiverMesher.LatticeProud"/>), so the shader lifts the water toward the
/// camera by that much more and draws it over that ground; 0 elsewhere. <see cref="Claim"/> is how
/// much nearer the strip's own water is than any other curve's where three or more curves meet
/// (<see cref="RiverJunction"/>): the strip draws only where it is not negative, so the strips there draw their union once.
/// Flow slows to zero at both ends of every curve, so neighbouring curves never disagree about the ripple drift; at a
/// junction it runs on and blends with the other curves' flow instead.</summary>
public sealed record RiverMeshData(float[] Positions, float[] Normals, float[] Lanes, float[] Flow, float[] Info, float[] Rock,
    float[] Depth, float[] Channel, float[] Claim, float[] SeaFloor, float[] Shore, int[] Indices)
{
    /// <summary>Deepest water the renderer tells apart; deeper reads as this deep.</summary>
    public const float DepthRange = 0.15f;

    /// <summary>Number of vertices.</summary>
    public int VertexCount => Positions.Length / 3;
}

/// <summary>Builds the river water and riverbed strips (and the ponds at river ends) of one chunk from <see cref="TerrainField.Rivers"/>. Strips follow
/// each curve with lanes across its width and drape over the rendered terrain (<see cref="TerrainLattice"/>), so the water
/// lies in the carved channel. Waterfalls are drawn by <see cref="WaterfallMesher"/>: a mouth that falls off a sea cliff
/// gets no strip, a river that feeds a fall runs on under the back of its ledge rock, where the fall's tongue lies on top
/// of it, and a river along the foot of a cliff softens in past the far side of its fall, under its plunge pool. A river
/// that ends in a pond widens into it (see <see cref="RiverNetwork.PondFlare"/>), its water stills and settles to the
/// pond's level, and its strip closes in a lobed cap round the pond's far shore, so river and pond are one body of water
/// with one bank. Where three or more curves meet, their strips overlap and each draws only the points nearest its own
/// water (see <see cref="RiverJunction"/>), all settled to one level there. A strip piece belongs to the chunk holding its
/// midpoint, which shares wrap copies and dirty signatures with the chunk meshes; a cap goes with the piece at its end.</summary>
public static class RiverMesher
{
    /// <summary>Outer edge of the riverbed band, in lanes (see <see cref="Lanes"/>): a little past the carved channel's rim,
    /// where the bare bed thins out into the ground.</summary>
    public const float BankExtent = 3.6f;
    /// <summary>Width of one lane of bank past the waterline, in world units, for water of half width
    /// <paramref name="width"/>: the water's own half width, but no wider than a lowland river's, so the band of bare bed
    /// keeps the same width where a river widens into a pond or a mouth.</summary>
    public static double BankUnit(double width, TerrainTuning tuning) => Math.Min(width, tuning.RiverWidth);
    /// <summary>How far bank normals lean toward the water at most, as a share of the up vector, partway up the bank.</summary>
    private const double BankLean = 0.5;
    private const double SlopeSpan = 0.2;
    /// <summary>Lanes across a strip: the water in half widths (with one lane on each waterline, so it stays level all the
    /// way to the shore), then in bank widths the steep bank just above it and the riverbed beyond. The water lies flat
    /// across, so it takes one lane between the centre and each waterline: one more on each side would add a sixth of the
    /// strip's triangles and only bend how its depth, foam and claim run across it. The bank keeps its lanes: past the
    /// waterline the strip drapes over the ground, and at a junction its claim changes too fast to span a wider lane.</summary>
    private static readonly float[] LanesAcross = [-BankExtent, -2.6f, -1.9f, -1.15f, -1f, 0f, 1f, 1.15f, 1.9f, 2.6f, BankExtent];
    /// <summary>How far a section may stand from the line between its neighbours, in world units, and how far any other
    /// value it draws may differ from theirs interpolated, for the strip to leave it out (see <see cref="Strips.Thin"/>).</summary>
    private const double ThinPosition = 0.003, ThinValue = 0.02;
    /// <summary>Sections in each quarter of the cap round a pond's far shore.</summary>
    private const int CapSections = 9;
    /// <summary>Distance along a curve from a node over which its bend eases into the bend all curves there share.</summary>
    private const double JointEase = 0.25;
    /// <summary>Distance along a curve from a junction within which the junction sets the level of its water (see
    /// <see cref="RiverJunction.LevelAlong"/>), past where the waters of the curves there overlap and where its own
    /// waterline still lies on its own banks (at most half the curve), and the distance beyond over which its own level
    /// takes over again.</summary>
    private const double JunctionReach = 0.45, JunctionEaseOut = 0.2;

    /// <summary>Lengths of a foot river, from its start, over which its water and its wet bank soften in.</summary>
    private const double FootWaterIn = 0.06, FootBankIn = 0.2;
    /// <summary>Height above the water beyond which a foot river's outer bank lanes on its open side count as climbing a
    /// cliff rather than its bank, where cliff lift stands under them (see <see cref="Strips.Climbs"/>), and are kept at
    /// the water's level too. Where the ground there is a hill, they follow it as any bank does.</summary>
    private const double LiftedLane = 0.06;
    /// <summary>Most the drawn ground stands above the water, inside its waterlines, for that to count as the lattice
    /// standing proud of the ground it is drawn from rather than as a shore. The channel is carved into the exact height
    /// field, but the ground is drawn from a coarser lattice, whose chords stand up to about this much higher round a
    /// pond's bowl or on a carved slope. The water lies flat over such ground and the shader draws it over it
    /// (<see cref="RiverMeshData.Shore"/>), except running onto a fall, where the river runs brim-full over ground
    /// rounding down to the ledge (see <see cref="FallLedge.Brim"/>) and lies on it instead. Higher ground, such as a
    /// wall's foot, is the shore and hides the water.</summary>
    public const double LatticeProud = 0.045;
    /// <summary>How far over the level the network lays along a river (<see cref="RiverCurve.Water"/>) the drawn water may
    /// stand. The ground is drawn from a lattice whose waterlines stand a few thousandths over the exact height field's on
    /// a carved bank, and the water keeps to them; held to the exact level it would draw narrower than its channel.</summary>
    private const double WaterSlack = 0.005;
    /// <summary>How far out from the side of a rock column the water it stands in churns and streaks white (see
    /// <see cref="RiverMeshData.Rock"/>). Wider than a lane, so the contact falls off across the water the camera sees
    /// rather than within one triangle.</summary>
    private const double RockFoam = 0.14;
    /// <summary>Reach behind <see cref="FallLedge.BrimReach"/> over which the brim a river keeps up to before its fall
    /// eases in, and how far below the brim it starts.</summary>
    private const double BrimEase = 0.15;
    /// <summary><see cref="RiverMeshData.SeaFloor"/> where no water tile is in the ground's blend: well above sea level.</summary>
    private const float InlandSeaFloor = 1;

    /// <summary>The chunk's river surface, or null when no river passes through it.</summary>
    public static RiverMeshData? Build(TerrainChunk chunk, TerrainField field, int k = TerrainMesher.DefaultResolution) =>
        Build(chunk, field, new TerrainLattice(field, k));

    /// <summary>The chunk's river surface over terrain whose resolution varies by chunk (see
    /// <see cref="TerrainChunks.ResolutionAt"/>), or null when no river passes through it.</summary>
    public static RiverMeshData? Build(TerrainChunk chunk, TerrainField field, Func<double, double, int> resolutionAt) =>
        Build(chunk, field, new TerrainLattice(field, resolutionAt));

    private static RiverMeshData? Build(TerrainChunk chunk, TerrainField field, TerrainLattice lattice)
    {
        var mesh = new Strips(field, lattice, RocksNear(chunk, field));
        double period = field.Period;
        double[] shifts = field.Snapshot.Grid.Spec.Wrap ? [-period, 0, period] : [0];
        foreach (var curve in field.Rivers.Curves)
            foreach (double shift in shifts)
                if (Overlaps(curve, shift, chunk)) mesh.Add(curve, shift, chunk);
        return mesh.Indices.Count == 0 ? null : mesh.ToData();
    }

    /// <summary>The level of the water in the pond at one end of a curve, drawn over <paramref name="lattice"/> with the
    /// curve moved by <paramref name="shift"/>: the height its still water lies at.</summary>
    internal static double PondLevel(TerrainField field, TerrainLattice lattice, RiverCurve c, bool atStart, double shift) =>
        new Strips(field, lattice, []).PondLevel(c, atStart, shift);

    /// <summary>The wall columns a strip piece owned by the chunk can touch (pieces reach a little past it), with their
    /// waterline radius, in the chunk's frame (on a wrapping map, those just across the seam moved by a period) and in
    /// order of x.</summary>
    private static (double X, double Z, double Radius)[] RocksNear(TerrainChunk chunk, TerrainField field)
    {
        const double reach = 0.5;
        double x0 = chunk.X0 - reach, x1 = chunk.X1 + reach, z0 = chunk.Z0 - reach, z1 = chunk.Z1 + reach, period = field.Period;
        var rocks = field.CliffRocks(x0, x1, z0, z1);
        if (field.Snapshot.Grid.Spec.Wrap)
        {
            if (x0 < 0) rocks = rocks.Concat(field.CliffRocks(x0 + period, period, z0, z1));
            if (x1 > period) rocks = rocks.Concat(field.CliffRocks(0, x1 - period, z0, z1));
        }
        double centre = (chunk.X0 + chunk.X1) / 2;
        return [.. rocks.Select(r => (X: field.Snapshot.Nearest(r.X, centre), r.Z, Radius: TerrainField.CliffRockRadius * r.Scale)).OrderBy(r => r.X)];
    }

    private static bool Overlaps(RiverCurve curve, double shift, TerrainChunk chunk)
    {
        double minX = curve.X.Min() + shift, maxX = curve.X.Max() + shift, minZ = curve.Z.Min(), maxZ = curve.Z.Max();
        return maxX >= chunk.X0 && minX <= chunk.X1 && maxZ >= chunk.Z0 && minZ <= chunk.Z1;
    }

    private sealed class Strips(TerrainField field, TerrainLattice lattice, (double X, double Z, double Radius)[] rocks)
    {
        private readonly List<float> _positions = [], _normals = [], _lanes = [], _flow = [], _info = [], _rock = [], _depth = [],
            _channel = [], _claim = [], _seaFloor = [], _shore = [];
        // Every per-vertex list with its stride and how far a value in it may stray from its neighbours' for Thin.
        private (List<float> Values, int Stride, double Tolerance)[]? _attributes;
        private (List<float> Values, int Stride, double Tolerance)[] Attributes => _attributes ??=
        [
            (_positions, 3, ThinPosition), (_normals, 3, ThinValue), (_lanes, 2, ThinValue), (_flow, 2, ThinValue),
            (_info, 2, ThinValue), (_rock, 1, ThinValue), (_depth, 1, ThinValue), (_channel, 1, ThinValue),
            (_claim, 1, ThinValue), (_seaFloor, 1, ThinValue), (_shore, 1, ThinValue),
        ];
        // How far from a point a column's foot can be and still have its side within the foam's reach.
        private readonly double _rockReach = RockFoam + (rocks.Length == 0 ? 0 : rocks.Max(r => r.Radius));
        public List<int> Indices { get; } = [];
        // While building a strip: its curve and the junctions at its ends, with which end each is at.
        private RiverCurve? _curve;
        private readonly List<(bool AtStart, RiverJunction Junction)> _joints = [];
        private (double X, double Z, RiverJunction.Blend? Blend)? _joined;
        // The water levels down each curve asked for (see Walk and Run), with the frame each was drawn in.
        private readonly Dictionary<RiverCurve, List<(double Shift, double[] Levels)>> _walks = new(ReferenceEqualityComparer.Instance),
            _runs = new(ReferenceEqualityComparer.Instance);

        /// <summary>Emit every run of consecutive curve pieces whose midpoints lie in the chunk.</summary>
        public void Add(RiverCurve curve, double shift, TerrainChunk chunk)
        {
            // A mouth off a sea cliff is nothing but its waterfall.
            if (curve.Fall is { Course: FallCourse.Sea }) return;
            int sign = curve.Downstream;
            int i = 0;
            while (i < curve.Count - 1)
            {
                if (!Owned(curve, i, shift, chunk)) { i++; continue; }
                int end = i;
                while (end < curve.Count - 1 && Owned(curve, end, shift, chunk)) end++;
                Strip(curve, i, end, shift, sign);
                i = end;
            }
        }

        private static bool Owned(RiverCurve c, int i, double shift, TerrainChunk chunk) =>
            chunk.Contains((c.X[i] + c.X[i + 1]) / 2 + shift, (c.Z[i] + c.Z[i + 1]) / 2);

        /// <summary>Sections at samples first..last, joined lane by lane. A curve that feeds a fall runs on past the
        /// sample at that end, onto the ledge rock (see <see cref="RunOn"/>).</summary>
        private void Strip(RiverCurve c, int first, int last, double shift, int sign)
        {
            int start = _positions.Count / 3, sections = 0;
            _curve = c;
            _joints.Clear();
            _joined = null;
            foreach (bool atStart in new[] { true, false })
                if (RiverJunction.Joins(field.Rivers, c, atStart)) _joints.Add((atStart, Junction(c, atStart, shift)));
            if (first == 0 && c.Feeds != null && c.FeedsAtStart) sections += RunOn(c, shift, sign);
            if (first == 0 && c.StartPond != null) sections += Cap(c, atStart: true, shift, sign);
            int own = _positions.Count / 3;
            for (int i = first; i <= last; i++) Section(c, i, shift, sign);
            sections += Thin(own, last - first + 1, LanesAcross.Length);
            if (last == c.Count - 1 && c.Feeds != null && !c.FeedsAtStart) sections += RunOn(c, shift, sign);
            if (last == c.Count - 1 && c.EndPond != null) sections += Cap(c, atStart: false, shift, sign);
            Join(start, sections, LanesAcross.Length);
            _curve = null;
            _joints.Clear();
        }

        /// <summary>The junction at one end of a curve, in its frame: every curve there with its flow and white water at
        /// each sample and the level of its water on its own at its reach from the node: the lower waterline there.</summary>
        private RiverJunction Junction(RiverCurve c, bool atStart, double shift)
        {
            var arms = new List<RiverJunction.Arm>();
            int node = atStart ? c.Link.A : c.Link.B;
            foreach (var (curve, armShift) in RiverJunction.Curves(field, c, atStart, shift))
            {
                int n = curve.Count;
                double[] fx = new double[n], fz = new double[n], foam = new double[n];
                for (int i = 0; i < n; i++)
                {
                    var (speed, white) = Run(curve, i, armShift);
                    fx[i] = curve.TX[i] * curve.Downstream * speed;
                    fz[i] = curve.TZ[i] * curve.Downstream * speed;
                    foam[i] = white;
                }
                bool fromStart = curve.Link.A == node;
                double reach = Math.Min(JunctionReach, curve.Arc[^1] / 2);
                int s = fromStart ? Array.FindIndex(curve.Arc, a => a >= reach) : Array.FindLastIndex(curve.Arc, a => curve.Arc[^1] - a >= reach);
                var cut = new Cut(curve.X[s] + armShift, curve.Z[s], curve.TX[s], curve.TZ[s], curve.Width[s], curve.Arc[s], 0, 0, 1, 0);
                double level = double.MaxValue;
                foreach (int side in new[] { -1, 1 }) { var (x, z) = At(cut, side); level = Math.Min(level, lattice.Sample(x, z).Height); }
                level = Math.Min(level, Ceiling(curve, curve.Arc[s]));
                arms.Add(new RiverJunction.Arm(curve, armShift, fx, fz, foam, fromStart,
                    fromStart ? curve.Arc[s] - curve.Arc[0] : curve.Arc[^1] - curve.Arc[s], level));
            }
            return new RiverJunction([.. arms], field.Tuning);
        }

        /// <summary>How far the water of a section has settled to the level a junction at an end of its curve sets, and
        /// that level; (0, 0) away from any. It never stands over the ground at a waterline that lies on the curve's own
        /// bank rather than in another river's water. A curve that rises in a spring keeps its own level: its water stills
        /// only into the spring (see <see cref="Lanes"/>).</summary>
        private (double Still, double Level) JunctionLevel(RiverCurve c, Cut cut)
        {
            (double Still, double Level) best = (0, 0);
            if (c.StartPond is { Spring: true } || c.EndPond is { Spring: true }) return best;
            foreach (var (_, junction) in _joints)
            {
                var (settle, level) = junction.LevelAlong(c, cut.Arc, JunctionEaseOut);
                foreach (int side in new[] { -1, 1 })
                {
                    var (x, z) = At(cut, side);
                    if (!junction.InOtherWater(c, x, z)) level = Math.Min(level, lattice.Sample(x, z).Height);
                }
                level = Math.Min(level, Ceiling(c, cut.Arc));
                if (settle > best.Still) best = (settle, level);
            }
            return best;
        }

        /// <summary>Leaves out the sections of a run, the last ones written from vertex <paramref name="first"/> on, that
        /// draw nothing their neighbours would not: where every value of every vertex lies on the line between the same
        /// vertex of the sections either side (by arc length), within <see cref="ThinPosition"/> and
        /// <see cref="ThinValue"/>. That keeps every section on a bend, a slope that steepens, a junction's seam, a pond,
        /// rock foam or a fade, and drops every other one along a plain reach. The first and last are always kept: a
        /// neighbouring chunk's strip meets them there. Never two in a row, so no gap spans more than two samples.
        /// Returns the number kept.</summary>
        private int Thin(int first, int sections, int lanes)
        {
            var attributes = Attributes;
            Span<bool> keep = stackalloc bool[sections];
            keep[0] = keep[^1] = true;
            for (int s = 1; s < sections - 1; s++)
                keep[s] = !keep[s - 1] || !Between(first, s, lanes, attributes);
            int kept = 0;
            foreach (var (values, stride, _) in attributes)
            {
                int size = stride * lanes, at = first * stride, write = 0;
                for (int s = 0; s < sections; s++)
                {
                    if (!keep[s]) continue;
                    if (write != s)
                        for (int k = 0; k < size; k++) values[at + write * size + k] = values[at + s * size + k];
                    write++;
                }
                values.RemoveRange(at + write * size, values.Count - at - write * size);
                kept = write;
            }
            return kept;
        }

        /// <summary>Whether every value of section <paramref name="s"/> lies on the line between those of the sections
        /// before and after it.</summary>
        private bool Between(int first, int s, int lanes, (List<float> Values, int Stride, double Tolerance)[] attributes)
        {
            int a = first + (s - 1) * lanes, m = a + lanes, b = m + lanes;
            double alongA = _lanes[a * 2 + 1], span = _lanes[b * 2 + 1] - alongA;
            if (Math.Abs(span) < 1e-9) return false;
            double t = (_lanes[m * 2 + 1] - alongA) / span;
            foreach (var (values, stride, tolerance) in attributes)
                for (int l = 0; l < lanes; l++)
                    for (int k = 0; k < stride; k++)
                    {
                        float va = values[(a + l) * stride + k], vm = values[(m + l) * stride + k], vb = values[(b + l) * stride + k];
                        if (Math.Abs(vm - (va + (vb - va) * t)) > tolerance) return false;
                    }
            return true;
        }

        /// <summary>Triangles between consecutive sections of <paramref name="lanes"/> vertices each.</summary>
        private void Join(int start, int sections, int lanes)
        {
            for (int s = 0; s < sections - 1; s++)
                for (int l = 0; l < lanes - 1; l++)
                {
                    int v00 = start + s * lanes + l, v01 = v00 + 1, v10 = v00 + lanes, v11 = v10 + 1;
                    Triangle(v00, v10, v01);
                    Triangle(v01, v10, v11);
                }
        }

        /// <summary>One cross-section of a strip: centre, unit tangent along the curve, water half width, arc length,
        /// flow speed, white water, and how much of the water shows there.</summary>
        /// <summary>One cross-section of a strip: centre, unit tangent along the curve, water half width, arc length,
        /// flow speed, white water, how much of the water shows there, and how far it has settled to the level of a pond it
        /// runs into (<see cref="Still"/> of the way to <see cref="Level"/>). A section of a pond's cap turns its two halves
        /// <see cref="Turn"/> radians from straight across toward <see cref="Out"/> times the tangent, the way out past the
        /// end, with its water's edge on each side at <see cref="Shore"/> times the half width.</summary>
        private readonly record struct Cut(double X, double Z, double TX, double TZ, double Width, double Arc, double Speed,
            float Foam, double Dry, double Bend, double FromStart = double.MaxValue, double Still = 0, double Level = 0,
            double Turn = 0, int Out = 1, double ShorePlus = 1, double ShoreMinus = 1);

        private void Section(RiverCurve c, int i, double shift, int sign)
        {
            double tx = c.TX[i], tz = c.TZ[i];
            double cx = c.X[i] + shift, cz = c.Z[i];
            var (speed, foam) = Run(c, i, shift);
            double dry = Dry(c.StartsDry && c.StartPond == null, c.Arc[i]) * Dry(c.EndsDry && c.EndPond == null, c.Arc[^1] - c.Arc[i]);
            // A river along the foot of a cliff starts against the rocks past the far side of its fall; it softens in
            // there, its water quickly and its wider wet bank more gently, so its end never shows as a cut.
            double start = c.Fall is { AlongFoot: true } fall ? (fall.AtStart ? c.Arc[i] : c.Arc[^1] - c.Arc[i]) : double.MaxValue;
            // Where it widens into a pond the water settles to the pond's level; near a junction, to the junction's.
            double stillA = Still(c.StartPond, c.Arc[i]), stillB = Still(c.EndPond, c.Arc[^1] - c.Arc[i]);
            double still = Math.Max(stillA, stillB);
            var cut = new Cut(cx, cz, tx, tz, c.Width[i], c.Arc[i], speed, (float)foam, dry, SharedBend(c, i) * (1 - still), start);
            // Leading out from the foot of a wall to its spring, the river stands further out from the rocks than along the
            // foot, and its carve reaches them over the gap: its water widens on the wall's side to reach them too, as far
            // as the pond, whose own shore takes over.
            if (c.Foot is { } foot && i < c.OffFoot.Length && c.OffFoot[i] > 0)
            {
                double wider = 1 + c.OffFoot[i] * (1 - still) / c.Width[i];
                bool plus = -tz * foot.DirectionX + tx * foot.DirectionZ <= 0;
                cut = plus ? cut with { ShorePlus = wider } : cut with { ShoreMinus = wider };
            }
            var (settle, level) = still > 0 ? (still, PondLevel(c, atStart: stillA >= stillB, shift)) : JunctionLevel(c, cut);
            Lanes(c, cut with { Still = settle, Level = level }, shift, sign);
        }

        /// <summary>How fast the water runs at sample i, and how white it is. It runs faster and whiter down a slope, and
        /// slows to a standstill where it widens into a pond and toward each end of its curve, so neighbouring curves never
        /// disagree about the ripple drift, except at a junction, where it runs on and the curves' flows blend
        /// (<see cref="RiverJunction"/>).</summary>
        private (double Speed, double Foam) Run(RiverCurve c, int i, double shift)
        {
            double tx = c.TX[i], tz = c.TZ[i];
            double cx = c.X[i] + shift, cz = c.Z[i];
            // Slope along the exact tangent, so curves meeting at a node agree there.
            double slope = Math.Abs(field.HeightAt(cx + tx * SlopeSpan, cz + tz * SlopeSpan)
                - field.HeightAt(cx - tx * SlopeSpan, cz - tz * SlopeSpan)) / (2 * SlopeSpan);
            var rivers = field.Rivers;
            double fromStart = RiverJunction.Joins(rivers, c, atStart: true) ? double.MaxValue : c.Arc[i];
            double fromEnd = RiverJunction.Joins(rivers, c, atStart: false) ? double.MaxValue : c.Arc[^1] - c.Arc[i];
            double still = Math.Max(Still(c.StartPond, c.Arc[i]), Still(c.EndPond, c.Arc[^1] - c.Arc[i]));
            double speed = (0.5 + Math.Min(2 * slope, 1.5)) * SmoothStep(0, 0.3, Math.Min(fromStart, fromEnd));
            return (speed * (1 - still), SmoothStep(0.25, 0.7, slope) * (1 - still));
        }

        /// <summary>Signed curvature at sample i, eased near each end of the curve into the curvature at the node there that
        /// every curve meeting at it agrees on (<see cref="JointBend"/>). A curve's own estimate at its end looks only one
        /// way, so two curves meeting at a node would disagree; the bend sets how far the bank lanes on the inside reach,
        /// and their sections at the node would not line up.</summary>
        private double SharedBend(RiverCurve c, int i)
        {
            double bend = Bend(c, i);
            double fromStart = c.Arc[i], fromEnd = c.Arc[^1] - c.Arc[i];
            if (fromStart < JointEase) bend += (JointBend(c, atStart: true) - Bend(c, 0)) * SmoothStep(JointEase, 0, fromStart);
            if (fromEnd < JointEase) bend += (JointBend(c, atStart: false) - Bend(c, c.Count - 1)) * SmoothStep(JointEase, 0, fromEnd);
            return bend;
        }

        /// <summary>The curvature at the node at one end of a curve, as that curve signs it: the mean of the end estimates of
        /// every curve meeting there, each turned to this curve's sense (a curve that leaves the node the way this one
        /// arrives signs its bend the other way round).</summary>
        private double JointBend(RiverCurve c, bool atStart)
        {
            int node = atStart ? c.Link.A : c.Link.B, e = atStart ? 0 : c.Count - 1;
            var rivers = field.Rivers;
            double sum = 0;
            int count = 0;
            foreach (int l in rivers.Graph.LinksAt(node))
            {
                var other = rivers.Curves[l];
                int oe = other.Link.A == node ? 0 : other.Count - 1;
                double sense = c.TX[e] * other.TX[oe] + c.TZ[e] * other.TZ[oe] >= 0 ? 1 : -1;
                sum += sense * Bend(other, oe);
                count++;
            }
            return count == 0 ? Bend(c, e) : sum / count;
        }

        /// <summary>How far the water has stilled toward a pond at a distance along the curve from the end it lies at.</summary>
        private static double Still(RiverPond? pond, double fromEnd) =>
            pond is { } p ? SmoothStep(RiverNetwork.PondFlare * p.Radius, RiverNetwork.StillFrom * p.Radius, fromEnd) : 0;

        /// <summary>The level of a pond's water: the lowest ground on its shore, round its cap and along the reach where the
        /// river widens into it, so the still water meets the ground all round and never stands above it.</summary>
        public double PondLevel(RiverCurve c, bool atStart, double shift)
        {
            double shore = ShoreLevel(c, atStart, shift);
            // A pond downstream lies no higher than the river that runs into it.
            return atStart == (c.Downstream > 0) ? shore : Math.Min(shore, Run(c, shift)[atStart ? 0 : c.Count - 1]);
        }

        /// <summary>The lowest ground on the shore of the pond at one end of a curve, round its cap and along the reach
        /// where the river widens into it.</summary>
        private double ShoreLevel(RiverCurve c, bool atStart, double shift)
        {
            var pond = (atStart ? c.StartPond : c.EndPond)!;
            double level = double.MaxValue;
            for (int k = 0; k <= 2 * CapSections; k++)
            {
                var cut = CapCut(c, pond, atStart, shift, k, level: 0);
                foreach (int side in new[] { -1, 1 }) { var (x, z) = At(cut, side); level = Math.Min(level, lattice.Sample(x, z).Height); }
            }
            for (int i = 0; i < c.Count; i++)
            {
                double fromEnd = atStart ? c.Arc[i] : c.Arc[^1] - c.Arc[i];
                if (Still(pond, fromEnd) <= 0) continue;
                var cut = new Cut(c.X[i] + shift, c.Z[i], c.TX[i], c.TZ[i], c.Width[i], c.Arc[i], 0, 0, 1, 0);
                foreach (int side in new[] { -1, 1 }) { var (x, z) = At(cut, side); level = Math.Min(level, lattice.Sample(x, z).Height); }
            }
            return Math.Min(level, Ceiling(c, atStart ? c.Arc[0] : c.Arc[^1]));
        }

        /// <summary>The cap that closes a strip round the far shore of the pond it ends in: sections that all pass through the
        /// end of the curve and turn, a quarter turn on each side, from straight across to straight out past the end, so the
        /// two halves meet at the far shore. Its water is still and level with the pond's, and its shore lobes out by the
        /// pond's outline. Returns the number of sections, which come before the curve's own at its start.</summary>
        private int Cap(RiverCurve c, bool atStart, double shift, int sign)
        {
            var pond = (atStart ? c.StartPond : c.EndPond)!;
            double level = PondLevel(c, atStart, shift);
            for (int k = 1; k <= CapSections; k++)
                Lanes(c, CapCut(c, pond, atStart, shift, atStart ? CapSections + 1 - k : k, level), shift, sign);
            return CapSections;
        }

        /// <summary>Section <paramref name="k"/> (0 = straight across at the end, <see cref="CapSections"/> = out past it)
        /// of a pond's cap.</summary>
        private Cut CapCut(RiverCurve c, RiverPond pond, bool atStart, double shift, int k, double level)
        {
            int e = atStart ? 0 : c.Count - 1, outward = atStart ? -1 : 1;
            double tx = c.TX[e], tz = c.TZ[e], turn = Math.PI / 2 * k / CapSections;
            // The pond's outline, faded in from the river's own width at straight across.
            double Shore(int side)
            {
                double sx = -tz * side * Math.Cos(turn) + tx * outward * Math.Sin(turn);
                double sz = tx * side * Math.Cos(turn) + tz * outward * Math.Sin(turn);
                return 1 + (pond.RadiusAt(Math.Atan2(sz, sx)) / pond.Radius - 1) * Math.Sin(turn);
            }
            double arc = atStart ? c.Arc[0] - turn * pond.Radius : c.Arc[^1] + turn * pond.Radius;
            return new Cut(c.X[e] + shift, c.Z[e], tx, tz, c.Width[e], arc, 0, 0, 1, 0, Still: 1, Level: level, Turn: turn,
                Out: outward, ShorePlus: Shore(1), ShoreMinus: Shore(-1));
        }

        /// <summary>The sections a curve that feeds a fall runs on by past its end sample: straight along the fall, at
        /// the width it reaches the lip with, from the fall's corner up under the back of the ledge rock (see
        /// <see cref="WaterfallMesher.RiverRunsTo"/>), where the fall's tongue takes over on top. The corner can lie well
        /// behind the brink, and without this the ground between would show. Returns the number of sections added, which
        /// come before the curve's own when it feeds the fall at its start.</summary>
        private int RunOn(RiverCurve c, double shift, int sign)
        {
            var fall = c.Feeds!;
            var ledge = field.LedgeOf(fall);
            bool atStart = c.FeedsAtStart;
            int e = atStart ? 0 : c.Count - 1;
            double dx = ledge.DirectionX, dz = ledge.DirectionZ;
            // The ledge is in the frame of the fall's own curve, which may lie a period away from this one's.
            double along = (c.X[e] - field.Snapshot.Nearest(ledge.X, c.X[e])) * dx + (c.Z[e] - ledge.Z) * dz;
            double length = WaterfallMesher.RiverRunsTo(ledge) - along;
            if (length <= 0) return 0;
            int n = Math.Max(1, (int)Math.Ceiling(length / RiverNetwork.SampleStep));
            // The strip's tangent keeps the curve's orientation, so its lanes line up with the curve's.
            double orient = c.TX[e] * dx + c.TZ[e] * dz >= 0 ? 1 : -1;
            for (int k = 1; k <= n; k++)
            {
                // Before the curve's own sections, the furthest comes first.
                int step = atStart ? n + 1 - k : k;
                double s = length * step / n;
                double arc = atStart ? c.Arc[0] - s : c.Arc[^1] + s;
                Lanes(c, new Cut(c.X[e] + dx * s + shift, c.Z[e] + dz * s, dx * orient, dz * orient, c.Width[e], arc, 0, 0, 1, 0),
                    shift, sign);
            }
            return n;
        }

        private void Lanes(RiverCurve c, Cut cut, double shift, int sign)
        {
            double tx = cut.TX, tz = cut.TZ, cx = cut.X, cz = cut.Z;
            double fx = tx * sign * cut.Speed, fz = tz * sign * cut.Speed;
            // Water is level across: every water lane lies at the ground of the lower waterline, and where the ground
            // rises above that level (towards the higher bank, or the foot of a wall) it hides the water, so the shore
            // follows the ground instead of the water tilting up onto it. Nor does it rise over the level the network lays
            // along the river (RiverCurve.Water), which never climbs downstream: where the drawn ground at both waterlines
            // stands a little higher, the water stays flat and the ground there is its shore.
            double water = Math.Min(Math.Min(lattice.Sample(At(cut, -1).X, At(cut, -1).Z).Height, lattice.Sample(At(cut, 1).X, At(cut, 1).Z).Height),
                Math.Min(Ceiling(c, cut.Arc), RunAt(c, cut.Arc, shift)));
            water += (cut.Level - water) * cut.Still;
            // A river along the foot of a cliff runs its inner half under the wall. Its bank lanes on that side keep to the
            // water's level, so they slip under the face and the rocks instead of climbing onto the brink, and so do its
            // outer ones where they would climb a cliff rather than a bank.
            // Where it stills into a spring its banks follow the ground like a pond's, all round, except where they would
            // climb a cliff: the pond lies against the wall's columns, and a bank drawn up the face would hang in front of
            // them.
            bool spring = cut.Still > 0 && (c.StartPond is { Spring: true } || c.EndPond is { Spring: true });
            double wallSide = c.Foot is { } foot && !spring ? (-tz * foot.DirectionX + tx * foot.DirectionZ > 0 ? -1 : 1) : 0;
            // A river that feeds a fall keeps its water up to the ledge's brim over its last reach (see FallLedge.Brim).
            // How far the water follows the ground it runs over onto a fall (see LatticeProud): wholly at the brink.
            double brink = 0;
            if (c.Feeds is { } fed)
            {
                var ledge = field.LedgeOf(fed);
                double behind = -((cx - field.Snapshot.Nearest(ledge.X, cx)) * ledge.DirectionX + (cz - ledge.Z) * ledge.DirectionZ);
                // Full from BrimReach behind the brink on, easing in over the reach before, so the water never steps.
                brink = 1 - SmoothStep(FallLedge.BrimReach, FallLedge.BrimReach + BrimEase, behind);
                water = Math.Max(water, ledge.Brim - BrimEase * (1 - brink));
            }
            foreach (float across in LanesAcross)
            {
                var (x, z) = At(cut, across);
                var (y, nx, ny, nz) = lattice.Sample(x, z);
                double ground = y;
                bool wet = Math.Abs(across) <= 1;
                bool level = wet || (wallSide != 0
                    ? across * wallSide > 0 ? y > water : y > water + LiftedLane && Climbs(x, z)
                    : spring && y > water + LiftedLane && Climbs(x, z));
                // The water lies flat at its level all the way to its waterlines, as still water does, never riding up onto
                // the ground; where the lattice only stands proud of it, it is drawn over that ground (Shore). Only running
                // onto a fall does it lie on the ground.
                bool proud = wet && y > water && y - water <= LatticeProud;
                double shore = 0;
                if (level)
                {
                    double over = proud ? y - water : 0;
                    (y, nx, ny, nz) = (water + over * brink, 0, 1, 0);
                    shore = over * (1 - brink);
                }
                // Bank lanes keep the ground's shading, turning up towards the water, and lean toward it on the steep wall
                // just above the waterline, so the light picks out the channel's sides.
                double flat = Math.Clamp((1.5 - Math.Abs(across)) / 0.85, 0, 1);
                nx *= 1 - flat; nz *= 1 - flat; ny += (1 - ny) * flat;
                if (!level)
                {
                    // Toward the water: back across the section, to the centre line or the middle of a pond.
                    var (ix, iz) = Inward(cut, x, z);
                    double lean = Lean(across);
                    nx += ix * lean; nz += iz * lean;
                }
                double shows = cut.Dry * SmoothStep(0, wet ? FootWaterIn : FootBankIn, cut.FromStart);
                Vertex(x, y, z, nx, ny, nz, across, cut.Arc, fx, fz, shows, cut.Foam, Math.Abs(across) <= 1.5 ? Rock(x, z) : 0,
                    wet ? Math.Max(0, water - ground) : 0, shore);
            }
        }

        /// <summary>The level of the water at each sample of a curve as it is drawn: its <see cref="Walk"/>, with each end
        /// where just one other plain river meets it (see <see cref="Beside"/>) brought down to that river's level there,
        /// so the two strips end in one section at one level instead of a step across the water. Away from the node each
        /// keeps its own level: carrying the lower one on down the course would let one low bank drain every river below
        /// it.</summary>
        private double[] Run(RiverCurve c, double shift) => Cached(_runs, c, shift, levels =>
        {
            Array.Copy(Walk(c, shift), levels, c.Count);
            foreach (bool atA in new[] { true, false })
                if (Beside(c, atA, shift) is var (other, end, otherShift))
                {
                    int own = atA ? 0 : c.Count - 1;
                    levels[own] = Math.Min(levels[own], Walk(other, otherShift)[end]);
                }
        });

        /// <summary>The level of the water at each sample of a curve on its own, walking down it from its upstream end:
        /// each section's own level (see <see cref="Own"/>), and never above the level upstream of it, from the pond it
        /// rises in if it has one. The drawn ground at the waterlines wanders by a few thousandths from section to
        /// section, and the water would rise and fall with it.</summary>
        private double[] Walk(RiverCurve c, double shift) => Cached(_walks, c, shift, levels =>
        {
            bool down = c.Downstream > 0;
            double level = (down ? c.StartPond : c.EndPond) != null ? ShoreLevel(c, atStart: down, shift) : double.PositiveInfinity;
            var joints = Joints(c, shift);
            for (int j = 0; j < c.Count; j++)
            {
                int i = down ? j : c.Count - 1 - j;
                levels[i] = level = Math.Min(level, Own(c, i, shift, joints));
            }
        });

        /// <summary>Levels down a curve in a frame, worked out once.</summary>
        private static double[] Cached(Dictionary<RiverCurve, List<(double Shift, double[] Levels)>> cache, RiverCurve c,
            double shift, Action<double[]> fill)
        {
            if (!cache.TryGetValue(c, out var known)) cache[c] = known = [];
            foreach (var (s, l) in known)
                if (s == shift) return l;
            var levels = new double[c.Count];
            fill(levels);
            known.Add((shift, levels));
            return levels;
        }

        /// <summary>The other river at one end of a curve, where just the two meet in a plain bend of the course: no fall,
        /// ledge, pond or junction at that node. Gives its sample at the node and the frame that brings it beside the
        /// curve.</summary>
        private (RiverCurve Curve, int End, double Shift)? Beside(RiverCurve c, bool atA, double shift)
        {
            var rivers = field.Rivers;
            int node = atA ? c.Link.A : c.Link.B, own = atA ? 0 : c.Count - 1;
            var links = rivers.Graph.LinksAt(node);
            if (links.Count != 2 || rivers.Graph.IsOpen(node) || Ends(c, atA)) return null;
            var other = rivers.Curves[links[0]] is var first && ReferenceEquals(first, c) ? rivers.Curves[links[1]] : first;
            bool atStart = other.Link.A == node;
            if (ReferenceEquals(other, c) || Ends(other, atStart)) return null;
            int end = atStart ? 0 : other.Count - 1;
            return (other, end, shift + field.Snapshot.Nearest(other.X[end], c.X[own]) - other.X[end]);
        }

        /// <summary>Whether something other than the plain river stands at one end of a curve: a fall, the ledge it feeds,
        /// or a pond.</summary>
        private static bool Ends(RiverCurve c, bool atStart) =>
            c.Fall is { } fall && fall.AtStart == atStart || c.Feeds != null && c.FeedsAtStart == atStart
            || (atStart ? c.StartPond : c.EndPond) != null;

        /// <summary>The junctions at the ends of a curve, as <see cref="Strip"/> gathers them.</summary>
        private List<(bool AtStart, RiverJunction Junction)> Joints(RiverCurve c, double shift)
        {
            if (ReferenceEquals(c, _curve)) return _joints;
            var joints = new List<(bool AtStart, RiverJunction Junction)>();
            foreach (bool atStart in new[] { true, false })
                if (RiverJunction.Joins(field.Rivers, c, atStart)) joints.Add((atStart, Junction(c, atStart, shift)));
            return joints;
        }

        /// <summary>A section's own level: the ground of its lower waterline, no higher than <see cref="Ceiling"/>,
        /// leaving out a waterline that lies in another river's water at one of the junctions.</summary>
        private double Own(RiverCurve c, int i, double shift, List<(bool AtStart, RiverJunction Junction)> joints)
        {
            var cut = new Cut(c.X[i] + shift, c.Z[i], c.TX[i], c.TZ[i], c.Width[i], c.Arc[i], 0, 0, 1, 0);
            double own = Ceiling(c, c.Arc[i]);
            foreach (int side in new[] { -1, 1 })
            {
                var (x, z) = At(cut, side);
                if (!joints.Any(j => j.Junction.InOtherWater(c, x, z))) own = Math.Min(own, lattice.Sample(x, z).Height);
            }
            return own;
        }

        /// <summary>The drawn level of the water at arc length <paramref name="arc"/> along a curve (see <see cref="Run"/>),
        /// between its samples.</summary>
        private double RunAt(RiverCurve c, double arc, double shift)
        {
            var levels = Run(c, shift);
            int i = Array.BinarySearch(c.Arc, arc);
            if (i >= 0) return levels[i];
            i = ~i;
            if (i == 0) return levels[0];
            if (i >= c.Count) return levels[^1];
            double t = (arc - c.Arc[i - 1]) / (c.Arc[i] - c.Arc[i - 1]);
            return levels[i - 1] + (levels[i] - levels[i - 1]) * t;
        }

        /// <summary>The highest the water may be drawn at arc length <paramref name="arc"/> along a curve: the level the
        /// network lays there, which never climbs downstream, and <see cref="WaterSlack"/> over it.</summary>
        private static double Ceiling(RiverCurve c, double arc) => c.WaterAt(arc) + WaterSlack;

        /// <summary>Whether drawn cliff lift stands at a point: more than <see cref="LiftedLane"/> of it, once the rivers have
        /// taken away what they take.</summary>
        public bool Climbs(double x, double z) => field.Rivers.Lifted(x, z, field.CliffLiftAt(x, z)) > LiftedLane;

        /// <summary>How far a bank normal leans toward the water at a lane: none on the water or at the outer edge of the
        /// band, where the strip meets the ground, rising and falling slowly over the bank between. A lean that peaks on
        /// the narrow lanes just above the waterline shades them as a thin line along the bank.</summary>
        private static double Lean(double across)
        {
            double a = Math.Abs(across);
            return BankLean * SmoothStep(1, 1.9, a) * (1 - SmoothStep(1.9, BankExtent, a));
        }

        /// <summary>How much of the strip shows at a distance along the curve from one of its ends: all of it at a joint or a
        /// pond, fading in from a dead end that runs on out of sight.</summary>
        private static double Dry(bool tapers, double fromEnd) => tapers ? SmoothStep(0, 0.35, fromEnd) : 1;

        /// <summary>The point at lane <paramref name="across"/> of a section: water half widths out to the waterline, bank
        /// widths beyond (see <see cref="BankUnit"/>). Lanes on the inside of a bend stop short of its centre of curvature,
        /// so the strip never folds: the water stops at the limit, and the bank eases toward it without reaching it, so its
        /// lanes stay apart and the bed shades smoothly across them. A cap section's halves turn out past the end of the
        /// curve.</summary>
        private (double X, double Z) At(Cut cut, double across)
        {
            double a = Math.Abs(across), side = Math.Sign(across);
            double width = cut.Width * (side > 0 ? cut.ShorePlus : cut.ShoreMinus);
            double limit = cut.Bend * side > 0 ? 0.85 / Math.Abs(cut.Bend) : double.PositiveInfinity;
            double water = Math.Min(Math.Min(a, 1) * width, limit);
            double bank = Math.Max(0, a - 1) * BankUnit(cut.Width, field.Tuning), room = limit - water;
            double reach = water + (double.IsPositiveInfinity(room) ? bank : room * Math.Tanh(bank / Math.Max(room, 1e-9)));
            double dx = -cut.TZ * side * Math.Cos(cut.Turn) + cut.TX * cut.Out * Math.Sin(cut.Turn);
            double dz = cut.TX * side * Math.Cos(cut.Turn) + cut.TZ * cut.Out * Math.Sin(cut.Turn);
            return (cut.X + dx * reach, cut.Z + dz * reach);
        }

        /// <summary>The way a bank point at (x, z) leans toward the water: back to the section's centre (cx, cz), or near a
        /// seam at a junction toward the nearest water of all the rivers there, the same way for the strips on both sides.</summary>
        private (double X, double Z) Inward(Cut cut, double x, double z)
        {
            var (ix, iz) = Normalize(cut.X - x, cut.Z - z);
            if (Joined(x, z) is not { } joint) return (ix, iz);
            return Normalize(ix + (joint.InX - ix) * joint.Ease, iz + (joint.InZ - iz) * joint.Ease);
        }

        private static (double X, double Z) Normalize(double x, double z)
        {
            double n = Math.Sqrt(x * x + z * z);
            return n < 1e-12 ? (0, 0) : (x / n, z / n);
        }

        private void Vertex(double x, double y, double z, double nx, double ny, double nz, double across, double along,
            double fx, double fz, double fade, double foam, double rock, double depth, double shore)
        {
            // Near a seam at a junction the strip draws the junction's lane, flow, white water and water level, which its
            // neighbour draws on the other side.
            double claim = RiverJunction.Unclaimed;
            bool wet = Math.Abs(across) <= 1;
            if (Joined(x, z) is { } joint)
            {
                across = Math.CopySign(Math.Abs(across) + (joint.Across - Math.Abs(across)) * joint.Ease, across);
                // Its own water takes the junction's level, and so does its bank where that lies in a neighbour's water, so
                // both strips draw the water on a seam at one height.
                if (wet || Math.Abs(across) <= 1)
                {
                    double lift = (joint.Level - y) * joint.Ease;
                    y += lift;
                    depth = Math.Max(0, depth + lift);
                }
                fx += (joint.FlowX - fx) * joint.Ease;
                fz += (joint.FlowZ - fz) * joint.Ease;
                foam += (joint.Foam - foam) * joint.Ease;
                claim = joint.Claim;
            }
            double n = Math.Sqrt(nx * nx + ny * ny + nz * nz);
            _positions.AddRange([(float)x, (float)y, (float)z]);
            _normals.AddRange([(float)(nx / n), (float)(ny / n), (float)(nz / n)]);
            _lanes.AddRange([(float)across, (float)along]);
            _flow.AddRange([(float)fx, (float)fz]);
            _info.AddRange([(float)fade, (float)foam]);
            _rock.Add((float)rock);
            _depth.Add((float)depth);
            _channel.Add((float)field.Rivers.Channel(x, z));
            _claim.Add((float)claim);
            _shore.Add((float)shore);
            // Away from open water no sea lies anywhere near; the height lookup is spared there.
            _seaFloor.Add(field.WaterShare(x, z) > 0 ? (float)field.SeaFloorAt(x, z) : InlandSeaFloor);
        }

        /// <summary>The say of the junction nearest to being contested at a point of the strip being built, or null where
        /// its curve meets no junction.</summary>
        private RiverJunction.Blend? Joined(double x, double z)
        {
            if (_joints.Count == 0) return null;
            // A bank vertex asks twice, for its lean and for the rest.
            if (_joined is { } last && last.X == x && last.Z == z) return last.Blend;
            RiverJunction.Blend? best = null;
            foreach (var (_, junction) in _joints)
                if (junction.At(_curve!, x, z) is var blend && (best == null || blend.Claim < best.Value.Claim)) best = blend;
            _joined = (x, z, best);
            return best;
        }

        /// <summary>How hard the water at (x, z) runs against a cliff wall's rock column: 1 at the side of the nearest column,
        /// falling to 0 <see cref="RockFoam"/> out from it.</summary>
        private double Rock(double x, double z)
        {
            // Only columns within the foam's reach of the point count; they lie in a window of the x-sorted list.
            double reach = _rockReach, gap = RockFoam;
            int i = FirstAtOrAfter(x - reach);
            for (; i < rocks.Length && rocks[i].X <= x + reach; i++)
            {
                double dx = rocks[i].X - x, dz = rocks[i].Z - z;
                if (Math.Abs(dz) > reach) continue;
                gap = Math.Min(gap, Math.Sqrt(dx * dx + dz * dz) - rocks[i].Radius);
            }
            return 1 - SmoothStep(0, RockFoam, gap);
        }

        private int FirstAtOrAfter(double x)
        {
            int lo = 0, hi = rocks.Length;
            while (lo < hi)
            {
                int mid = (lo + hi) >> 1;
                if (rocks[mid].X < x) lo = mid + 1; else hi = mid;
            }
            return lo;
        }

        /// <summary>Signed curvature at sample i: positive when the curve turns toward its +across side (-tz, tx).</summary>
        private static double Bend(RiverCurve c, int i)
        {
            int prev = Math.Max(0, i - 1), next = Math.Min(c.Count - 1, i + 1);
            double ds = c.Arc[next] - c.Arc[prev];
            if (ds <= 1e-9) return 0;
            return ((c.TX[next] - c.TX[prev]) * -c.TZ[i] + (c.TZ[next] - c.TZ[prev]) * c.TX[i]) / ds;
        }

        /// <summary>Wind every triangle counter-clockwise seen from above, like the chunk meshes.</summary>
        private void Triangle(int a, int b, int c)
        {
            double ax = _positions[a * 3], az = _positions[a * 3 + 2];
            double ux = _positions[b * 3] - ax, uz = _positions[b * 3 + 2] - az;
            double vx = _positions[c * 3] - ax, vz = _positions[c * 3 + 2] - az;
            bool up = uz * vx - ux * vz > 0;
            Indices.AddRange(up ? [a, b, c] : [a, c, b]);
        }

        public RiverMeshData ToData() =>
            new([.. _positions], [.. _normals], [.. _lanes], [.. _flow], [.. _info], [.. _rock], [.. _depth], [.. _channel],
                [.. _claim], [.. _seaFloor], [.. _shore], [.. Indices]);
    }

    private static double SmoothStep(double edge0, double edge1, double x)
    {
        double t = Math.Clamp((x - edge0) / (edge1 - edge0), 0, 1);
        return t * t * (3 - 2 * t);
    }
}
