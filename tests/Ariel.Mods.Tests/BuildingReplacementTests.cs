using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using S = Ariel.Content.Schema;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Replacement on the shipped content: the later building of a line replaces the earlier one, never the other
/// way round. A row lists its replacers in <c>ReplacedBy</c> (the source's <c>ReplaceBuildings</c>, which the native rules
/// read as "replaced by"), and a mod's building names the base buildings it replaces in <c>ReplaceBuildings</c>.</summary>
public sealed class BuildingReplacementTests
{
    private static readonly Lazy<ContentDb> Content = new(() => ModLoader.Build(new LoadedMods().Sources));

    [Theory]
    [InlineData("cities:forge", "cities:factory")]
    [InlineData("cities:walls", "cities:high_walls")]
    [InlineData("cities:walls", "cities:bunker")]
    [InlineData("cities:high_walls", "cities:star_fort")]
    [InlineData("cities:bunker", "cities:advanced_shielding")]
    [InlineData("cities:airport", "cities:spaceport")]
    [InlineData("cities:firepit", "religion:buddhist_temple")]
    [InlineData("religion:buddhist_monastery", "cities:public_school")]
    public void The_upgrade_replaces_the_building_it_supersedes(string earlier, string upgrade)
    {
        var sim = P7ModFixture.Scenario(Content.Value);
        var city = P7ModFixture.City(sim, 39);
        var buildings = sim.Content.Services.Get<ICityBuildingService>().Single();
        Assert.True(CityBuildingRules.Replaces(sim.Content.Get<S.BuildingDef>(upgrade), sim.Content.Get<S.BuildingDef>(earlier)));
        Assert.False(CityBuildingRules.Replaces(sim.Content.Get<S.BuildingDef>(earlier), sim.Content.Get<S.BuildingDef>(upgrade)));
        city.Buildings.AddRange([earlier, upgrade]);
        Assert.Equal([upgrade], buildings.EffectiveBuildings(sim, city.Id));
    }

    [Fact]
    public void A_city_with_the_earlier_building_may_build_the_upgrade_but_not_the_other_way_round()
    {
        var sim = P7ModFixture.Scenario(Content.Value);
        var forge = P7ModFixture.City(sim, 39);
        var factory = P7ModFixture.City(sim, 44);
        forge.Buildings.Add("cities:forge");
        factory.Buildings.Add("cities:factory");
        Assert.DoesNotContain(Replaced, Refusals(sim, forge, "cities:factory"));
        Assert.Contains(Replaced, Refusals(sim, factory, "cities:forge"));
    }

    [Fact]
    public void A_civilizations_unique_upgrade_replaces_by_its_class()
    {
        // The Forge names the Factory's class, which the German Assembly Plant shares.
        var forge = Content.Value.Get<S.BuildingDef>("cities:forge");
        var assembly = Content.Value.Get<S.BuildingDef>("cities:german_assembly_plant");
        Assert.Equal("cities:factory", assembly.DefaultBuilding);
        Assert.True(CityBuildingRules.Replaces(assembly, forge));
        Assert.False(CityBuildingRules.Replaces(forge, assembly));
    }

    [Fact]
    public void No_building_of_the_content_replaces_one_of_a_later_era_that_replaces_it()
    {
        // A replacement cycle would leave both buildings of a pair switched off in a city holding both.
        var all = Content.Value.Get<S.BuildingDef>().All.ToArray();
        var pairs = all.SelectMany(a => all.Where(b => CityBuildingRules.Replaces(a, b) && CityBuildingRules.Replaces(b, a))
            .Select(b => a.Id + " <-> " + b.Id)).ToArray();
        Assert.Empty(pairs);
    }

    [Theory]
    [InlineData(30, "cities:walls")]
    [InlineData(50, "cities:walls", "cities:high_walls")]
    [InlineData(75, "cities:walls", "cities:high_walls", "cities:star_fort")]
    // The Star Fort has to replace the Walls itself: a replaced High Walls no longer replaces anything.
    [InlineData(75, "cities:walls", "cities:star_fort")]
    [InlineData(100, "cities:high_walls", "cities:bunker", "cities:advanced_shielding")]
    public void Only_the_highest_wall_defends_the_city(int defense, params string[] walls)
    {
        var sim = P7ModFixture.Scenario(Content.Value);
        var city = P7ModFixture.City(sim, 39);
        city.Buildings.AddRange(walls);
        Assert.Equal(defense, sim.Content.Services.Get<ICombatService>().Single().CityDefense(sim, city.Id));
    }

    [Fact]
    public void A_granted_upgrade_defends_the_city_and_replaces_its_walls()
    {
        var sim = P7ModFixture.Scenario(Content.Value);
        var shield = P7ModFixture.City(sim, 39);
        var walled = P7ModFixture.City(sim, 44);
        walled.Buildings.Add("cities:bunker");
        var combat = sim.Content.Services.Get<ICombatService>().Single();
        Assert.Equal(75, combat.CityDefense(sim, walled.Id));
        shield.Buildings.Add("cities:national_shield");
        Assert.Equal(100, combat.CityDefense(sim, walled.Id));
    }

    private const string Replaced = "Replaced by an upgraded building";
    private static IReadOnlyList<string> Refusals(Simulation sim, City city, string building) =>
        sim.Content.Services.Get<ICityProductionService>().Single().Validate(sim, city.Id, "cities:building", building)
            .Failures.Select(f => f.Explanation).ToList();
}
