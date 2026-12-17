using Ariel.Content;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>The standard computer player (<c>ai:standard</c>).
/// Planning is sequential, so each decision sees the effect of the previous one: commands go through
/// <see cref="Simulation.TryApply"/> (the normal validate/apply path) inside <see cref="Decide"/>, and nothing
/// is returned for the engine to apply again. A turn runs every registered <see cref="IAiPlanner"/>, the AI's own
/// and those mods contribute, in <see cref="IAiPlanner.Order"/>. Retained goals and missions live in the saved player
/// component, not on this shared service. Every decision depends on authoritative state and <c>sim.Rng</c>.</summary>
public class StandardAi(string id = "ai:standard", IReadOnlyDictionary<string, string>? options = null) : IPlayerAI
{
    private static readonly IReadOnlyDictionary<string, string> NoOptions = new Dictionary<string, string>(StringComparer.Ordinal);

    public string Id { get; } = id;

    /// <summary>Variant options this instance plays with (such as <c>ai:personality</c>), read through
    /// <see cref="AiContext.PolicyOption"/>. Empty for the shipped AI; an evaluation harness registers a variant under
    /// its own id to play a second configuration beside it.</summary>
    public IReadOnlyDictionary<string, string> Options { get; } = options ?? NoOptions;

    /// <summary>The options of the AI registered under <paramref name="aiId"/>, empty for none or another kind of AI.</summary>
    internal static IReadOnlyDictionary<string, string> OptionsOf(Simulation sim, string? aiId) =>
        aiId is not null && sim.Content.PlayerAIs.TryGet(aiId, out var ai) && ai is StandardAi standard ? standard.Options : NoOptions;

    /// <summary>Planners executed for a turn. Benchmark subclasses ("Jill") can override this to swap or wrap a
    /// single planner while inheriting the rest of <see cref="StandardAi"/> ("Jack").</summary>
    protected virtual IEnumerable<IAiPlanner> SelectPlanners(AiContext ctx) => ctx.Catalog.Planners;

    public IEnumerable<GameCommand> Decide(Simulation sim, int playerId)
    {
        var ctx = AiContext.ForTurn(sim, playerId);
        try
        {
            if (ctx.Self.Extensions.Get<AiPlayerState>(sim.Content) is not null)
                ctx.Issue(new PruneAiIntentCommand { Player = playerId });
            if (ctx.Cities.Count == 0 && ctx.Units.Count == 0) return [];
            foreach (var planner in SelectPlanners(ctx))
                using (sim.Profiler.Measure(ProfileKind.AiPlanner, planner)) planner.Plan(ctx);
            return [];
        }
        finally { ctx.EndTurn(); }
    }
}
