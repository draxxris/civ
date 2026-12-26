using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Plays simulated starts and fails when a city cannot feed or content itself: a food deficit or a single angry
/// citizen on the first turn, or population lost to starvation in the opening turns.</summary>
[Trait("Category", "E2E")]
public sealed class SimulatedStartFoodTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private const int OpeningTurns = 30;
    private const ulong Seeds = 3;

    [Theory]
    [InlineData("ancient")]
    [InlineData("classical")]
    [InlineData("medieval")]
    [InlineData("renaissance")]
    [InlineData("industrial")]
    [InlineData("modern")]
    [InlineData("transhuman")]
    [InlineData("future")]
    public void No_city_starts_hungry_or_angry_or_starves_in_its_opening(string era)
    {
        var failures = new List<string>();
        for (ulong seed = 1; seed <= Seeds; seed++)
            failures.AddRange(Hunger(Create(mods.Content, era, seed), OpeningTurns).Select(f => $"seed {seed}: {f}"));
        Assert.True(failures.Count == 0, $"{failures.Count} failures\n{string.Join('\n', failures)}");
    }

    /// <summary>The control for the test above: the same detector on cities of their era's size over unimproved land,
    /// with no wider borders and no buildings for their welfare, reports them.</summary>
    [Fact]
    public void Era_sized_cities_on_unimproved_land_are_reported()
    {
        const string era = "industrial";
        var original = mods.Content.Get<EraDef>("foundation:era_" + era);
        var bare = (EraDef)typeof(object).GetMethod("MemberwiseClone", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)!
            .Invoke(original, null)!;
        typeof(EraDef).GetProperty(nameof(EraDef.SimulatedStartImprovesLand))!.SetValue(bare, false);
        foreach (var none in new[] { nameof(EraDef.SimulatedStartCultureLevels), nameof(EraDef.SimulatedStartHappinessBuildings),
                     nameof(EraDef.SimulatedStartHealthBuildings), nameof(EraDef.SimulatedStartCommerceBuildings) })
            typeof(EraDef).GetProperty(none)!.SetValue(bare, 0);
        var content = ModLoader.Build(mods.Sources.Append(new ModSource
        {
            Manifest = new() { Id = "probe", Version = "1", Dependencies = ["foundation"], References = ["foundation"] },
            Root = mods.Root, Instance = new Bare(bare),
        }));
        var sim = Create(content, era, 1);
        foreach (var city in sim.State.Cities)
        {
            sim.Rules().CityCommands.Resize(sim, city, original.SimulatedStartPopulation);
            sim.Rules().CityWork.Assign(sim, city.Id);
        }
        var failures = Hunger(sim, 2);
        Assert.Contains(failures, f => f.Contains("starts with a food deficit"));
        Assert.Contains(failures, f => f.Contains("starved"));
        Assert.Contains(failures, f => f.Contains("angry"));
    }

    private static Simulation Create(ContentDb content, string era, ulong seed) =>
        GameFactory.CreateAi(content, seed, era: "foundation:era_" + era,
            gameOptions: new(StringComparer.Ordinal) { ["foundation:gameoption_simulated_start"] = true });

    /// <summary>Every food deficit and angry citizen at the start and every city that falls below its starting size on a turn it could not
    /// feed itself.</summary>
    private static List<string> Hunger(Simulation sim, int turns)
    {
        var failures = new List<string>();
        Assert.NotEmpty(sim.State.Cities);
        var start = sim.State.Cities.ToDictionary(c => c.Id, c => c.Population);
        foreach (var city in sim.State.Cities)
        {
            long difference = sim.Rules().CityGrowth.Calculate(sim, city.Id).Difference;
            if (difference < 0) failures.Add($"{city.Name} (size {city.Population}) starts with a food deficit of {-difference}");
            int angry = sim.Rules().CityWellbeing.Calculate(sim, city.Id).Angry;
            if (angry > 0) failures.Add($"{city.Name} (size {city.Population}) starts with {angry} angry");
        }
        for (int turn = 0; turn < turns; turn++)
        {
            var short_ = sim.State.Cities.Where(c => start.ContainsKey(c.Id)
                    && c.FoodStored + sim.Rules().CityGrowth.Calculate(sim, c.Id).Difference < 0)
                .ToDictionary(c => c.Id, c => c.Population);
            sim.AdvanceTurn();
            foreach (var city in sim.State.Cities)
                if (short_.TryGetValue(city.Id, out int before) && city.Population < before && city.Population < start[city.Id])
                    failures.Add($"{city.Name} starved from {before} to {city.Population} on turn {sim.State.Turn}");
        }
        return failures;
    }

    private sealed class Bare(EraDef era) : IMod
    {
        public void Register(IModContext context) => context.Content<EraDef>().Override(era);
    }
}
