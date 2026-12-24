using Godot;

namespace Ariel.Client;

/// <summary>
/// The exhaust of a standing truck's running engine: a few soft puffs now and then. Ambient, so it runs alongside the
/// unit's idle gestures rather than being one. A model asks for it with an empty <c>puff_N</c> node at the mouth of its
/// exhaust pipe. It stops as soon as the truck turns, drives or fights. Timing is seeded by the unit, so a group does not
/// puff together. Allocates nothing while it runs.
/// </summary>
internal sealed partial class TruckExhaust : Node
{
    private const int PuffsPerBurst = 5;
    private const float PuffGap = 0.16f;
    private static readonly Color Smoke = new(0.6f, 0.59f, 0.6f, 0.95f);

    private readonly UnitActor _actor;
    private readonly Node3D _pipe;
    private readonly SeaEffects _effects;
    private readonly Random _random;

    private Stillness _stillness;
    private float _puffWait;
    private int _puffsLeft;

    public TruckExhaust(UnitActor actor, Node3D pipe, SeaEffects effects, int seed)
    {
        Name = "TruckExhaust";
        _actor = actor;
        _pipe = pipe;
        _effects = effects;
        _random = new Random(seed * 7919 + 17);
        _puffWait = Range(0.3f, 2.5f);
    }

    public override void _Process(double delta)
    {
        if (!_stillness.Holds(_actor))
        {
            _puffsLeft = 0;
            return;
        }
        if ((_puffWait -= (float)delta) > 0) return;
        if (_puffsLeft == 0) _puffsLeft = PuffsPerBurst;
        _puffWait = --_puffsLeft > 0 ? PuffGap : Range(2.2f, 4.5f);
        if (!_pipe.IsVisibleInTree()) return;
        var back = -_pipe.GlobalBasis.Z.Normalized();
        // Up as well as back: from most sides the pipe is behind the body, and the puff must clear it to be seen.
        _effects.Puff(_pipe.GlobalPosition + _effects.Disc(0.012f), back * 0.3f + Vector3.Up * _effects.Range(0.45f, 0.55f),
            0.05f, _effects.Range(0.13f, 0.16f), _effects.Range(1.3f, 1.6f), Smoke, 0);
    }

    private float Range(float from, float to) => from + (float)_random.NextDouble() * (to - from);
}
