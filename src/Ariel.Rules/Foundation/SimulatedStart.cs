using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Rules.World;

namespace Ariel.Rules.Foundation;

/// <summary>The simulated start: every nation begins with its era's number of cities, joined by roads. Capitals are
/// founded first and then one city per nation per round, so no nation takes all the good land by going first. A nation
/// gets as many cities as fit on the land it can walk from its start. The land round them is then improved and each
/// city sized to what it can hold.</summary>
internal static class SimulatedStart
{
    internal const string Option = "foundation:gameoption_simulated_start";
    /// <summary>How far from its start position a capital may stand.</summary>
    private const int CapitalReach = 2;

    /// <summary>Whether this game asks for one, and the loaded game can answer: a site survey and an era with cities.</summary>
    internal static bool Wanted(Simulation sim) => sim.IsOptionEnabled(Option) && sim.Rules().CitySites is not null
        && sim.Content.Get<EraDef>(sim.Settings.StartingEra).SimulatedStartCities > 0;

    /// <summary>Found every nation's cities from its start position and join them by road. Returns each player's city
    /// tiles, capital first, by player id.</summary>
    internal static Dictionary<int, List<TileId>> Found(Simulation sim, IReadOnlyList<TileId> starts)
    {
        var survey = sim.Rules().CitySites!;
        var commands = sim.Rules().CityCommands;
        var era = sim.Content.Get<EraDef>(sim.Settings.StartingEra);
        int wanted = era.SimulatedStartCities;
        var players = sim.State.Players.OrderBy(p => p.Id).Select(p => p.Id).ToArray();
        var regions = players.ToDictionary(p => p, p => LandLinks.Region(sim, starts[p]));
        var cities = players.ToDictionary(p => p, _ => new List<TileId>());
        var founded = new List<City>();
        var full = new HashSet<int>();
        bool Allowed(int player, TileId tile) => regions[player].Contains(tile) && commands.ValidateSite(sim, player, tile) is null;
        for (int round = 0; round < wanted; round++)
            foreach (int player in players)
            {
                if (full.Contains(player)) continue;
                var site = round == 0
                    ? survey.Best(sim, player,
                        sim.State.Grid.Range(starts[player], CapitalReach).Where(t => Allowed(player, t)).ToArray())
                    : survey.Next(sim, player, t => Allowed(player, t));
                if (site is not { } tile) { full.Add(player); continue; }
                founded.Add(commands.FoundAt(sim, player, tile));
                cities[player].Add(tile);
            }
        var capitals = cities.Values.Where(own => own.Count > 0).Select(own => sim.State.Grid.HexOf(own[0])).ToHashSet();
        var production = ProductionBuildings(sim.Content, era.Id);
        foreach (var city in founded)
        {
            commands.Resize(sim, city, capitals.Contains(city.Position)
                ? era.SimulatedStartCapitalPopulation : era.SimulatedStartPopulation);
            if (production.Count > 0) commands.Grant(sim, city, production[0]);
        }
        // Borders widen once every city stands, a level a round, so the sites are chosen as a new city's would be.
        for (int level = 0; level < era.SimulatedStartCultureLevels; level++)
            foreach (var city in founded) sim.Rules().CityCulture.Raise(sim, city.Id, 1);
        // Roads first: what an improvement gives can depend on the road through it.
        foreach (int player in players) LandLinks.Join(sim, player, cities[player]);
        var buildings = new SimulatedStartBuildings(sim, era);
        foreach (var city in founded) buildings.Welfare(city);
        if (era.SimulatedStartImprovesLand) SimulatedStartLand.Improve(sim, era, founded, production);
        SimulatedStartSizes.Fit(sim, founded, capitals, production);
        foreach (var city in founded) buildings.Commerce(city);
        SimulatedStartSizes.Fit(sim, founded, capitals, production);
        // Each city has food in store, as one that has been growing would: a passing shortfall does not shrink it.
        foreach (var city in founded) city.FoodStored = sim.Rules().CityGrowth.Calculate(sim, city.Id).Threshold / 2;
        return cities;
    }

    /// <summary>A border gives no sight, so show each nation the land it claims. Asked once setup has finished changing
    /// the map, so that what is remembered is what stands there.</summary>
    internal static void Show(Simulation sim)
    {
        for (int i = 0; i < sim.State.Plots.Length; i++)
            if (sim.State.Plots[i].Owner is { } owner)
                sim.Rules().Visibility.RevealPlot(sim, new TileId(i), sim.TeamOf(owner).Id);
    }

    /// <summary>The production buildings the eras before the starting one introduce, latest first.</summary>
    private static List<string> ProductionBuildings(ContentDb content, string startingEra) =>
        content.Get<EraDef>().All.OrderBy(e => e.StartPercent).ThenBy(e => e.Id, StringComparer.Ordinal)
            .TakeWhile(e => e.Id != startingEra).Select(e => e.ProductionBuilding).OfType<string>().Reverse().ToList();
}
