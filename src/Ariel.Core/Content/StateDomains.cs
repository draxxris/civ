using System.Text.Json.Nodes;

namespace Ariel.Content;

/// <summary>A named part of the game state, registered by the module that owns its meaning, so that writers can say
/// they write only inside it and readers can say they never read it (<see cref="Game.Simulation"/>, "Write windows").
/// <see cref="Paths"/> locate its fields in the canonical state JSON, from the state's root: segments are separated by
/// <c>/</c>, <c>*</c> matches every element of an array or every property of an object, and the last segment names
/// the field (<c>Cities/*/Worked</c>, <c>Cities/*/Extensions/{module}:{component}/{field}</c>). The paths are used only
/// to verify declarations; they do not route writes. A field belongs to at most one domain, and everything that no
/// domain names is the state's remainder, which every reader reads.</summary>
/// <para>A private domain (<see cref="Private"/>) is never read by a modifier source or kept query, nor by anything
/// either asks (<see cref="IStateReader"/>); turn systems, commands and their validation, unit calculations (never
/// kept) and planning code of any module may read it: the computer player's saved intent, or a tally only its own
/// turn system spends, for instance. Every reader counts it as unread without
/// naming it.</para>
/// <para>A domain may also hold the order of an id-keyed list (<see cref="Orders"/>): which place each element has,
/// but not which elements the list holds, nor any of their fields. No field path can name a list's order, so
/// verification compares such a list matched by each element's <c>Id</c> once a window that declares the order closes.
/// A writer that only moves an element within the list, as an upgrade does by removing a unit and adding it again, can
/// then declare what it writes; one that adds or removes an element writes the list's membership, which no domain
/// holds.</para>
public sealed record StateDomain(string Id, IReadOnlyList<string> Paths, bool Private = false)
{
    /// <summary>The lists whose element order this domain holds, by their paths from the state's root (<c>Units</c>).
    /// Each element is an object with an integer <c>Id</c>, which no domain may hold.</summary>
    public IReadOnlyList<string> Orders { get; init; } = [];
}

/// <summary>A rule that reads the state and can say which state domains it never reads, directly or through any rule
/// it asks: a modifier source, or a provider another module's rule calls while it computes.</summary>
public interface IStateReader
{
    /// <summary>The state domains (<see cref="StateDomain"/>) this reader never reads, directly or through any rule it
    /// asks, given the loaded content: a reader that calls other modules' providers must leave out what any of them
    /// may read (<see cref="StateDomainRegistry.UnreadByAll(IReadOnlyList{string}, ContentDb, IEnumerable{object})"/>). Null, the default, declares nothing. A wrong
    /// declaration makes the game use stale answers; <see cref="Game.Simulation.VerifyWrites"/> catches it where a run
    /// exercises it. An id no loaded module registered declares nothing. The declaration covers the calculations the
    /// kernel keeps across writes, city, player and team ones (<see cref="ModifierSink.Collect(ModifierContext)"/>): what a source
    /// reads for a unit or plot calculation, such as the unit itself, does not count, because those are never kept.</summary>
    IReadOnlyList<string>? UnreadDomains(ContentDb content) => null;
}

/// <summary>A part of a plot yield calculation that can say which state domains it never reads there, directly or
/// through any rule it asks: a modifier source that contributes to plot calculations
/// (<see cref="IModifierSource.ContributesTo"/>), a rule that adjusts a plot's yields after them, or a rule the
/// calculation asks, such as irrigation. <see cref="IStateReader.UnreadDomains"/> covers only the city, player and team
/// calculations the kernel keeps; this covers the plot calculation, whose yields the rules keep per player and plot
/// across writes (a <see cref="Game.KeptQuery{TKey,TValue}"/>) under what every part declares
/// (<see cref="StateDomainRegistry.UnreadByAll(IReadOnlyList{string}, IEnumerable{object}, Func{object, IReadOnlyList{string}?})"/>).
/// A part that is not one of these, or declares nothing (null, the default), may read everything, and then the plot
/// yields are kept only across private writes. A wrong declaration makes the game use stale yields;
/// <see cref="Game.Simulation.VerifyWrites"/> computes every reused one again and throws where a run exercises
/// it.</summary>
public interface IPlotStateReader
{
    /// <summary>The state domains this part never reads while it computes a plot's yields, given the loaded content.
    /// Null declares nothing.</summary>
    IReadOnlyList<string>? UnreadForPlots(ContentDb content) => null;
}

/// <summary>The state domains the kernel itself owns and writes, outside any module: what its own bookkeeping
/// windows declare (<see cref="Game.Simulation"/>, "Write windows"). Every registry holds them.</summary>
public static class KernelStateDomains
{
    /// <summary>The owner prefix of the kernel's domain ids.</summary>
    public const string Owner = "kernel";
    /// <summary>Where the turn stands: which players have ended it (<c>Players/*/EndedTurn</c>) and the turn order's
    /// segments and active segment (<c>TurnOrder</c>). Private: no modifier source or kept query reads it, only the
    /// kernel, command validation and planners do, so ending a player's turn or passing a segment leaves every kept
    /// answer standing.</summary>
    public const string TurnProgress = "kernel:turn_progress";
    internal static readonly IReadOnlyList<string> TurnProgressPaths = ["Players/*/EndedTurn", "TurnOrder"];
    /// <summary>The order of the unit list (<c>Units</c>), and nothing else: not which units it holds, nor their
    /// fields. Removing a unit and adding it again, as an upgrade does, moves it to the end of the list and every later
    /// unit up one place. Private: no modifier source or kept query depends on the order, since each one that walks the
    /// units counts them, sums integers over them, tests whether any matches or collects them into a set. Turn systems,
    /// commands and planners walk the list in order, and they may.</summary>
    public const string UnitOrder = "kernel:unit_order";
    internal static readonly IReadOnlyList<string> UnitOrderLists = ["Units"];
    /// <summary>Declarations, one list each, so the kernel resolves each once.</summary>
    public static readonly IReadOnlyList<string> TurnProgressOnly = [TurnProgress];
}

/// <summary>The registered state domains, at most <see cref="Capacity"/>, each with a bit in a <see cref="ulong"/>
/// mask. A declaration names domains by id; the registry resolves a list to its mask once per list instance.</summary>
public sealed class StateDomainRegistry
{
    /// <summary>The most domains a ruleset may register: one bit each in a 64-bit mask.</summary>
    public const int Capacity = 64;
    private readonly List<StateDomain> _domains = new();
    private readonly Dictionary<string, int> _index = new(StringComparer.Ordinal);
    private readonly System.Runtime.CompilerServices.ConditionalWeakTable<IReadOnlyList<string>, StrongBox> _masks = new();
    private bool _frozen;

    private sealed class StrongBox(ulong value, bool unknown) { public readonly ulong Value = value; public readonly bool Unknown = unknown; }

    /// <summary>A registry that holds the kernel's own domains (<see cref="KernelStateDomains"/>) before any module
    /// registers its own.</summary>
    public StateDomainRegistry()
    {
        Register(new(KernelStateDomains.TurnProgress, KernelStateDomains.TurnProgressPaths, Private: true), KernelStateDomains.Owner);
        Register(new(KernelStateDomains.UnitOrder, [], Private: true) { Orders = KernelStateDomains.UnitOrderLists }, KernelStateDomains.Owner);
    }

    /// <summary>Registered domains in registration order; a domain's bit is its index.</summary>
    public IReadOnlyList<StateDomain> All => _domains;

    /// <summary>The mask of the private domains, which every reader counts as unread.</summary>
    public ulong PrivateMask { get; private set; }

    /// <summary>The mask of every registered domain.</summary>
    public ulong AllMask => _domains.Count == Capacity ? ulong.MaxValue : (1UL << _domains.Count) - 1;

    internal void Register(StateDomain domain, string owner)
    {
        if (_frozen) throw new InvalidOperationException("State domain registry is frozen");
        if (!domain.Id.StartsWith(owner + ":", StringComparison.Ordinal) || domain.Id.Length == owner.Length + 1)
            throw new ArgumentException($"State domain '{domain.Id}' must belong to '{owner}'");
        if (_index.ContainsKey(domain.Id)) throw new InvalidOperationException($"Duplicate state domain '{domain.Id}'");
        if (_domains.Count == Capacity) throw new InvalidOperationException($"More than {Capacity} state domains");
        if (domain.Paths.Count == 0 && domain.Orders.Count == 0) throw new ArgumentException($"State domain '{domain.Id}' names no field");
        foreach (var path in domain.Paths.Concat(domain.Orders))
            if (path.Length == 0 || path.Split('/').Any(s => s.Length == 0) || path.EndsWith('*'))
                throw new ArgumentException($"State domain '{domain.Id}' has a malformed path '{path}'");
        foreach (var other in _domains)
        {
            foreach (var path in domain.Paths)
                if (other.Paths.Any(p => Overlap(p, path)) || other.Orders.Any(list => OrderOverlap(list, path)))
                    throw new ArgumentException($"State domain '{domain.Id}' path '{path}' overlaps '{other.Id}'");
            foreach (var list in domain.Orders)
                if (other.Orders.Any(o => SameList(o, list)) || other.Paths.Any(p => OrderOverlap(list, p)))
                    throw new ArgumentException($"State domain '{domain.Id}' order of '{list}' overlaps '{other.Id}'");
        }
        if (domain.Private) PrivateMask |= 1UL << _domains.Count;
        _index.Add(domain.Id, _domains.Count);
        _domains.Add(domain);
    }

    internal void Freeze() => _frozen = true;

    /// <summary>The mask of the listed domain ids. An id no loaded module registered is left out, and
    /// <paramref name="unknown"/> says so: a domain that is not registered names no field, so what a declaration meant
    /// by it lies in the state's remainder. A writer that names one therefore writes the remainder, and a reader that
    /// names one as unread declares nothing by it.</summary>
    public ulong Mask(IReadOnlyList<string> ids, out bool unknown)
    {
        var box = _masks.GetValue(ids, list =>
        {
            ulong mask = 0;
            bool missing = false;
            foreach (var id in list)
                if (_index.TryGetValue(id, out int bit)) mask |= 1UL << bit;
                else missing = true;
            return new StrongBox(mask, missing);
        });
        unknown = box.Unknown;
        return box.Value;
    }

    /// <summary>The domains a reader never reads, as a mask: what it declares, and every private domain.</summary>
    public ulong UnreadMask(IStateReader reader, ContentDb content) =>
        (reader.UnreadDomains(content) is { } ids ? Mask(ids, out _) : 0UL) | PrivateMask;

    /// <summary>The ids in <paramref name="own"/> that every one of <paramref name="providers"/> also declares unread:
    /// what a reader that calls those providers may declare. A provider that is not an <see cref="IStateReader"/>, or
    /// declares nothing, leaves nothing.</summary>
    public static IReadOnlyList<string> UnreadByAll(IReadOnlyList<string> own, ContentDb content, IEnumerable<object> providers) =>
        UnreadByAll(own, providers, provider => (provider as IStateReader)?.UnreadDomains(content));

    /// <summary>The ids in <paramref name="own"/> that every one of <paramref name="providers"/> also declares unread
    /// by <paramref name="declaration"/>, which gives null for a provider that declares nothing and so leaves
    /// nothing: the same rule as for <see cref="IStateReader"/> providers, for another kind of declaration
    /// (<see cref="IPlotStateReader"/>).</summary>
    public static IReadOnlyList<string> UnreadByAll(IReadOnlyList<string> own, IEnumerable<object> providers,
        Func<object, IReadOnlyList<string>?> declaration)
    {
        IEnumerable<string> result = own;
        foreach (var provider in providers)
        {
            if (declaration(provider) is not { } theirs) return [];
            result = result.Intersect(theirs, StringComparer.Ordinal);
        }
        return result.ToArray();
    }

    /// <summary>Whether a domain id is registered.</summary>
    public bool Contains(string id) => _index.ContainsKey(id);

    /// <summary>Remove every field of the domains in <paramref name="mask"/> from a state JSON tree, so that what is
    /// left can be compared before and after a write that declared only those domains. A list whose order one of them
    /// holds is sorted by its elements' ids instead, so that what is left compares the list matched by id.</summary>
    public void Strip(JsonNode root, ulong mask)
    {
        for (int i = 0; i < _domains.Count; i++)
            if ((mask & (1UL << i)) != 0)
            {
                foreach (var path in _domains[i].Paths) Strip(root, path.Split('/'), 0);
                foreach (var list in _domains[i].Orders) SortById(root, list.Split('/'), 0);
            }
    }

    private static void SortById(JsonNode? node, string[] segments, int at)
    {
        if (node is null) return;
        if (at == segments.Length)
        {
            if (node is not JsonArray array) return;
            var items = array.ToArray();
            array.Clear();
            foreach (var item in items.OrderBy(item => long.Parse(item!["Id"]!.ToJsonString(), System.Globalization.CultureInfo.InvariantCulture)))
                array.Add(item);
            return;
        }
        if (segments[at] == "*")
        {
            if (node is JsonArray all) foreach (var item in all) SortById(item, segments, at + 1);
            else if (node is JsonObject every) foreach (var (_, value) in every) SortById(value, segments, at + 1);
        }
        else if (node is JsonObject obj && obj.TryGetPropertyValue(segments[at], out var child)) SortById(child, segments, at + 1);
    }

    private static void Strip(JsonNode? node, string[] segments, int at)
    {
        if (node is null) return;
        string segment = segments[at];
        bool last = at == segments.Length - 1;
        if (segment == "*")
        {
            if (node is JsonArray array) foreach (var item in array) Strip(item, segments, at + 1);
            else if (node is JsonObject all) foreach (var (_, value) in all) Strip(value, segments, at + 1);
            return;
        }
        if (node is not JsonObject obj) return;
        if (last) obj.Remove(segment);
        else if (obj.TryGetPropertyValue(segment, out var child)) Strip(child, segments, at + 1);
    }

    // A list's order overlaps a field path that holds the whole list (the list itself, or an object that contains it)
    // or names its elements' ids, by which verification matches them.
    private static bool OrderOverlap(string list, string path)
    {
        var x = list.Split('/'); var y = path.Split('/');
        if (y.Length != x.Length + 2 && y.Length > x.Length) return false;
        for (int i = 0; i < Math.Min(x.Length, y.Length); i++)
            if (x[i] != y[i] && x[i] != "*" && y[i] != "*") return false;
        return y.Length <= x.Length || (y[x.Length] == "*" && y[^1] == "Id");
    }

    // Two orders overlap when they may name the same list.
    private static bool SameList(string a, string b)
    {
        var x = a.Split('/'); var y = b.Split('/');
        if (x.Length != y.Length) return false;
        for (int i = 0; i < x.Length; i++)
            if (x[i] != y[i] && x[i] != "*" && y[i] != "*") return false;
        return true;
    }

    // Two paths overlap when one names a field the other contains or the same field.
    private static bool Overlap(string a, string b)
    {
        var x = a.Split('/'); var y = b.Split('/');
        for (int i = 0; i < Math.Min(x.Length, y.Length); i++)
            if (x[i] != y[i] && x[i] != "*" && y[i] != "*") return false;
        return true;
    }
}
