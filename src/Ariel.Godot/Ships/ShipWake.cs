using Godot;

namespace Ariel.Client;

/// <summary>
/// The foam trail of one spell of travel: a ribbon on the water along the path the stern has taken, spreading and fading
/// with age (shaders/wake.gdshader). It stays where it was laid and lasts until its newest stretch has faded.
/// </summary>
internal sealed partial class ShipWake : MeshInstance3D
{
    private const int Capacity = 64;
    private const float Life = 1.7f, Spacing = 0.07f, Spread = 0.34f;

    private readonly Vector3[] _points = new Vector3[Capacity];
    private readonly float[] _born = new float[Capacity], _run = new float[Capacity];
    private readonly ImmediateMesh _ribbon = new();
    private readonly float _halfBeam;
    private readonly Func<Vector3, float> _surface;
    private int _first, _count;

    public ShipWake(float halfBeam, Material material, Func<Vector3, float> surface)
    {
        _halfBeam = halfBeam;
        _surface = surface;
        Mesh = _ribbon;
        MaterialOverride = material;
        CastShadow = ShadowCastingSetting.Off;
    }

    private int Slot(int i) => (_first + i) % Capacity;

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
        _ribbon.ClearSurfaces();
        if (_count < 2) return _count > 0;
        float head = _run[Slot(_count - 1)];
        _ribbon.SurfaceBegin(Mesh.PrimitiveType.TriangleStrip);
        for (int i = 0; i < _count; i++)
        {
            int slot = Slot(i);
            var along = _points[Slot(Math.Min(i + 1, _count - 1))] - _points[Slot(Math.Max(i - 1, 0))];
            var across = new Vector3(-along.Z, 0, along.X).Normalized();
            float age = (clock - _born[slot]) / Life, back = head - _run[slot];
            // Narrow under the counter, at the hull's width a little aft, then spreading as it ages.
            float half = Mathf.Min(_halfBeam * 0.5f + back * 0.45f, _halfBeam * 1.25f) + age * Spread;
            var colour = new Color(1, 1, 1, 1 - age);
            for (int side = -1; side <= 1; side += 2)
            {
                _ribbon.SurfaceSetColor(colour);
                _ribbon.SurfaceSetUV(new Vector2(side, _run[slot]));
                _ribbon.SurfaceSetUV2(new Vector2(back, 0));
                _ribbon.SurfaceAddVertex(_points[slot] + across * (half * side));
            }
        }
        _ribbon.SurfaceEnd();
        return true;
    }
}
