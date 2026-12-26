using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Rules.Cities;

namespace Ariel.Rules.Foundation;

/// <summary>Takes each city of a simulated start down from its era's size to the largest one its land holds (see
/// <see cref="Holds"/>). Every other city of a nation stays below its capital, unless the capital holds only one.</summary>
internal static class SimulatedStartSizes
{
    internal static void Fit(Simulation sim, IReadOnlyList<City> cities, IReadOnlySet<Hex> capitals,
        IReadOnlyList<string> production)
    {
        var work = sim.Rules().CityWork;
        foreach (var city in cities) work.Assign(sim, city.Id);
        var capital = cities.Where(c => capitals.Contains(c.Position)).ToDictionary(c => c.Owner);
        var ordered = cities.OrderByDescending(c => capitals.Contains(c.Position)).ThenBy(c => c.Id).ToArray();
        // Sizes only fall, so this ends. A city that shrinks frees tiles for its own nation only, so only nations that
        // shrank are asked again until all hold.
        var active = ordered.Select(c => c.Owner).ToHashSet();
        while (active.Count > 0)
        {
            var shrankOwners = new HashSet<int>();
            foreach (var city in ordered)
            {
                if (!active.Contains(city.Owner)) continue;
                work.Assign(sim, city.Id);
                int limit = capital.TryGetValue(city.Owner, out var seat) && seat != city
                    ? Math.Max(1, seat.Population - 1) : int.MaxValue;
                while (city.Population > 1 && (city.Population > limit || !Holds(sim, city)))
                {
                    sim.Rules().CityCommands.Resize(sim, city, city.Population - 1);
                    work.Assign(sim, city.Id);
                    shrankOwners.Add(city.Owner);
                }
                if (city.Population == 1) while (Fallback(sim, city, production)) work.Assign(sim, city.Id);
            }
            active = shrankOwners;
        }
    }

    /// <summary>Where the newest production building leaves a city short of food, put the one before it in its place.
    /// Returns whether it did.</summary>
    internal static bool Fallback(Simulation sim, City city, IReadOnlyList<string> production)
    {
        if (sim.Rules().CityGrowth.Calculate(sim, city.Id).Difference >= 0) return false;
        var civilization = sim.Content.Get<CivilizationDef>(sim.State.PlayerById(city.Owner).Civilization);
        for (int i = 0; i + 1 < production.Count; i++)
        {
            var building = sim.Content.Get<BuildingDef>(production[i]);
            var own = civilization.BuildingOverrides.GetValueOrDefault(building.DefaultBuilding, building.Id);
            if (own is null || !city.Buildings.Contains(own)) continue;
            sim.Rules().CityCommands.Revoke(sim, city, own);
            sim.Rules().CityCommands.Grant(sim, city, production[i + 1]);
            return true;
        }
        return false;
    }

    /// <summary>A size holds when the city has food to spare and no angry citizen: a point of surplus, so that one worked
    /// tile changing hands does not starve it, and either happiness to spare or a citizen's food, against one more
    /// unhappiness, as when the nation founds another city in the opening turns.</summary>
    internal static bool Holds(Simulation sim, City city) => Holds(sim, city, out _);

    internal static bool Holds(Simulation sim, City city, out bool angry)
    {
        bool isAngry = false;
        bool holds = CityReadScope.Run(sim, _ =>
        {
            var mood = sim.Rules().CityWellbeing.Calculate(sim, city.Id);
            isAngry = mood.Angry > 0;
            long surplus = sim.Rules().CityGrowth.Calculate(sim, city.Id).Difference;
            return mood.Angry == 0 && surplus >= 0
                && (mood.Happy > mood.Unhappy || surplus >= sim.Content.Get<RuleConstantsDef>().All.Single().Values.FoodConsumptionPerPopulation);
        });
        angry = isAngry;
        return holds;
    }
}
