using Ariel.Game;
using Ariel.Presentation;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Military;

/// <summary>Offers a pillaging unit its pillage order. On its owner's own plot the same order is a dismantling, and the
/// offer is labelled with what would come off.</summary>
internal sealed class PillageOffers : IUnitActionSource
{
    public IEnumerable<UnitActionOffer> Offers(Simulation sim, int player, Unit unit)
    {
        if (!MilitaryData.Definition(sim, unit).Pillage) yield break;
        var command = new PillageCommand { Player = player, Unit = unit.Id };
        var plot = sim.State.PlotAt(unit.Position);
        yield return UnitService.Dismantles(plot, unit) && Target(sim, plot) is { } name
            ? new("pillage", $"Dismantle: {name}", command, $"Take it off your own plot, for no {Currency.Plural}")
            : new("pillage", "Pillage", command);
    }

    /// <summary>The name of what pillage would take: the improvement before the route.</summary>
    private static string? Target(Simulation sim, Plot plot) => plot.Improvement is { } improvement
        ? sim.Content.Get<S.ImprovementDef>(improvement).Name
        : plot.Route is { } route ? sim.Content.Get<S.RouteDef>(route).Name : null;
}
