using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Rules.Foundation;

/// <summary>Takes each city of a simulated start down from its era's size to the largest one its land holds (see
/// <see cref="Holds"/>). Every other city of a nation stays below its capital, unless the capital holds only one.</summary>
internal static class SimulatedStartSizes
{
    internal static void Fit(Simulation sim, IReadOnlyList<City> cities, IReadOnlySet<Hex> capitals)
    {
        var work = sim.Rules().CityWork;
        foreach (var city in cities) work.Assign(sim, city.Id);
        var capital = cities.Where(c => capitals.Contains(c.Position)).ToDictionary(c => c.Owner);
        // Sizes only fall, so this ends. A city that shrinks frees tiles, so every city is asked again until all hold.
        bool shrank = true;
        while (shrank)
        {
            shrank = false;
            foreach (var city in cities.OrderByDescending(c => capitals.Contains(c.Position)).ThenBy(c => c.Id))
            {
                work.Assign(sim, city.Id);
                int limit = capital.TryGetValue(city.Owner, out var seat) && seat != city
                    ? Math.Max(1, seat.Population - 1) : int.MaxValue;
                while (city.Population > 1 && (city.Population > limit || !Holds(sim, city)))
                {
                    sim.Rules().CityCommands.Establish(sim, city, city.Population - 1, null);
                    work.Assign(sim, city.Id);
                    shrank = true;
                }
            }
        }
    }

    /// <summary>A size holds when the city has no food deficit and no angry citizen, and one more unhappiness, as when
    /// the nation founds another city in the opening turns, would not starve it: it has happiness to spare, or a
    /// citizen's food.</summary>
    internal static bool Holds(Simulation sim, City city)
    {
        var mood = sim.Rules().CityWellbeing.Calculate(sim, city.Id);
        long surplus = sim.Rules().CityGrowth.Calculate(sim, city.Id).Difference;
        return mood.Angry == 0 && surplus >= 0
            && (mood.Happy > mood.Unhappy || surplus >= sim.Content.Get<RuleConstantsDef>().All.Single().Values.FoodConsumptionPerPopulation);
    }
}
