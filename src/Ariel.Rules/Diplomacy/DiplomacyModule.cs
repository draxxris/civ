using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;

namespace Ariel.Rules.Diplomacy;

/// <summary>Attitudes, agreements (open borders, defensive pacts) and deals between players. Contact, war and peace and
/// the memory ledger are the Relations module's, which asks this one which agreements bind teams and how players regard
/// each other; this module adds the memories deals leave. The computer player's use of diplomacy is the
/// <c>ai</c> module's.</summary>
public sealed class DiplomacyModule : IPreparableMod
{
    private static readonly ModJsonFile<MemoryKindDef[]> Memories = new("data/memory-kind.json");
    private static readonly ModJsonFile<CivicDiplomacyDef[]> Civics = new("data/civic-diplomacy.json");
    public IReadOnlyList<ModJsonFile> PreparationFiles => [Memories, Civics];

    public void Register(IModContext context)
    {
        MemoryKinds.Load(context, Memories);
        ContentRegistration.Load(context, Civics);
        var service = new DiplomacyService();
        context.RegisterService<IDiplomacyService>("diplomacy", service);
        context.RegisterService<Ariel.Presentation.IGameScreen>("screen", new DiplomacyScreen());
        context.RegisterService<ILedgerSourceLabel>("attitude_labels", new AttitudeLabels());
        context.RegisterStateComponent<DiplomacyState>("state");
        context.RegisterService<IStateComponentValidator>("state_validator", new DiplomacyStateValidator());
        context.RegisterPrivateStateDomain("proposals", "Extensions/diplomacy:state/Deals", "Extensions/diplomacy:state/NextDealId");
        context.RegisterCommand<SignOpenBordersCommand>("open_borders");
        context.RegisterCommand<SignDefensivePactCommand>("defensive_pact");
        context.RegisterCommand<CancelAgreementCommand>("cancel_agreement");
        context.RegisterCommand<ProposeDealCommand>("propose_deal");
        context.RegisterCommand<ExecuteDealCommand>("execute_deal");
        context.RegisterCommand<CancelDealCommand>("cancel_deal");
        context.RegisterCommand<CancelTradeItemCommand>("cancel_trade_item");
        context.Subscribe<WarDeclared>("war_ends_agreements", DiplomacyService.EndAgreements);
        context.TurnSystems.Register(new DiplomacyDeals(service));
        context.TurnSystems.Register(new DiplomacyHistory(service));
    }
}
internal sealed class DiplomacyDeals(DiplomacyService service) : ITurnSystem
{
    public string Id => "diplomacy:deals";
    // Player phases all run before Map, so settling here sees each player's Gold income first.
    public int Order => TurnPhase.Map + 1;
    public void Run(Simulation sim) => service.SettleDeals(sim);
}
/// <summary>Grows the favourite-civic counter attitudes read. The base game has already met this
/// turn's contacts (<c>relations:turn</c>, before <see cref="TurnPhase.GameEnd"/>).</summary>
internal sealed class DiplomacyHistory(DiplomacyService service) : ITurnSystem
{
    public string Id => "diplomacy:history";
    public int Order => TurnPhase.GameEnd;
    public void Run(Simulation sim) => service.UpdateHistory(sim);
}

internal sealed class DiplomacyStateValidator : IStateComponentValidator
{
    public void Validate(Simulation sim)
    {
        var state = sim.State.Extensions.Get<DiplomacyState>(sim.Content);
        if (state is null) return;
        foreach (var key in state.Agreements.Keys)
        {
            if (!TeamPair.TryParse(key, out var pair))
                throw new InvalidDataException($"Malformed diplomacy agreement key '{key}'");
            if (sim.State.FindTeam(pair.First) is null || sim.State.FindTeam(pair.Second) is null)
                throw new InvalidDataException($"Diplomacy agreement '{key}' references a nonexistent team");
        }
        foreach (var key in state.Histories.Keys)
        {
            if (!PlayerDirection.TryParse(key, out var dir))
                throw new InvalidDataException($"Malformed diplomacy history key '{key}'");
            if (sim.State.FindPlayer(dir.FromPlayer) is null || sim.State.FindPlayer(dir.TowardPlayer) is null)
                throw new InvalidDataException($"Diplomacy history '{key}' references a nonexistent player");
        }
        if (state.NextDealId < 1) state.NextDealId = 1;
        var seen = new HashSet<int>();
        foreach (var deal in state.Deals)
        {
            if (deal.Id <= 0) throw new InvalidDataException($"Invalid diplomacy deal id {deal.Id}");
            if (!seen.Add(deal.Id)) throw new InvalidDataException($"Duplicate diplomacy deal id {deal.Id}");
            if (deal.Id >= state.NextDealId) state.NextDealId = checked(deal.Id + 1);
        }
    }
}
