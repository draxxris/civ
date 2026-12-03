using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Embarkation;

/// <summary>Lets land units step onto water on their own once their team knows <see cref="EmbarkationRulesDef.Tech"/>,
/// one plot per turn. Afloat they have no combat strength and cannot attack, and land units cannot attack onto water; landing ends the unit's
/// moves unless it is amphibious. Transports stay the better way across: the base game boards one waiting on the
/// plot before a unit embarks.</summary>
internal sealed class EmbarkationRules : IEmbarkRule
{
    internal const string RulesId = "embarkation:rules";
    internal const string LandDomain = "military:domain_land";

    internal static EmbarkationRulesDef Rules(Simulation sim) => sim.Content.Get<EmbarkationRulesDef>(RulesId);

    /// <summary>Whether units of this type may ever embark: land units that cannot already go everywhere, filtered by
    /// the rules' categories and animal switch.</summary>
    internal static bool EligibleType(EmbarkationRulesDef rules, S.UnitDef def)
    {
        if (def.Domain != LandDomain || def.CanMoveAllTerrain) return false;
        if (def.Animal && !rules.Animals) return false;
        // Movement asks this for every water plot a search prices, so it loops instead of allocating LINQ delegates.
        if (!rules.Categories.IsEmpty && !Shares(def.Categories, rules.Categories)) return false;
        return rules.ExcludedCategories.IsEmpty || !Shares(def.Categories, rules.ExcludedCategories);
    }
    private static bool Shares(System.Collections.Immutable.ImmutableArray<string> categories, System.Collections.Immutable.ImmutableArray<string> listed)
    {
        for (int i = 0; i < categories.Length; i++)
            if (listed.Contains(categories[i])) return true;
        return false;
    }

    public bool CanEmbark(Simulation sim, Unit unit)
    {
        var rules = Rules(sim);
        return EligibleType(rules, sim.Content.Get<S.UnitDef>(unit.Type)) && sim.KnowsTech(unit.Owner, rules.Tech);
    }

    /// <summary>A whole turn's allowance for a water plot of one of the rules' terrains (the coast, not the open
    /// ocean). Impassable water (ice) the base game's terrain checks refuse after this.</summary>
    public int? EntryCost(Simulation sim, Unit unit, TileId tile, int fullMoves)
    {
        var terrain = sim.State.Plots[tile.Value].Terrain;
        return sim.Content.Get<S.TerrainDef>(terrain).IsWater && Rules(sim).Terrains.Contains(terrain) && CanEmbark(sim, unit)
            ? fullMoves : null;
    }

    /// <summary>Every plot costs the whole allowance.</summary>
    public int LeastEntryCost(Simulation sim, Unit unit, int fullMoves) => fullMoves;

    public bool LandingEndsMoves(Simulation sim, Unit unit) =>
        sim.Rules().Units.Effect(sim, unit.Id, "amphibious") <= 0;

    /// <summary>The base game asks only for an attack from an embarked plot or onto a plot the attacker could enter only
    /// embarked; every such attack by a land unit is refused, whether or not it may embark now (a unit left afloat by
    /// a flood or an unloading cannot attack either). Other domains are left to other rules.</summary>
    public bool MayAttack(Simulation sim, Unit attacker, TileId from, TileId to) =>
        sim.Content.Get<S.UnitDef>(attacker.Type).Domain != LandDomain;

    /// <summary>A land unit afloat has no combat strength when the rules say so (<see cref="EmbarkationRulesDef.Defenceless"/>):
    /// it never defends, and an enemy that enters its plot sinks it without a fight or a capture. The base game asks
    /// only for a unit that stands embarked.</summary>
    public bool Defenceless(Simulation sim, Unit unit) =>
        Rules(sim).Defenceless && sim.Content.Get<S.UnitDef>(unit.Type).Domain == LandDomain;

    /// <summary>Whether this land unit stands embarked on the map. A unit the state does not hold, such as a probe a
    /// preview builds, is never embarked.</summary>
    internal static bool Embarked(Simulation sim, Unit unit) =>
        sim.Content.Get<S.UnitDef>(unit.Type).Domain == LandDomain
        && ReferenceEquals(sim.State.FindUnit(unit.Id), unit)
        && sim.Rules().Units.Carriage(sim, unit.Id) == UnitCarriage.Embarked;
}

/// <summary>Draws a land unit as a boat (<see cref="EmbarkationRulesDef.BoatArt"/>) while it stands embarked.</summary>
internal sealed class EmbarkedAppearance : IUnitAppearanceService
{
    public string? Art(Simulation sim, Unit unit) => EmbarkationRules.Embarked(sim, unit) ? EmbarkationRules.Rules(sim).BoatArt : null;
}
