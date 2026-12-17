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
        var chosen = candidates.GetRange(0, count);
        var unchosen = candidates.GetRange(count, candidates.Count - count);
        SupplyFood(chosen, unchosen, neededFood);
        foreach (var choice in chosen)
        {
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
        var candidates = new List<WorkChoice>();
        foreach (var t in sim.State.Grid.Range(area.Center, area.Radius))
            if (CanWork(sim, city, area, t))
            {
                var y = yields.Calculate(sim, city.Owner, t).Yields;
                candidates.Add(new(t.Value, null, Score(foodWeight, tuning, y), y.Food));
            }
        foreach (var specialist in sim.Content.Get<S.SpecialistDef>().All)
        {
            int slots = Math.Min(available, Specialists.Slots(sim, city, specialist.Id, effects));
            if (slots <= 0) continue;
            var bonus = SpecialistBonuses.Of(effects, specialist.Id);
            long score = SpecialistScore(foodWeight, tuning, specialist, bonus);
            long food = specialist.Yields.Food + bonus.Food / 100;
            for (int i = 0; i < slots; i++) candidates.Add(new(int.MaxValue, specialist.Id, score, food));
        }
        return (available, neededFood, candidates);
    }
    private readonly record struct WorkChoice(int Tile, string? Specialist, long Score, long Food);
    private static long Score(int foodWeight, S.HexOverridesDef tuning, YieldVector y) =>
        y.Food * foodWeight + y.Production * tuning.GovernorProductionWeight + y.Commerce * tuning.GovernorCommerceWeight;

    /// <summary>The bonus hundredths a specialist earns from the city's effects, by yield and commerce. A line counts
    /// when its key is the bonus key itself (every specialist) or starts with it and ends with the specialist's id.
    /// One pass over the lines collects all six.</summary>
    private readonly record struct SpecialistBonuses(long Food, long Production, long Commerce, long Research, long Gold, long Culture)
    {
        private const string Prefix = "cities:specialist_";

        public static SpecialistBonuses Of(ModifierSink effects, string specialistId)
        {
            long food = 0, production = 0, commerce = 0, research = 0, gold = 0, culture = 0;
            foreach (var line in effects.Lines)
            {
                if (!line.Key.StartsWith(Prefix, StringComparison.Ordinal)) continue;
                if (Matches(line.Key, "cities:specialist_food_hundredths", specialistId)) food += line.Amount;
                else if (Matches(line.Key, "cities:specialist_production_hundredths", specialistId)) production += line.Amount;
                else if (Matches(line.Key, "cities:specialist_commerce_hundredths", specialistId)) commerce += line.Amount;
                else if (Matches(line.Key, "cities:specialist_research_hundredths", specialistId)) research += line.Amount;
                else if (Matches(line.Key, "cities:specialist_gold_hundredths", specialistId)) gold += line.Amount;
                else if (Matches(line.Key, "cities:specialist_culture_hundredths", specialistId)) culture += line.Amount;
            }
            return new(food, production, commerce, research, gold, culture);
        }

        private static bool Matches(string lineKey, string key, string specialistId) => lineKey == key
            || (lineKey.StartsWith(key, StringComparison.Ordinal) && lineKey.EndsWith(specialistId, StringComparison.Ordinal));
    }

    private static long SpecialistScore(int foodWeight, S.HexOverridesDef tuning, S.SpecialistDef s, SpecialistBonuses bonus)
    {
        long foodH = s.Yields.Food * 100 + bonus.Food;
        long prodH = s.Yields.Production * 100 + bonus.Production;
        long commH = s.Yields.Commerce * 100 + bonus.Commerce;
        long resGoldH = (s.Commerces.Research + s.Commerces.Gold) * 100 + bonus.Research + bonus.Gold;
        long cultH = s.Commerces.Culture * 100 + bonus.Culture;
        long yieldScore = (foodH * foodWeight + prodH * tuning.GovernorProductionWeight + commH * tuning.GovernorCommerceWeight) / 100;
        long commerceScore = (resGoldH * tuning.GovernorCommerceWeight + cultH * Math.Max(1, tuning.GovernorCommerceWeight / 2)) / 100;
        long gpScore = s.GreatPeopleRateChange;
        return yieldScore + commerceScore + gpScore;
    }

    private static void SupplyFood(List<WorkChoice> chosen, List<WorkChoice> unchosen, long neededFood)
    {
        if (chosen.Count == 0 || unchosen.Count == 0) return;
        long food = chosen.Sum(c => c.Food);
        while (food < neededFood)
        {
            int worstIdx = -1;
            for (int i = 0; i < chosen.Count; i++)
                if (worstIdx < 0 || chosen[i].Food < chosen[worstIdx].Food
                    || (chosen[i].Food == chosen[worstIdx].Food && chosen[i].Score < chosen[worstIdx].Score))
                    worstIdx = i;
            int bestIdx = -1;
            for (int i = 0; i < unchosen.Count; i++)
                if (unchosen[i].Food > chosen[worstIdx].Food
                    && (bestIdx < 0 || unchosen[i].Food > unchosen[bestIdx].Food
                        || (unchosen[i].Food == unchosen[bestIdx].Food && unchosen[i].Score > unchosen[bestIdx].Score)))
                    bestIdx = i;
            if (bestIdx < 0) break;
            food += unchosen[bestIdx].Food - chosen[worstIdx].Food;
            (chosen[worstIdx], unchosen[bestIdx]) = (unchosen[bestIdx], chosen[worstIdx]);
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
    internal void AssignPlayer(Simulation sim, int player)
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
