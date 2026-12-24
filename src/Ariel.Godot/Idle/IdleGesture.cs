namespace Ariel.Client;

/// <summary>
/// One thing a standing unit can do, self-contained: it chooses its own variation, moves its own parts and puts them
/// back. Its unit's <see cref="IdleScheduler"/> decides when it plays. A gesture is only made for a model that has the
/// parts it moves, and each unit has its own instance. None allocates while it plays.
/// </summary>
internal abstract class IdleGesture
{
    /// <summary>How often it is picked, against the other gestures of the same unit.</summary>
    public virtual float Weight => 1f;

    /// <summary>The least and most seconds the unit waits after playing it.</summary>
    public virtual (float Least, float Most) Rest => (3.5f, 9f);

    /// <summary>Whether it moves the body or the legs, and so must be dropped at once when something else takes the whole
    /// body (<see cref="IdleScheduler.DropBody"/>).</summary>
    public virtual bool MovesBody => false;

    /// <summary>Choose this play's variation. <paramref name="random"/> is the unit's own.</summary>
    public abstract void Start(Random random);

    /// <summary>Play on; true once it is over and its parts are at rest.</summary>
    public abstract bool Advance(float delta);

    /// <summary>Cancelled: ease the parts back; true once they are at rest.</summary>
    public abstract bool Settle(float delta);

    /// <summary>Cancelled: put the parts back at once.</summary>
    public abstract void Drop();
}
