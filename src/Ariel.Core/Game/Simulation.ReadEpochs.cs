using System.Collections.Concurrent;

namespace Ariel.Game;

/// <summary>Per-epoch memo storage owned by a <see cref="Simulation"/> (or an active read span) and discarded when the
/// epoch or span ends. Keeping tables here rather than in per-memo <see cref="ThreadLocal{T}"/> fields ensures dead
/// simulations and speculative forks are never pinned on idle threadpool threads and avoids <see cref="ThreadLocal{T}"/>
/// slot leaks when rule services are instantiated per <see cref="Content.ContentDb"/>.</summary>
internal sealed class ReadEpochCache
{
    public long Epoch { get; }
    private readonly ConcurrentDictionary<object, object> _memos = new(ReferenceEqualityComparer.Instance);

    public ReadEpochCache(long epoch) => Epoch = epoch;

    public ConcurrentDictionary<TKey, TValue> Table<TKey, TValue>(object memo) where TKey : notnull
    {
        if (_memos.TryGetValue(memo, out var existing))
            return (ConcurrentDictionary<TKey, TValue>)existing;
        return (ConcurrentDictionary<TKey, TValue>)_memos.GetOrAdd(
            memo, static _ => new ConcurrentDictionary<TKey, TValue>());
    }

    public bool TryGetTable<TKey, TValue>(object memo, out ConcurrentDictionary<TKey, TValue>? table) where TKey : notnull
    {
        if (_memos.TryGetValue(memo, out var existing))
        {
            table = (ConcurrentDictionary<TKey, TValue>)existing;
            return true;
        }
        table = null;
        return false;
    }
}

/// <summary>A span in which the caller that opened it promises not to write the game state, so rules may reuse what
/// they derived from it. Drawing from the RNG stream is not a write of the state: rules derive nothing from it, and AI
/// planners draw from it while planning. The kernel ends the span itself before any write it performs: every command (<see
/// cref="Simulation.TryApply"/>), every turn rollover and every wholesale state replacement. Disposing the handle ends
/// it early; a handle whose span already ended does nothing.</summary>
public readonly struct ReadEpochScope : IDisposable
{
    private readonly Simulation? _sim;
    private readonly long _epoch;
    internal ReadEpochScope(Simulation sim, long epoch) { _sim = sim; _epoch = epoch; }
    /// <summary>End the span if it is still the open one.</summary>
    public void Dispose() => _sim?.EndReadEpoch(_epoch);
}

/// <summary>A read span (<see cref="Simulation.OpenReadSpan"/>): one bracketed, read-only query on one thread.
/// Disposing it ends the span if it is still open; a handle that opened nothing does nothing.</summary>
public readonly struct ReadSpanScope : IDisposable
{
    private readonly Simulation? _sim;
    private readonly long _epoch;
    internal ReadSpanScope(Simulation sim, long epoch) { _sim = sim; _epoch = epoch; }
    /// <summary>End the span if it is still this thread's open one.</summary>
    public void Dispose() => _sim?.EndReadSpan(_epoch);
}

/// <summary>Snapshot of a parent thread's active read span, passed to worker threads in a parallel read-only loop via
/// <see cref="Simulation.JoinReadSpan"/> so workers participate in the same epoch and share its memoized answers.</summary>
public readonly struct ReadSpanToken
{
    internal readonly Simulation? Sim;
    internal readonly long Epoch;
    internal readonly ReadEpochCache? Cache;
    internal ReadSpanToken(Simulation sim, long epoch, ReadEpochCache cache) { Sim = sim; Epoch = epoch; Cache = cache; }
}

public sealed partial class Simulation
{
    private long _epochs, _readEpoch;
    private ReadEpochCache? _epochCache;
    private ulong _epochHash;
    // The read span open on this thread, if any: one per thread, for one simulation.
    [ThreadStatic] private static Simulation? t_spanSim;
    [ThreadStatic] private static long t_spanEpoch;
    [ThreadStatic] private static ReadEpochCache? t_spanCache;
    [ThreadStatic] private static ulong t_spanHash;
    [ThreadStatic] private static bool t_spanVerify;

    /// <summary>The open read epoch, or this thread's open read span (<see cref="OpenReadSpan"/>), or 0 when neither
    /// is open. A rule may key memoised reads on (this simulation, this value) and reuse them while it stays the same:
    /// no write happens until it changes. The value of an ended epoch or span is never reused.</summary>
    public long ReadEpoch => _readEpoch != 0 ? _readEpoch : ReferenceEquals(t_spanSim, this) ? t_spanEpoch : 0;

    /// <summary>The active memo cache for this thread's open epoch or span on this simulation, or null outside one.</summary>
    internal ReadEpochCache? CurrentEpochCache(out long epoch)
    {
        if (_epochCache is { } cache)
        {
            epoch = cache.Epoch;
            return cache;
        }
        if (ReferenceEquals(t_spanSim, this) && t_spanCache is { } spanCache)
        {
            epoch = spanCache.Epoch;
            return spanCache;
        }
        epoch = 0;
        return null;
    }

    /// <summary>When set, opening a read epoch hashes the state (without the RNG words) and ending one hashes it again,
    /// throwing if anything changed in between: a write that bypassed the kernel while a caller had promised none. Costs two state hashes
    /// per epoch, so it is for tests and verification runs. Not saved.</summary>
    public bool VerifyReadEpochs { get; set; }

    /// <summary>Open a read epoch, ending any open one. The caller promises not to write the state, directly or through
    /// services, until it disposes the handle; commands it issues end the epoch first. Inside a command, which may
    /// write, no epoch opens and the handle does nothing.</summary>
    public ReadEpochScope OpenReadEpoch()
    {
        EndReadEpoch();
        if (_commandDepth > 0) return default;
        long epoch = Interlocked.Increment(ref _epochs);
        _epochCache = new ReadEpochCache(epoch);
        _readEpoch = epoch;
        if (VerifyReadEpochs) _epochHash = StateHasher.Hash(State);
        return new ReadEpochScope(this, epoch);
    }

    internal void EndReadEpoch(long epoch)
    {
        if (_readEpoch == epoch) EndReadEpoch();
    }

    /// <summary>Open a read span on this thread for one bracketed query that only reads, unless an epoch or a span is
    /// already open, in which case the query reads under that one and the handle does nothing. Unlike an epoch, a
    /// span is seen only by the thread that opened it and may open inside a command: its opener disposes it before
    /// returning, so it never spans a write. Several threads may each hold their own span over one simulation as long
    /// as none writes, which any concurrent read already requires.</summary>
    public ReadSpanScope OpenReadSpan()
    {
        if (ReadEpoch != 0) return default;
        long epoch = Interlocked.Increment(ref _epochs);
        bool verify = VerifyReadEpochs;
        if (verify) t_spanHash = StateHasher.Hash(State);
        (t_spanSim, t_spanEpoch, t_spanCache, t_spanVerify) = (this, epoch, new ReadEpochCache(epoch), verify);
        return new ReadSpanScope(this, epoch);
    }

    /// <summary>Capture this thread's active read span so worker threads in a parallel read-only loop can join it via
    /// <see cref="JoinReadSpan"/>. Returns default when a simulation-wide read epoch is already open (workers see it
    /// directly) or when no read span is open on this thread.</summary>
    public ReadSpanToken CaptureReadSpan() =>
        _readEpoch == 0 && ReferenceEquals(t_spanSim, this) && t_spanCache is { } cache
            ? new ReadSpanToken(this, t_spanEpoch, cache)
            : default;

    /// <summary>Join a parent thread's read span on a worker thread for the duration of a parallel read-only loop.
    /// Always dispose the returned handle before the worker returns to the thread pool.</summary>
    public ReadSpanScope JoinReadSpan(ReadSpanToken token)
    {
        if (token.Cache is null || !ReferenceEquals(token.Sim, this) || ReadEpoch != 0) return default;
        (t_spanSim, t_spanEpoch, t_spanCache, t_spanVerify) = (this, token.Epoch, token.Cache, false);
        return new ReadSpanScope(this, token.Epoch);
    }

    internal void EndReadSpan(long epoch)
    {
        if (ReferenceEquals(t_spanSim, this) && t_spanEpoch == epoch) EndReadSpan();
    }

    /// <summary>End this thread's open span over this simulation, if any.</summary>
    private void EndReadSpan()
    {
        if (!ReferenceEquals(t_spanSim, this)) return;
        long epoch = t_spanEpoch;
        bool verify = t_spanVerify;
        (t_spanSim, t_spanEpoch, t_spanCache, t_spanVerify) = (null, 0, null, false);
        if (verify && VerifyReadEpochs && StateHasher.Hash(State) != t_spanHash)
            throw new InvalidOperationException($"The state changed during read span {epoch} without a command");
    }

    /// <summary>End the open epoch and this thread's open span, if any. Called before every kernel write.</summary>
    internal void EndReadEpoch()
    {
        EndReadSpan();
        if (_readEpoch == 0) return;
        long epoch = _readEpoch;
        _readEpoch = 0;
        _epochCache = null;
        if (VerifyReadEpochs && StateHasher.Hash(State) != _epochHash)
            throw new InvalidOperationException($"The state changed during read epoch {epoch} without a command");
    }
}
