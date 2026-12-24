using Godot;

namespace Ariel.Client;

/// <summary>Whether a unit is standing with nothing else moving it. Asked once a frame, as it remembers where the unit
/// was.</summary>
internal struct Stillness
{
    private Vector3? _anchor;

    public bool Holds(UnitActor actor)
    {
        var anchor = actor.Anchor;
        bool still = (_anchor is not { } last || last == anchor) && actor.Resting && !actor.Turning && actor.Ship?.Busy != true
            && actor.Lunge == 0 && actor.Shake == 0 && actor.Fall == 0;
        _anchor = anchor;
        return still;
    }
}
