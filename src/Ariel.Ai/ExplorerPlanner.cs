using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Exploration: reveal the map from the nearest frontier, and walk onto goody huts.</summary>
internal sealed class ExplorerPlanner(AiContext ctx)
{
    private const int Range = 12;
    private readonly List<TileId> _targets = new();

    /// <summary>Explore with this unit. Returns false when nothing is left to explore.</summary>
    public bool Explore(Unit unit)
    {
        if (unit.MovesLeft <= 0) return true;
        var reach = ctx.Reach(unit);
        var here = ctx.Grid.TileAt(unit.Position);
        var candidates = ctx.Grid.Range(here, Range).Where(t => t != here && Interesting(t, reach) && _targets.All(x => ctx.Grid.Distance(x, t) > 2))
            .OrderBy(t => Priority(t) + ctx.Grid.Distance(here, t) * 10).ThenBy(t => t.Value).Take(4).ToArray();
        foreach (var tile in candidates)
        {
            _targets.Add(tile);
            if (ctx.MoveToward(unit, ctx.Grid.HexOf(tile))) return true;
        }
        return false;
    }

    private int Priority(TileId tile) => IsGoody(tile) ? -40 : 0;

    private bool IsGoody(TileId tile) => ctx.Sim.State.Plots[tile.Value].Improvement is { } id && ctx.Sim.Content.Get<ImprovementDef>(id).Goody;

    /// <summary>A revealed plot beside the unknown, or a goody hut, that the unit could reach: on its own landmass (or
    /// body of water, for a ship), or when it can embark, on any land. Open water is no target for a unit that only
    /// crosses it, even while it stands afloat.</summary>
    internal bool Interesting(TileId tile, UnitReach reach)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        if (!plot.Revealed.Contains(ctx.Team.Id)) return false;
        if (reach.Embarks ? ctx.Sim.Content.Get<TerrainDef>(plot.Terrain).IsWater : plot.AreaId != reach.Area) return false;
        if (plot.Owner is { } owner && owner != ctx.PlayerId && !ctx.IsEnemy(owner)) return false;
        if (IsGoody(tile)) return true;
        return ctx.Grid.Neighbors(tile).Any(n => !ctx.Sim.State.Plots[n.Value].Revealed.Contains(ctx.Team.Id));
    }
}
