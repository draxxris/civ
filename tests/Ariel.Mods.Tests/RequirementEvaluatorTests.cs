using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>Every requirement evaluator's bare answer (<see cref="IRequirementEvaluator.Passes"/>) must be its explained
/// answer's success (<see cref="IRequirementEvaluator.Evaluate"/> returning null), and the bare tree answer
/// (<see cref="RequirementService.Passes"/>) the explained tree's (<see cref="RequirementService.Evaluate"/>), for every
/// leaf the content holds, in the subjects the rules ask about: a player alone, each city at its plot, and units at
/// theirs, in a played game.</summary>
public sealed class RequirementEvaluatorTests
{
    // The standard mods with the optional ones whose leaves the AI asks (corporations, espionage, projects), so their
    // evaluators are checked too.
    private static readonly Lazy<ContentDb> Content = new(() => ModLoader.Build(new LoadedMods().Sources.Concat(
        new[] { "Corporations", "Espionage", "ProjectsVictory" }
            .Select(name => ModLoader.FromDirectory(Path.Combine(AppContext.BaseDirectory, "optional-mods", name))))));

    [Fact]
    public void Every_evaluator_answers_bare_exactly_as_it_explains()
    {
        var sim = Played();
        var evaluators = sim.Content.Services.Get<IRequirementEvaluator>().ToDictionary(e => e.Kind, StringComparer.Ordinal);
        var leaves = Leaves(sim.Content, evaluators.Values);
        var contexts = Contexts(sim);
        // A scenario's players hold no cities: a player-wide leaf then counts nothing.
        var empty = GameFactory.Scenario(sim.Content);
        contexts.AddRange(empty.State.Players.Select(p => new RequirementContext(empty, p.Id)));
        var answered = new Dictionary<string, (int Passed, int Failed)>(StringComparer.Ordinal);
        foreach (var leaf in leaves)
        {
            var evaluator = evaluators[leaf.Kind];
            foreach (var context in contexts)
            {
                bool explained = evaluator.Evaluate(leaf, context) is null;
                Assert.True(explained == evaluator.Passes(leaf, context),
                    $"{leaf.Kind} {leaf.Id} (count {leaf.Count}, param {leaf.Param}) for player {context.Player}, city {context.City?.Id}, unit {context.Unit?.Id}");
                var (passed, failed) = answered.GetValueOrDefault(leaf.Kind);
                answered[leaf.Kind] = explained ? (passed + 1, failed) : (passed, failed + 1);
            }
        }
        // The kinds the AI weighs most must have been seen both ways, so neither answer went untested.
        foreach (var kind in new[] { "tech", "civic", "bonus", "building", "building-class", "game-option", "condition", "corporation" })
            Assert.True(answered.TryGetValue(kind, out var seen) && seen.Passed > 0 && seen.Failed > 0, $"{kind} was not seen both passing and failing");
    }

    [Fact]
    public void Every_content_requirement_passes_bare_exactly_as_it_evaluates()
    {
        var sim = Played();
        var requirements = sim.Content.Requirements;
        var trees = Definitions(sim.Content, Types(sim.Content.Services.Get<IRequirementEvaluator>()))
            .Select(d => d.Requirements).OfType<Requirement>().Distinct().ToArray();
        int passed = 0, failed = 0;
        foreach (var context in Contexts(sim))
            foreach (var tree in trees)
            {
                bool explained = requirements.Evaluate(tree, context).Success;
                Assert.Equal(explained, requirements.Passes(tree, context));
                if (explained) passed++; else failed++;
            }
        Assert.True(passed > 0 && failed > 0);
    }

    /// <summary>An industrial start played a dozen turns, so cities hold buildings and resources, and every other city
    /// given branches of two corporations, which none founds so early.</summary>
    private Simulation Played()
    {
        var sim = GameFactory.CreateAi(Content.Value, seed: 5, players: 4, era: "foundation:era_industrial");
        for (int i = 0; i < 12; i++) sim.AdvanceTurn();
        var corporations = sim.Content.Get<Ariel.Mods.Corporations.CorporationDef>().All.Take(2).Select(c => c.Id);
        foreach (var city in sim.State.Cities.Where((_, i) => i % 2 == 0))
            city.Extensions.Set(sim.Content, new Ariel.Mods.Corporations.CorporationCityState { Corporations = new(corporations, StringComparer.Ordinal) });
        return sim;
    }

    private static List<RequirementContext> Contexts(Simulation sim)
    {
        var contexts = new List<RequirementContext>();
        foreach (var player in sim.State.Players)
        {
            contexts.Add(new(sim, player.Id));
            foreach (var city in sim.State.Cities.Where(c => c.Owner == player.Id))
                contexts.Add(new(sim, player.Id, city, sim.State.Grid.TileAt(city.Position)));
            foreach (var unit in sim.State.Units.Where(u => u.Owner == player.Id).Take(4))
                contexts.Add(new(sim, player.Id, Plot: sim.State.Grid.TileAt(unit.Position), Unit: unit));
        }
        return contexts;
    }

    /// <summary>Every leaf of every definition's requirements, and for each evaluator that names definitions, a leaf
    /// for each of them under the counts and parameters leaves use.</summary>
    private static List<Requirement.Leaf> Leaves(ContentDb content, IEnumerable<IRequirementEvaluator> evaluators)
    {
        var leaves = new HashSet<Requirement.Leaf>();
        var all = evaluators.ToArray();
        foreach (var definition in Definitions(content, Types(all))) Collect(definition.Requirements, leaves);
        foreach (var evaluator in all.OfType<IContentRequirementEvaluator>())
            foreach (var definition in Definitions(content, [evaluator.DefinitionType]))
                foreach (var param in new int?[] { null, 1, 2 })
                {
                    leaves.Add(new(evaluator.Kind, definition.Id, null, param));
                    leaves.Add(new(evaluator.Kind, definition.Id, 2, param));
                    leaves.Add(new(evaluator.Kind, definition.Id, 0, param));
                }
        return leaves.Where(l => all.Any(e => e.Kind == l.Kind)).ToList();
    }

    private static void Collect(Requirement? requirement, HashSet<Requirement.Leaf> leaves)
    {
        switch (requirement)
        {
            case Requirement.Leaf leaf: leaves.Add(leaf); break;
            case Requirement.All all: foreach (var item in all.Items) Collect(item, leaves); break;
            case Requirement.Any any: foreach (var item in any.Items) Collect(item, leaves); break;
            case Requirement.Not not: Collect(not.Item, leaves); break;
        }
    }

    /// <summary>The definition types the evaluators name, and those whose requirements the rules ask.</summary>
    private static IEnumerable<Type> Types(IEnumerable<IRequirementEvaluator> evaluators) => evaluators
        .OfType<IContentRequirementEvaluator>().Select(e => e.DefinitionType)
        .Concat([typeof(S.BuildingDef), typeof(S.UnitDef), typeof(S.TechDef), typeof(S.CivicDef), typeof(S.PromotionDef),
            typeof(S.BuildDef), typeof(S.ProcessDef), typeof(S.CultureLevelDef)])
        .Distinct();

    private static IEnumerable<ContentDef> Definitions(ContentDb content, IEnumerable<Type> types)
    {
        var get = typeof(ContentDb).GetMethods().Single(m => m.Name == nameof(ContentDb.Get) && m.IsGenericMethod && m.GetParameters().Length == 0);
        foreach (var type in types)
        {
            var registry = get.MakeGenericMethod(type).Invoke(content, null)!;
            foreach (var definition in (IEnumerable<ContentDef>)registry.GetType().GetProperty("All")!.GetValue(registry)!)
                yield return definition;
        }
    }
}
