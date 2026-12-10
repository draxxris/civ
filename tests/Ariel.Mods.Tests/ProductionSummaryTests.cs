using Ariel.Content;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The short effect line under a row in the city screen's production list, generated from content.</summary>
public sealed class ProductionSummaryTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private ContentDb Content => mods.Content;

    private string Summary(string kind, string id)
    {
        var production = Content.Services.Get<IProductionKind>().Single(k => k.Id == kind);
        return production.Summary(Content, production.Definition(Content, id));
    }

    [Theory]
    [InlineData("cities:building", "cities:library", "+2 culture, +15% research")]
    [InlineData("cities:building", "cities:university", "+3 culture, +25% research")]
    [InlineData("cities:building", "cities:walls", "+30% defence")]
    [InlineData("cities:building", "cities:edinburgh_castle", "+100% defence, +4 culture")]
    [InlineData("cities:building", "cities:granary", "+1 health, Keeps 30% food on growth")]
    [InlineData("cities:building", "cities:forge", "+15% production, -1 health")]
    [InlineData("cities:building", "cities:market", "+25% gold, +1 merchant slot")]
    // Commerce a building keeps once obsolete is paid while it runs as well, so it reads as a plain effect.
    [InlineData("cities:building", "cities:stonehenge", "+8 culture")]
    [InlineData("cities:building", "cities:federal_reserve", "+10 gold, -10% maintenance in all cities")]
    [InlineData("cities:unit", "military:warrior", "Str 2 · 1 move · Melee")]
    [InlineData("cities:unit", "military:scout", "Str 1 · 2 moves · Recon")]
    [InlineData("cities:unit", "military:worker", "2 moves · Worker")]
    [InlineData("economy:process", "economy:process_wealth", "Production → gold")]
    public void Real_items_summarize_their_leading_effects(string kind, string id, string expected) =>
        Assert.Equal(expected, Summary(kind, id));

    [Theory]
    [InlineData("cities:meeting_hall", "+1 happy with Alcohol")]
    [InlineData("cities:mill", "+1 food with Corn, +1 food with Rice")]
    [InlineData("cities:replicator_plant", "+25% production with power")]
    [InlineData("cities:kremlin", "+2 great people points")]
    public void A_building_with_only_conditional_effects_names_each_condition(string id, string expected) =>
        Assert.Equal(expected, Summary("cities:building", id));

    // The bazaar also gains health with a bonus, which its summary leaves out because it has effects of its own.
    [Fact]
    public void A_building_with_unconditional_effects_leaves_its_conditional_ones_out()
    {
        var summary = Summary("cities:building", "cities:bazaar");
        Assert.Equal("+15% gold, +1 merchant slot", summary);
        Assert.DoesNotContain(" with ", summary);
    }

    [Theory]
    [InlineData("economy:process", "economy:process_idle")]
    [InlineData("cities:building", "cities:railgun_turret")]
    public void An_item_with_nothing_to_say_has_an_empty_summary(string kind, string id) =>
        Assert.Equal("", Summary(kind, id));

    [Fact]
    public void Every_summary_stays_within_the_length_and_effect_caps()
    {
        int checkedItems = 0;
        foreach (var kind in Content.Services.Get<IProductionKind>())
            foreach (var def in kind.Candidates(Content))
            {
                var summary = kind.Summary(Content, def);
                Assert.True(summary.Length <= 40, $"{def.Id}: '{summary}' is {summary.Length} characters");
                Assert.True(summary.Split(", ").Length <= 3, $"{def.Id}: '{summary}' names more than three effects");
                checkedItems++;
            }
        Assert.True(checkedItems > 800);
    }

    [Fact]
    public void A_definitions_summary_is_made_once_and_then_reused()
    {
        var kind = Content.Services.Get<IProductionKind>().Single(k => k.Id == "cities:building");
        var def = kind.Definition(Content, "cities:library");
        Assert.Same(kind.Summary(Content, def), kind.Summary(Content, def));
    }
}
