using Ariel.Content;

namespace Ariel.Game;

/// <summary>Whether anything a reader reads may have been written between two points of kernel work, for derived data a
/// rule keeps up to date itself rather than recomputing it each time, as sight keeps plot memories: the rule takes a
/// mark when its data is current (<see cref="Mark"/>) and later asks whether that data can still be current
/// (<see cref="Unchanged"/>). The reader declares what it never reads (<see cref="IStateReader.UnreadDomains"/>), and
/// writers declare what they write, exactly as for <see cref="KeptQuery{TKey,TValue}"/> ("Kept contributions, state
/// domains and write windows" in DESIGN.md). A mark holds only inside the kernel work it was taken in
/// (<see cref="Simulation.EnterKernel"/>), only for the simulation it was taken from, and never while an open write
/// window may be writing what the reader reads. A rule that relies on it should check its data under
/// <see cref="Simulation.VerifyWrites"/>, which is what proves its declaration.</summary>
public sealed class StateWatch
{
    private readonly IStateReader _reader;
    private readonly System.Runtime.CompilerServices.ConditionalWeakTable<ContentDb, Box> _masks = new();
    private sealed class Box(ulong value) { public readonly ulong Value = value; }

    /// <summary>A watch over what <paramref name="reader"/> declares it reads.</summary>
    public StateWatch(IStateReader reader) => _reader = reader;

    /// <summary>A mark for the state as it is now, to pass to <see cref="Unchanged"/> later; 0, which is never
    /// unchanged, outside kernel work.</summary>
    public long Mark(Simulation sim) => sim.KeepsAnswers ? sim.WriteStamp : 0;

    /// <summary>Whether nothing the reader reads can have changed since <paramref name="mark"/>, taken from this
    /// simulation: inside kernel work, nothing it reads was written since and no open window may be writing it now.</summary>
    public bool Unchanged(Simulation sim, long mark)
    {
        if (mark == 0 || !sim.KeepsAnswers) return false;
        ulong unread = _masks.GetValue(sim.Content, db => new(db.StateDomains.UnreadMask(_reader, db))).Value;
        return !sim.WritingNow(unread) && !sim.WrittenSince(unread, mark);
    }
}
