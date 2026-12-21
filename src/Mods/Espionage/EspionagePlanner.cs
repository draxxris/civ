using Ariel.Ai;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Mods.Espionage;

/// <summary>The computer player's espionage, run just before the military planner
/// (<see cref="AiPlannerOrder.Military"/> - 50) so spies can destroy walls or incite a revolt before the army
/// assaults on the same turn.</summary>
internal sealed class EspionageAiPlanner : IAiPlanner
{
    public string Id => "espionage:planner";
    public int Order => AiPlannerOrder.Military - 50;
    public void Plan(AiContext ctx) => new EspionagePlanner(ctx).Plan();
}

/// <summary>What the city planner should build for espionage: spies, one per <see cref="EspionagePlanner.CitiesPerSpy"/>
/// cities once a rival is known, ranked a little above an ordinary naval explorer.</summary>
internal sealed class SpyWishes : IProductionWishes
{
    internal const long SpyScore = 150;
    public string Id => "espionage:spies";

    public IEnumerable<ProductionWish> Wishes(AiContext ctx, City city)
    {
        var planner = new EspionagePlanner(ctx);
        if (!planner.WantsSpy()) yield break;
        int have = planner.SpyCount();
        long baseScore = have == 0 && ctx.Cities.Count >= 2 ? 1200 : 450;
        long bonus = ctx.Strategy?.Posture.IsOffensive() == true ? 40 : 0;
        foreach (var unit in ctx.Sim.Content.Get<UnitDef>().All.Where(u => EspionageService.UnitRules(ctx.Sim.Content, u.Id).Spy))
            yield return new("cities:unit", unit.Id, baseScore + bonus + 1000L / Math.Max(1, unit.Cost));
    }
}

/// <summary>Points the espionage budget at one rival, walks spies to that rival's cities, and runs the best mission the
/// points allow: stealing a technology first, then sabotaging a wonder, and in war, stirring unrest or stealing gold.
/// The rival is chosen from what this player can see: enemies first, then the nearest known civilization.</summary>
internal sealed class EspionagePlanner(AiContext ctx)
{
    internal const int ReviewInterval = 5, FocusWeight = 4, OtherWeight = 1, CitiesPerSpy = 6;
    private IEspionageService? Espionage => ctx.Sim.Service<IEspionageService>();

    public void Plan()
    {
        if (Espionage is not { } espionage || ctx.Cities.Count == 0) return;
        int? focus = FocusTeam();
        if ((ctx.Turn + ctx.PlayerId) % ReviewInterval == 0) Weights(espionage, focus);
        foreach (var spy in ctx.Units.Where(u => ctx.Alive(u) && u.Health > 0 && u.MovesLeft > 0 && !ctx.HasActed(u) && EspionageService.UnitRules(ctx.Sim.Content, u.Type).Spy)
            .OrderBy(u => u.Id).ToList())
            Act(spy, focus);
    }

    /// <summary>Total spies owned or currently queued across all cities.</summary>
    public int SpyCount() =>
        ctx.Units.Count(u => EspionageService.UnitRules(ctx.Sim.Content, u.Type).Spy)
        + ctx.Cities.Sum(c => c.ProductionQueue.Count(o => o.Kind == "cities:unit"
            && EspionageService.UnitRules(ctx.Sim.Content, o.ContentId).Spy));

    /// <summary>Spies wanted: one per <see cref="CitiesPerSpy"/> cities once a rival is known, or two when lagging
    /// behind a known rival in technology so espionage can help catch up.</summary>
    public bool WantsSpy()
    {
        if (Espionage is null || FocusTeam() is not { } focus) return false;
        int minSpies = ctx.Sim.State.TeamById(focus).Techs.Count - ctx.Team.Techs.Count >= 3 && ctx.Cities.Count >= 3 ? 2 : 1;
        return SpyCount() < Math.Max(minSpies, ctx.Cities.Count / CitiesPerSpy);
    }

    private IEnumerable<City> KnownRivalCities() => ctx.Sim.State.Cities.Where(c => ctx.Sim.TeamOf(c.Owner).Id != ctx.Team.Id
        && PlayerRules.IsNation(ctx.Sim, c.Owner) && ctx.Sim.State.PlotAt(c.Position).Revealed.Contains(ctx.Team.Id)
        && ctx.Sim.Rules().Relations.HasMet(ctx.Sim, ctx.Team.Id, ctx.Sim.TeamOf(c.Owner).Id));

    /// <summary>An enemy team when at war or preparing war; otherwise the known rival with stealable technologies
    /// (most stealable techs first), falling back to the nearest known civilization.</summary>
    public int? FocusTeam()
    {
        int? strategicTeam = ctx.Strategy?.TargetPlayer is { } target ? ctx.Sim.TeamOf(target).Id : null;
        var espionage = Espionage;
        var rivals = KnownRivalCities().GroupBy(c => ctx.Sim.TeamOf(c.Owner).Id)
            .Select(g =>
            {
                var sampleCity = g.OrderBy(c => c.Id).First();
                int stealable = espionage is not null ? espionage.StealableTechnologies(ctx.Sim, ctx.PlayerId, sampleCity.Id).Count : 0;
                return (Team: g.Key, Enemy: ctx.Team.Wars.Contains(g.Key),
                    Stealable: stealable,
                    Distance: g.Min(c => ctx.Cities.Min(own => ctx.Grid.Distance(own.Position, c.Position))));
            })
            .OrderByDescending(r => r.Enemy)
            .ThenByDescending(r => r.Team == strategicTeam)
            .ThenByDescending(r => r.Stealable > 0)
            .ThenByDescending(r => r.Stealable)
            .ThenBy(r => r.Distance).ThenBy(r => r.Team).ToList();
        return rivals.Count == 0 ? null : rivals[0].Team;
    }

    private void Weights(IEspionageService espionage, int? focus)
    {
        foreach (var team in ctx.Sim.State.Teams.Where(t => t.Id != ctx.Team.Id).OrderBy(t => t.Id))
        {
            int weight = team.Id == focus ? FocusWeight : OtherWeight;
            if (espionage.ValidateWeight(ctx.Sim, ctx.PlayerId, team.Id, weight) is not null) continue;
            if (espionage.Weight(ctx.Sim, ctx.PlayerId, team.Id) != weight)
                ctx.Issue(new SetEspionageWeightCommand { Player = ctx.PlayerId, TargetTeam = team.Id, Weight = weight });
        }
    }

    private void Act(Unit spy, int? focus)
    {
        ctx.MarkActed(spy);
        if (ctx.Sim.State.CityAt(spy.Position) is { } here && ctx.Sim.TeamOf(here.Owner).Id != ctx.Team.Id)
        {
            if (TryMission(spy, here)) return;
            // Wait inside the city for points to build up.
            return;
        }
        if (focus is not { } team) return;
        bool hostile = ctx.Team.Wars.Contains(team)
            || (ctx.Strategy?.TargetPlayer is { } targetPlayer && ctx.Sim.TeamOf(targetPlayer).Id == team);
        var candidates = KnownRivalCities().Where(c => ctx.Sim.TeamOf(c.Owner).Id == team)
            .Where(c => ctx.Sim.State.PlotAt(c.Position).AreaId == ctx.Sim.State.PlotAt(spy.Position).AreaId);
        var target = hostile
            ? candidates
                .OrderByDescending(ArmyAtGates)
                .ThenBy(c => ctx.Cities.Min(own => ctx.Grid.Distance(own.Position, c.Position)))
                .ThenByDescending(c => c.Population)
                .ThenBy(c => c.Id).FirstOrDefault()
            : candidates
                .OrderByDescending(c => c.Population).ThenBy(c => ctx.Grid.Distance(spy.Position, c.Position)).ThenBy(c => c.Id).FirstOrDefault();
        if (target is not null) ctx.MoveToward(spy, target.Position);
    }

    private bool ArmyAtGates(City city) => ctx.Units.Any(u => ctx.Alive(u) && u.Health > 0
        && ctx.Def(u).Strength > 0 && ctx.Grid.Distance(u.Position, city.Position) <= 2);

    /// <summary>Missions in order of worth. Candidates are the target's own stealable technologies, cheapest first, so
    /// each spy prices tens of technologies instead of the whole catalog. Every mission is still checked by the
    /// normal command, and the AI issues every mission the rules define.</summary>
    public bool TryMission(Unit spy, City city)
    {
        var missions = ctx.Sim.Rules().Missions;
        foreach (var (mission, tech) in Missions(city))
        {
            // Most refusals are a mission the team cannot yet afford. Asking the command's own validation first keeps
            // the read epoch, and what the rules keep in it, that a refused command would end.
            var order = EspionageMissions.Order(ctx.PlayerId, spy.Id, mission, tech);
            if (missions.Validate(ctx.Sim, order.Player, order.Unit, order.Mission, order.Subject) is null && ctx.Issue(order))
                return true;
        }
        return false;
    }

    private bool AtWarWith(int player) => player != ctx.PlayerId && ctx.Team.Wars.Contains(ctx.Sim.TeamOf(player).Id);
    private bool IsHostileTarget(int player) => AtWarWith(player) || ctx.Strategy?.TargetPlayer == player;

    private IEnumerable<(EspionageMissionKind, string?)> Missions(City city)
    {
        var service = Espionage!;
        var research = ctx.Sim.Rules().Research;
        bool hostile = IsHostileTarget(city.Owner);
        bool breaching = hostile && ArmyAtGates(city);

        // When our army is at the gates of a hostile city, breach defenses BEFORE the assault:
        // permanently destroy Walls/Castles, or incite a revolt to zero city defense for this turn's attack.
        if (breaching)
        {
            foreach (var bId in DefensiveBuildings(city))
                yield return (EspionageMissionKind.DestroyBuilding, bId);
            yield return (EspionageMissionKind.InciteRevolt, null);
        }

        // Only what this rival knows and this player can research; cheapest first, so the first candidate is the
        // most likely to be affordable.
        var stealable = service.StealableTechnologies(ctx.Sim, ctx.PlayerId, city.Id);
        if (research is not null)
            foreach (var tech in stealable
                .OrderBy(t => research.CalculateCost(ctx.Sim, ctx.Team.Id, t).Cost).ThenBy(t => t, StringComparer.Ordinal))
                yield return (EspionageMissionKind.StealTech, tech);
        if (city.ProductionQueue.FirstOrDefault() is { Kind: "cities:building" } head
            && CityBuildingRules.IsWonder(ctx.Sim.Content.Get<BuildingDef>(head.ContentId)))
            yield return (EspionageMissionKind.SabotageProduction, null);
        if (hostile && !breaching)
            foreach (var bId in DefensiveBuildings(city))
                yield return (EspionageMissionKind.DestroyBuilding, bId);
        if (!breaching)
            yield return (EspionageMissionKind.InciteRevolt, null);
        yield return (EspionageMissionKind.CounterEspionage, null);
        if (!AtWarWith(city.Owner)) yield break;
        yield return (EspionageMissionKind.FomentUnhappiness, null);
        yield return (EspionageMissionKind.StealTreasury, null);
    }

    private IEnumerable<string> DefensiveBuildings(City city) => city.Buildings
        .Select(id => ctx.Sim.Content.TryGet<BuildingDef>(id, out var b) ? b : null)
        .Where(b => b is not null && b.DefensePercent > 0 && !b.Capital && !CityBuildingRules.IsWonder(b))
        .OrderByDescending(b => b!.DefensePercent).ThenBy(b => b!.Id, StringComparer.Ordinal)
        .Select(b => b!.Id);
}
