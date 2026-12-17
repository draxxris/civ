using Ariel.Ai;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Modding;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Verifies data-driven leader personalities (<see cref="AiPersonality"/>) and orthogonal Jack-vs-Jill
/// <see cref="StandardAi"/> variant configuration.</summary>
public sealed class AiPersonalityTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private readonly ContentDb _content = mods.Content;

    [Fact]
    public void LeaderPersonalities_DistinguishAggressiveAndScientificLeaders()
    {
        var leaders = _content.Get<LeaderDef>().All;
        var alboin = leaders.First(l => l.Name == "Alboin");
        var alfred = leaders.First(l => l.Name == "Alfred");

        var agg = AiPersonality.FromLeader(alboin);
        var sci = AiPersonality.FromLeader(alfred);

        Assert.Equal(PersonalityArchetype.Aggressive, agg.Archetype);
        Assert.True(agg.Aggression >= 75, $"Expected Alboin aggression >= 75, got {agg.Aggression}");
        Assert.True(agg.WarPowerShift < 0);
        Assert.True(agg.ArmyTargetPercent > 100);
        Assert.Equal("victory:domination", agg.PreferredVictory);

        Assert.Equal(PersonalityArchetype.Scientific, sci.Archetype);
        Assert.True(sci.Science > agg.Science, $"Expected Alfred science ({sci.Science}) > Alboin ({agg.Science})");
        Assert.True(sci.WarPowerShift > agg.WarPowerShift);
        Assert.Equal("victory:science", sci.PreferredVictory);
    }

    [Fact]
    public void TechAndBuildingBonuses_ReflectPersonalityPreferences()
    {
        var agg = AiPersonality.FromLeader(null, "aggressive");
        var sci = AiPersonality.FromLeader(null, "scientific");

        var militaryTech = _content.Get<TechDef>().All.First(t => t.Flavors.GetValueOrDefault("military") >= 5 && t.Flavors.GetValueOrDefault("science") == 0);
        var scienceTech = _content.Get<TechDef>().All.First(t => t.Flavors.GetValueOrDefault("science") >= 5 && t.Flavors.GetValueOrDefault("military") == 0);

        Assert.True(agg.TechBonus(militaryTech) > sci.TechBonus(militaryTech));
        Assert.True(sci.TechBonus(scienceTech) > agg.TechBonus(scienceTech));

        var library = _content.Get<BuildingDef>("cities:library");
        var barracks = _content.Get<BuildingDef>("cities:barracks");

        Assert.True(sci.BuildingBonus(library) > agg.BuildingBonus(library));
        Assert.True(agg.BuildingBonus(barracks) > sci.BuildingBonus(barracks));
    }

    [Fact]
    public void JackVsJill_VariantOptionsReachEveryContextOfThePlayer()
    {
        var content = ModLoader.Build(Ariel.Composition.GameContent.Staged(AppContext.BaseDirectory).Append(new ModSource
        {
            Manifest = new ModManifest { Id = "variant_test", Name = "Variant test", Version = "1.0.0" },
            Instance = new VariantMod(),
            Root = "",
        }));
        var sim = GameFactory.Scenario(content);
        sim.State.PlayerById(0).Ai = "variant_test:jill";
        sim.State.PlayerById(1).Ai = "ai:standard";

        // A context built the way a command builds one, outside the AI's own turn, still plays the variant.
        var jill = NewContext(sim, 0);
        Assert.Equal("settle", jill.PolicyOption("great_people:strategy"));
        Assert.Equal(PersonalityArchetype.Scientific, jill.Personality.Archetype);
        var jack = NewContext(sim, 1);
        Assert.Null(jack.PolicyOption("great_people:strategy"));
        Assert.Empty(new StandardAi().Options);
    }

    private static AiContext NewContext(Ariel.Game.Simulation sim, int player) =>
        (AiContext)Activator.CreateInstance(typeof(AiContext), System.Reflection.BindingFlags.NonPublic | System.Reflection.BindingFlags.Instance,
            null, [sim, player], null)!;

    private sealed class VariantMod : IMod
    {
        public void Register(IModContext context) => context.PlayerAIs.Register(new StandardAi("variant_test:jill",
            new Dictionary<string, string> { ["ai:personality"] = "scientific", ["great_people:strategy"] = "settle" }));
    }
}
