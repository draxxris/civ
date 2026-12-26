using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

internal sealed class CityWork(ICityWellbeingService wellbeing) : ICityWorkService
{
    public string DefaultSpecialist(Simulation sim) => Specialists.Citizen;

    public int Radius(Simulation sim, int cityId) => Radius(sim, sim.State.CityById(cityId));
    private static int Radius(Simulation sim, City city)
    {
        // The radius never falls below 2, so a city without buildings may start the building maximum at 0.
        int buildingRadius = 0;
        foreach (var b in CityData.Active(sim, city)) buildingRadius = Math.Max(buildingRadius, b.WorkableRadius);
        return Math.Clamp(Math.Max(CityData.Level(sim, city).CityRadius, buildingRadius), 2, 3);
    }
    public IReadOnlyList<TileId> WorkArea(Simulation sim, int cityId) => sim.State.Grid.Range(CityData.Tile(sim, sim.State.CityById(cityId)), Radius(sim, cityId)).ToArray();
    public string? Validate(Simulation sim, int cityId, IReadOnlyList<TileId> tiles, IReadOnlyDictionary<string, int> specialists) =>
        CityReadScope.Run(sim, _ => ValidateScoped(sim, cityId, tiles, specialists));
    private string? ValidateScoped(Simulation sim, int cityId, IReadOnlyList<TileId> tiles, IReadOnlyDictionary<string, int> specialists)
    {
        var city = sim.State.CityById(cityId);
        var effects = CityData.Effects(sim, city);
        int available = city.Population - wellbeing.Calculate(sim, city.Id).Angry;
        if (tiles.Count + specialists.Values.Sum() > available) return "Too many working citizens";
        var seen = new HashSet<TileId>();
        var area = Area.Of(sim, city);
        foreach (var tile in tiles)
        {
            if (tile.Value < 0 || tile.Value >= sim.State.Plots.Length) return "Work plot is outside the map";
            if (!seen.Add(tile)) return "Duplicate work plot";
            if (!CanWork(sim, city, area, tile)) return "Work plot is unavailable";
        }
        foreach (var pair in specialists)
        {
            if (!sim.Content.TryGet<S.SpecialistDef>(pair.Key, out _)) return "Unknown specialist";
            if (pair.Value < 0 || pair.Value > Specialists.Slots(sim, city, pair.Key, effects)) return "Insufficient specialist slots: " + pair.Key;
        }
        return null;
    }
    /// <summary>The city's own plot and work radius, which every plot it weighs is measured against.</summary>
    private readonly record struct Area(TileId Center, int Radius)
    {
        public static Area Of(Simulation sim, City city) => new(CityData.Tile(sim, city), CityWork.Radius(sim, city));
    }
    private static bool CanWork(Simulation sim, City city, Area area, TileId tile)
    {
        var plot = sim.State.Plots[tile.Value];
        if (tile == area.Center || sim.State.CityAtTile(tile) is not null) return false;
        if (plot.Owner != city.Owner || sim.State.Grid.Distance(area.Center, tile) > area.Radius) return false;
        if (BlockedPlot(sim, city, tile, plot)) return false;
        var worker = sim.State.WorkingCity(tile);
        return worker is null || worker.Id == city.Id;
    }
    /// <summary>Strip <paramref name="tile"/> from whichever city was working it when plot ownership flips to a
    /// different owner, so the gaining player can immediately work the tile and the former owner stops counting its yields.</summary>
    internal static void ReleaseForeignWorker(Simulation sim, TileId tile, int? newOwner)
    {
        if (sim.State.WorkingCity(tile) is { } worker && worker.Owner != newOwner)
            worker.Worked.Remove(tile);
    }
    private static bool BlockedPlot(Simulation sim, City city, TileId tile, Plot plot)
    {
        if (sim.Content.Get<S.TerrainDef>(plot.Terrain).Impassable || plot.Kind == PlotKind.Peak) return true;
        if (plot.Feature is { } f && sim.Content.Get<S.FeatureDef>(f).Impassable) return true;
        return sim.Rules().CityConnections.IsTileBlockaded(sim, tile, sim.TeamOf(city.Owner).Id);
    }
    public void Assign(Simulation sim, int cityId)
    {
        var city = sim.State.CityById(cityId);
        var state = CityData.Edit(sim, city);
        if (state.ManualWork) { Prune(sim, city); return; }
        city.Worked.Clear(); city.Specialists.Clear();
        // Choosing the assignment only reads state; the city changes after the choice.
        var (available, neededFood, candidates) = CityReadScope.Run(sim, _ => Candidates(sim, city, state.AvoidGrowth));
        // Best score first, then plot, then specialist: plots are distinct and repeated specialist slots are alike, so
        // the order is total and an unstable sort gives the same choice.
        candidates.Sort(static (a, b) =>
        {
            int order = b.Score.CompareTo(a.Score);
            if (order == 0) order = a.Tile.CompareTo(b.Tile);
            return order != 0 ? order : StringComparer.Ordinal.Compare(a.Specialist, b.Specialist);
        });
        int count = Math.Min(available, candidates.Count);
        SupplyFood(candidates, count, neededFood);
        for (int i = 0; i < count; i++)
        {
            var choice = candidates[i];
            if (choice.Specialist is { } specialist) city.Specialists[specialist] = city.Specialists.GetValueOrDefault(specialist) + 1;
            else city.Worked.Add(new(choice.Tile));
        }
        city.Worked.Sort();
    }
    private (int Available, long NeededFood, List<WorkChoice> Candidates) Candidates(Simulation sim, City city, bool avoidGrowth)
    {
        var wb = wellbeing.Calculate(sim, city.Id);
        int available = city.Population - wb.Angry;
        var yields = sim.Rules().PlotYields;
        var effects = CityData.Effects(sim, city);
        var tuning = sim.Content.Get<S.HexOverridesDef>().All.Single();
        var rules = sim.Content.Get<S.RuleConstantsDef>().All.Single().Values;
        var area = Area.Of(sim, city);
        long centerFood = Math.Max(yields.Calculate(sim, city.Owner, area.Center).Yields.Food,
            sim.Content.Get<S.YieldDef>("foundation:yield_food").MinCity);
        long neededFood = Math.Max(0, (long)rules.FoodConsumptionPerPopulation * city.Population + wb.FoodPenalty - centerFood);
        int foodWeight = avoidGrowth ? 1 : tuning.GovernorFoodWeight;
        var otherWorked = OtherWorkedTiles(sim, city);
        var candidates = new List<WorkChoice>(48);
        foreach (var t in sim.State.Grid.Range(area.Center, area.Radius))
        {
            if (t == area.Center || sim.State.CityAtTile(t) is not null) continue;
            var plot = sim.State.Plots[t.Value];
            if (plot.Owner != city.Owner) continue;
            // The set only spares the search of every city for the tiles no other city works.
            if (otherWorked is not null && otherWorked.Contains(t) && sim.State.WorkingCity(t)!.Id != city.Id) continue;
            if (BlockedPlot(sim, city, t, plot)) continue;
            var y = yields.Calculate(sim, city.Owner, t).Yields;
            candidates.Add(new(t.Value, null, Score(foodWeight, tuning, y), y.Food));
        }
        foreach (var specialist in sim.Content.Get<S.SpecialistDef>().All)
        {
            int slots = Math.Min(available, Specialists.Slots(sim, city, specialist.Id, effects));
            if (slots <= 0) continue;
            var worth = Specialists.Worth(sim, city, effects, specialist);
            long score = SpecialistScore(foodWeight, tuning, specialist, worth);
            long food = worth.YieldHundredths.Food / 100;
            for (int i = 0; i < slots; i++) candidates.Add(new(int.MaxValue, specialist.Id, score, food));
        }
        return (available, neededFood, candidates);
    }
    private readonly record struct WorkChoice(int Tile, string? Specialist, long Score, long Food);
    private static long Score(int foodWeight, S.HexOverridesDef tuning, YieldVector y) =>
        y.Food * foodWeight + y.Production * tuning.GovernorProductionWeight + y.Commerce * tuning.GovernorCommerceWeight;

    /// <summary>How much the governor wants one more specialist of this kind, from what it adds to the city
    /// (<see cref="Specialists.Worth"/>): yields at their weights, research and gold at the commerce weight, culture
    /// at half of it, and its great people points.</summary>
    private static long SpecialistScore(int foodWeight, S.HexOverridesDef tuning, S.SpecialistDef s, SpecialistWorth worth)
    {
        var y = worth.YieldHundredths;
        var c = worth.CommerceHundredths;
        long resGoldH = c[FoundationCommerce.ResearchKey] + c[FoundationCommerce.GoldKey];
        long cultH = c[FoundationCommerce.CultureKey];
        long yieldScore = (y.Food * foodWeight + y.Production * tuning.GovernorProductionWeight + y.Commerce * tuning.GovernorCommerceWeight) / 100;
        long commerceScore = (resGoldH * tuning.GovernorCommerceWeight + cultH * Math.Max(1, tuning.GovernorCommerceWeight / 2)) / 100;
        return yieldScore + commerceScore + s.GreatPeopleRateChange;
    }

    private static HashSet<TileId>? OtherWorkedTiles(Simulation sim, City city)
    {
        HashSet<TileId>? worked = null;
        var cities = sim.State.Cities;
        for (int i = 0; i < cities.Count; i++)
        {
            var other = cities[i];
            if (other.Id == city.Id || other.Worked.Count == 0) continue;
            worked ??= new();
            for (int j = 0; j < other.Worked.Count; j++) worked.Add(other.Worked[j]);
        }
        return worked;
    }

    private static void SupplyFood(List<WorkChoice> candidates, int count, long neededFood)
    {
        if (count == 0 || count >= candidates.Count) return;
        long food = 0;
        for (int i = 0; i < count; i++) food += candidates[i].Food;
        while (food < neededFood)
        {
            int worstIdx = -1;
            for (int i = 0; i < count; i++)
                if (worstIdx < 0 || candidates[i].Food < candidates[worstIdx].Food
                    || (candidates[i].Food == candidates[worstIdx].Food && candidates[i].Score < candidates[worstIdx].Score))
                    worstIdx = i;
            int bestIdx = -1;
            for (int i = count; i < candidates.Count; i++)
                if (candidates[i].Food > candidates[worstIdx].Food
                    && (bestIdx < 0 || candidates[i].Food > candidates[bestIdx].Food
                        || (candidates[i].Food == candidates[bestIdx].Food && candidates[i].Score > candidates[bestIdx].Score)))
                    bestIdx = i;
            if (bestIdx < 0) break;
            food += candidates[bestIdx].Food - candidates[worstIdx].Food;
            (candidates[worstIdx], candidates[bestIdx]) = (candidates[bestIdx], candidates[worstIdx]);
        }
    }
    private void Prune(Simulation sim, City city)
    {
        int available = city.Population - wellbeing.Calculate(sim, city.Id).Angry;
        var effects = CityData.Effects(sim, city);
        var area = Area.Of(sim, city);
        city.Worked = city.Worked.Where(t => CanWork(sim, city, area, t)).Distinct().Take(available).ToList();
        city.Worked.Sort();
        available -= city.Worked.Count;
        var specialists = new SortedDictionary<string, int>(StringComparer.Ordinal);
        foreach (var pair in city.Specialists)
        {
            int count = Math.Clamp(pair.Value, 0, Math.Min(available, Specialists.Slots(sim, city, pair.Key, effects)));
            if (count > 0) specialists[pair.Key] = count;
            available -= count;
        }
        city.Specialists = specialists;
    }
    public void AssignPlayer(Simulation sim, int player)
    {
        // Clear automatic assignments first so saved previous-turn city order cannot bias shared plot choice.
        foreach (var city in CityData.Owned(sim, player))
            if (!CityData.Read(sim, city).ManualWork) city.Worked.Clear();
        foreach (var city in CityData.Owned(sim, player)) Assign(sim, city.Id);
    }
}

internal sealed class AssignWorkPhase(CityWork work) : IPlayerTurnSystem
{
    public string Id => "cities:assign_work";
    public int Order => TurnPhase.AssignWork;
    public IReadOnlyList<string>? WriteDomains => CityStateDomains.WorkOnly;
    public void Run(Simulation sim, int player) => work.AssignPlayer(sim, player);
    public void Run(Simulation sim) { foreach (var p in sim.State.Players.OrderBy(p => p.Id)) Run(sim, p.Id); }
}
