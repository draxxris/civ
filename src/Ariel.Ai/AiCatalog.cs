using System.Runtime.CompilerServices;
using Ariel.Content;
using Ariel.Content.Schema;

namespace Ariel.Ai;

/// <summary>What the AI uses a unit definition for.</summary>
internal enum UnitRole { Other, Settler, Worker, Explorer, Melee, Siege, Medic, NavalExplorer, NavalCombat, NavalTransport, Air }

/// <summary>Immutable per-ruleset lookups derived from content. Safe to share between games.</summary>
internal sealed class AiCatalog
{
    private static readonly ConditionalWeakTable<ContentDb, AiCatalog> Cache = new();
    internal const string Explore = "military:unitai_explore", CityDefense = "military:unitai_city_defense", Attack = "military:unitai_attack", Medic = "military:unitai_medic";
    public IReadOnlyList<BuildingDef> Buildings { get; }
    public IReadOnlyList<UnitDef> Units { get; }
    public IReadOnlyList<TechDef> Techs { get; }
    public IReadOnlyDictionary<string, UnitRole> Roles { get; }
    public IReadOnlyDictionary<string, string[]> TechLeaves { get; }
    public IReadOnlyDictionary<string, List<string>> TechUnlocks { get; }
    public IReadOnlyList<BuildDef> WorkerBuilds { get; }
    /// <summary>Every civic option by ordinal id, with the civics that fill it in content order.</summary>
    public IReadOnlyList<(string Option, CivicDef[] Civics)> CivicOptions { get; }
    /// <summary>Every registered planner in turn order: ascending <see cref="IAiPlanner.Order"/>, then ordinal id.</summary>
    public IReadOnlyList<IAiPlanner> Planners { get; }
    /// <summary>Every registered source of production wishes, by ordinal id.</summary>
    public IReadOnlyList<IProductionWishes> Wishes { get; }
    /// <summary>Every registered valuer of each subject, by ordinal id; empty arrays when no mod registered one, which
    /// the scoring paths test before building a subject.</summary>
    public IAiValuer<ResourceSubject>[] ResourceValuers { get; }
    public IAiValuer<BuildingSubject>[] BuildingValuers { get; }
    public IAiValuer<UnitSubject>[] UnitValuers { get; }
    public IAiValuer<TechSubject>[] TechValuers { get; }
    public IAiValuer<CivicSubject>[] CivicValuers { get; }
    public IAiValuer<CitySubject>[] CityValuers { get; }

    public static AiCatalog For(ContentDb content) => Cache.GetValue(content, c => new AiCatalog(c));

    private AiCatalog(ContentDb content)
    {
        Buildings = content.Get<BuildingDef>().All.Where(b => b.Cost > 0).OrderBy(b => b.Id, StringComparer.Ordinal).ToArray();
        Units = content.Get<UnitDef>().All.Where(u => u.Cost > 0 || u.CanFoundCity).OrderBy(u => u.Id, StringComparer.Ordinal).ToArray();
        Techs = content.Get<TechDef>().All.Where(t => !t.Disable).OrderBy(t => t.Id, StringComparer.Ordinal).ToArray();
        Roles = content.Get<UnitDef>().All.ToDictionary(u => u.Id, u => Classify(content, u), StringComparer.Ordinal);
        // Builds that lay or repair an improvement or route. Dismantling stays out: decay sheds unpaid upkeep instead.
        WorkerBuilds = content.Get<BuildDef>().All.Where(b => b.ImprovementType is not null || b.RouteType is not null || b.Repairs is not null).OrderBy(b => b.Id, StringComparer.Ordinal).ToArray();
        CivicOptions = content.Get<CivicOptionDef>().All.OrderBy(o => o.Id, StringComparer.Ordinal)
            .Select(o => (o.Id, content.Get<CivicDef>().All.Where(c => c.Option == o.Id).ToArray())).ToArray();
        var leaves = new Dictionary<string, string[]>(StringComparer.Ordinal);
        var unlocks = new Dictionary<string, List<string>>(StringComparer.Ordinal);
        foreach (var def in Buildings.Cast<ContentDef>().Concat(Units)) Index(def, leaves, unlocks);
        TechLeaves = leaves; TechUnlocks = unlocks;
        // The service registry rejects two planners, wish sources or valuers of one subject with one id at load.
        Planners = content.Services.Get<IAiPlanner>().OrderBy(p => p.Order).ThenBy(p => p.Id, StringComparer.Ordinal).ToArray();
        Wishes = ById(content.Services.Get<IProductionWishes>());
        ResourceValuers = ById(content.Services.Get<IAiValuer<ResourceSubject>>());
        BuildingValuers = ById(content.Services.Get<IAiValuer<BuildingSubject>>());
        UnitValuers = ById(content.Services.Get<IAiValuer<UnitSubject>>());
        TechValuers = ById(content.Services.Get<IAiValuer<TechSubject>>());
        CivicValuers = ById(content.Services.Get<IAiValuer<CivicSubject>>());
        CityValuers = ById(content.Services.Get<IAiValuer<CitySubject>>());
        var exclusions = content.Services.Get<IAiBuildingExclusion>();
        Excluded = Buildings.Where(b => exclusions.Any(e => e.Excludes(content, b))).Select(b => b.Id).ToHashSet(StringComparer.Ordinal);
    }

    /// <summary>The buildings a mod leaves out of the city planner's choices (<see cref="IAiBuildingExclusion"/>).</summary>
    public IReadOnlySet<string> Excluded { get; }

    private static T[] ById<T>(IEnumerable<T> services) where T : IHasId =>
        services.OrderBy(s => s.Id, StringComparer.Ordinal).ToArray();

    private static void Index(ContentDef def, Dictionary<string, string[]> leaves, Dictionary<string, List<string>> unlocks)
    {
        var techs = new List<string>();
        Collect(def.Requirements, techs);
        leaves[def.Id] = techs.ToArray();
        foreach (var tech in techs.Distinct(StringComparer.Ordinal))
        {
            if (!unlocks.TryGetValue(tech, out var list)) unlocks[tech] = list = new();
            list.Add(def.Id);
        }
    }

    private static void Collect(Requirement? r, List<string> techs)
    {
        switch (r)
        {
            case Requirement.Leaf { Kind: "tech" } leaf: techs.Add(leaf.Id); break;
            case Requirement.All all: foreach (var i in all.Items) Collect(i, techs); break;
            case Requirement.Any any: foreach (var i in any.Items) Collect(i, techs); break;
        }
    }

    private static UnitRole Classify(ContentDb content, UnitDef u)
    {
        if (u.Domain == "military:domain_air") return UnitRole.Air;
        if (u.Domain == "military:domain_sea") return NavalRole(u);
        if (u.Domain != "military:domain_land") return UnitRole.Other;
        if (u.CanFoundCity) return UnitRole.Settler;
        if (u.WorkRate > 0 && u.Builds.Count > 0) return UnitRole.Worker;
        if (u.Strength <= 0) return IsDedicatedMedic(content, u) ? UnitRole.Medic : UnitRole.Other;
        if (u.UnitAiTypes.ContainsKey(Explore) && u.Strength <= 2) return UnitRole.Explorer;
        if (IsSiege(u)) return UnitRole.Siege;
        return UnitRole.Melee;
    }

    private static bool IsDedicatedMedic(ContentDb content, UnitDef u)
    {
        if (u.UnitAiTypes.ContainsKey(Medic)) return true;
        foreach (var (promoId, enabled) in u.FreePromotions)
        {
            if (!enabled || !content.TryGet<PromotionDef>(promoId, out var p)) continue;
            if (p.SameTileHealChange > 0 || p.AdjacentTileHealChange > 0) return true;
        }
        return false;
    }

    private static UnitRole NavalRole(UnitDef u)
    {
        if (u.Cargo > 0 || u.TotalCargo > 0) return UnitRole.NavalTransport;
        if (u.Strength <= 0) return UnitRole.Other;
        if (u.UnitAiTypes.GetValueOrDefault("military:unitai_explore_sea")
            && !u.UnitAiTypes.GetValueOrDefault("military:unitai_attack_sea")) return UnitRole.NavalExplorer;
        return UnitRole.NavalCombat;
    }

    private static bool IsSiege(UnitDef u) => u.BombardRate > 0 || u.BombRange > 0 || u.CollateralDamage > 0
        || u.CityAttack >= 40 && u.Strength >= 4 && !u.UnitAiTypes.ContainsKey(CityDefense);
}
