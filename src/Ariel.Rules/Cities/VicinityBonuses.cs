using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

/// <summary>Shared requirement and yield predicate. The caller supplies the nonrecursive city bonus ledger.</summary>
internal static class VicinityBonuses
{
    internal static bool Has(Simulation sim, City city, string bonus, IReadOnlyDictionary<string, int> available, int requiredCount = 1)
    {
        if (available.GetValueOrDefault(bonus) <= 0 || !Known(sim, city.Owner, bonus)) return false;
        int count = CityData.Active(sim, city).Sum(b => BuildingEffects.FreeBonusCount(sim, b, bonus));
        var center = CityData.Tile(sim, city);
        if (sim.State.Plots[center.Value].Bonus == bonus) count++;
        if (count >= requiredCount) return true;
        // A plot counts only when it is valid and connected. Validity reads the plot alone, so it is asked first, and
        // the city's connected tiles, a network flood when its kept answer is stale, only once a valid plot is found.
        IReadOnlySet<TileId>? connected = null;
        foreach (var tile in sim.Rules().CityWork.WorkArea(sim, city.Id))
        {
            if (tile == center || !ValidPlot(sim, city, tile, bonus)) continue;
            connected ??= sim.Rules().Resources.ConnectedTiles(sim, city.Owner, city.Id);
            if (connected.Contains(tile) && ++count >= requiredCount) return true;
        }
        return false;
    }
    private static bool Known(Simulation sim, int player, string bonus)
    {
        var def = sim.Content.Get<S.BonusDef>(bonus);
        if (def.RevealTech is { } reveal && !sim.KnowsTech(player, reveal)) return false;
        return def.ObsoleteTech is not { } obsolete || !sim.KnowsTech(player, obsolete);
    }
    private static bool ValidPlot(Simulation sim, City city, TileId tile, string bonus)
    {
        var plot = sim.State.Plots[tile.Value];
        if (plot.Owner != city.Owner || plot.Bonus != bonus) return false;
        return plot.ActiveImprovement is { } id && sim.Content.Get<S.ImprovementDef>(id).BonusEffects.GetValueOrDefault(bonus)?.MakesValid == true;
    }
}
