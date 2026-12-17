using Ariel.Content;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Spends surplus gold on finishing production, never dipping below a reserve.</summary>
internal sealed class HurryPlanner(AiContext ctx, CityPlanner cities)
{
    private const string HurryGold = "cities:hurry_gold";
    private const string HurryPopulation = "cities:hurry_population";
    private const int MaxPerTurn = 2;

    public void Plan()
    {
        var hurry = ctx.Service<ICityHurryService>();
        if (ctx.Strategy is not null) WhipPopulation(hurry);
        long spare = ctx.Self.Treasury - 2 * EconomyPlanner.Reserve(ctx.Cities.Count);
        if (spare <= 0) return;
        int done = 0;
        foreach (var view in cities.Views.OrderByDescending(Urgency).ThenByDescending(v => v.Population).ThenBy(v => v.City.Id))
        {
            if (done >= MaxPerTurn || spare <= 0) return;
            if (view.City.ProductionQueue.FirstOrDefault() is not { } head || head.Kind == "economy:process") continue;
            if (hurry.Validate(ctx.Sim, ctx.PlayerId, view.City.Id, HurryGold) is not null) continue;
            long gold = hurry.Calculate(ctx.Sim, view.City.Id, HurryGold).Gold;
            if (gold <= 0 || gold > spare || !ctx.Issue(new HurryCityCommand { Player = ctx.PlayerId, CityId = view.City.Id, HurryId = HurryGold })) continue;
            spare -= gold; done++;
        }
    }

    /// <summary>Use Slavery / population hurry when a city has spare population near its happy cap or faces an
    /// immediate threat, converting capped citizens into settlers, core infrastructure, or war units.</summary>
    private void WhipPopulation(ICityHurryService hurry)
    {
        int whipped = 0;
        foreach (var view in cities.Views.OrderByDescending(Urgency).ThenByDescending(v => v.Population).ThenBy(v => v.City.Id))
        {
            if (whipped >= MaxPerTurn) return;
            if (view.Population < 4) continue;
            if (view.City.ProductionQueue.FirstOrDefault() is not { } head || head.Kind == "economy:process") continue;
            if (hurry.Validate(ctx.Sim, ctx.PlayerId, view.City.Id, HurryPopulation) is not null) continue;
            int popCost = hurry.Calculate(ctx.Sim, view.City.Id, HurryPopulation).Population;
            if (popCost <= 0 || popCost > Math.Max(1, view.Population / 3)) continue;
            int happy = ctx.HappyMargin(view.City);
            bool urgentDefense = view.Threat > 0 && head.Kind == "cities:unit"
                && ctx.Catalog.Roles.GetValueOrDefault(head.ContentId) == UnitRole.Melee;
            bool worthWhip = urgentDefense || (happy <= 1 && happy >= -2 && WorthWhipping(head));
            if (!worthWhip) continue;
            if (ctx.Issue(new HurryCityCommand { Player = ctx.PlayerId, CityId = view.City.Id, HurryId = HurryPopulation }))
                whipped++;
        }
    }

    private bool WorthWhipping(ProductionOrder head)
    {
        if (head.Kind == "cities:unit")
        {
            var role = ctx.Catalog.Roles.GetValueOrDefault(head.ContentId);
            if (role is UnitRole.Settler or UnitRole.Worker) return true;
            return ctx.Strategy?.Posture is StrategicPosture.PrepareWar or StrategicPosture.TotalWar or StrategicPosture.Defend
                && role is UnitRole.Melee or UnitRole.Siege;
        }
        if (head.Kind == "cities:building")
        {
            var b = ctx.Sim.Content.Get<Ariel.Content.Schema.BuildingDef>(head.ContentId);
            return b.YieldChanges.Food > 0 || b.YieldModifiers.Food > 0
                || b.YieldModifiers.Production > 0 || b.CommerceModifiers.Research > 0 || b.CommerceModifiers.Gold > 0;
        }
        return false;
    }

    /// <summary>Defenders in threatened cities first, then settlers, then wonders, then everything else.</summary>
    public int Urgency(CityView view)
    {
        if (view.City.ProductionQueue.FirstOrDefault() is not { } head) return 0;
        if (head.Kind == "cities:unit")
        {
            var role = ctx.Catalog.Roles.GetValueOrDefault(head.ContentId);
            if (view.Threat > 0 && role is UnitRole.Melee) return 3;
            if (role == UnitRole.Settler) return 2;
            if (ctx.Strategy?.Posture is StrategicPosture.PrepareWar or StrategicPosture.TotalWar or StrategicPosture.Defend
                && role is UnitRole.Melee or UnitRole.Siege) return 2;
            return 0;
        }
        return head.Kind == "cities:building"
            && CityBuildingRules.IsWonder(ctx.Sim.Content.Get<Ariel.Content.Schema.BuildingDef>(head.ContentId)) ? 1 : 0;
    }
}
