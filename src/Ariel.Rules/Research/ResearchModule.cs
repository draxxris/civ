using Ariel.Content.Schema;
using Ariel.Modding;
using Ariel.Game;

namespace Ariel.Rules.Research;

/// <summary>Team research, discoveries, technology requirements, and the browsable technology tree.</summary>
public sealed class ResearchModule : IPreparableMod
{
    private static readonly ModJsonFile<TechDef[]> Technologies = new("data/tech.json");
    public IReadOnlyList<ModJsonFile> PreparationFiles => [Technologies];

    public void Register(IModContext context)
    {
        context.RegisterService<Ariel.Presentation.ISoundSource>("sounds", new ResearchSounds());
        ContentRegistration.Load(context, Technologies);
        ContentRegistration.Evaluator<TechDef>(context, "tech", (leaf, subject) => subject.Sim.KnowsTech(subject.Player, leaf.Id));
        var research = new ResearchService();
        context.RegisterService<IResearchService>("research", research);
        context.RegisterService<ITechTreePresentation>("tech_tree", new TechTreePresentation());
        context.RegisterService<ISetupPolicy>("setup", new TechTreeSetupPolicy());
        context.RegisterStateComponent<ResearchTeamState>("team_state");
        // Research progress, the current choice and the research state are read by Research's own rules and planners,
        // never by a modifier source; a discovery widens the research step (ResearchService.Discover).
        context.RegisterPrivateStateDomain("progress", "Teams/*/Research", "Teams/*/Researching", "Teams/*/Extensions/research:team_state");
        context.RegisterCommand<SetTeamResearchCommand>("set_research");
        context.TurnSystems.Register(new ResearchPhase(research));
    }
}
