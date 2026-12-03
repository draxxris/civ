using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

internal sealed class CityRequirements : ICityRequirementService
{
    public string? Evaluate(Requirement.Leaf leaf, RequirementContext context) => Holds(leaf, context) switch
    {
        true => null, false => $"Required {leaf.Kind}: {leaf.Id}", null => $"Requirement {leaf.Kind} {leaf.Id} has unavailable runtime state"
    };
    public bool Passes(Requirement.Leaf leaf, RequirementContext context) => Holds(leaf, context) == true;
    /// <summary>The leaf's answer, or null when no runtime state answers its kind or id.</summary>
    private static bool? Holds(Requirement.Leaf leaf, RequirementContext context) =>
        leaf.Kind switch
        {
            "condition" => Condition(leaf, context),
            "culture-level" => context.City is { } city
                && CityData.Level(context.Sim, city).SpeedThresholds[context.Sim.Settings.GameSpeed]
                    >= context.Sim.Content.Get<S.CultureLevelDef>(leaf.Id).SpeedThresholds[context.Sim.Settings.GameSpeed],
            "era" => CityData.Era(context.Sim, context.Player).Id == leaf.Id,
            "bonus" => Vicinity(leaf, context),
            _ => null
        };
    private static bool? Condition(Requirement.Leaf leaf, RequirementContext context)
    {
        var sim = context.Sim;
        if (leaf.Id is "foundation:coastal" or "foundation:river" or "foundation:fresh_water") return Location(leaf, context);
        return leaf.Id switch
        {
            "foundation:population" => context.City?.Population >= (leaf.Count ?? 1),
            "foundation:city_count" => CityData.Owned(sim, context.Player).Count() >= (leaf.Count ?? 1),
            "foundation:team_count" => sim.State.Teams.Count >= (leaf.Count ?? 1),

            _ => null
        };
    }
    private static bool Location(Requirement.Leaf leaf, RequirementContext context)
    {
        var sim = context.Sim;
        var tile = context.Plot ?? (context.City is { } c ? CityData.Tile(sim, c) : (TileId?)null);
        if (tile is not { } t) return false;
        return leaf.Id switch
        {
            "foundation:coastal" => CityData.Coastal(sim, t, leaf.Count ?? 0),
            "foundation:river" => sim.State.Plots[t.Value].RiverEdges != 0,
            _ => sim.Rules().Water.IsFreshWater(sim, t)
        };
    }
    private static bool Vicinity(Requirement.Leaf leaf, RequirementContext context)
    {
        if (context.City is not { } city) return false;
        var sim = context.Sim;
        int count = leaf.Count ?? 1;
        return VicinityKept.Get(sim, (city.Id, leaf.Id, count),
            () => VicinityBonuses.Has(sim, city, leaf.Id, BuildingEffects.Bonuses(sim, city), count));
    }
    /// <summary>A vicinity resource answer resolves the city's resource set, floods its network and walks its work area,
    /// and production eligibility asks it for every candidate building from every scoring thread. It follows what
    /// building effects follow for the same question, so it is kept under their declaration.</summary>
    private static readonly KeptQuery<(int City, string Bonus, int Count), bool> VicinityKept =
        new("cities:vicinity_bonus", new CityData.BuildingsReader());
}
internal sealed class BuildingRequirement(string kind) : IContentRequirementEvaluator
{
    public string Kind => kind;
    public Type DefinitionType => typeof(S.BuildingDef);
    public string? Evaluate(Requirement.Leaf leaf, RequirementContext context)
    {
        if (Holds(leaf, context, out int needed, out string? category)) return null;
        if (kind == "building") return "Requires local building: " + leaf.Id;
        return leaf.Param == 1 ? $"Requires {needed} empire buildings of class: {category}" : "Requires local building class: " + category;
    }
    public bool Passes(Requirement.Leaf leaf, RequirementContext context) => Holds(leaf, context, out _, out _);
    /// <summary>Whether the leaf holds, with the count it needs and, for a class leaf, the class: what a failure names.</summary>
    private bool Holds(Requirement.Leaf leaf, RequirementContext context, out int needed, out string? category)
    {
        needed = leaf.Count ?? 1;
        category = null;
        var sim = context.Sim;
        if (kind == "building") return context.City is { } local && Count(CityData.Active(sim, local), leaf.Id, byClass: false) >= needed;
        category = sim.Content.Get<S.BuildingDef>(leaf.Id).DefaultBuilding;
        if (leaf.Param == 1)
        {
            needed = Math.Max(1, needed * (100 + CityData.World(sim).BuildingClassPrereqModifier) / 100);
            int count = 0;
            foreach (var owned in CityData.Owned(sim, context.Player)) count += Count(CityData.EffectiveBuildings(sim, owned), category, byClass: true);
            return count >= needed;
        }
        return context.City is { } city && Count(CityData.Active(sim, city), category, byClass: true) >= needed;
    }
    /// <summary>How many of <paramref name="buildings"/> are <paramref name="id"/>, or of its class.</summary>
    private static int Count(IEnumerable<S.BuildingDef> buildings, string id, bool byClass)
    {
        int count = 0;
        foreach (var building in buildings)
            if ((byClass ? building.DefaultBuilding : building.Id) == id) count++;
        return count;
    }
}
