using Ariel.Content;
using Ariel.Game;
using Ariel.Presentation;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Military;

internal static class UnitUpgrades
{
    internal static long Price(Simulation sim, Unit unit, S.UnitDef target)
    {
        if (!PlayerRules.IsNation(sim, unit.Owner)) return 0;
        var constants = MilitaryData.Constants(sim);
        long difference = ProductionCost(sim, target) - ProductionCost(sim, MilitaryData.Definition(sim, unit));
        long price = constants.BaseUnitUpgradeCost + Math.Max(0, difference * constants.UnitUpgradeCostPerProduction / 100);
        if (sim.State.PlayerById(unit.Owner).Ai is not null)
        {
            var handicap = sim.Content.Get<S.HandicapDef>(sim.Settings.Handicap);
            price = price * handicap.AiUnitUpgradePercent / 100;
            var currentEra = sim.Content.Get<S.EraDef>(sim.State.PlayerById(unit.Owner).Extensions.Get<CityPlayerState>(sim.Content)?.CurrentEra ?? sim.Settings.StartingEra);
            int era = sim.Content.Get<S.EraDef>().All.Count(e => e.StartPercent < currentEra.StartPercent);
            price = price * Math.Max(0, 100 + handicap.AiPerEraModifier * era) / 100;
        }
        var effects = MilitaryData.Effects(sim, unit);
        price = price * Math.Max(0, 100 + MilitaryData.Effect(effects, "upgrade_price_percent")) / 100;
        int discount = Math.Clamp(MilitaryData.Effect(effects, "upgrade_discount"), 0, 100);
        price -= price * discount / 100;
        price = price * Math.Max(100, 100 + 5 * (MilitaryData.Read(sim, unit).Level - 4)) / 100;
        return Math.Max(0, price);
    }
    private static long ProductionCost(Simulation sim, S.UnitDef def)
    {
        long cost = def.Cost * (long)sim.Content.Get<S.GameSpeedDef>(sim.Settings.GameSpeed).TrainPercent / 100;
        return cost * sim.Content.Get<S.EraDef>(sim.Settings.StartingEra).TrainPercent / 100;
    }
    /// <summary>False only when <see cref="Validate"/> must refuse (<see cref="IUnitService.MayUpgrade"/>).</summary>
    internal static bool MayUpgrade(Simulation sim, Unit unit, string targetId)
    {
        if (unit.MovesLeft <= 0 || !sim.Content.TryGet<S.UnitDef>(targetId, out var target) || target.Cost < 0) return false;
        // A training city must pass the target's requirements for its owner, who owns the unit too (TrainingCity). A
        // technology leaf asks only that owner's team, so requirements that fail on technologies alone fail in every city.
        return !sim.Content.Requirements.Refuses(target.Requirements, new(sim, unit.Owner), "tech");
    }
    internal static string? Validate(Simulation sim, Unit unit, string targetId)
    {
        if (unit.MovesLeft <= 0) return "No moves left";
        if (!sim.Content.TryGet<S.UnitDef>(targetId, out var target)) return "Unknown unit type";
        if (target.Cost < 0) return ProductionFailures.UnitCost;
        if (!Reachable(sim, MilitaryData.Definition(sim, unit), target.DefaultUnit, new(StringComparer.Ordinal))) return "No upgrade path";
        if (!Replacement(sim, unit.Owner, target)) return "Civilization has a different class replacement";
        if (!MilitaryData.Friendly(sim, unit.Owner, sim.State.PlotAt(unit.Position).Owner)) return "Upgrade requires friendly territory";
        if (!TrainingCity(sim, unit, targetId)) return "No eligible nearby training city";
        if (ValidateCargo(sim, unit, target) is { } cargoError) return cargoError;
        if (sim.State.PlayerById(unit.Owner).Treasury < Price(sim, unit, target)) return $"Insufficient {Currency.Plural}";
        return null;
    }
    private static string? ValidateCargo(Simulation sim, Unit unit, S.UnitDef target)
    {
        if (MilitaryData.Read(sim, unit).TransportId is { } transportId)
        {
            var transport = sim.State.FindUnit(transportId);
            if (transport is null || transport.Health <= 0) return "Transport does not exist";
            if (UnitService.CargoKindError(MilitaryData.Definition(sim, transport), target) is { } kindError) return kindError;
        }
        var cargo = sim.Rules().Units.CargoUnits(sim, unit.Id);
        if (cargo.Count > 0)
        {
            int newCapacity = Math.Max(target.Cargo, target.TotalCargo) + MilitaryData.Effect(MilitaryData.Effects(sim, unit), "cargo");
            if (cargo.Count > newCapacity) return "Upgraded transport has insufficient cargo capacity";
            foreach (int cargoId in cargo)
            {
                if (UnitService.CargoKindError(target, MilitaryData.Definition(sim, sim.State.UnitById(cargoId))) is { } kindError)
                    return kindError;
            }
        }
        return null;
    }
    private static bool Reachable(Simulation sim, S.UnitDef from, string targetClass, HashSet<string> visited)
    {
        if (!visited.Add(from.Id)) return false;
        foreach (var pair in from.Upgrades.OrderBy(p => p.Key, StringComparer.Ordinal))
        {
            if (!pair.Value) continue;
            var next = sim.Content.Get<S.UnitDef>(pair.Key);
            if (next.DefaultUnit == targetClass || Reachable(sim, next, targetClass, visited)) return true;
        }
        return false;
    }
    private static bool Replacement(Simulation sim, int player, S.UnitDef target)
    {
        var civId = sim.State.PlayerById(player).Civilization;
        if (civId.Length == 0) return target.Id == target.DefaultUnit;
        var civ = sim.Content.Get<S.CivilizationDef>(civId);
        return civ.UnitOverrides.GetValueOrDefault(target.DefaultUnit, target.DefaultUnit) == target.Id;
    }
    private static bool TrainingCity(Simulation sim, Unit unit, string target)
    {
        var service = sim.Rules().CityProduction;
        return sim.State.Cities.Where(c => c.Owner == unit.Owner).OrderBy(c => c.Id).Any(c =>
            sim.State.Grid.Distance(c.Position, unit.Position) <= MilitaryData.Raw(sim, "MAX_UNIT_UPGRADE_CITY_DISTANCE", 3)
            && SameArea(sim, c, unit) && service.CanProduce(sim, c.Id, "cities:unit", target));
    }
    private static bool SameArea(Simulation sim, City city, Unit unit)
    {
        var plot = sim.State.PlotAt(unit.Position);
        if (sim.State.PlotAt(city.Position).AreaId == plot.AreaId) return true;
        if (!sim.Content.Get<S.TerrainDef>(plot.Terrain).IsWater) return false;
        return city.Position == unit.Position || sim.State.Grid.Neighbors(sim.State.Grid.TileAt(city.Position))
            .Any(t => sim.State.Plots[t.Value].AreaId == plot.AreaId && sim.Content.Get<S.TerrainDef>(sim.State.Plots[t.Value].Terrain).IsWater);
    }
    internal static void Apply(Simulation sim, Unit unit, string targetId)
    {
        var target = sim.Content.Get<S.UnitDef>(targetId);
        if (ValidateCargo(sim, unit, target) is { } cargoError) throw new InvalidOperationException(cargoError);
        // The command declares the unit, sight, the treasury and the list's order (UnitStateDomains.UpgradeWrites). A
        // blockade reads its unit's type, so upgrading a blockading unit changes what kept readers see: widen first.
        if (MilitaryData.Read(sim, unit).Activity == UnitActivity.Blockade) sim.WidenWriteWindow();
        sim.Rules().WorkerBuilds?.Cancel(sim, unit.Owner, unit.Id);
        sim.State.PlayerById(unit.Owner).Treasury -= Price(sim, unit, target);
        var converted = new Unit { Id = unit.Id, Owner = unit.Owner, Type = targetId, Position = unit.Position,
            Experience = Math.Min(unit.Experience, MilitaryData.Constants(sim).MaxExperienceAfterUpgrade), Health = unit.Health,
            Promotions = new(unit.Promotions, StringComparer.Ordinal), Extensions = unit.Extensions, MovesLeft = 0 };
        MilitaryData.Edit(sim, converted).ExperienceRemainder = 0;
        sim.State.RemoveUnit(unit.Id); sim.State.AddUnit(converted);
        foreach (var p in target.FreePromotions.Where(p => p.Value).OrderBy(p => p.Key, StringComparer.Ordinal)) converted.Promotions.Add(p.Key);
        MilitaryData.Sight(sim);
    }
}
