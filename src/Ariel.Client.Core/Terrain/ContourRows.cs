using System.Numerics;
using System.Runtime.InteropServices;

namespace Ariel.Client.Terrain;

/// <summary>
/// Lays out a crop that may bend (<see cref="CropRows.Bends"/>) on a tile that roads run through, engine-free. Its rows are
/// contours of the distance to the tile's roads, so they follow every swerve and corner and stay evenly spaced without
/// ever crossing. A row of a joined crop is a chain of joints exactly one step apart with a cell on each link, so the
/// wires and posts of neighbouring cells meet; plants that stand by themselves are spaced along the same contours. Several distances for the first row are tried on each piece of ground, and the one that holds
/// the most cells, up to <see cref="CropRows.Most"/>, wins. A piece where bending costs too many cells gets the straight
/// rows of <see cref="RoadsideRows"/>.
/// <para>
/// The working storage is kept between calls, so one planner lays out one tile at a time.
/// </para>
/// </summary>
public sealed class ContourRows
{
    /// <summary>The distances tried for the first row, evenly over one spacing, and the places a row may begin, over one
    /// step.</summary>
    private const int Shifts = 8, Starts = 4;
    /// <summary>The most a row turns at a joint (radians): the post hides a kink this small, and a sharper one ends it.</summary>
    public const float MostBend = 0.45f;
    private static readonly float LeastDot = MathF.Cos(MostBend);
    /// <summary>A cell that goes less than this far across the screen, for its length, counts as upright.</summary>
    private const float Upright = 0.25f;
    /// <summary>The fewest cells a row is worth.</summary>
    private const int ShortestRow = 2;
    /// <summary>Rows are set this much closer than on an open tile, as straight ones are beside a road.</summary>
    private const float Closer = 0.88f;
    /// <summary>The same share of half the gap a straight row needs clear either side.</summary>
    private const float RowShare = 0.4f;
    /// <summary>And of half its cell for a plant that stands by itself, every way.</summary>
    private const float PlantShare = 0.65f;
    /// <summary>A plant's place is looked for this often along a contour.</summary>
    private const float Pace = 0.01f;
    /// <summary>Two rows come no nearer each other than this share of the gap, where a contour folds back on itself.</summary>
    private const float Apart = 0.75f;
    /// <summary>Bent rows are kept while they hold this share of the cells straight ones would.</summary>
    private const float Worthwhile = 0.85f;
    /// <summary>The raster the contours are read from.</summary>
    private const float Grain = 0.04f;
    private const int Half = 27, Side = 2 * Half + 1, Edges = 2 * Side * Side;

    /// <summary>A chain of joints in a list of them, and what its cells' looks are drawn from.</summary>
    private readonly record struct Chain(int Piece, int First, int Joints, uint Seed, int Ordinal);

    /// <summary>A cell already set, ready to be measured against.</summary>
    private readonly record struct Link(Vector2 From, Vector2 Way, float LengthSquared, Vector2 Least, Vector2 Most)
    {
        public static Link Of(Vector2 from, Vector2 to) =>
            new(from, to - from, Math.Max((to - from).LengthSquared(), 1e-9f), Vector2.Min(from, to), Vector2.Max(from, to));
    }

    // The distance to the roads at each place of the raster, and the least and most of each square's four corners.
    private readonly float[] _far = new float[Side * Side], _low = new float[Side * Side], _high = new float[Side * Side];
    // Contour tracing, by raster edge. A mark says which contour level an entry belongs to, so nothing is cleared.
    private readonly int[] _marked = new int[Edges], _walked = new int[Edges];
    private readonly (int A, int B)[] _next = new (int, int)[Edges];
    private readonly Vector2[] _points = new Vector2[Edges];
    private readonly List<int> _keys = new();
    private readonly List<List<Vector2>> _contours = new();
    private int _mark;
    private readonly List<Link> _links = new();
    // The joints of every chain of every shift; the chains of the start being tried and of the best one so far; those of
    // the current shift; and the best of each piece.
    private readonly List<Vector2> _joints = new();
    private List<Chain> _trial = new(), _kept = new();
    private readonly List<Chain> _shifted = new();
    private readonly List<List<Chain>> _best = new();
    private readonly List<float> _score = new();

    /// <summary>The cells of a crop on the free ground of a tile whose roads are <paramref name="roads"/>.</summary>
    public IReadOnlyList<CropCell> Cells(TileGround ground, RouteTilePlan roads, CropRows rows, uint seed)
    {
        float gap = rows.Gap * Closer, step = rows.Joined ? rows.Step : rows.Step * Closer;
        float side = rows.Joined ? gap / 2 * RowShare : Math.Min(gap, step) / 2 * PlantShare;
        var (nearest, furthest) = Measure(ground, roads);
        for (int piece = 0; piece < ground.Pieces; piece++)
        {
            if (piece == _best.Count)
            {
                _best.Add(new List<Chain>());
                _score.Add(0);
            }
            _best[piece].Clear();
            _score[piece] = -1;
        }

        _joints.Clear();
        Span<int> ordinals = stackalloc int[sbyte.MaxValue + 1];
        for (int shift = 0; shift < Shifts; shift++)
        {
            _shifted.Clear();
            _links.Clear();
            ordinals.Clear();
            int row = 0;
            for (float level = nearest + side + gap * shift / Shifts; level <= furthest; level += gap, row++)
            {
                int contours = Contours(ground.Centre, level);
                for (int i = 0; i < contours; i++)
                    Plant(ground, _contours[i], rows.Joined, step, side, gap, unchecked(seed + (uint)(row * 31)), ordinals);
            }
            for (int piece = 0; piece < ground.Pieces; piece++)
            {
                float worth = Worth(piece, rows);
                if (worth <= _score[piece]) continue;
                _score[piece] = worth;
                _best[piece].Clear();
                foreach (var chain in _shifted)
                    if (chain.Piece == piece) _best[piece].Add(chain);
            }
        }

        var straight = RoadsideRows.Cells(ground, rows, seed);
        var plain = new List<List<CropCell>>[ground.Pieces];
        for (int first = 0, end = 0; first < straight.Count; first = end)
        {
            while (!straight[end++].Closes) { }
            var run = new List<CropCell>(end - first);
            for (int i = first; i < end; i++) run.Add(straight[i]);
            (plain[ground.PieceAt(run[0].Centre)] ??= new()).Add(run);
        }
        var found = new List<List<CropCell>>();
        for (int piece = 0; piece < ground.Pieces; piece++)
        {
            int bent = 0, flat = 0;
            foreach (var chain in _best[piece]) bent += chain.Joints - 1;
            if (plain[piece] != null)
                foreach (var run in plain[piece]) flat += run.Count;
            if (bent > 0 && Capped(bent, rows) >= Worthwhile * Capped(flat, rows))
                foreach (var chain in _best[piece]) found.Add(CellsOf(chain));
            else if (plain[piece] != null) found.AddRange(plain[piece]);
        }
        if (rows.Most > 0) Trim(found, rows.Most);
        int count = 0;
        foreach (var run in found) count += run.Count;
        var cells = new CropCell[count];
        int at = 0;
        foreach (var run in found)
        {
            run.CopyTo(cells, at);
            at += run.Count;
        }
        return cells;
    }

    /// <summary>Fills the raster with the distance to the roads, and returns the least and most on free ground.</summary>
    private (float Nearest, float Furthest) Measure(TileGround ground, RouteTilePlan roads)
    {
        var lines = new Vector2[Math.Max(1, roads.Paths.Count)][];
        // A road that leads nowhere is a round piece of road.
        if (roads.Paths.Count == 0) lines[0] = [roads.Centre, roads.Centre];
        for (int i = 0; i < roads.Paths.Count; i++)
        {
            var samples = roads.Paths[i].Samples;
            var line = lines[i] = new Vector2[samples.Count];
            for (int s = 0; s < line.Length; s++) line[s] = samples[s].Position;
        }
        float nearest = float.MaxValue, furthest = 0;
        for (int i = 0; i < _far.Length; i++)
        {
            var p = ground.Centre + new Vector2(i % Side - Half, i / Side - Half) * Grain;
            float d = float.MaxValue;
            foreach (var line in lines) d = Math.Min(d, RouteJunction.DistanceSquared(line, p));
            _far[i] = d = MathF.Sqrt(d);
            if (ground.PieceAt(p) < 0) continue;
            (nearest, furthest) = (Math.Min(nearest, d), Math.Max(furthest, d));
        }
        for (int y = 0; y < Side - 1; y++)
            for (int x = 0; x < Side - 1; x++)
            {
                int at = y * Side + x;
                float a = _far[at], b = _far[at + 1], c = _far[at + Side], e = _far[at + Side + 1];
                _low[at] = Math.Min(Math.Min(a, b), Math.Min(c, e));
                _high[at] = Math.Max(Math.Max(a, b), Math.Max(c, e));
            }
        return (nearest, furthest);
    }

    private static float Capped(int cells, CropRows rows) => rows.Most > 0 ? Math.Min(cells, rows.Most) : cells;

    /// <summary>How good the current shift is for one piece: its cells up to the most wanted, then long rows that face the
    /// camera.</summary>
    private float Worth(int piece, CropRows rows)
    {
        int cells = 0, runs = 0;
        float facing = 0;
        foreach (var chain in _shifted)
        {
            if (chain.Piece != piece) continue;
            runs++;
            cells += chain.Joints - 1;
            for (int i = 1; i < chain.Joints; i++)
                facing += Math.Abs(Vector2.Normalize(_joints[chain.First + i] - _joints[chain.First + i - 1]).X);
        }
        return cells == 0 ? 0 : Capped(cells, rows) + 0.6f * facing / cells - 0.15f * runs;
    }

    private List<CropCell> CellsOf(Chain chain)
    {
        var run = new List<CropCell>(chain.Joints - 1);
        for (int i = 1; i < chain.Joints; i++)
        {
            var (from, to) = (_joints[chain.First + i - 1], _joints[chain.First + i]);
            run.Add(new CropCell((from + to) / 2, Vector2.Normalize(to - from), i == chain.Joints - 1,
                Hash32.Mix(chain.Seed ^ (unchecked((uint)(chain.Ordinal * 977 + i)) * 0x85EBCA6Bu))));
        }
        return run;
    }

    /// <summary>Takes cells off row ends, shortest rows first, until no more than <paramref name="most"/> are left.</summary>
    private static void Trim(List<List<CropCell>> runs, int most)
    {
        int extra = runs.Sum(r => r.Count) - most;
        foreach (var run in runs.OrderBy(r => r.Count).ToArray())
        {
            if (extra <= 0) return;
            if (run.Count <= extra || run.Count - extra < ShortestRow)
            {
                runs.Remove(run);
                extra -= run.Count;
                continue;
            }
            run.RemoveRange(run.Count - extra, extra);
            run[^1] = run[^1] with { Closes = true };
            extra = 0;
        }
    }

    /// <summary>Sets the rows of one contour, added to the current shift: a chain of joints a step apart along every stretch
    /// of it that has room, or a plant wherever there is room for one.</summary>
    private void Plant(TileGround ground, List<Vector2> contour, bool joined, float step, float side, float gap, uint seed,
        Span<int> ordinals)
    {
        // What is left over at a row's two ends is shared between them: try starting a little way in, too.
        int most = 0;
        _kept.Clear();
        for (int start = 0; start < Starts; start++)
        {
            int from = _joints.Count;
            _trial.Clear();
            float skip = step * start / Starts;
            int cells = joined ? Chains(ground, contour, step, side, gap, skip) : Stands(ground, contour, step, side, gap, skip);
            if (cells > most)
            {
                (_trial, _kept) = (_kept, _trial);
                most = cells;
            }
            else _joints.RemoveRange(from, _joints.Count - from);
        }
        foreach (var chain in _kept)
        {
            var joints = CollectionsMarshal.AsSpan(_joints).Slice(chain.First, chain.Joints);
            // The whole row runs rightward, so its fruit hangs toward the camera. Its most level link says which way
            // that is: the others agree or are all but upright.
            float level = 0;
            for (int i = 1; i < joints.Length; i++)
                if (MathF.Abs(joints[i].X - joints[i - 1].X) > MathF.Abs(level)) level = joints[i].X - joints[i - 1].X;
            if (level < 0) joints.Reverse();
            _shifted.Add(chain with { Seed = seed, Ordinal = ordinals[chain.Piece]++ });
            if (joined)
                for (int i = 1; i < joints.Length; i++) _links.Add(Link.Of(joints[i - 1], joints[i]));
            else
            {
                var stem = (joints[0] + joints[1]) / 2;
                _links.Add(Link.Of(stem, stem));
            }
        }
    }

    /// <summary>Puts into the trial the plants that fit on a contour from <paramref name="skip"/> along, a step apart or
    /// more, and returns how many there are. Each is kept as a chain of one cell about it, lying along the contour.</summary>
    private int Stands(TileGround ground, List<Vector2> contour, float step, float side, float gap, float skip)
    {
        float length = 0;
        for (int i = 1; i < contour.Count; i++) length += Vector2.Distance(contour[i - 1], contour[i]);
        float clear = Math.Min(gap, step) * Apart, squared = step * step;
        int cells = 0, segment = 1, set = _links.Count;
        float passed = 0;
        Vector2? last = null;
        for (float at = skip; at <= length; at += Pace)
        {
            float span;
            while (passed + (span = Vector2.Distance(contour[segment - 1], contour[segment])) < at && segment < contour.Count - 1)
            {
                passed += span;
                segment++;
            }
            var p = Vector2.Lerp(contour[segment - 1], contour[segment], span > 0 ? Math.Min(1, (at - passed) / span) : 0);
            if (last is { } before && Vector2.DistanceSquared(before, p) < squared) continue;
            int piece = Clearing(ground, p, side);
            if (piece < 0 || Crowds(p, p, clear, false)) continue;
            // The contour's own steps are too short to tell its direction by.
            var way = contour[Math.Min(segment + 2, contour.Count - 1)] - contour[Math.Max(segment - 3, 0)];
            var half = (way.LengthSquared() > 0 ? Vector2.Normalize(way) : Vector2.UnitX) * (step / 2);
            _trial.Add(new Chain(piece, _joints.Count, 2, 0, 0));
            _joints.Add(p - half);
            _joints.Add(p + half);
            // A contour may come round to where it began.
            _links.Add(Link.Of(p, p));
            last = p;
            cells++;
        }
        _links.RemoveRange(set, _links.Count - set);
        return cells;
    }

    /// <summary>The piece that all the ground a plant needs about a point lies on, or -1.</summary>
    private static int Clearing(TileGround ground, Vector2 p, float side)
    {
        int piece = ground.PieceAt(p);
        if (piece < 0) return -1;
        bool Free(float x, float y) => ground.PieceAt(p + new Vector2(x, y)) == piece;
        float slant = side * 0.7072f;
        return Free(side, 0) && Free(-side, 0) && Free(0, side) && Free(0, -side)
            && Free(slant, slant) && Free(slant, -slant) && Free(-slant, slant) && Free(-slant, -slant) ? piece : -1;
    }

    /// <summary>Puts into the trial the chains of joints a step apart that fit on a contour, walking it from
    /// <paramref name="skip"/> along, and returns how many cells they hold.</summary>
    private int Chains(TileGround ground, List<Vector2> contour, float step, float side, float gap, float skip)
    {
        // The row being built is the joints from here to the end of the list.
        int first = _joints.Count, piece = -1, segment = 1, cells = 0;
        float walked = 0;
        var joint = contour[0];
        // How this row has run so far across the screen: -1 left, 1 right, 0 straight up or down.
        int heading = 0, set = _links.Count;
        while (segment < contour.Count && walked < skip)
        {
            float left = Vector2.Distance(joint, contour[segment]);
            if (walked + left > skip) joint += (contour[segment] - joint) * ((skip - walked) / left);
            else joint = contour[segment++];
            walked = Math.Min(skip, walked + left);
        }

        void End()
        {
            int joints = _joints.Count - first;
            if (joints > ShortestRow)
            {
                _trial.Add(new Chain(piece, first, joints, 0, 0));
                cells += joints - 1;
                // The next row of this contour keeps clear of this one, so they never share a post.
                for (int i = first + 1; i < _joints.Count; i++) _links.Add(Link.Of(_joints[i - 1], _joints[i]));
                first = _joints.Count;
            }
            else if (joints > 0) _joints.RemoveRange(first, joints);
            heading = 0;
        }

        float squared = step * step;
        while (segment < contour.Count)
        {
            // The next point of the contour a step from the joint.
            int i = segment;
            var from = joint;
            while (i < contour.Count && Vector2.DistanceSquared(joint, contour[i]) < squared) from = contour[i++];
            if (i == contour.Count) break;
            // No cell starts on ground that is not free, so there is nothing more to work out there.
            if (ground.PieceAt(joint) >= 0)
            {
                var way = contour[i] - from;
                var off = from - joint;
                float a = way.LengthSquared(), b = 2 * Vector2.Dot(off, way), c = off.LengthSquared() - squared;
                float t = a > 0 ? (-b + MathF.Sqrt(Math.Max(0, b * b - 4 * a * c))) / (2 * a) : 0;
                var next = from + way * t;
                int here = Room(ground, joint, next, side);
                int going = MathF.Abs(next.X - joint.X) < Upright * step ? 0 : MathF.Sign(next.X - joint.X);
                int joints = _joints.Count - first;
                // A row ends before a sharp corner, and before it doubles back and would turn its fruit from the camera.
                if (joints > 0 && (here != piece || going * heading < 0
                        || joints > 1 && Vector2.Dot(_joints[^1] - _joints[^2], next - joint) < squared * LeastDot))
                    End();
                if (here >= 0 && !Crowds(joint, next, gap * Apart, _joints.Count == first))
                {
                    if (going != 0) heading = going;
                    if (_joints.Count == first) _joints.Add(joint);
                    _joints.Add(next);
                    piece = here;
                    (joint, segment) = (next, i);
                    continue;
                }
            }
            End();
            // Feel forward a little at a time for where the next row can begin.
            float ahead = Vector2.Distance(joint, contour[segment]);
            if (ahead > TileGround.Step) joint += (contour[segment] - joint) * (TileGround.Step / ahead);
            else joint = contour[segment++];
        }
        End();
        _links.RemoveRange(set, _links.Count - set);
        return cells;
    }

    /// <summary>The piece that a whole cell, from joint to joint and either side, lies on, or -1.</summary>
    private static int Room(TileGround ground, Vector2 from, Vector2 to, float side)
    {
        int piece = ground.PieceAt(from);
        if (piece < 0) return -1;
        var along = Vector2.Normalize(to - from);
        var across = new Vector2(-along.Y, along.X) * side;
        for (int i = 0; i <= 4; i++)
        {
            var p = Vector2.Lerp(from, to, i / 4f);
            if (ground.PieceAt(p) != piece || ground.PieceAt(p + across) != piece || ground.PieceAt(p - across) != piece) return -1;
        }
        return piece;
    }

    /// <summary>Whether a cell would come within <paramref name="clear"/> of one already set: asked of its middle and far
    /// end, and of its near end too where it starts a row.</summary>
    private bool Crowds(Vector2 from, Vector2 to, float clear, bool first)
    {
        var middle = (from + to) / 2;
        Vector2 least = Vector2.Min(from, to) - new Vector2(clear), most = Vector2.Max(from, to) + new Vector2(clear);
        float squared = clear * clear;
        foreach (ref readonly var link in CollectionsMarshal.AsSpan(_links))
        {
            if (link.Least.X > most.X || link.Most.X < least.X || link.Least.Y > most.Y || link.Most.Y < least.Y) continue;
            if (ToLink(link, middle) < squared || ToLink(link, to) < squared || first && ToLink(link, from) < squared) return true;
        }
        return false;
    }

    /// <summary>The square of how far a point lies from a cell.</summary>
    private static float ToLink(in Link link, Vector2 p)
    {
        float t = Math.Clamp(Vector2.Dot(p - link.From, link.Way) / link.LengthSquared, 0, 1);
        return Vector2.DistanceSquared(p, link.From + link.Way * t);
    }

    private static Vector2 At(Vector2 centre, int index) => centre + new Vector2(index % Side - Half, index / Side - Half) * Grain;

    /// <summary>Traces the lines along which the raster's value is <paramref name="level"/> (marching squares) into the
    /// first of <see cref="_contours"/>, and returns how many there are.</summary>
    private int Contours(Vector2 centre, float level)
    {
        // A crossing is named by the raster edge it lies on: the lower place's index, twice, plus one for an upright edge.
        int mark = ++_mark;
        _keys.Clear();
        Span<int> crossed = stackalloc int[4];
        for (int y = 0; y < Side - 1; y++)
            for (int x = 0; x < Side - 1; x++)
            {
                int at = y * Side + x, count = 0;
                // Most squares lie wholly to one side of the level.
                if (_low[at] >= level || _high[at] < level) continue;
                Cross(at, at + 1, at * 2, centre, level, crossed, ref count);
                Cross(at + 1, at + Side + 1, (at + 1) * 2 + 1, centre, level, crossed, ref count);
                Cross(at + Side, at + Side + 1, (at + Side) * 2, centre, level, crossed, ref count);
                Cross(at, at + Side, at * 2 + 1, centre, level, crossed, ref count);
                for (int i = 0; i + 1 < count; i += 2)
                {
                    Join(crossed[i], crossed[i + 1], mark);
                    Join(crossed[i + 1], crossed[i], mark);
                }
            }

        int found = 0;
        // Open lines from their ends first, then whatever closed rings are left.
        for (int pass = 0; pass < 2; pass++)
            foreach (int start in _keys)
            {
                if (_walked[start] == mark || pass == 0 && _next[start].B >= 0) continue;
                if (found == _contours.Count) _contours.Add(new List<Vector2>());
                var line = _contours[found++];
                line.Clear();
                for (int key = start; key >= 0;)
                {
                    _walked[key] = mark;
                    line.Add(_points[key]);
                    var (a, b) = _next[key];
                    key = _walked[a] != mark ? a : b >= 0 && _walked[b] != mark ? b : -1;
                }
            }
        return found;
    }

    /// <summary>Notes where the level crosses the edge between two places of the raster, if it does.</summary>
    private void Cross(int a, int b, int key, Vector2 centre, float level, Span<int> crossed, ref int count)
    {
        if (_far[a] < level == _far[b] < level) return;
        _points[key] = Vector2.Lerp(At(centre, a), At(centre, b), (level - _far[a]) / (_far[b] - _far[a]));
        crossed[count++] = key;
    }

    private void Join(int from, int to, int mark)
    {
        if (_marked[from] == mark) _next[from].B = to;
        else
        {
            _marked[from] = mark;
            _next[from] = (to, -1);
            _keys.Add(from);
        }
    }
}
