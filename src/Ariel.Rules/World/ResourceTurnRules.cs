using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>Discovery of new resources on worked improved tiles.</summary>
internal sealed class ResourceTurnRules
{
    private readonly Simulation _sim;
    private readonly int _constructPercent;

    internal ResourceTurnRules(Simulation sim)
    {
        _sim = sim;
        _constructPercent = Math.Max(0, sim.Content.Get<S.GameSpeedDef>(sim.Settings.GameSpeed).ConstructPercent);
    }

    internal void Advance(TileId tile, bool worked)
    {
        var plot = _sim.State.Plots[tile.Value];
        if (plot.Owner is not { } owner || plot.ActiveImprovement is not { } id) return;
        var improvement = _sim.Content.Get<S.ImprovementDef>(id);
        if (worked && plot.Bonus is null) Discover(tile, plot, owner, improvement);
    }

    private void Discover(TileId tile, Plot plot, int owner, S.ImprovementDef improvement)
    {
        foreach (var bonus in _sim.Content.Get<S.BonusDef>().All)
        {
            int range = improvement.BonusEffects.GetValueOrDefault(bonus.Id)?.DiscoveryRandomRange ?? 0;
            if (range <= 0 || !Revealed(owner, bonus)) continue;
            if (!Placement.BonusValid(_sim.State.Grid, _sim.State.Plots, _sim.Content, tile, bonus, _sim.State.AreaSize(plot.AreaId))) continue;
            Int128 odds = (Int128)range * _constructPercent / 100;
            if (_sim.Rng.Next(WorldTurnMath.Range(odds)) != 0) continue;
            // A resource is the plot itself, beyond the improvement step's declared plot work.
            _sim.WidenWriteWindow();
            plot.Bonus = bonus.Id;
            _sim.Events.Publish(new BonusDiscovered(tile, bonus.Id, owner));
            break;
        }
    }

    // Discovery uses revealed bonuses, including obsolete ones; yield queries exclude obsolete bonuses.
    private bool Revealed(int owner, S.BonusDef bonus) => bonus.RevealTech is null || _sim.KnowsTech(owner, bonus.RevealTech);
}
