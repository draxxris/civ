using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>Single-feature disappearance and adjacent growth, in tile then ordinal feature order.</summary>
internal sealed class FeatureTurnRules(Simulation sim, byte[] tileWork)
{
    private readonly int _odds = WorldTurnMath.Range((Int128)10000
        * sim.Content.Get<S.GameSpeedDef>(sim.Settings.GameSpeed).VictoryDelayPercent / 100);
    /// <summary>The features that can ever appear on a bare plot, in ordinal order: one that neither grows nor spreads
    /// never passes <see cref="CanGrow"/>, so leaving it out draws nothing differently.</summary>
    private readonly S.FeatureDef[] _growing = sim.Content.Get<S.FeatureDef>().All
        .Where(f => f.Growth > 0 || f.Spread > 0 || f.BorderSpreadTurns > 0).ToArray();
    private readonly bool _anyGrowAnywhere = sim.Content.Get<S.FeatureDef>().All
        .Any(f => (f.Growth > 0 || f.Spread > 0) && f.CanGrowAnywhere);
    // Rule constants are frozen content: read once per turn, not once per plot and feature.
    private readonly Int128 _growthPercent = Int128.Max(0, (Int128)100 + WorldTurnMath.Raw(sim, "FEATURE_GROWTH_MODIFIER", 25));
    private readonly Int128 _routePercent = Int128.Max(0, (Int128)100 + WorldTurnMath.Raw(sim, "ROUTE_FEATURE_GROWTH_MODIFIER", -25));

    internal void Advance(TileId tile, byte flags)
    {
        var plot = sim.State.Plots[tile.Value];
        if (plot.Feature is { } current)
        {
            int disappearance = sim.Content.Get<S.FeatureDef>(current).Disappearance;
            if (disappearance > 0 && sim.Rng.Next(_odds) < disappearance) Change(tile, current, null);
            return; // A disappeared feature cannot regrow in the same turn.
        }
        if ((flags & 4) != 0) return; // City center.
        int adjacent = AdjacentFeatures(tile);
        if (adjacent == 0 && !_anyGrowAnywhere) return;
        bool occupied = sim.State.HasUnitsAt(tile);
        foreach (var feature in _growing)
        {
            // Without the feature next door, only a feature that grows anywhere has a chance to appear here.
            if (!feature.CanGrowAnywhere && Array.IndexOf(_adjacent, feature.Id, 0, adjacent) < 0) continue;
            if (!CanGrow(tile, plot, feature, occupied)) continue;
            Int128 probability = GrowthProbability(tile, plot, feature);
            if (probability <= 0 || sim.Rng.Next(_odds) >= probability) continue;
            Change(tile, null, feature.Id);
            break;
        }
    }

    /// <summary>Fill <see cref="_adjacent"/> with the features on the tile's neighbors; returns how many.</summary>
    private int AdjacentFeatures(TileId tile)
    {
        int count = 0;
        foreach (var neighbor in sim.State.Grid.Neighbors(tile))
            if (sim.State.Plots[neighbor.Value].Feature is { } feature) _adjacent[count++] = feature;
        return count;
    }
    private readonly string[] _adjacent = new string[6];

    private bool CanGrow(TileId tile, Plot plot, S.FeatureDef feature, bool occupied)
    {
        // A border-spreading feature takes only unimproved plots inside a player's borders; a route alone does not
        // block it. Unowned plots have no owner (null), not a negative one.
        if (feature.BorderSpreadTurns > 0 && (plot.Owner is null || plot.Improvement is not null || plot.BuildProgress.Count > 0))
            return false;
        bool grows = (feature.Growth > 0 || feature.BorderSpreadTurns > 0) && !occupied;
        if (!grows && feature.Spread <= 0) return false;
        if (!CanOvergrow(tile, plot, feature)) return false;
        if (!Placement.FeatureValid(sim.State.Grid, sim.State.Plots, sim.Content, tile, feature)) return false;
        return plot.Bonus is null || feature.Spread > 0
            || sim.Content.Get<S.BonusDef>(plot.Bonus).Features.GetValueOrDefault(feature.Id);
    }

    private bool CanOvergrow(TileId tile, Plot plot, S.FeatureDef feature) => plot.Improvement is null
        || (feature.CanGrowAnywhere && (tileWork[tile.Value] & 1) == 0 && !Geography.Water(sim.Content, plot));

    private Int128 GrowthProbability(TileId tile, Plot plot, S.FeatureDef feature)
    {
        if (feature.BorderSpreadTurns > 0)
            return Math.Max(1, _odds / feature.BorderSpreadTurns);
        Int128 probability = feature.CanGrowAnywhere ? feature.Growth : 0;
        foreach (var neighbor in sim.State.Grid.Neighbors(tile))
        {
            var adjacent = sim.State.Plots[neighbor.Value];
            if (adjacent.Feature != feature.Id) continue;
            probability += adjacent.Improvement is { } improvement
                ? sim.Content.Get<S.ImprovementDef>(improvement).FeatureGrowth : feature.Growth;
            probability += feature.Spread;
        }
        probability = probability * _growthPercent / 100;
        if (plot.Route is not null) probability = probability * _routePercent / 100;
        return probability;
    }

    private void Change(TileId tile, string? previous, string? next)
    {
        // A feature is the plot itself, beyond the improvement step's declared plot work.
        sim.WidenWriteWindow();
        sim.State.Plots[tile.Value].Feature = next;
        sim.Events.Publish(new FeatureChanged(tile, previous, next));
    }
}
