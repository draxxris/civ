using Ariel.Ai;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Mods.ProjectsVictory;

/// <summary>Teaches the AI to build Space Race projects (Apollo Program + spaceship parts) and strategic team/world
/// projects, prioritizing them strongly when pursuing a Science victory.</summary>
internal sealed class ProjectWishes(ProjectService service) : IProductionWishes
{
    public string Id => "projects_victory:wishes";

    public IEnumerable<ProductionWish> Wishes(AiContext ctx, City city)
    {
        if (ctx.Strategy?.Posture is StrategicPosture.Defend or StrategicPosture.Stabilize) yield break;
        bool scienceGoal = ctx.Strategy?.VictoryGoal == "victory:science"
            || ctx.Personality.Archetype == PersonalityArchetype.Scientific;
        bool aggressive = ctx.Personality.Archetype == PersonalityArchetype.Aggressive;

        // Concentrate expensive spaceship parts in the empire's stronger production cities when possible.
        var yields = ctx.Service<ICityYieldService>();
        long myProd = yields.Calculate(ctx.Sim, city.Id).Yields.Production;
        bool strongHub = ctx.Cities.Count <= 3
            || myProd >= ctx.Cities.Average(c => yields.Calculate(ctx.Sim, c.Id).Yields.Production);

        foreach (var project in ctx.Sim.Content.Get<ProjectDef>().All.OrderBy(p => p.Id, StringComparer.Ordinal))
        {
            if (project.Cost <= 0) continue;
            if (service.ValidateProject(ctx.Sim, city.Id, project.Id).Failures.Count > 0) continue;

            bool spaceProject = project.Spaceship || project.Victory == ProjectVictories.Spaceship
                || project.Victory == "projects_victory:space_race";
            long score;
            if (spaceProject)
            {
                score = strongHub ? 2500 : 1400;
                if (scienceGoal) score += 500;
                if (project.VictoryThresholds.Count == 0 && !project.Spaceship) score += 250; // Apollo Program prerequisite
            }
            else
            {
                score = strongHub ? 620 : 380;
                if (aggressive && project.Id is "projects_victory:manhattan_project" or "projects_victory:sdi")
                    score += 180;
            }
            yield return new(ProjectKind.KindId, project.Id, score);
        }
    }
}

/// <summary>Tilts late-game research toward technologies that unlock Apollo Program and spaceship parts when
/// pursuing a Science victory.</summary>
internal sealed class ProjectTechValuer : IAiValuer<TechSubject>
{
    public string Id => "projects_victory:tech_valuer";

    public int Adjust(AiContext ctx, in TechSubject subject)
    {
        bool scienceGoal = ctx.Strategy?.VictoryGoal == "victory:science"
            || (ctx.Turn >= 200 && ctx.Personality.Science >= 65);
        if (!scienceGoal) return 0;

        int bonus = 0;
        foreach (var project in ctx.Sim.Content.Get<ProjectDef>().All)
        {
            if (!project.Spaceship && project.Victory != "projects_victory:space_race") continue;
            if (project.TechPrereq == subject.Tech.Id || MentionsTech(project.Requirements, subject.Tech.Id))
                bonus += project.Spaceship ? 90 : 120;
        }
        return Math.Min(180, bonus);
    }

    private static bool MentionsTech(Requirement? req, string techId) => req switch
    {
        Requirement.Leaf { Kind: "tech" } leaf => leaf.Id == techId,
        Requirement.All all => all.Items.Any(i => MentionsTech(i, techId)),
        Requirement.Any any => any.Items.Any(i => MentionsTech(i, techId)),
        _ => false,
    };
}
