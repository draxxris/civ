using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Rules.Relations;

/// <summary>Per-war attrition and city siege pressure. Attrition is tracked separately for every active team-to-team
/// war on <see cref="TeamRelation"/>: it rises from unit losses, city losses, hurried military production, and having
/// cities besieged, and falls when enemy cities are captured or razed. Active attrition feeds
/// <c>cities:war_weariness</c> (scaled by <c>cities:war_weariness_percent</c>), while hostile military might inside a
/// city's borders adds direct <c>relations:siege</c> unhappiness.</summary>
public sealed class WarAttrition : IModifierSource
{
    public const int SiegeRadius = 3;
    public const int SiegeThresholdTier1 = 8, SiegeThresholdTier2 = 16, SiegeThresholdTier3 = 28;
    public const int AttritionWearinessDivisor = 200;

    internal static void OnCombat(Simulation sim, CombatResolved combat)
    {
        if (combat.Report is not { LoserDied: true } report || combat.LoserOwner < 0) return;
        int loser = combat.LoserOwner;
        bool attackerLost = report.AttackerOwner == loser;
        int winner = attackerLost ? report.DefenderOwner : report.AttackerOwner;
        string type = attackerLost ? report.AttackerType : report.DefenderType;
        if (winner < 0 || !sim.Content.TryGet<UnitDef>(type, out var def)) return;
        AdjustBetweenPlayers(sim, loser, winner, Math.Max(4, def.Cost / 10));
    }

    internal static void OnCityCaptured(Simulation sim, CityCaptured capture)
    {
        int pop = sim.State.FindCity(capture.City)?.Population ?? 1;
        AdjustBetweenPlayers(sim, capture.PreviousOwner, capture.Player, 50 + 8 * pop);
        AdjustBetweenPlayers(sim, capture.Player, capture.PreviousOwner, -(35 + 5 * pop));
    }

    internal static void OnCityRazed(Simulation sim, CityRazed raze)
    {
        if (raze.CapturedFrom is not { } victim) return;
        AdjustBetweenPlayers(sim, victim, raze.Player, 15);
        AdjustBetweenPlayers(sim, raze.Player, victim, -15);
    }

    internal static void OnProductionHurried(Simulation sim, ProductionHurried hurried)
    {
        if (hurried.Kind != "cities:unit" || !sim.Content.TryGet<UnitDef>(hurried.ContentId, out var def)) return;
        if (def.Strength <= 0 && def.BombardRate <= 0 && def.AirCombat <= 0) return;
        if (!PlayerRules.IsNation(sim, hurried.Player)) return;
        int team = sim.TeamOf(hurried.Player).Id;
        int delta = Math.Max(4, (int)(hurried.Production / 15) + hurried.Population * 4);
        foreach (int enemyTeam in sim.State.TeamById(team).Wars)
        {
            if (!PlayerRules.TeamNegotiates(sim, enemyTeam)) continue;
            AdjustTeams(sim, team, enemyTeam, delta);
        }
    }

    /// <summary>Adds per-turn war attrition for every nation city currently besieged by a warring nation's forces.</summary>
    internal static void TickSieges(Simulation sim)
    {
        foreach (var city in sim.State.Cities)
        {
            if (!PlayerRules.IsNation(sim, city.Owner)) continue;
            int team = sim.TeamOf(city.Owner).Id;
            if (sim.State.TeamById(team).Wars.Count == 0) continue;
            int siegeLevel = SiegeUnhappiness(sim, city);
            if (siegeLevel <= 0) continue;
            var byEnemyTeam = EnemyBorderStrengthByTeam(sim, city);
            foreach (var (enemyTeam, strength) in byEnemyTeam)
            {
                if (!PlayerRules.TeamNegotiates(sim, enemyTeam)) continue;
                if (strength < SiegeThresholdTier1 / 2) continue;
                AdjustTeams(sim, team, enemyTeam, 2 + 2 * siegeLevel);
            }
        }
    }

    /// <summary>Total hostile combat strength standing on plots owned by <paramref name="city"/>'s owner within
    /// <see cref="SiegeRadius"/> tiles of the city.</summary>
    public static int SiegeStrength(Simulation sim, City city)
    {
        var ownerTeam = sim.TeamOf(city.Owner);
        if (ownerTeam.Wars.Count == 0) return 0;
        int total = 0;
        foreach (var tile in sim.State.Grid.Range(sim.State.Grid.TileAt(city.Position), SiegeRadius))
        {
            var plot = sim.State.Plots[tile.Value];
            if (plot.Owner != city.Owner) continue;
            foreach (var unit in sim.State.UnitsAt(sim.State.Grid.HexOf(tile)))
            {
                if (unit.Health <= 0 || unit.Owner == city.Owner) continue;
                if (!ownerTeam.Wars.Contains(sim.TeamOf(unit.Owner).Id)) continue;
                int strength = sim.Content.Get<UnitDef>(unit.Type).Strength;
                if (strength > 0) total += strength * unit.Health / 100;
            }
        }
        return total;
    }

    /// <summary>Direct city unhappiness caused by enemy military might within the city's borders (rationing / siege).</summary>
    public static int SiegeUnhappiness(Simulation sim, City city)
    {
        int strength = SiegeStrength(sim, city);
        int raw = strength >= SiegeThresholdTier3 ? 3
            : strength >= SiegeThresholdTier2 ? 2
            : strength >= SiegeThresholdTier1 ? 1
            : 0;
        return Math.Min(raw, city.Population);
    }

    private static Dictionary<int, int> EnemyBorderStrengthByTeam(Simulation sim, City city)
    {
        var ownerTeam = sim.TeamOf(city.Owner);
        var byTeam = new Dictionary<int, int>();
        foreach (var tile in sim.State.Grid.Range(sim.State.Grid.TileAt(city.Position), SiegeRadius))
        {
            var plot = sim.State.Plots[tile.Value];
            if (plot.Owner != city.Owner) continue;
            foreach (var unit in sim.State.UnitsAt(sim.State.Grid.HexOf(tile)))
            {
                if (unit.Health <= 0 || unit.Owner == city.Owner) continue;
                int enemyTeam = sim.TeamOf(unit.Owner).Id;
                if (!ownerTeam.Wars.Contains(enemyTeam)) continue;
                int strength = sim.Content.Get<UnitDef>(unit.Type).Strength;
                if (strength > 0)
                    byTeam[enemyTeam] = byTeam.GetValueOrDefault(enemyTeam) + strength * unit.Health / 100;
            }
        }
        return byTeam;
    }

    private static void AdjustBetweenPlayers(Simulation sim, int sufferingPlayer, int enemyPlayer, int delta)
    {
        if (delta == 0 || sufferingPlayer == enemyPlayer) return;
        if (!sim.State.Players.Any(p => p.Id == sufferingPlayer) || !sim.State.Players.Any(p => p.Id == enemyPlayer)) return;
        if (!PlayerRules.IsNation(sim, sufferingPlayer) || !PlayerRules.IsNation(sim, enemyPlayer)) return;
        AdjustTeams(sim, sim.TeamOf(sufferingPlayer).Id, sim.TeamOf(enemyPlayer).Id, delta);
    }

    private static void AdjustTeams(Simulation sim, int sufferingTeam, int enemyTeam, int delta)
    {
        if (delta == 0 || sufferingTeam == enemyTeam) return;
        if (!sim.State.TeamById(sufferingTeam).Wars.Contains(enemyTeam)) return;
        var relation = RelationsService.Read(sim).GetRelation(sufferingTeam, enemyTeam);
        if (relation is not { AtWar: true }) return;
        sim.WidenWriteWindow();
        relation.AddAttrition(sufferingTeam, delta);
    }

    /// <summary>War attrition reads city population (<see cref="CityStateDomains.Growth"/>), unit positions/health,
    /// plot owners (widened on change), and team relations (widened on change); it never reads city work, queues,
    /// production tallies, culture points, anger turns, treasury, or revealed fog.</summary>
    private static readonly IReadOnlyList<string> Unread =
    [
        CityStateDomains.Work, CityStateDomains.Queue, CityStateDomains.Culture,
        CityStateDomains.PlotCulture, CityStateDomains.Production, CityStateDomains.ConscriptAnger,
        EconomyStateDomains.HurryAnger, EconomyStateDomains.Treasury, UnitStateDomains.Revealed,
    ];

    public IReadOnlyList<string>? UnreadDomains(ContentDb content) => Unread;

    public bool ContributesTo(ModifierScope scope) => scope == ModifierScope.City;

    public void Contribute(ModifierContext context, ModifierSink sink)
    {
        if (context.Scope != ModifierScope.City || context.City is not { } city) return;
        int team = context.Sim.TeamOf(city.Owner).Id;
        int totalAttrition = context.Sim.Rules().Relations.TotalWarAttrition(context.Sim, team);
        if (totalAttrition > 0)
        {
            long weariness = (long)totalAttrition * Math.Max(1, city.Population) / AttritionWearinessDivisor;
            if (weariness > 0) sink.Add("relations:war_attrition", "cities:war_weariness", weariness);
        }
        int siegeUnhappy = SiegeUnhappiness(context.Sim, city);
        if (siegeUnhappy > 0) sink.Add("relations:siege", "cities:unhappiness", siegeUnhappy);
    }
}
