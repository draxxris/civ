using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;

namespace Ariel.Mods.Revolution;

public sealed class RevolutionMod : IPreparableMod
{
    private static readonly ModJsonFile<RevolutionRulesDef> Rules = new("data/revolution-rules.json");
    private static readonly ModJsonFile<CivicRevolutionDef[]> Civics = new("data/civic-revolution.json");
    public IReadOnlyList<ModJsonFile> PreparationFiles => [Rules, Civics];

    public void Register(IModContext context)
    {
        Ariel.Rules.ContentRegistration.Load(context, Civics);
        var rules = Rules.Read(context.Data);
        ValidateThresholds(rules);
        ValidateResponses(rules);
        ValidateFactors(rules);
        context.Content<RevolutionRulesDef>().Register(rules);
        var service = new RevolutionService();
        context.RegisterService<IRevolutionService>("queries", service);
        context.RegisterService<Ariel.Presentation.ICityPanel>("stability", new StabilityCityPanel());
        context.RegisterService<Ariel.Presentation.IPlayerSummaryItem>("unrest_summary", new UnrestSummary());
        context.RegisterService<Ariel.Presentation.INotificationSource>("notices", new RevolutionNotices());
        context.RegisterService<IModifierSource>("unrest", service);
        context.RegisterStateComponent<RevolutionCityState>("city_state");
        // A city's instability, revolt turns and last update are read by Revolution's own steps and planners; the one
        // modifier source that reads them sees only whether the city mutinies, and the instability step widens before
        // that changes (RevolutionService.Update).
        context.RegisterPrivateStateDomain("instability", "Cities/*/Extensions/revolution:city_state");
        context.RegisterCommand<SuppressRebellionCommand>("suppress_rebellion");
        context.RegisterService<ITimerKind>("rebellion_cooldown", new TimerKind(RevolutionService.CooldownKind));
        // Another rebellion or incited revolt prolongs unrest under way; a conquest ends it.
        context.RegisterService<ITimerKind>("unrest_timer", new TimerKind(RevolutionService.UnrestKind) { Stacking = TimerStacking.Prolong });
        // A conquest must not hand the loser's instability, cooldown or unrest to the winner.
        context.Subscribe<CityCaptured>("reset_capture", (sim, captured) =>
        {
            if (sim.State.FindCity(captured.City) is { } city) city.Extensions.Set(sim.Content, new RevolutionCityState());
        });
        // A city that broke away starts calm under its own flag.
        context.Subscribe<CitySeceded>("reset_secession", (sim, seceded) =>
        {
            if (sim.State.FindCity(seceded.City) is { } city) city.Extensions.Set(sim.Content, new RevolutionCityState());
        });
        context.TurnSystems.Register(new InstabilityTurns(service));
        context.TurnSystems.Register(new RebellionTurns(service));
        context.RegisterService<ICityUnrest>("unrest_level", service);
        context.RegisterService<Ariel.Ai.IAiPlanner>("planner", new StabilityAiPlanner());
        context.RegisterService<Ariel.Ai.IStrategicAdvisor>("strategic_advisor", new StabilityStrategicAdvisor());
    }

    private static void ValidateThresholds(RevolutionRulesDef rules)
    {
        if (rules.WarningThreshold < 0 || rules.MutinyThreshold <= rules.WarningThreshold
            || rules.RebellionThreshold <= rules.MutinyThreshold)
            throw new InvalidDataException("Invalid revolution thresholds");
    }

    private static void ValidateResponses(RevolutionRulesDef rules)
    {
        if (rules.RebellionRelease <= 0 || rules.SuppressionGold <= 0 || rules.SuppressionReduction <= 0
            || rules.CooldownTurns < 1 || rules.UnrestTurns < 1 || rules.RebelUnits < 1 || rules.SecessionTurns < 0 || rules.SecessionGarrison < 0)
            throw new InvalidDataException("Invalid revolution responses");
    }

    private static void ValidateFactors(RevolutionRulesDef rules)
    {
        if (rules.WellbeingFactor <= 0 || rules.DistanceFactor <= 0 || rules.GarrisonFactor > 0
            || rules.UndefendedFactor < 0 || rules.GoldenAgeFactor > 0 || rules.NaturalRecovery > 0
            || rules.MaxGarrison < 0 || rules.AnarchyFactor < 0 || rules.IntolerancePercent < 0
            || rules.NonStateReligionFactor < 0 || rules.MutinyUnhappiness < 0 || rules.UnrestUnhappiness < 0
            || rules.InciteInstability < 0)
            throw new InvalidDataException("Invalid revolution instability factors");
    }
}

internal sealed class InstabilityTurns(RevolutionService service) : IPlayerTurnSystem
{
    public string Id => "revolution:instability";
    public int Order => TurnPhase.PlayerEnd + 1;
    public IReadOnlyList<string>? WriteDomains => Instability;
    private static readonly IReadOnlyList<string> Instability = ["revolution:instability"];
    public void Run(Simulation sim, int player)
    {
        if (!PlayerRules.IsNation(sim, player)) return;
        foreach (var city in sim.State.Cities.Where(c => c.Owner == player).OrderBy(c => c.Id)) service.Update(sim, city);
    }
}

internal sealed class RebellionTurns(RevolutionService service) : ITurnSystem
{
    public string Id => "revolution:rebellions";
    public int Order => TurnPhase.GameEnd;
    public void Run(Simulation sim)
    {
        foreach (var city in sim.State.Cities.OrderBy(c => c.Id).ToArray()) 
        {
            service.Rebel(sim, city);
            RevoltSecession.Run(sim, city, RevolutionService.Rules(sim));
        }
    }
}
