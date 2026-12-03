using Ariel.Content;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary><see cref="RequirementService.Refuses"/> decides a requirement from one kind of leaf and treats every other
/// leaf as unknown, so it may refuse only where the full evaluation fails whatever those other leaves answer.
/// <see cref="RequirementService.PassesKind"/> is <see cref="RequirementService.EvaluateKind"/>'s answer alone.</summary>
public sealed class RequirementRefusalTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private static readonly Requirement Known = new Requirement.Leaf("tech", "research:mining");
    private static readonly Requirement Unknown = new Requirement.Leaf("tech", "research:bronze_working");
    private static readonly Requirement.Leaf Option = new("game-option", "foundation:gameoption_realistic_culture_spread");

    [Fact]
    public void A_refusal_holds_whatever_the_other_leaves_answer()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.TeamOf(0).Techs.Add("research:mining");
        var requirements = sim.Content.Requirements;
        var context = new RequirementContext(sim, 0);
        var trees = Trees();
        int refused = 0;
        foreach (var tree in trees)
        {
            if (!requirements.Refuses(tree, context, "tech")) continue;
            refused++;
            Assert.False(requirements.Passes(tree, context));
            Assert.False(requirements.Passes(Flip(tree), context));
        }
        Assert.True(refused > 0);

        Assert.True(requirements.Refuses(new Requirement.All([Unknown, Option]), context, "tech"));
        Assert.False(requirements.Refuses(new Requirement.Any([Unknown, Option]), context, "tech"));
        Assert.True(requirements.Refuses(new Requirement.Not(Known), context, "tech"));
        Assert.True(requirements.Refuses(new Requirement.Any([]), context, "tech"));
        Assert.False(requirements.Refuses(null, context, "tech"));
        // Evaluating the technologies alone fails here, though the requirement passes while the option is off.
        var forbidden = new Requirement.Not(new Requirement.All([Known, Option]));
        Assert.False(requirements.Refuses(forbidden, context, "tech"));
        Assert.False(requirements.EvaluateKind(forbidden, context, "tech").Success);
    }

    // The bare answer for one kind of leaf must agree with the explained one on every shape of tree, and on every
    // building and unit requirement the content holds, for the kinds the rules and the planners ask.
    [Fact]
    public void The_bare_answer_for_one_kind_matches_its_explained_evaluation()
    {
        var sim = GameFactory.Scenario(mods.Content);
        sim.TeamOf(0).Techs.Add("research:mining");
        var requirements = sim.Content.Requirements;
        var context = new RequirementContext(sim, 0);
        var trees = Trees().Select(t => (Requirement?)t).ToList();
        trees.AddRange([null, new Requirement.All([]), new Requirement.Any([]), new Requirement.Not(new Requirement.Any([Option]))]);
        trees.AddRange(sim.Content.Get<Ariel.Content.Schema.BuildingDef>().All.Select(b => b.Requirements));
        trees.AddRange(sim.Content.Get<Ariel.Content.Schema.UnitDef>().All.Select(u => u.Requirements));
        int passed = 0, failed = 0;
        foreach (string kind in new[] { "tech", "civic", "game-option" })
            foreach (var tree in trees)
            {
                bool explained = requirements.EvaluateKind(tree, context, kind).Success;
                Assert.Equal(explained, requirements.PassesKind(tree, context, kind));
                if (explained) passed++; else failed++;
            }
        Assert.True(passed > 0 && failed > 0);
    }

    /// <summary>Trees of up to three levels over a known and an unknown technology, an option leaf and its negation,
    /// which stand for an unknown leaf taking each answer.</summary>
    private static List<Requirement> Trees()
    {
        Requirement[] leaves = [Known, Unknown, Option, new Requirement.Not(Option)];
        var trees = leaves.ToList();
        foreach (var a in leaves)
        {
            trees.Add(new Requirement.Not(a));
            foreach (var b in leaves)
            {
                trees.Add(new Requirement.All([a, b]));
                trees.Add(new Requirement.Any([a, b]));
                trees.Add(new Requirement.Not(new Requirement.All([a, b])));
                trees.Add(new Requirement.Not(new Requirement.Any([a, b])));
                foreach (var c in leaves)
                {
                    trees.Add(new Requirement.All([new Requirement.Any([a, b]), c]));
                    trees.Add(new Requirement.Any([new Requirement.All([a, b]), new Requirement.Not(c)]));
                }
            }
        }
        return trees;
    }

    /// <summary>The same tree with the option leaf's answer reversed.</summary>
    private static Requirement Flip(Requirement tree) => tree switch
    {
        Requirement.Leaf leaf when leaf == Option => new Requirement.Not(Option),
        Requirement.All all => new Requirement.All(all.Items.Select(Flip).ToArray()),
        Requirement.Any any => new Requirement.Any(any.Items.Select(Flip).ToArray()),
        Requirement.Not not => new Requirement.Not(Flip(not.Item)),
        _ => tree,
    };
}
