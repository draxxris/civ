using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>Takes a route or improvement off a plot (<see cref="IPlotClearance"/>).</summary>
internal sealed class PlotClearance : IPlotClearance
{
    public string? Refusal(Simulation sim, TileId tile, PlotPart part)
    {
        if (sim.State.CityAt(sim.State.Grid.HexOf(tile)) is not null) return "Cannot clear a city plot";
        var plot = sim.State.Plots[tile.Value];
        if (part == PlotPart.Route) return plot.Route is null ? "No route here" : null;
        if (plot.Improvement is not { } id) return "No improvement here";
        var improvement = sim.Content.Get<S.ImprovementDef>(id);
        if (improvement.Goody) return "Cannot remove a goody hut";
        return improvement.Permanent ? "Cannot remove a permanent improvement" : null;
    }

    public PlotRemoval Remove(Simulation sim, TileId tile, PlotPart part)
    {
        var plot = sim.State.Plots[tile.Value];
        plot.BuildProgress.Clear();
        if (part == PlotPart.Route)
        {
            string? route = plot.Route;
            plot.Route = null;
            return new(null, null, route, false);
        }
        string id = plot.Improvement!;
        var improvement = sim.Content.Get<S.ImprovementDef>(id);
        plot.Improvement = improvement.ImprovementPillage;
        plot.ImprovementTurns = 0;
        return new(id, improvement.ImprovementPillage, null, improvement.ActsAsCity);
    }
}
