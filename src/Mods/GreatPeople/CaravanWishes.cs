using Ariel.Ai;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Mods.GreatPeople;

/// <summary>Production wishes for buildable production-hurry caravans (e.g. Trade Caravan, Caravan). Nearby
/// established peacetime cities train a caravan to help rush a World Wonder in another city or jumpstart a newly
/// settled city's core food/production infrastructure.</summary>
internal sealed class CaravanWishes : IProductionWishes
{
    internal const int MaxCaravanDistance = 10;
    public string Id => "great_people:caravans";

    public IEnumerable<ProductionWish> Wishes(AiContext ctx, City city)
    {
        bool atWarWithNation = ctx.Team.Wars.Any(w => PlayerRules.TeamNegotiates(ctx.Sim, w));
        if (ctx.Cities.Count < 2 || atWarWithNation || ctx.Strategy?.Posture == StrategicPosture.PrepareWar) yield break;
        bool threatened = ctx.Sim.State.Units.Any(u => u.Health > 0 && u.Owner != ctx.PlayerId
            && ctx.Team.Wars.Contains(ctx.Sim.TeamOf(u.Owner).Id)
            && ctx.Def(u).Strength > 0 && ctx.Grid.Distance(u.Position, city.Position) <= 3);
        if (city.Population < 5 || threatened) yield break;
        // Don't interrupt a city that is itself building a World Wonder.
        if (city.ProductionQueue.FirstOrDefault() is { Kind: "cities:building" } ownOrder
            && CityBuildingRules.IsWonder(ctx.Sim.Content.Get<BuildingDef>(ownOrder.ContentId)))
            yield break;

        int cityArea = ctx.Sim.State.PlotAt(city.Position).AreaId;
        bool wonderTarget = false, youngTarget = false, anyBuildingTarget = false;
        foreach (var other in ctx.Cities)
        {
            if (other.Id == city.Id) continue;
            if (ctx.Sim.State.PlotAt(other.Position).AreaId != cityArea) continue;
            if (ctx.Grid.Distance(city.Position, other.Position) > MaxCaravanDistance) continue;
            if (other.ProductionQueue.FirstOrDefault() is not { Kind: "cities:building" } order) continue;
            anyBuildingTarget = true;
            var building = ctx.Sim.Content.Get<BuildingDef>(order.ContentId);
            if (CityBuildingRules.IsWonder(building)) wonderTarget = true;
            else if (other.Population <= 3 && GreatPersonPlanner.IsStarterInfrastructure(building)) youngTarget = true;
        }
        var production = ctx.Service<ICityProductionService>();
        bool canProcess = production.CanProduce(ctx.Sim, city.Id, "economy:process", "economy:process_research")
            || production.CanProduce(ctx.Sim, city.Id, "economy:process", "economy:process_wealth");
        bool idleFallback = !canProcess && anyBuildingTarget;
        if (!wonderTarget && !youngTarget && !idleFallback) yield break;

        int cityProd = (int)ctx.Service<ICityYieldService>().Calculate(ctx.Sim, city.Id).Yields.Production;
        if (cityProd < 8) yield break;

        int activeCaravans = CountCaravans(ctx);
        int maxCaravans = Math.Clamp(ctx.Cities.Count / 3, 1, 3);
        if (activeCaravans >= maxCaravans) yield break;

        // Fallback priority: never preempts worthwhile buildings (80..800) or military needs (120..400),
        // so mature cities with nothing better to build funnel hammers into wonders, young cities, or
        // neighboring builds (especially before Research/Wealth processes are unlocked).
        long baseScore = wonderTarget ? 45 : youngTarget ? 35 : 20;
        var best = ctx.Sim.Content.Get<UnitDef>().All
            .Where(u => IsBuildableCaravan(ctx, u) && production.CanProduce(ctx.Sim, city.Id, "cities:unit", u.Id))
            .OrderByDescending(u => GreatPeopleData.Unit(ctx.Sim.Content, u.Id).BaseHurry * 100 / Math.Max(1, u.Cost))
            .ThenBy(u => u.Cost)
            .ThenBy(u => u.Id, StringComparer.Ordinal)
            .FirstOrDefault();
        if (best is not null)
            yield return new("cities:unit", best.Id, baseScore);
    }

    private static bool IsBuildableCaravan(AiContext ctx, UnitDef u)
    {
        if (u.Cost <= 0) return false;
        var gp = GreatPeopleData.Unit(ctx.Sim.Content, u.Id);
        return gp.BaseHurry > 0 && !gp.GreatGeneral && !gp.GreatPeoples.Any(p => p.Value);
    }

    private static int CountCaravans(AiContext ctx)
    {
        int count = 0;
        foreach (var u in ctx.Units)
            if (ctx.Alive(u) && u.Health > 0 && IsBuildableCaravan(ctx, ctx.Def(u))) count++;
        foreach (var c in ctx.Cities)
            foreach (var o in c.ProductionQueue)
                if (o.Kind == "cities:unit" && IsBuildableCaravan(ctx, ctx.Sim.Content.Get<UnitDef>(o.ContentId)))
                    count++;
        return count;
    }
}
