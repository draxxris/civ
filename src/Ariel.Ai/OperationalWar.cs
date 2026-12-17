using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Operational war coordination while the strategy is offensive (<see cref="StrategicPostures.IsOffensive(StrategicPosture?)"/>): computes concrete Strike Force quotas
/// (siege + attackers) for a war target and designates the empire's top production hubs to fulfill them.</summary>
internal sealed class OperationalWar(AiContext ctx)
{
    public readonly record struct StrikeQuota(int WantedSiege, int WantedAttackers, int HaveSiege, int HaveAttackers)
    {
        public bool NeedsSiege => HaveSiege < WantedSiege;
        public bool NeedsAttackers => HaveAttackers < WantedAttackers;
        public bool Ready => HaveSiege >= Math.Min(2, WantedSiege) && HaveAttackers >= Math.Min(4, WantedAttackers);
    }

    public bool Active => ctx.Strategy?.Posture.IsOffensive() == true;

    public StrikeQuota Quota()
    {
        int enemyCities = ctx.EnemyCities.Count;
        if (enemyCities == 0 && ctx.Strategy?.TargetPlayer is { } target)
            enemyCities = ctx.Sim.State.Cities.Count(c => c.Owner == target
                && ctx.Sim.State.PlotAt(c.Position).Revealed.Contains(ctx.Team.Id));
        int wantedSiege = Math.Clamp(2 + enemyCities / 3, 2, 5);
        int wantedAttackers = Math.Clamp(4 + enemyCities / 2, 4, 8);
        int haveSiege = ctx.CountUnits(UnitRole.Siege) + ctx.CountQueued(UnitRole.Siege);
        int haveAttackers = ctx.CountUnits(UnitRole.Melee) + ctx.CountQueued(UnitRole.Melee);
        return new(wantedSiege, wantedAttackers, haveSiege, haveAttackers);
    }

    /// <summary>Whether <paramref name="city"/> is one of the top two production hubs mobilized for the Strike Force.</summary>
    public bool IsWarHub(CityView city, IReadOnlyList<CityView> allViews)
    {
        if (!Active || city.Production < 4) return false;
        int rank = 0;
        foreach (var v in allViews)
            if (v.City.Id != city.City.Id && (v.Production > city.Production
                || (v.Production == city.Production && v.City.Id < city.City.Id)))
                rank++;
        return rank < 2;
    }

    /// <summary>Scores an enemy city as a conquest target: lower is better (closer, weaker garrison, higher population).</summary>
    public long TargetScore(City city, int distanceFromHome)
    {
        int garrisonStrength = ctx.Sim.State.UnitsAt(city.Position)
            .Where(u => ctx.IsEnemy(u.Owner) && u.Health > 0)
            .Sum(u => ctx.Def(u).Strength * u.Health / 100);
        return distanceFromHome * 3L + garrisonStrength / 3L - city.Population;
    }

    /// <summary>Returns the dominant visible combat type (e.g. mounted, melee) fielded by active war enemies or our
    /// planned war target, when large enough to warrant counter-unit production.</summary>
    public string? DominantEnemyCombatType()
    {
        int? target = ctx.Strategy?.TargetPlayer;
        var counts = new Dictionary<string, int>(StringComparer.Ordinal);
        int total = 0;
        foreach (var unit in ctx.Sim.State.Units)
        {
            if (unit.Health <= 0 || unit.Owner == ctx.PlayerId) continue;
            bool relevant = (ctx.IsEnemy(unit.Owner) && PlayerRules.IsNation(ctx.Sim, unit.Owner))
                || (target is { } t && unit.Owner == t);
            if (!relevant || !ctx.Sim.State.PlotAt(unit.Position).Visible.Contains(ctx.Team.Id)) continue;
            if (ctx.Def(unit).CombatType is not { } combatType) continue;
            counts[combatType] = counts.GetValueOrDefault(combatType) + 1;
            total++;
        }
        if (total < 2) return null;
        var top = counts.OrderByDescending(kv => kv.Value).ThenBy(kv => kv.Key, StringComparer.Ordinal).First();
        return top.Value >= 3 || (top.Value >= 2 && top.Value * 100 >= total * 40) ? top.Key : null;
    }

    /// <summary>Effective strength bonus for units with a direct combat-type modifier against
    /// <paramref name="dominantEnemyType"/>, scaled by the unit's own strength so obsolete counters never beat modern units.</summary>
    public static int CounterBonus(Ariel.Content.Schema.UnitDef unit, string? dominantEnemyType) =>
        dominantEnemyType is not null
            ? unit.Strength * Math.Max(0, unit.CombatTypeModifiers.GetValueOrDefault(dominantEnemyType)) / 20
            : 0;
}
