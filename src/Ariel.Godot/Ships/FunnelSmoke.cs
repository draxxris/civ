using Godot;

namespace Ariel.Client;

/// <summary>
/// The smoke of a coal- or oil-burning ship, out of the empty <c>funnel_N</c> nodes at the tops of its smokestacks: a light
/// plume while it lies still, thick and dark under way, drifting down the wind and left behind as the ship runs on. It
/// stops when the ship sinks. Ambient, so it runs alongside the guns' idle gestures. Puffs go into
/// <see cref="SeaEffects"/>' pools; timing is seeded by the unit. Allocates nothing while it runs.
/// </summary>
internal sealed partial class FunnelSmoke : Node
{
    private static readonly Vector3 Wind = new(0.09f, 0, -0.05f);
    private static readonly Color Standing = new(0.3f, 0.3f, 0.31f, 0.95f), Steaming = new(0.15f, 0.155f, 0.165f, 1f);

    private readonly UnitActor _actor;
    private readonly Node3D[] _funnels;
    private readonly float[] _wait;
    private readonly ShipRig _ship;
    private readonly SeaEffects _effects;
    private readonly Random _random;

    private FunnelSmoke(UnitActor actor, Node3D[] funnels, ShipRig ship, SeaEffects effects, int seed)
    {
        Name = "FunnelSmoke";
        _actor = actor;
        _funnels = funnels;
        _ship = ship;
        _effects = effects;
        _random = new Random(seed * 7919 + 29);
        _wait = new float[funnels.Length];
        for (int i = 0; i < _wait.Length; i++) _wait[i] = Range(0, 0.3f);
    }

    /// <summary>The smoke for <paramref name="model"/>'s funnels, or null when it has none.</summary>
    public static FunnelSmoke? For(UnitActor actor, Node3D model, ShipRig ship, SeaEffects effects, int seed)
    {
        var funnels = model.FindChildren("funnel_*", nameof(Node3D), true, false).OfType<Node3D>().ToArray();
        return funnels.Length == 0 ? null : new FunnelSmoke(actor, funnels, ship, effects, seed);
    }

    public override void _Process(double delta)
    {
        if (_ship.Sinking || !_actor.IsVisibleInTree()) return;
        float step = (float)delta;
        bool under = _ship.UnderWay;
        // Off the screen it would only take room in the pools.
        bool seen = GetViewport().GetCamera3D() is not { } camera || camera.IsPositionInFrustum(_actor.GlobalPosition);
        for (int i = 0; i < _funnels.Length; i++)
        {
            if ((_wait[i] -= step) > 0) continue;
            _wait[i] = under ? Range(0.03f, 0.045f) : Range(0.11f, 0.16f);
            if (!seen) continue;
            var mouth = _funnels[i].GlobalPosition;
            var velocity = Wind * Range(0.7f, 1.3f) + Vector3.Up * Range(0.14f, 0.21f) + _effects.Disc(0.025f);
            if (under)
                _effects.Puff(mouth + _effects.Disc(0.012f), velocity, 0.065f, Range(0.16f, 0.21f), Range(1.8f, 2.5f), Steaming, 0);
            else
                _effects.Puff(mouth + _effects.Disc(0.008f), velocity, 0.042f, Range(0.12f, 0.155f), Range(2.2f, 3f), Standing, 0);
        }
    }

    private float Range(float from, float to) => from + (float)_random.NextDouble() * (to - from);
}
