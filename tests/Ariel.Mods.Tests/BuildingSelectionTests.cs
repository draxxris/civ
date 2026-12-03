using System.Collections.Immutable;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using S = Ariel.Content.Schema;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Which of a set of buildings run and which count, with replacements and extensions that form cycles. Such
/// content is invalid but must not hang, and which building is asked first decides the answer, so the city rules must
/// ask in the order a scan of the whole set asked: this compares them with that scan for every set.</summary>
public sealed class BuildingSelectionTests
{
    private static readonly Lazy<ContentDb> Content = new(() =>
    {
        var loaded = new LoadedMods();
        var source = new ModSource { Manifest = new() { Id = "cycle", Version = "1", References = ["research", "foundation", "cities", "world"] },
            Root = loaded.Root, Instance = new CycleMod() };
        return ModLoader.Build(loaded.Sources.Append(source));
    });
    private static readonly string[] Ids = ["cycle:a", "cycle:b", "cycle:c", "cycle:d", "cycle:e", "cycle:f", "cycle:g", "cycle:h"];

    [Fact]
    public void Running_and_counted_sets_match_a_scan_of_the_whole_set_for_every_cyclic_set()
    {
        var sim = P7ModFixture.Scenario(Content.Value);
        var city = P7ModFixture.City(sim, 39);
        var service = sim.Content.Services.Get<ICityBuildingService>().Single();
        for (int mask = 0; mask < 1 << Ids.Length; mask++)
        {
            var ids = Ids.Where((_, i) => (mask & 1 << i) != 0).ToArray();
            city.Buildings.Clear();
            city.Buildings.AddRange(ids);
            // Each answer resolves a set of its own, as the city rules do.
            Assert.Equal(new Scan(sim.Content, ids).Active(), service.ActiveBuildings(sim, city.Id));
            Assert.Equal(new Scan(sim.Content, ids).Effective(), service.EffectiveBuildings(sim, city.Id));
        }
    }

    /// <summary>The scan the city rules made before the content's replacers were indexed: every building of the set,
    /// in ordinal order, asked whether it replaces the one in question. None of these buildings needs a tech or a
    /// civic, so a building's own activity is always true.</summary>
    private sealed class Scan(ContentDb content, IEnumerable<string> ids)
    {
        private readonly S.BuildingDef[] _buildings = ids.Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal)
            .Select(content.Get<S.BuildingDef>).ToArray();
        private readonly Dictionary<string, bool> _active = new(StringComparer.Ordinal);
        private readonly HashSet<string> _visiting = new(StringComparer.Ordinal);
        public string[] Active() => _buildings.Where(IsActive).Select(b => b.Id).ToArray();
        public string[] Effective() => _buildings.Where(b => HasBase(b) && !HasReplacer(b)).Select(b => b.Id).ToArray();
        private bool IsActive(S.BuildingDef building)
        {
            if (_active.TryGetValue(building.Id, out bool active)) return active;
            if (!_visiting.Add(building.Id)) return false;
            active = HasBase(building) && !HasReplacer(building);
            _visiting.Remove(building.Id);
            _active[building.Id] = active;
            return active;
        }
        private bool HasBase(S.BuildingDef building) => building.ExtendsBuildingClass is not { Length: > 0 } category
            || _buildings.Any(b => b.Id != building.Id && (b.DefaultBuilding == category || b.Id == category) && IsActive(b));
        private bool HasReplacer(S.BuildingDef building) =>
            _buildings.Any(replacer => CityBuildingRules.Replaces(replacer, building) && IsActive(replacer));
    }

    private sealed class CycleMod : IMod
    {
        public void Register(IModContext context)
        {
            var buildings = context.Content<S.BuildingDef>();
            static ImmutableDictionary<string, bool> Of(params string[] ids) => ids.ToImmutableDictionary(id => id, _ => true);
            // a, b and c replace each other in a ring; d is replaced by e, which names it from its own side, and e
            // replaces a's class; f extends c's class and replaces e; g names h with a false entry, which replaces
            // nothing, and h shares a's class, so whatever replaces the class replaces it too.
            buildings.Register(new() { Id = "cycle:a", DefaultBuilding = "cycle:a", Cost = 1, ReplaceBuildings = Of("cycle:b") });
            buildings.Register(new() { Id = "cycle:b", DefaultBuilding = "cycle:b", Cost = 1, ReplaceBuildings = Of("cycle:c") });
            buildings.Register(new() { Id = "cycle:c", DefaultBuilding = "cycle:c", Cost = 1, ReplaceBuildings = Of("cycle:a") });
            buildings.Register(new() { Id = "cycle:d", DefaultBuilding = "cycle:d", Cost = 1, ReplacedBy = ["cycle:e"] });
            buildings.Register(new() { Id = "cycle:e", DefaultBuilding = "cycle:e", Cost = 1, ReplaceBuildings = Of("cycle:a") });
            buildings.Register(new() { Id = "cycle:f", DefaultBuilding = "cycle:f", Cost = 1, ExtendsBuildingClass = "cycle:c",
                ReplaceBuildings = Of("cycle:e") });
            buildings.Register(new() { Id = "cycle:g", DefaultBuilding = "cycle:g", Cost = 1,
                ReplaceBuildings = ImmutableDictionary<string, bool>.Empty.Add("cycle:h", false), ReplacedBy = ["cycle:f"] });
            buildings.Register(new() { Id = "cycle:h", DefaultBuilding = "cycle:a", Cost = 1, ReplaceBuildings = Of("cycle:f") });
        }
    }
}
