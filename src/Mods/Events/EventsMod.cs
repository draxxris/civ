using Ariel.Rules;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Mods;

namespace Ariel.Mods.Events;

/// <summary>Deterministic random events with player choices. An option's lasting happiness, health and plot yield
/// changes are timed effects in the base game's store.</summary>
public sealed class EventsMod : IPreparableMod
{
    private static readonly ModJsonFile<EventTriggerDef[]> Triggers = new("data/event-trigger.json");
    private static readonly ModJsonFile<EventOptionDef[]> Options = new("data/event-option.json");
    public IReadOnlyList<ModJsonFile> PreparationFiles => [Triggers, Options];

    public void Register(IModContext context)
    {
        ContentRegistration.Load(context, Triggers);
        ContentRegistration.Load(context, Options);
        var service = new EventService();
        context.RegisterService<IEventService>("queries", service);
        context.RegisterService<Ariel.Presentation.IGameScreen>("screen", new EventsScreen());
        context.RegisterService<Ariel.Presentation.INotificationSource>("notices", new EventNotices());
        context.RegisterService<Ariel.Presentation.IPediaSource>("pedia", new EventPedia());
        context.RegisterStateComponent<EventState>("state");
        context.RegisterService<IStateComponentValidator>("event_state_validator", new EventStateValidator());
        // Each resolution is its own effect, so two answers to one trigger both apply.
        context.RegisterService<ITimerKind>("option_effect", new TimerKind(EventService.OptionEffectKind) { Stacking = TimerStacking.Stack });
        context.RegisterCommand<ChooseEventOptionCommand>("choose_option");
        context.TurnSystems.Register(new EventTurn(service));
    }
}

internal sealed class EventTurn(EventService service) : ITurnSystem
{
    public string Id => "events:turn";
    public int Order => TurnPhase.Spawns;
    public void Run(Simulation sim) => service.RunTurn(sim);
}

internal sealed class EventStateValidator : IStateComponentValidator
{
    public void Validate(Simulation sim)
    {
        var state = sim.State.Extensions.Get<EventState>(sim.Content);
        if (state is null) return;
        if (state.NextEventId < 1) state.NextEventId = 1;
        var seen = new HashSet<int>();
        foreach (var pending in state.Pending)
        {
            if (pending.Id <= 0) throw new InvalidDataException($"Invalid pending event id {pending.Id}");
            if (!seen.Add(pending.Id)) throw new InvalidDataException($"Duplicate pending event id {pending.Id}");
            if (pending.Id >= state.NextEventId) state.NextEventId = checked(pending.Id + 1);
        }
    }
}
