namespace Ariel.Game;

/// <summary>A rule's answers within one read epoch (<see cref="Simulation.ReadEpoch"/>). While the epoch stays open the
/// state cannot change, so an answer derived from it holds; tables live on the active epoch or read span and are
/// discarded when it ends, so dead simulations are never pinned on idle threads. Outside an epoch nothing is kept and
/// every call computes afresh. A stored value is handed to every later asker in the epoch, so it must be immutable or
/// copied by the caller.</summary>
public sealed class ReadEpochMemo<TKey, TValue> where TKey : notnull
{
    /// <summary>The epoch's value for <paramref name="key"/>, made by <paramref name="create"/> on the first ask.</summary>
    public TValue GetOrAdd<TArg>(Simulation sim, TKey key, TArg arg, Func<Simulation, TKey, TArg, TValue> create)
    {
        var cache = sim.CurrentEpochCache(out long epoch);
        if (cache is null) return create(sim, key, arg);
        var table = cache.Table<TKey, TValue>(this);
        if (table.TryGetValue(key, out var value)) return value;
        value = create(sim, key, arg);
        if (sim.ReadEpoch == epoch) table[key] = value;
        return value;
    }

    /// <summary>Whether the open epoch already holds a value for <paramref name="key"/>; never outside an epoch.</summary>
    public bool TryGet(Simulation sim, TKey key, out TValue value)
    {
        var cache = sim.CurrentEpochCache(out _);
        if (cache is not null && cache.TryGetTable<TKey, TValue>(this, out var table))
            return table!.TryGetValue(key, out value!);
        value = default!;
        return false;
    }

    /// <summary>Keep <paramref name="value"/> for the rest of the open epoch; does nothing outside one.</summary>
    public void Set(Simulation sim, TKey key, TValue value)
    {
        var cache = sim.CurrentEpochCache(out _);
        if (cache is not null) cache.Table<TKey, TValue>(this)[key] = value;
    }
}
