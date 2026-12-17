using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Operational war coordination for <c>ai:strategic</c>: computes concrete Strike Force quotas
/// (siege + attackers) for a war target and designates the empire's top production hubs to fulfill them.</summary>
internal sealed class OperationalWar(AiContext ctx)
{
    public readonly record struct StrikeQuota(int WantedSiege, int WantedAttackers, int HaveSiege, int HaveAttackers)
    {
        public bool NeedsSiege => HaveSiege < WantedSiege;
        public bool NeedsAttackers => HaveAttackers < WantedAttackers;
        public bool Ready => HaveSiege >= Math.Min(2, WantedSiege) && HaveAttackers >= Math.Min(4, WantedAttackers);
    }

    public bool Active => ctx.Strategy?.Posture is StrategicPosture.PrepareWar or StrategicPosture.TotalWar;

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
}
