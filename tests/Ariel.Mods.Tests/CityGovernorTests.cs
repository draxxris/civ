using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>City Governor benchmark and regression suite: verifies that <see cref="ICityWorkService.Assign"/>
/// leaves weak tiles unworked in favor of specialists, shifts happy-capped (<c>AvoidGrowth</c>) cities into
/// specialists/production, and never starves a city when food tiles exist.</summary>
public sealed class CityGovernorTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private readonly ContentDb _content = mods.Content;

    private Simulation SetupCity(int pop, string terrain, string? building = null, bool avoidGrowth = false, Action<Simulation, City>? customize = null)
    {
        var sim = GameFactory.Scenario(_content);
        var center = sim.State.Grid.TileAt(4, 4);
        foreach (var t in sim.State.Grid.Range(center, 3))
        {
            sim.State.Plots[t.Value].Terrain = terrain;
            sim.State.Plots[t.Value].Owner = 0;
            sim.State.Plots[t.Value].Feature = null;
            sim.State.Plots[t.Value].Improvement = null;
            sim.State.Plots[t.Value].Kind = PlotKind.Flat;
        }
        var city = new City { Id = sim.State.NextCityId++, Owner = 0, Population = pop, Culture = 100, Position = sim.State.Grid.HexOf(center) };
        city.Buildings.Add("cities:palace");
        city.Buildings.Add("cities:aqueduct");
        if (building is not null) city.Buildings.Add(building);
        sim.State.AddCity(city);
        sim.State.RebuildIndexes();
        customize?.Invoke(sim, city);
        var cmd = new SetCityAssignmentsCommand { Player = 0, CityId = city.Id, Automatic = true, AvoidGrowth = avoidGrowth };
        Assert.True(sim.TryApply(cmd, out var error), error);
        sim.Rules().CityWork.Assign(sim, city.Id);
        return sim;
    }

    private const string Library = "cities:library";

    [Fact]
    public void Governor_prefers_scientists_over_weak_tundra_tiles_when_food_is_met()
    {
        var sim = SetupCity(pop: 3, terrain: "world:tundra", building: Library, customize: (s, city) =>
        {
            // Give the city center fresh water and 2 rich flood-plains grass tiles so food is easily met,
            // leaving weak tundra tiles for the 3rd citizen.
            var center = s.State.Grid.TileAt(city.Position);
            s.State.Plots[center.Value].RiverEdges = 1;
            int given = 0;
            foreach (var n in s.State.Grid.Neighbors(center))
            {
                if (given++ < 2)
                {
                    s.State.Plots[n.Value].Terrain = "world:grass";
                    s.State.Plots[n.Value].Feature = "world:flood_plains";
                    s.State.Plots[n.Value].Bonus = "world:corn";
                    s.State.Plots[n.Value].Improvement = "world:improvement_improvement_farm";
                    s.State.Plots[n.Value].RiverEdges = 1;
                }
            }
        });
        var city = sim.State.Cities[0];
        var growth = sim.Rules().CityGrowth.Calculate(sim, city.Id);
        var workedInfo = string.Join(", ", city.Worked.Select(t =>
        {
            var y = sim.Rules().PlotYields.Calculate(sim, 0, t).Yields;
            return $"{sim.State.Plots[t.Value].Terrain}({y.Food}/{y.Production}/{y.Commerce})";
        }));
        Assert.True(city.Specialists.GetValueOrDefault("foundation:specialist_scientist") >= 1,
            $"Expected at least 1 scientist instead of working weak tundra tiles, got {city.Specialists.GetValueOrDefault("foundation:specialist_scientist")} scientists, {city.Worked.Count} worked=[{workedInfo}], foodDiff={growth.Difference}.");
    }

    [Fact]
    public void Governor_shifts_avoid_growth_city_from_excess_farms_to_specialists_without_starving()
    {
        var sim = SetupCity(pop: 4, terrain: "world:grass", building: Library, avoidGrowth: true, customize: (s, city) =>
        {
            var center = s.State.Grid.TileAt(city.Position);
            foreach (var n in s.State.Grid.Neighbors(center))
            {
                s.State.Plots[n.Value].Feature = "world:flood_plains"; s.State.Plots[n.Value].Improvement = "world:improvement_improvement_farm"; s.State.Plots[n.Value].RiverEdges = 1;
            }
        });
        var city = sim.State.Cities[0];
        var growth = sim.Rules().CityGrowth.Calculate(sim, city.Id);
        Assert.True(growth.Difference >= 0, $"City starved under AvoidGrowth: Difference={growth.Difference}");
        Assert.True(city.Specialists.GetValueOrDefault("foundation:specialist_scientist") >= 1,
            "Expected AvoidGrowth city with surplus food to assign specialists rather than wasting food.");
    }

    [Fact]
    public void Governor_never_starves_when_food_tiles_exist_even_with_high_scoring_specialists()
    {
        var sim = SetupCity(pop: 4, terrain: "world:plains", building: Library, customize: (s, city) =>
        {
            var center = s.State.Grid.TileAt(city.Position);
            foreach (var n in s.State.Grid.Neighbors(center))
            {
                s.State.Plots[n.Value].Terrain = "world:grass";
                s.State.Plots[n.Value].Feature = "world:flood_plains"; s.State.Plots[n.Value].Improvement = "world:improvement_improvement_farm"; s.State.Plots[n.Value].RiverEdges = 1;
            }
        });
        var city = sim.State.Cities[0];
        var growth = sim.Rules().CityGrowth.Calculate(sim, city.Id);
        Assert.True(growth.Difference >= 0, $"City starved despite available grass tiles: Difference={growth.Difference}");
    }

    [Fact]
    public void Governor_respects_specialist_modifier_bonuses()
    {
        var techCivic = _content.Get<CivicDef>("government:technocracy");
        Simulation RunWithCivic(bool enableTechnocracy) => SetupCity(pop: 3, terrain: "world:plains", building: Library, customize: (s, city) =>
        {
            var center = s.State.Grid.TileAt(city.Position);
            s.State.Plots[center.Value].RiverEdges = 1;
            int given = 0;
            foreach (var n in s.State.Grid.Neighbors(center))
            {
                if (given++ < 2)
                {
                    s.State.Plots[n.Value].Terrain = "world:grass";
                    s.State.Plots[n.Value].Feature = "world:flood_plains";
                    s.State.Plots[n.Value].Bonus = "world:corn";
                    s.State.Plots[n.Value].Improvement = "world:improvement_improvement_farm";
                    s.State.Plots[n.Value].RiverEdges = 1;
                }
                else
                {
                    // Plains + Forest = 1 food, 2 prod -> score 22 (beats base scientist 21, loses to Technocracy scientist 29).
                    s.State.Plots[n.Value].Feature = "world:forest";
                }
            }
            if (enableTechnocracy && techCivic.Option is not null)
                s.State.PlayerById(0).Civics[techCivic.Option] = techCivic.Id;
        });

        var baseSim = RunWithCivic(enableTechnocracy: false);
        var boostedSim = RunWithCivic(enableTechnocracy: true);
        Assert.Equal(0, baseSim.State.Cities[0].Specialists.GetValueOrDefault("foundation:specialist_scientist"));
        Assert.True(boostedSim.State.Cities[0].Specialists.GetValueOrDefault("foundation:specialist_scientist") >= 1,
            "Expected Technocracy (+2 specialist research) to tip the governor from working a plains forest to assigning a Scientist.");
    }

    [Fact]
    public void Governor_counts_what_buildings_give_specialists()
    {
        // Einstein's lab gives each scientist 2 research through the building's own specialist changes, which the
        // city's totals count: the governor values the scientist by the same rule, so it beats the plains forest.
        Simulation Run(bool lab) => SetupCity(pop: 3, terrain: "world:plains", building: Library, customize: (s, city) =>
        {
            var center = s.State.Grid.TileAt(city.Position);
            s.State.Plots[center.Value].RiverEdges = 1;
            int given = 0;
            foreach (var n in s.State.Grid.Neighbors(center))
            {
                if (given++ < 2)
                {
                    s.State.Plots[n.Value].Terrain = "world:grass";
                    s.State.Plots[n.Value].Feature = "world:flood_plains";
                    s.State.Plots[n.Value].Bonus = "world:corn";
                    s.State.Plots[n.Value].Improvement = "world:improvement_improvement_farm";
                    s.State.Plots[n.Value].RiverEdges = 1;
                }
                else s.State.Plots[n.Value].Feature = "world:forest";
            }
            if (lab) city.Buildings.Add("cities:einstein_lab");
        });

        Assert.Equal(0, Run(lab: false).State.Cities[0].Specialists.GetValueOrDefault("foundation:specialist_scientist"));
        Assert.True(Run(lab: true).State.Cities[0].Specialists.GetValueOrDefault("foundation:specialist_scientist") >= 1,
            "Expected Einstein's lab (+2 research per scientist) to tip the governor from a plains forest to a Scientist.");
    }

    [Fact]
    public void Governor_grows_on_grassland_before_assigning_unboosted_scientist()
    {
        var sim = SetupCity(pop: 3, terrain: "world:grass", building: Library, avoidGrowth: false, customize: (s, city) =>
        {
            var center = s.State.Grid.TileAt(city.Position);
            s.State.Plots[center.Value].RiverEdges = 1;
            int given = 0;
            foreach (var n in s.State.Grid.Neighbors(center))
            {
                if (given++ < 2)
                {
                    s.State.Plots[n.Value].Feature = "world:flood_plains";
                    s.State.Plots[n.Value].Bonus = "world:corn";
                    s.State.Plots[n.Value].Improvement = "world:improvement_improvement_farm";
                    s.State.Plots[n.Value].RiverEdges = 1;
                }
            }
        });
        var city = sim.State.Cities[0];
        Assert.Equal(0, city.Specialists.GetValueOrDefault("foundation:specialist_scientist"));
        Assert.Equal(3, city.Worked.Count);
    }
}
