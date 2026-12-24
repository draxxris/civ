using Godot;

namespace Ariel.Client;

/// <summary>
/// When a standing unit does something: it waits a few seconds, picks one of the unit's gestures by weight (never the
/// one just played, where there are others), plays it to the end and waits again. Anything that stops the unit standing
/// (a move, a turn, a blow, a death) cancels the gesture, which eases back to rest. A unit off the screen starts none.
/// Each unit keeps its own time, seeded by its id, so that a group does not move together. Presentation only. A node of
/// its own, so a standing unit's actor need not process; it allocates nothing as it runs.
/// </summary>
internal sealed partial class IdleScheduler : Node
{
    /// <summary>Seconds to the first gesture of a new actor, and to the next once a unit stands again.</summary>
    private const float LeastFirst = 0.4f, MostFirst = 5f, LeastResume = 2f, MostResume = 6f;

    private readonly UnitActor _actor;
    private readonly IdleGesture[] _gestures;
    private readonly Random _random;
    private Stillness _stillness;
    private IdleGesture? _current, _last;
    private float _wait;
    private bool _standing = true, _cancelled;

    private IdleScheduler(UnitActor actor, IdleGesture[] gestures, int seed)
    {
        Name = "IdleScheduler";
        // Before the actors, so that one posing itself this frame poses what the gesture has just set.
        ProcessPriority = -1;
        _actor = actor;
        _gestures = gestures;
        _random = new Random(seed * 7919 + 17);
        _wait = Range(LeastFirst, MostFirst);
    }

    /// <summary>The scheduler for <paramref name="gestures"/>, or null when the unit has none.</summary>
    public static IdleScheduler? For(UnitActor actor, List<IdleGesture> gestures, int seed) =>
        gestures.Count == 0 ? null : new IdleScheduler(actor, gestures.ToArray(), seed);

    /// <summary>Something else takes the whole body: a gesture that moves it is undone at once.</summary>
    public void DropBody()
    {
        if (_current is not { MovesBody: true } gesture) return;
        gesture.Drop();
        End(gesture);
    }

    public override void _Process(double delta)
    {
        float step = (float)delta;
        bool standing = _stillness.Holds(_actor);
        if (standing && !_standing) _wait = Range(LeastResume, MostResume);
        _standing = standing;

        if (_current is { } gesture)
        {
            _cancelled |= !standing;
            if (!_cancelled)
            {
                if (gesture.Advance(step)) End(gesture);
            }
            // Cut short: the wait set as the unit stands again is kept.
            else if (gesture.Settle(step)) _current = null;
            return;
        }
        if (!standing || (_wait -= step) > 0f) return;
        if (!Seen())
        {
            _wait = Range(LeastResume, MostResume);
            return;
        }
        _current = _last = Pick();
        _cancelled = false;
        _current.Start(_random);
    }

    private void End(IdleGesture gesture)
    {
        _current = null;
        _wait = Range(gesture.Rest.Least, gesture.Rest.Most);
    }

    private bool Seen() => _actor.IsVisibleInTree()
        && (GetViewport().GetCamera3D() is not { } camera || camera.IsPositionInFrustum(_actor.GlobalPosition));

    private IdleGesture Pick()
    {
        if (_gestures.Length == 1) return _gestures[0];
        float total = 0f;
        foreach (var gesture in _gestures)
            if (gesture != _last) total += gesture.Weight;
        float roll = _random.NextSingle() * total;
        IdleGesture picked = _gestures[0];
        foreach (var gesture in _gestures)
        {
            if (gesture == _last) continue;
            picked = gesture;
            if ((roll -= gesture.Weight) < 0f) break;
        }
        return picked;
    }

    private float Range(float from, float to) => from + (to - from) * _random.NextSingle();
}
