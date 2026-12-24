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

    private readonly Vector3[] _points = new Vector3[Capacity];
    private readonly float[] _born = new float[Capacity], _run = new float[Capacity];
    private readonly ImmediateMesh _ribbon = new();
    private readonly ShipWaterline _hull;
    private Transform3D _ship;
    private float _hullSet = float.MinValue, _hullStrength;
    private readonly Func<Vector3, float> _surface;
    private int _first, _count;

    public ShipWake(ShipWaterline hull, Material material, Func<Vector3, float> surface)
    {
        _hull = hull;
        _surface = surface;
        Mesh = _ribbon;
        MaterialOverride = material;
        CastShadow = ShadowCastingSetting.Off;
    }

    private int Slot(int i) => (_first + i) % Capacity;

    /// <summary>The ship is under way at <paramref name="ship"/> (level, facing +Z), breaking the water this hard.</summary>
    public void Follow(Transform3D ship, float strength, float clock)
    {
        _ship = ship;
        _hullStrength = strength;
        _hullSet = clock;
    }

    /// <summary>The stern is at <paramref name="at"/>. The newest point follows it until it has run far enough to stay.</summary>
    public void Add(Vector3 at, float clock)
    {
        at.Y = _surface(at);
        if (_count >= 2 && _points[Slot(_count - 2)].DistanceTo(at) < Spacing)
        {
            int head = Slot(_count - 1);
            _points[head] = at;
            _born[head] = clock;
            _run[head] = _run[Slot(_count - 2)] + _points[Slot(_count - 2)].DistanceTo(at);
            return;
        }
        float run = 0;
        if (_count > 0)
        {
            var before = _points[Slot(_count - 1)];
            float step = before.DistanceTo(at);
            if (step > 1) _count = 0; // Too far for one frame: the ship was moved to another copy of the map. Start over.
            else run = _run[Slot(_count - 1)] + step;
        }
        if (_count == Capacity) { _first = Slot(1); _count--; }
        int slot = Slot(_count++);
        _points[slot] = at;
        _born[slot] = clock;
        _run[slot] = run;
    }

    /// <summary>Draw it as it looks now; false once there is nothing left to see.</summary>
    public bool Redraw(float clock)
    {
        while (_count > 0 && clock - _born[_first] >= Life) { _first = Slot(1); _count--; }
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
        _ribbon.SurfaceBegin(Mesh.PrimitiveType.TriangleStrip);
        for (int i = 0; i < _count; i++)
        {
            int slot = Slot(i);
            var along = _points[Slot(Math.Min(i + 1, _count - 1))] - _points[Slot(Math.Max(i - 1, 0))];
            var across = new Vector3(-along.Z, 0, along.X).Normalized();
            float age = (clock - _born[slot]) / Life, back = head - _run[slot];
            float half = astern + Mathf.Min(back * 0.25f, _hull.HalfBeam * 0.5f) + age * Spread;
            // Its ends are feathered, save where the foam along the hull still runs into it.
            float ends = Mathf.SmoothStep(0, Feather, _run[slot] - tail) * Mathf.Lerp(Mathf.SmoothStep(0, Feather, back), 1, fed);
            var colour = new Color(1, 1, 1, (1 - age) * ends);
            for (int side = -1; side <= 1; side += 2)
            {
                _ribbon.SurfaceSetColor(colour);
                _ribbon.SurfaceSetUV(new Vector2(side, _run[slot]));
                _ribbon.SurfaceSetUV2(new Vector2(back, 0));
                _ribbon.SurfaceAddVertex(_points[slot] + across * (half * side));
            }
        }
        _ribbon.SurfaceEnd();
    }
}
