using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Presentation;

namespace Ariel.Mods.Infrastructure;

/// <summary>Infrastructure: a player pays upkeep each turn for the routes and defensive works on their own plots (city
/// plots aside), so blanketing an empire in roads has a price. A player who cannot pay sees the least useful of them
/// fall into disrepair (<see cref="Plot.Disrepair"/>) before any unit is disbanded; what decays stays built, does
/// nothing and costs nothing until a worker repairs it. It answers the base game's <see cref="IRecurringCost"/>,
/// <see cref="IBuildUpkeep"/> and <see cref="IDeficitRelief"/> seams; prices are its own rows attached to the base
/// routes and improvements.</summary>
public sealed class InfrastructureMod : IPreparableMod
{
    private static readonly ModJsonFile<RouteInfrastructureDef[]> Routes = new("data/route-infrastructure.json");
    private static readonly ModJsonFile<ImprovementInfrastructureDef[]> Improvements = new("data/improvement-infrastructure.json");
    private static readonly ModJsonFile<ModifierKeyDef[]> ModifierKeys = new("data/modifier-key.json");
    public IReadOnlyList<ModJsonFile> PreparationFiles => [Routes, Improvements, ModifierKeys];

    public void Register(IModContext context)
    {
        Ariel.Rules.ContentRegistration.Load(context, Routes);
        Ariel.Rules.ContentRegistration.Load(context, Improvements);
        Ariel.Rules.ContentRegistration.Load(context, ModifierKeys);
        var upkeep = new InfrastructureUpkeep();
        context.RegisterService<IRecurringCost>("upkeep", upkeep);
        context.RegisterService<IBuildUpkeep>("build_upkeep", upkeep);
        context.RegisterService<IDeficitRelief>("decay", new InfrastructureDecay());
        context.RegisterService<INotificationSource>("notices", new InfrastructureNotices());
        context.RegisterService<ILedgerSourceLabel>("labels", new InfrastructureLabels());
    }
}

internal sealed class InfrastructureNotices : INotificationSource
{
    public string Id => "infrastructure:notices";

    public Notice? Describe(NoticeContext context, DomainEvent e) => e is InfrastructureDecayed d && d.Player == context.Player
        ? new("infrastructure_decay", Text(d), Tone: Tone.Warn)
        : null;

    private static string Text(InfrastructureDecayed d)
    {
        var parts = new List<string>();
        if (d.Routes.Count > 0) parts.Add(d.Routes.Count == 1 ? "1 route" : $"{d.Routes.Count} routes");
        if (d.Improvements.Count > 0) parts.Add(d.Improvements.Count == 1 ? "1 fortification" : $"{d.Improvements.Count} fortifications");
        return $"Unpaid upkeep: {string.Join(" and ", parts)} fell into disrepair";
    }
}

internal sealed class InfrastructureLabels : ILedgerSourceLabel
{
    public string? Label(Simulation sim, string source) => source == "infrastructure:upkeep" ? "Infrastructure upkeep" : null;
}
