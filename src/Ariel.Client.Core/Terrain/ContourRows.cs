using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>
/// Lays out a crop that may bend (<see cref="CropRows.Bends"/>) on a tile that roads run through, engine-free. Its rows are
/// contours of the distance to the tile's roads, so they follow every swerve and corner and stay evenly spaced without
/// ever crossing. A row is a chain of joints exactly one step apart with a cell on each link, so the wires and posts of
/// neighbouring cells meet. Several distances for the first row are tried on each piece of ground, and the one that holds
/// the most cells, up to <see cref="CropRows.Most"/>, wins. A piece where bending costs too many cells gets the straight
/// rows of <see cref="RoadsideRows"/>.
/// </summary>
public static class ContourRows
{
    /// <summary>The distances tried for the first row, evenly over one spacing.</summary>
    private const int Shifts = 8, Starts = 4;
    /// <summary>The most a row turns at a joint (radians): the post hides a kink this small, and a sharper one ends it.</summary>
    public const float MostBend = 0.45f;
    /// <summary>A cell that goes less than this far across the screen, for its length, counts as upright.</summary>
    private const float Upright = 0.25f;
    /// <summary>The fewest cells a row is worth.</summary>
    private const int ShortestRow = 2;
    /// <summary>Rows are set this much closer than on an open tile, as straight ones are beside a road.</summary>
    private const float Closer = 0.88f;
    /// <summary>The same share of half the gap a straight row needs clear either side.</summary>
    private const float RowShare = 0.4f;
    /// <summary>Two rows come no nearer each other than this share of the gap, where a contour folds back on itself.</summary>
    private const float Apart = 0.75f;
    /// <summary>Bent rows are kept while they hold this share of the cells straight ones would.</summary>
    private const float Worthwhile = 0.85f;
    /// <summary>The raster the contours are read from.</summary>
    private const float Grain = 0.04f;
    private const int Half = 27, Side = 2 * Half + 1;

    /// <summary>The cells of a crop on the free ground of a tile whose roads are <paramref name="roads"/>.</summary>
    public static IReadOnlyList<CropCell> Cells(TileGround ground, RouteTilePlan roads, CropRows rows, uint seed)
    {
        float gap = rows.Gap * Closer, side = gap / 2 * RowShare;
        var lines = roads.Paths.Count == 0 ? [[roads.Centre, roads.Centre]]
            : roads.Paths.Select(path => path.Samples.Select(s => s.Position).ToArray()).ToArray();
        var far = new float[Side * Side];
        float nearest = float.MaxValue, furthest = 0;
        for (int i = 0; i < far.Length; i++)
        {
            var p = At(ground.Centre, i);
            float d = float.MaxValue;
            foreach (var line in lines) d = Math.Min(d, RouteJunction.Distance(line, p));
            far[i] = d;
            if (ground.PieceAt(p) < 0) continue;
            (nearest, furthest) = (Math.Min(nearest, d), Math.Max(furthest, d));
        }

        var best = new List<List<CropCell>>[ground.Pieces];
        var score = new float[ground.Pieces];
        for (int shift = 0; shift < Shifts; shift++)
        {
            var runs = Enumerable.Range(0, ground.Pieces).Select(_ => new List<List<CropCell>>()).ToArray();
            var links = new List<(Vector2 From, Vector2 To)>();
            int row = 0;
            for (float level = nearest + side + gap * shift / Shifts; level <= furthest; level += gap, row++)
                foreach (var contour in Contours(far, ground.Centre, level))
                    Plant(ground, contour, rows.Step, side, gap, unchecked(seed + (uint)(row * 31)), links, runs);
            for (int piece = 0; piece < ground.Pieces; piece++)
            {
                float worth = Worth(runs[piece], rows);
                if (best[piece] != null && worth <= score[piece]) continue;
                (best[piece], score[piece]) = (runs[piece], worth);
            }
        }

        var straight = RoadsideRows.Cells(ground, rows, seed);
        var found = new List<List<CropCell>>();
        for (int piece = 0; piece < ground.Pieces; piece++)
        {
            var plain = Runs(straight).Where(run => ground.PieceAt(run[0].Centre) == piece).ToList();
            int bent = best[piece].Sum(r => r.Count), flat = plain.Sum(r => r.Count);
            found.AddRange(Capped(bent, rows) >= Worthwhile * Capped(flat, rows) && bent > 0 ? best[piece] : plain);
        }
        if (rows.Most > 0) Trim(found, rows.Most);
        return found.SelectMany(r => r).ToArray();
    }

    private static float Capped(int cells, CropRows rows) => rows.Most > 0 ? Math.Min(cells, rows.Most) : cells;

    /// <summary>How good a layout of one piece is: its cells up to the most wanted, then long rows that face the camera.</summary>
    private static float Worth(List<List<CropCell>> runs, CropRows rows)
    {
        int cells = 0;
        float facing = 0;
        foreach (var run in runs)
        {
            cells += run.Count;
            foreach (var cell in run) facing += Math.Abs(cell.Along.X);
        }
        return cells == 0 ? 0 : Capped(cells, rows) + 0.6f * facing / cells - 0.15f * runs.Count;
    }

    private static IEnumerable<List<CropCell>> Runs(IReadOnlyList<CropCell> cells)
    {
        var run = new List<CropCell>();
        foreach (var cell in cells)
        {
            run.Add(cell);
            if (!cell.Closes) continue;
            yield return run;
            run = new List<CropCell>();
        }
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

    /// <summary>Sets the rows of one contour: a chain of joints a step apart along every stretch of it that has room.</summary>
    private static void Plant(TileGround ground, List<Vector2> contour, float step, float side, float gap, uint seed,
        List<(Vector2 From, Vector2 To)> links, List<List<CropCell>>[] runs)
    {
        // What is left over at a row's two ends is shared between them: try starting a little way in, too.
        var joints = new List<Vector2>();
        float length = 0;
        for (int i = 1; i < contour.Count; i++) length += Vector2.Distance(contour[i - 1], contour[i]);
        List<(int Piece, List<Vector2> Joints)> best = [];
        int most = 0;
        for (int start = 0; start < Starts; start++)
        {
            var found = Chains(ground, contour, step, side, gap, step * start / Starts, links);
            int cells = found.Sum(c => c.Joints.Count - 1);
            if (cells > most) (best, most) = (found, cells);
        }
        foreach (var (piece, chain) in best)
        {
            // The whole row runs rightward, so its fruit hangs toward the camera.
            // Its most level link says which way that is: the others agree or are all but upright.
            float level = 0;
            for (int i = 1; i < chain.Count; i++)
                if (MathF.Abs(chain[i].X - chain[i - 1].X) > MathF.Abs(level)) level = chain[i].X - chain[i - 1].X;
            if (level < 0) chain.Reverse();
            var run = new List<CropCell>(chain.Count - 1);
            for (int i = 1; i < chain.Count; i++)
            {
                var along = Vector2.Normalize(chain[i] - chain[i - 1]);
                run.Add(new CropCell((chain[i - 1] + chain[i]) / 2, along, i == chain.Count - 1,
                    Hash32.Mix(seed ^ (unchecked((uint)(runs[piece].Count * 977 + i)) * 0x85EBCA6Bu))));
                links.Add((chain[i - 1], chain[i]));
            }
            runs[piece].Add(run);
        }
    }

    /// <summary>The chains of joints a step apart that fit on a contour, walking it from <paramref name="skip"/> along.</summary>
    private static List<(int Piece, List<Vector2> Joints)> Chains(TileGround ground, List<Vector2> contour, float step, float side,
        float gap, float skip, List<(Vector2 From, Vector2 To)> links)
    {
        var chains = new List<(int Piece, List<Vector2> Joints)>();
        var chain = new List<Vector2>();
        int piece = -1, segment = 1;
        float walked = 0;
        var joint = contour[0];
        // How this row has run so far across the screen: -1 left, 1 right, 0 straight up or down.
        int heading = 0, set = links.Count;
        while (segment < contour.Count && walked < skip)
        {
            float left = Vector2.Distance(joint, contour[segment]);
            if (walked + left > skip) joint += (contour[segment] - joint) * ((skip - walked) / left);
            else joint = contour[segment++];
            walked = Math.Min(skip, walked + left);
        }

        void End()
        {
            if (chain.Count > ShortestRow)
            {
                chains.Add((piece, chain));
                // The next row of this contour keeps clear of this one, so they never share a post.
                for (int i = 1; i < chain.Count; i++) links.Add((chain[i - 1], chain[i]));
            }
            chain = new List<Vector2>();
            heading = 0;
        }

        while (segment < contour.Count)
        {
            // The next point of the contour a step from the joint.
            int i = segment;
            var from = joint;
            while (i < contour.Count && Vector2.Distance(joint, contour[i]) < step) from = contour[i++];
            if (i == contour.Count) break;
            var way = contour[i] - from;
            var off = from - joint;
            float a = way.LengthSquared(), b = 2 * Vector2.Dot(off, way), c = off.LengthSquared() - step * step;
            float t = a > 0 ? (-b + MathF.Sqrt(Math.Max(0, b * b - 4 * a * c))) / (2 * a) : 0;
            var next = from + way * t;
            int here = Room(ground, joint, next, side);
            int going = MathF.Abs(next.X - joint.X) < Upright * step ? 0 : MathF.Sign(next.X - joint.X);
            // A row ends before a sharp corner, and before it doubles back and would turn its fruit from the camera.
            if (chain.Count > 0 && (here != piece || going * heading < 0
                    || chain.Count > 1 && MathF.Abs(Turn(chain[^1] - chain[^2], next - joint)) > MostBend))
                End();
            if (here >= 0 && !Crowds(joint, next, gap * Apart, links, chain.Count == 0))
            {
                if (going != 0) heading = going;
                if (chain.Count == 0) chain.Add(joint);
                chain.Add(next);
                piece = here;
                (joint, segment) = (next, i);
            }
            else
            {
                End();
                // Feel forward a little at a time for where the next row can begin.
                float ahead = Vector2.Distance(joint, contour[segment]);
                if (ahead > TileGround.Step) joint += (contour[segment] - joint) * (TileGround.Step / ahead);
                else joint = contour[segment++];
            }
        }
        End();
        links.RemoveRange(set, links.Count - set);
        return chains;
    }

    private static float Turn(Vector2 a, Vector2 b) => MathF.Atan2(a.X * b.Y - a.Y * b.X, Vector2.Dot(a, b));

    /// <summary>The piece that a whole cell, from joint to joint and either side, lies on, or -1.</summary>
    private static int Room(TileGround ground, Vector2 from, Vector2 to, float side)
    {
        var along = Vector2.Normalize(to - from);
        var across = new Vector2(-along.Y, along.X) * side;
        int piece = ground.PieceAt(from);
        if (piece < 0) return -1;
        for (int i = 0; i <= 4; i++)
        {
            var p = Vector2.Lerp(from, to, i / 4f);
            if (ground.PieceAt(p) != piece || ground.PieceAt(p + across) != piece || ground.PieceAt(p - across) != piece) return -1;
        }
        return piece;
    }

    /// <summary>Whether a cell would come within <paramref name="clear"/> of one already set: asked of its middle and far
    /// end, and of its near end too where it starts a row.</summary>
    private static bool Crowds(Vector2 from, Vector2 to, float clear, List<(Vector2 From, Vector2 To)> links, bool first)
    {
        var middle = (from + to) / 2;
        foreach (var (a, b) in links)
            if (ToLink(a, b, middle) < clear || ToLink(a, b, to) < clear || first && ToLink(a, b, from) < clear) return true;
        return false;
    }

    private static float ToLink(Vector2 a, Vector2 b, Vector2 p)
    {
        var way = b - a;
        float t = Math.Clamp(Vector2.Dot(p - a, way) / Math.Max(way.LengthSquared(), 1e-9f), 0, 1);
        return Vector2.Distance(p, a + way * t);
    }

    private static Vector2 At(Vector2 centre, int index) => centre + new Vector2(index % Side - Half, index / Side - Half) * Grain;

    /// <summary>The lines along which the raster's value is <paramref name="level"/> (marching squares).</summary>
    private static List<List<Vector2>> Contours(float[] far, Vector2 centre, float level)
    {
        // A crossing is named by the raster edge it lies on: the lower place's index, twice, plus one for an upright edge.
        var next = new Dictionary<int, (int A, int B)>();
        var points = new Dictionary<int, Vector2>();
        Span<int> crossed = stackalloc int[4];
        void Link(int from, int to)
        {
            next[from] = next.TryGetValue(from, out var known) ? (known.A, to) : (to, -1);
        }
        for (int y = 0; y < Side - 1; y++)
            for (int x = 0; x < Side - 1; x++)
            {
                int at = y * Side + x, count = 0;
                void Edge(int a, int b, int key, Span<int> into)
                {
                    if (far[a] < level == far[b] < level) return;
                    points[key] = Vector2.Lerp(At(centre, a), At(centre, b), (level - far[a]) / (far[b] - far[a]));
                    into[count++] = key;
                }
                Edge(at, at + 1, at * 2, crossed);
                Edge(at + 1, at + Side + 1, (at + 1) * 2 + 1, crossed);
                Edge(at + Side, at + Side + 1, (at + Side) * 2, crossed);
                Edge(at, at + Side, at * 2 + 1, crossed);
                for (int i = 0; i + 1 < count; i += 2)
                {
                    Link(crossed[i], crossed[i + 1]);
                    Link(crossed[i + 1], crossed[i]);
                }
            }

        var seen = new HashSet<int>();
        var contours = new List<List<Vector2>>();
        // Open lines from their ends first, then whatever closed rings are left.
        foreach (bool ends in new[] { true, false })
            foreach (var (start, links) in next)
            {
                if (seen.Contains(start) || ends && links.B >= 0) continue;
                var line = new List<Vector2>();
                for (int key = start; key >= 0;)
                {
                    seen.Add(key);
                    line.Add(points[key]);
                    var (a, b) = next[key];
                    key = !seen.Contains(a) ? a : b >= 0 && !seen.Contains(b) ? b : -1;
                }
                contours.Add(line);
            }
        return contours;
    }
}
