using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

/// <summary>Per-thread memo for one read-only city query. Building activity, power and grants depend on every city
/// of the team, so nested queries would otherwise repeat whole-empire work for each city they visit. A scope only
/// lives inside a read-only call, so the state cannot change while it is open; it is never saved or shared.
/// <para>The outermost query opens a kernel read span (<see cref="Simulation.OpenReadSpan"/>) for its duration, so
/// the modifier sums and connected resource counts it asks again are kept too. While the simulation holds a read
/// epoch (<see cref="Simulation.ReadEpoch"/>), whose opener promises no writes and which the kernel ends before any,
/// every query on a thread shares one scope for that epoch instead, so an AI segment's many queries resolve each city
/// once.</para></summary>
internal sealed class CityReadScope
{
    [ThreadStatic] private static CityReadScope? t_current;
    // The last epoch's scope on this thread. Epoch values are never reused by a simulation, so a stale one never
    // matches.
    [ThreadStatic] private static CityReadScope? t_epoch;
    private Simulation _sim;
    private long _epoch;
    public readonly Dictionary<City, IReadOnlyList<S.BuildingDef>> Active = new(ReferenceEqualityComparer.Instance);
    public readonly Dictionary<City, IReadOnlyList<S.BuildingDef>> Effective = new(ReferenceEqualityComparer.Instance);
    public readonly Dictionary<City, S.CultureLevelDef> Level = new(ReferenceEqualityComparer.Instance);
    public readonly Dictionary<City, IReadOnlyList<S.BuildingDef>> ActiveWithoutPower = new(ReferenceEqualityComparer.Instance);
    public readonly Dictionary<City, (bool Powered, bool Dirty)> LocalPower = new(ReferenceEqualityComparer.Instance);
    public readonly Dictionary<City, string[]> FreeBuildings = new(ReferenceEqualityComparer.Instance);
    public readonly Dictionary<City, IReadOnlyDictionary<string, int>> Available = new(ReferenceEqualityComparer.Instance);
    public readonly Dictionary<int, SortedSet<string>> GrantCategories = new();
    public readonly Dictionary<int, IReadOnlyDictionary<string, int>> EmpireClasses = new();
    public readonly Dictionary<int, IReadOnlyList<(int City, S.BuildingDef Building)>> Reaching = new();
    public readonly Dictionary<(int Team, int Area), bool> AreaCleanPower = new();
    // Whole city answers. Their results are immutable, and nothing writes while the scope is open, so a city's
    // yields, wellbeing and growth are worked out once per scope however many readers ask: the economy asks yields
    // of every city for each forecast, and growth and the work choice ask wellbeing and yields again.
    public readonly Dictionary<City, CityYieldResult> Yields = new(ReferenceEqualityComparer.Instance);
    public readonly Dictionary<City, CityWellbeing> Wellbeing = new(ReferenceEqualityComparer.Instance);
    public readonly Dictionary<City, CityGrowthResult> Growth = new(ReferenceEqualityComparer.Instance);

    private CityReadScope(Simulation sim, long epoch) { _sim = sim; _epoch = epoch; }

    /// <summary>Run a read-only query inside the current scope for this simulation, opening one if needed.</summary>
    public static T Run<T>(Simulation sim, Func<CityReadScope, T> query)
    {
        if (t_current is { } current && ReferenceEquals(current._sim, sim)) return query(current);
        var previous = t_current;
        // The query only reads, so it runs in a read span: what it derives (this scope, the modifier sums, connected
        // resource counts) is shared by everything it asks, unless an epoch or span already shares more.
        using var span = sim.OpenReadSpan();
        t_current = ForEpoch(sim);
        try { return query(t_current); }
        finally { t_current = previous; }
    }

    private void Reset(Simulation sim, long epoch)
    {
        _sim = sim;
        _epoch = epoch;
        Active.Clear();
        Effective.Clear();
        Level.Clear();
        ActiveWithoutPower.Clear();
        LocalPower.Clear();
        FreeBuildings.Clear();
        Available.Clear();
        GrantCategories.Clear();
        EmpireClasses.Clear();
        Reaching.Clear();
        AreaCleanPower.Clear();
        Yields.Clear();
        Wellbeing.Clear();
        Growth.Clear();
    }

    private static CityReadScope ForEpoch(Simulation sim)
    {
        long epoch = sim.ReadEpoch;
        if (t_epoch is { } scope)
        {
            if (ReferenceEquals(scope._sim, sim) && scope._epoch == epoch) return scope;
            if (!ReferenceEquals(t_current, scope))
            {
                scope.Reset(sim, epoch);
                return scope;
            }
        }
        return t_epoch = new(sim, epoch);
    }

    /// <summary>Memoize one value in a scope table.</summary>
    public static TValue Memo<TKey, TValue>(Dictionary<TKey, TValue> table, TKey key, Func<TValue> compute) where TKey : notnull
    {
        if (table.TryGetValue(key, out var value)) return value;
        value = compute();
        table[key] = value;
        return value;
    }
}
