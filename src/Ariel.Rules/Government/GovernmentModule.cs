using Ariel.Content.Schema;
using Ariel.Modding;
using IModifierSource = Ariel.Content.IModifierSource;
using Ariel.Game;

namespace Ariel.Rules.Government;

/// <summary>Civic adoption, anarchy and derived civic effects.</summary>
public sealed class GovernmentModule : IPreparableMod
{
    private static readonly ModJsonFile<CivicDef[]> Civics = new("data/civic.json");
    private static readonly ModJsonFile<CivicOptionDef[]> Options = new("data/civic-option.json");
    private static readonly ModJsonFile<UpkeepDef[]> Upkeep = new("data/upkeep.json");
    public IReadOnlyList<ModJsonFile> PreparationFiles => [Civics, Options, Upkeep];

    public void Register(IModContext context)
    {
        ContentRegistration.Load(context, Civics);
        ContentRegistration.Load(context, Options);
        ContentRegistration.Load(context, Upkeep);
        ContentRegistration.Evaluator<CivicDef>(context, "civic", (leaf, subject) => Adopted(subject, leaf.Id));
        context.RegisterService<IGovernmentService>("civics", new GovernmentService());
        context.RegisterService<IModifierSource>("civics", new CivicEffects());
        context.RegisterStateComponent<GovernmentPlayerState>("player_state");
        // Rules and modifier sources see a player's anarchy and cooldown timers only through whether anarchy lasts
        // (GovernmentStatus.IsAnarchy), and the timers step widens before that changes (GovernmentTimers).
        context.RegisterPrivateStateDomain("timers", "Players/*/Extensions/government:player_state");
        context.RegisterCommand<SetCivicsCommand>("set_civics");
        context.TurnSystems.Register(new GovernmentTimers());
    }

    /// <summary>Whether the subject's civics (those proposed, else the player's) include <paramref name="civic"/>. Every
    /// civic leaf of every candidate the AI weighs asks it, so it walks the player's own table without boxing an
    /// enumerator.</summary>
    private static bool Adopted(Ariel.Content.RequirementContext subject, string civic)
    {
        if (subject.ProposedCivics is { } proposed)
        {
            foreach (var adopted in proposed.Values)
                if (string.Equals(adopted, civic, StringComparison.Ordinal)) return true;
            return false;
        }
        foreach (var adopted in subject.Sim.State.PlayerById(subject.Player).Civics.Values)
            if (string.Equals(adopted, civic, StringComparison.Ordinal)) return true;
        return false;
    }
}
