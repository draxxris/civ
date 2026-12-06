using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Infrastructure;

/// <summary>The upkeep a player pays for the routes and defensive works on their own plots, city plots aside. A part in
/// disrepair pays nothing. Prices are hundredths of a gold per plot; the total is scaled by the game speed's gold
/// modifier and <see cref="UpkeepPercent"/> and rounded down to whole gold once, for the whole empire.</summary>
internal sealed class InfrastructureUpkeep : IRecurringCost, IBuildUpkeep
{
    public const string UpkeepPercent = "infrastructure:upkeep_percent";
    private const string Source = "infrastructure:upkeep";

    public long Gold(Simulation sim, int player, List<LedgerLine> lines)
    {
        long routes = 0, works = 0;
        foreach (var tile in sim.State.Grid.Tiles)
        {
            var plot = sim.State.Plots[tile.Value];
            if (plot.Owner != player || !Charged(sim, tile)) continue;
            routes += RoutePrice(sim, plot.Route, plot.Disrepair);
            works += ImprovementPrice(sim, plot.Improvement, plot.Disrepair);
        }
        int scale = Scale(sim, player);
        long gold = (routes + works) * scale / 100 / 100;
        lines.Add(new(Source, "infrastructure:route_hundredths", routes));
        lines.Add(new(Source, "infrastructure:improvement_hundredths", works));
        lines.Add(new(Source, "infrastructure:upkeep", gold));
        return gold;
    }

    public long PerTurnHundredths(Simulation sim, int player, TileId tile, string buildId)
    {
        var plot = sim.State.Plots[tile.Value];
        if (plot.Owner != player || !Charged(sim, tile)) return 0;
        var after = sim.Rules().WorkerBuilds.Projected(sim, tile, buildId);
        long before = RoutePrice(sim, plot.Route, plot.Disrepair) + ImprovementPrice(sim, plot.Improvement, plot.Disrepair);
        long then = RoutePrice(sim, after.Route, after.Disrepair) + ImprovementPrice(sim, after.Improvement, after.Disrepair);
        return (then - before) * Scale(sim, player) / 100;
    }

    /// <summary>Whether a plot pays at all: anything but a city's own plot, whose route the city lays itself.</summary>
    internal static bool Charged(Simulation sim, TileId tile) => sim.State.CityAt(sim.State.Grid.HexOf(tile)) is null;

    /// <summary>A route's price on a plot, nothing while it is in disrepair.</summary>
    internal static long RoutePrice(Simulation sim, string? route, PlotDisrepair disrepair) =>
        route is null || (disrepair & PlotDisrepair.Route) != 0 ? 0
            : sim.Content.Attachment<RouteInfrastructureDef>(route)?.UpkeepHundredths ?? 0;

    /// <summary>An improvement's price on a plot, nothing while it is in disrepair.</summary>
    internal static long ImprovementPrice(Simulation sim, string? improvement, PlotDisrepair disrepair) =>
        improvement is null || (disrepair & PlotDisrepair.Improvement) != 0 ? 0
            : sim.Content.Attachment<ImprovementInfrastructureDef>(improvement)?.UpkeepHundredths ?? 0;

    /// <summary>The percent every price is scaled by: the game speed's gold modifier and the player's upkeep modifiers.</summary>
    internal static int Scale(Simulation sim, int player)
    {
        int speed = sim.Content.Get<S.GameSpeedDef>(sim.Settings.GameSpeed).GoldModifier;
        long modifier = ModifierSink.Collect(new(sim, ModifierScope.Player, player)).Ledger.Total(UpkeepPercent);
        return (int)Math.Max(0, speed * Math.Max(0, 100 + modifier) / 100);
    }
}
