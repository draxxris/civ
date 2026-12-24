using Godot;

namespace Ariel.Client;

/// <summary>
/// The foam of one spell of travel (shaders/wake.gdshader). From where the stem cuts the water, two strips run aft along
/// the hull's <see cref="ShipWaterline"/> and move with the ship; from the stern a ribbon lies along the path taken,
/// spreading and fading with age. The ribbon stays where it was laid and lasts until its newest stretch has faded.
/// </summary>
internal sealed partial class ShipWake : MeshInstance3D
{
    private const int Capacity = 64;
    private const float Life = 1.7f, Spacing = 0.07f, Spread = 0.34f;
    /// <summary>The foam along the hull: how wide it is at the stem, how fast it widens going aft and how wide it gets,
    /// how far ahead of the stem it piles up, and how long it lasts once the ship stops.</summary>
    private const float StemFoam = 0.035f, Flare = 0.2f, WidestFoam = 0.13f, StemAhead = 0.02f, Settle = 0.35f;
    /// <summary>The length over which a loose end of the trail thins to nothing.</summary>
    private const float Feather = 0.3f;
    /// <summary>A gap longer than this is no turn: the longest stern swings about half as far.</summary>
    private const float Jump = 3;

    private readonly Vector3[] _points = new Vector3[Capacity];
    private readonly float[] _born = new float[Capacity], _run = new float[Capacity];
    private readonly ImmediateMesh _ribbon = new();
    /// <summary>The trail as it is being drawn: its two edges, how far each rib reaches, and its colour there.</summary>
    private readonly Vector3[] _left = new Vector3[Capacity], _right = new Vector3[Capacity];
    private readonly float[] _reach = new float[Capacity];
    private readonly Color[] _colours = new Color[Capacity];
    private readonly ShipWaterline _hull;
    private Transform3D _ship;
    private float _hullSet = float.MinValue, _hullStrength;
    private readonly Func<Vector3, float> _surface;
    /// <summary>The points held, and how many of the newest are not yet laid.</summary>
    private int _first, _count, _loose;

    public ShipWake(ShipWaterline hull, Material material, Func<Vector3, float> surface)
    {
        _hull = hull;
        _surface = surface;
        Mesh = _ribbon;
        MaterialOverride = material;
        CastShadow = ShadowCastingSetting.Off;
    }

    private int Slot(int i) => (_first + i) % Capacity;

    private void Drop()
    {
        _first = Slot(1);
        _count--;
        _loose = Math.Min(_loose, _count);
    }

    /// <summary>The ship is under way at <paramref name="ship"/> (level, facing +Z), breaking the water this hard.</summary>
    public void Follow(Transform3D ship, float strength, float clock)
    {
        _ship = ship;
        _hullStrength = strength;
        _hullSet = clock;
    }

    /// <summary>
    /// The stern is at <paramref name="at"/>, the ship heading <paramref name="ahead"/>. A <paramref name="settled"/> ship,
    /// going the way it heads, lays the trail: the newest point follows it until it has run far enough to stay. While it
    /// comes round, its stern swinging across its path, the stretch up to the stern is only held there, to be drawn again
    /// from where the laid trail ends.
    /// </summary>
    public void Add(Vector3 at, Vector3 ahead, bool settled, float clock)
    {
        _count -= _loose;
        _loose = 0;
        at.Y = _surface(at);
        if (settled && _count >= 2 && _points[Slot(_count - 2)].DistanceTo(at) < Spacing)
        {
            int head = Slot(_count - 1);
            _points[head] = at;
            _born[head] = clock;
            _run[head] = _run[Slot(_count - 2)] + _points[Slot(_count - 2)].DistanceTo(at);
            return;
        }
        int laid = _count;
        if (_count > 0)
        {
            float step = _points[Slot(_count - 1)].DistanceTo(at);
            // Farther than a turn swings the longest stern: the ship was moved to another copy of the map. Start over.
            if (step > Jump) _count = laid = 0;
            else if (!settled && step < Spacing / 2) return;
            else if (step > Spacing * 2) Bridge(at, ahead, step, clock);
        }
        else if (!settled) return;
        Append(at, clock);
        if (!settled) _loose = _count - laid;
    }

    /// <summary>
    /// Fill the gap a turn leaves, the path turned across it, with a curve that leaves the way the trail ran and arrives
    /// the way the ship now heads.
    /// </summary>
    private void Bridge(Vector3 to, Vector3 ahead, float chord, float clock)
    {
        var from = _points[Slot(_count - 1)];
        float since = _born[Slot(_count - 1)];
        var leaving = _count >= 2 ? (from - _points[Slot(_count - 2)]).Normalized() : ahead;
        int pieces = Mathf.CeilToInt(chord / Spacing);
        for (int i = 1; i < pieces; i++)
        {
            float t = (float)i / pieces;
            var at = from.BezierInterpolate(from + leaving * (chord / 3), to - ahead * (chord / 3), to, t);
            at.Y = _surface(at);
            Append(at, Mathf.Lerp(since, clock, t));
        }
    }

    private void Append(Vector3 at, float clock)
    {
        float run = _count > 0 ? _run[Slot(_count - 1)] + _points[Slot(_count - 1)].DistanceTo(at) : 0;
        if (_count == Capacity) Drop();
        int slot = Slot(_count++);
        _points[slot] = at;
        _born[slot] = clock;
        _run[slot] = run;
    }

    /// <summary>Draw it as it looks now; false once there is nothing left to see.</summary>
    public bool Redraw(float clock)
    {
        while (_count > 0 && clock - _born[_first] >= Life) Drop();
        float along = _hullStrength * Mathf.Clamp(1 - (clock - _hullSet) / Settle, 0, 1);
        _ribbon.ClearSurfaces();
        if (along > 0)
        {
            DrawSide(-1, along);
            DrawSide(1, along);
        }
        DrawTrail(clock, along);
        return _count > 0 || along > 0;
    }

    private float FoamWidth(float aftOfStem) => Mathf.Min(StemFoam + aftOfStem * Flare, WidestFoam);

    /// <summary>The foam down one side of the hull, outside the waterline so none shows within an open boat.</summary>
    private void DrawSide(int side, float alpha)
    {
        var colour = new Color(1, 1, 1, alpha);
        float run = _count > 0 ? _run[Slot(_count - 1)] : 0;
        _ribbon.SurfaceBegin(Mesh.PrimitiveType.TriangleStrip);
        for (int i = -1; i < _hull.Count; i++)
        {
            // One step ahead of the stem, where the two sides meet in the water it throws up.
            var (z, half) = i < 0 ? (_hull.Bow + StemAhead, 0) : _hull.At(i);
            float back = _hull.Bow - z, outer = i < 0 ? StemFoam * 0.3f : half + FoamWidth(back);
            float inner = i < 0 ? 0 : Mathf.Max(half - 0.008f, 0);
            float travelled = run + (z - _hull.Stern);
            HullVertex(side * outer, z, side, travelled, colour);
            HullVertex(side * inner, z, side * 0.35f, travelled, colour);
        }
        _ribbon.SurfaceEnd();
    }

    private void HullVertex(float x, float z, float across, float travelled, Color colour)
    {
        var at = _ship * new Vector3(x, 0, z);
        at.Y = _surface(at);
        _ribbon.SurfaceSetColor(colour);
        _ribbon.SurfaceSetUV(new Vector2(across, travelled));
        _ribbon.SurfaceSetUV2(Vector2.Zero);
        _ribbon.SurfaceAddVertex(at);
    }

    private void DrawTrail(float clock, float fed)
    {
        if (_count < 2) return;
        float head = _run[Slot(_count - 1)], tail = _run[_first];
        // It takes over from the two sides where they end.
        float astern = _hull.SternHalf + FoamWidth(_hull.Length);
        for (int i = 0; i < _count; i++)
        {
            int slot = Slot(i);
            var along = _points[Slot(Math.Min(i + 1, _count - 1))] - _points[Slot(Math.Max(i - 1, 0))];
            var across = new Vector3(-along.Z, 0, along.X).Normalized();
            float age = (clock - _born[slot]) / Life, back = head - _run[slot];
            float half = astern + Mathf.Min(back * 0.25f, _hull.HalfBeam * 0.5f) + age * Spread;
            // Its ends are feathered, save where the foam along the hull still runs into it.
            float ends = Mathf.SmoothStep(0, Feather, _run[slot] - tail) * Mathf.Lerp(Mathf.SmoothStep(0, Feather, back), 1, fed);
            _colours[i] = new Color(1, 1, 1, (1 - age) * ends);
            _reach[i] = half;
            _left[i] = _points[slot] - across * half;
            _right[i] = _points[slot] + across * half;
        }
        Unfold(_left);
        Unfold(_right);
        // Each side is its own strip out from the path, so the churn stays along it where one side is drawn in.
        DrawHalf(_left, -1, head);
        DrawHalf(_right, 1, head);
    }

    /// <summary>
    /// On the inside of a bend tighter than the trail is wide, the edge runs back over itself and the triangles turn over.
    /// Cut each such loop out: every rib within it ends at the one point where the edge crosses, so the trail pinches there.
    /// </summary>
    private void Unfold(Vector3[] edge)
    {
        for (int i = 0; i < _count - 3; i++)
        {
            // A loop is no longer than the ribs that make it: what crosses further along is the path coming round again.
            float limit = _run[Slot(i)] + _reach[i] * 4;
            // The furthest crossing first, to take a whole loop at once.
            int last = i + 2;
            while (last < _count - 2 && _run[Slot(last + 1)] <= limit) last++;
            for (int j = last; j >= i + 2; j--)
            {
                if (!Crosses(edge[i], edge[i + 1], edge[j], edge[j + 1], out float t)) continue;
                var meet = edge[i].Lerp(edge[i + 1], t);
                for (int k = i + 1; k <= j; k++) edge[k] = new Vector3(meet.X, edge[k].Y, meet.Z);
                i = j - 1;
                break;
            }
        }
    }

    /// <summary>Whether two stretches cross, seen from above, and how far along the first.</summary>
    private static bool Crosses(Vector3 a, Vector3 b, Vector3 c, Vector3 d, out float t)
    {
        float abX = b.X - a.X, abZ = b.Z - a.Z, cdX = d.X - c.X, cdZ = d.Z - c.Z;
        float acX = c.X - a.X, acZ = c.Z - a.Z, turn = abX * cdZ - abZ * cdX;
        t = 0;
        if (Mathf.Abs(turn) < 1e-9f) return false;
        t = (acX * cdZ - acZ * cdX) / turn;
        float u = (acX * abZ - acZ * abX) / turn;
        return t >= 0 && t <= 1 && u >= 0 && u <= 1;
    }

    private void DrawHalf(Vector3[] edge, int side, float head)
    {
        _ribbon.SurfaceBegin(Mesh.PrimitiveType.TriangleStrip);
        for (int i = 0; i < _count; i++)
        {
            int slot = Slot(i);
            TrailVertex(edge[i], side, _run[slot], head, _colours[i]);
            TrailVertex(_points[slot], 0, _run[slot], head, _colours[i]);
        }
        _ribbon.SurfaceEnd();
    }

    private void TrailVertex(Vector3 at, float across, float run, float head, Color colour)
    {
        _ribbon.SurfaceSetColor(colour);
        _ribbon.SurfaceSetUV(new Vector2(across, run));
        _ribbon.SurfaceSetUV2(new Vector2(head - run, 0));
        _ribbon.SurfaceAddVertex(at);
    }
}
