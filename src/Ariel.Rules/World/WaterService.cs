using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

internal sealed class WaterService : IWaterService, IPlotStateReader
{
    /// <summary>Fresh water and irrigation follow plots' terrain, features, lakes, rivers, improvements and owners,
    /// the cities on them and the team's techs.</summary>
    public IReadOnlyList<string>? UnreadForPlots(ContentDb content) => WorldStateDomains.NeverReadByPlotYields;
    public bool IsFreshWater(Simulation sim, TileId tile)
    {
        var plot = sim.State.Plots[tile.Value];
        if (Geography.Water(sim.Content, plot) || plot.Kind == PlotKind.Peak) return false;
        if (plot.RiverEdges != 0) return true;
        // The plot and its neighbours (the radius-one range), without enumerating a range.
        if (Source(sim, tile)) return true;
        foreach (var neighbor in sim.State.Grid.Neighbors(tile))
            if (Source(sim, neighbor)) return true;
        return false;
    }
    private static bool Source(Simulation sim, TileId tile)
    {
        var plot = sim.State.Plots[tile.Value];
        return plot.IsLake || (plot.Feature is { } id && sim.Content.Get<S.FeatureDef>(id).AddsFreshWater);
    }
    public bool IsIrrigated(Simulation sim, int player, TileId tile)
    {
        if (IsFreshWater(sim, tile)) return true;
        if (!TeamCapabilities.Any(sim, player, static t => t.Irrigation)) return false;
        return Flood.Reaches(this, sim, player, tile);
    }
    /// <summary>The irrigation flood from a plot through the player's carriers to fresh water. Plot yields ask it for
    /// every improved plot they weigh, from several threads, so each thread keeps one map-sized mark buffer and one
    /// queue: a plot is marked when its value equals the flood's stamp, and each flood takes a new stamp instead of
    /// clearing the buffer. A flood asks nothing that floods again, so one buffer per thread serves.</summary>
    private static class Flood
    {
        [ThreadStatic] private static int[]? t_marks;
        [ThreadStatic] private static int t_stamp;
        [ThreadStatic] private static Queue<TileId>? t_queue;

        public static bool Reaches(WaterService water, Simulation sim, int player, TileId tile)
        {
            int count = sim.State.Grid.Count;
            var marks = t_marks;
            if (marks is null || marks.Length != count) { t_marks = marks = new int[count]; t_stamp = 0; }
            if (t_stamp == int.MaxValue) { Array.Clear(marks); t_stamp = 0; }
            int stamp = ++t_stamp;
            var queue = t_queue ??= new Queue<TileId>();
            queue.Clear();
            queue.Enqueue(tile);
            marks[tile.Value] = stamp;
            while (queue.TryDequeue(out var current))
                foreach (var neighbor in sim.State.Grid.Neighbors(current))
                {
                    if (marks[neighbor.Value] == stamp || !Carrier(sim, player, neighbor)) continue;
                    marks[neighbor.Value] = stamp;
                    if (water.IsFreshWater(sim, neighbor)) return true;
                    queue.Enqueue(neighbor);
                }
            return false;
        }
    }
    private static bool Carrier(Simulation sim, int player, TileId tile)
    {
        var plot = sim.State.Plots[tile.Value];
        if (plot.Owner != player) return false;
        return sim.State.CityAt(sim.State.Grid.HexOf(tile)) is not null
            || (plot.ActiveImprovement is { } id && sim.Content.Get<S.ImprovementDef>(id).CarriesIrrigation);
    }
}
