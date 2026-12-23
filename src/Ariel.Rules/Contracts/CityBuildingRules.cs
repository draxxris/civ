using Ariel.Content;
using B = Ariel.Content.Schema.BuildingDef;

namespace Ariel.Game;

/// <summary>Resolves activity within a supplied building set without querying empire grants or modifiers.</summary>
public static class CityBuildingRules
{
    /// <summary>The buildings a city actually runs, as the city rules decide: empire grants, power, replacement and
    /// extension included, in ordinal id order. Every rule that asks which buildings work must ask this, so the mods
    /// asking it declare the city rules as a dependency. <see cref="Active"/> only resolves a set the caller supplies.</summary>
    public static IReadOnlyList<B> Running(Simulation sim, City city) =>
        sim.Rules().CityBuildings.ActiveBuildings(sim, city.Id)
            .Order(StringComparer.Ordinal).Select(sim.Content.Get<B>).ToArray();

    /// <summary>Whether any building the city could run (<see cref="ICityBuildingService.CandidateBuildings"/>) matches.
    /// <see cref="Running"/> only narrows those, so a rule that adds something for matching buildings can pass over a
    /// city where this is false without resolving its running set, the expensive part of visiting every city of an
    /// empire.</summary>
    public static bool MayRun(Simulation sim, City city, Func<B, bool> match)
    {
        foreach (var id in sim.Rules().CityBuildings.CandidateBuildings(sim, city.Id))
            if (match(sim.Content.Get<B>(id))) return true;
        return false;
    }

    public static IReadOnlyList<B> Active(Simulation sim, City city, IEnumerable<string> buildings) =>
        new Selection(sim, city, buildings).Active();

    public static IReadOnlyList<B> Effective(Simulation sim, City city, IEnumerable<string> buildings) =>
        new Selection(sim, city, buildings).Effective();

    /// <summary>Whether the replacer replaces the building: the building names the replacer or its class in its own
    /// <c>ReplacedBy</c> (the Forge names the Factory), or the replacer names the building or its class in
    /// <c>ReplaceBuildings</c>, as a mod's building does about the base buildings it replaces (a religion's temple and
    /// the Fire Pit).</summary>
    public static bool Replaces(B replacer, B building) => replacer.Id != building.Id
        && (building.ReplacedBy.Contains(replacer.DefaultBuilding, StringComparer.Ordinal)
            || building.ReplacedBy.Contains(replacer.Id, StringComparer.Ordinal)
            || replacer.ReplaceBuildings.GetValueOrDefault(building.DefaultBuilding)
            || replacer.ReplaceBuildings.GetValueOrDefault(building.Id));

    /// <summary>A wonder is a building the world, a team or a player may hold only so many of. A building that declares
    /// no limit of its own covers its copies with `ClassLimits.NoLimit` (corporation buildings, the palace) and is not a
    /// wonder however tight its unused limit is, which is also why such a building never uses wonder capacity.</summary>
    public static bool IsWonder(B building) => !building.Limits.NoLimit
        && (building.Limits.World >= 0 || building.Limits.Team >= 0 || building.Limits.Player >= 0);

    /// <summary>Every building of the content that replaces <paramref name="building"/> (<see cref="Replaces"/>), in
    /// ordinal id order. The relation is the content's alone, so it is worked out once per content database: most
    /// buildings have no replacer at all, and a selection asked each of them about every replacing building it held.</summary>
    private static IReadOnlyList<B> ReplacersOf(ContentDb content, B building) =>
        ReplacerTables.GetValue(content, BuildReplacers).GetValueOrDefault(building.Id, []);
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<ContentDb, Dictionary<string, B[]>> ReplacerTables = new();
    // Inverts the two ways a replacement is named: the replaced building's ReplacedBy and the replacer's
    // ReplaceBuildings (each a building id or class). Replaces is asked of every pair found, so the relation is its own.
    private static Dictionary<string, B[]> BuildReplacers(ContentDb content)
    {
        var all = content.Get<B>().All.ToArray();
        var named = new Dictionary<string, List<B>>(StringComparer.Ordinal);
        foreach (var building in all)
        {
            Add(building.DefaultBuilding, building);
            if (building.Id != building.DefaultBuilding) Add(building.Id, building);
        }
        var found = new Dictionary<string, SortedDictionary<string, B>>(StringComparer.Ordinal);
        foreach (var replacer in all)
            foreach (var (name, replaces) in replacer.ReplaceBuildings)
                if (replaces && named.TryGetValue(name, out var buildings))
                    foreach (var building in buildings) Found(replacer, building);
        foreach (var building in all)
            foreach (var name in building.ReplacedBy)
                if (named.TryGetValue(name, out var replacers))
                    foreach (var replacer in replacers) Found(replacer, building);
        return found.ToDictionary(p => p.Key, p => p.Value.Values.ToArray(), StringComparer.Ordinal);

        void Add(string name, B building)
        {
            if (!named.TryGetValue(name, out var list)) named[name] = list = [];
            list.Add(building);
        }
        void Found(B replacer, B building)
        {
            if (!Replaces(replacer, building)) return;
            if (!found.TryGetValue(building.Id, out var replacers)) found[building.Id] = replacers = new(StringComparer.Ordinal);
            replacers[replacer.Id] = replacer;
        }
    }

    private sealed class Selection(Simulation sim, City city, IEnumerable<string> ids)
    {
        private readonly B[] _buildings = ids.Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).Select(sim.Content.Get<B>).ToArray();
        // The ids of the set, made when a building of it first has a replacer in the content.
        private HashSet<string>? _ids;
        private readonly Dictionary<string, bool> _active = new(StringComparer.Ordinal);
        private readonly HashSet<string> _visiting = new(StringComparer.Ordinal);

        public IReadOnlyList<B> Active() => _buildings.Where(IsActive).ToArray();
        public IReadOnlyList<B> Effective() => _buildings.Where(b => HasBase(b) && !HasReplacer(b)).ToArray();

        private bool IsActive(B building)
        {
            if (_active.TryGetValue(building.Id, out bool active)) return active;
            // Invalid cyclic extensions/replacements cannot recurse indefinitely.
            if (!_visiting.Add(building.Id)) return false;
            active = IsBaseActive(building) && HasBase(building) && !HasReplacer(building);
            _visiting.Remove(building.Id);
            _active[building.Id] = active;
            return active;
        }

        private bool IsBaseActive(B building)
        {
            if (building.ObsoleteTech is { } tech && sim.KnowsTech(city.Owner, tech)) return false;
            return !building.RequiresActiveCivics || sim.Content.Requirements.PassesKind(building.Requirements,
                new(sim, city.Owner, city, sim.State.Grid.TileAt(city.Position)), "civic");
        }

        private bool HasBase(B building) => building.ExtendsBuildingClass is not { Length: > 0 } category
            || _buildings.Any(b => b.Id != building.Id && (b.DefaultBuilding == category || b.Id == category) && IsActive(b));

        // The content's replacers of the building that the set holds, in the set's own ordinal order, so the same
        // activity checks run in the same sequence as a scan of the whole set: with a cyclic replacement, which one
        // is asked first decides the answer.
        private bool HasReplacer(B building)
        {
            var replacers = ReplacersOf(sim.Content, building);
            if (replacers.Count == 0) return false;
            _ids ??= _buildings.Select(b => b.Id).ToHashSet(StringComparer.Ordinal);
            foreach (var replacer in replacers)
                if (_ids.Contains(replacer.Id) && IsActive(replacer)) return true;
            return false;
        }
    }
}
