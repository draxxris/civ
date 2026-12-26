using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>One army per landmass. Gather first, advance at the slowest unit's pace, then prepare and assault.</summary>
internal sealed class AttackPlanner(AiContext ctx, UnitOrders orders)
{
    private const int ParallelUnits = 2;
    private readonly CampaignTargets _targets = new(ctx);

    public List<Unit> Plan(List<Unit> free, IReadOnlyList<CityView> views)
    {
        var remaining = new List<Unit>();
        // A theater is a landmass. Soldiers afloat stand in no theater until they land, so they never make a body of
        // water a campaign area; the later orders take them toward land.
        bool embarking = ctx.Sim.Rules().EmbarkRules.Count > 0;
        if (embarking) remaining.AddRange(free.Where(ctx.Embarked));
        var theaters = (embarking ? free.Where(u => !ctx.Embarked(u)) : free)
            .GroupBy(u => _targets.Area(u.Position)).OrderBy(g => g.Key).ToArray();
        if (theaters.Length > 0 && (ctx.EnemyCities.Count > 0 || AiIntent.Read(ctx).Campaigns.Count > 0)
            && ctx.Issue(new ReviewCampaignGoalsCommand { Player = ctx.PlayerId, Areas = theaters.Select(g => g.Key).ToArray() }))
            _targets.Reviewed(theaters[0].Key);
        foreach (var theater in theaters)
        {
            var force = theater.OrderBy(u => u.Id).ToList();
            if (_targets.SelectPrimaryTargetCity(theater.Key) is not { } target) { remaining.AddRange(force); continue; }
            if (!Ready(force, target)) { remaining.AddRange(force); continue; }
            Campaign(force, target);
        }
        return remaining;
    }

    internal const int MinimumForce = 3, DoomstackMinForce = 5, CollateralCredit = 500_000, DefenderNeed = 800_000, ReserveNeed = 1_000_000, UnknownOdds = 500_000;

    /// <summary>A force launches when its expected wins clear the defending stack: each unit counts its success odds
    /// against the current best defender, and siege adds credit for the collateral and bombard damage it deals first.</summary>
    public bool Ready(List<Unit> force, City target)
    {
        int defenders = Defenders(target);
        if (defenders == 0 && force.Count >= 1) return true;
        if (defenders == 1 && force.Count >= 2 && ExpectedWins(force, target.Position) >= 1_400_000) return true;
        int minForce = PlayerRules.IsNation(ctx.Sim, target.Owner) ? DoomstackMinForce : MinimumForce;
        if (force.Count < minForce) return false;
        long reserve = ctx.Strategy?.Posture == StrategicPosture.TotalWar && force.Any(u => ctx.Role(u) == UnitRole.Siege)
            ? 800_000 : ReserveNeed;
        return ExpectedWins(force, target.Position) >= (long)defenders * DefenderNeed + reserve;
    }

    /// <summary>Sum of success odds (millionths) of every unit against the tile's best defender, with collateral credit.</summary>
    public long ExpectedWins(IEnumerable<Unit> force, Hex target)
    {
        bool seen = ctx.Sim.State.PlotAt(target).Visible.Contains(ctx.Team.Id);
        long total = 0;
        foreach (var unit in force)
        {
            var def = ctx.Def(unit);
            // Unseen defenders cannot be previewed: an unseen city counts as an even fight, a seen empty one as a sure win.
            total += orders.Odds(unit, target) ?? (seen ? 1_000_000 : UnknownOdds);
            if (def.CollateralDamage > 0 || def.BombardRate > 0) total += CollateralCredit;
        }
        return total;
    }

    /// <summary>What a campaign's force does this turn, decided afresh from where it stands. A force with units beside the
    /// target is at the front (<see cref="Siege"/> or <see cref="Storm"/>, else it carries on approaching); an approaching
    /// force first gathers at the staging tile (<see cref="Muster"/>), then takes the assault tile and attacks from it
    /// (<see cref="Close"/>), or edges in beside the city when no assault tile is reachable (<see cref="Infiltrate"/>).</summary>
    internal enum CampaignPhase
    {
        /// <summary>Units beside the city hold while siege strips its defenses; the rear moves up.</summary>
        Siege,
        /// <summary>Units beside the city attack now; the rear moves up.</summary>
        Storm,
        /// <summary>Units still far off (or not yet gathered) walk to the staging tile; units beside the city hold.</summary>
        Muster,
        /// <summary>No assault tile: units not yet beside the city advance to the best land tile beside it.</summary>
        Infiltrate,
        /// <summary>The force moves onto the assault tile and attacks, unless siege should bombard first.</summary>
        Close,
    }

    private void Campaign(List<Unit> force, City target)
    {
        var stage = StagingTile(force, target);
        foreach (var unit in force) ctx.Done.Add(unit.Id);
        // Front-line units beside the city never walk backwards or sideways: they bombard and assault when strong
        // enough while the rear marches up.
        var front = force.Where(u => ctx.Grid.Distance(u.Position, target.Position) == 1).ToList();
        if (front.Count > 0)
        {
            Prepare(target.Position);
            switch (FrontPhase(front, force, target))
            {
                case CampaignPhase.Siege:
                    Reinforce(force, target, front[0].Position);
                    return;
                case CampaignPhase.Storm:
                    Assault(front, target.Position);
                    Reinforce(force, target, stage);
                    return;
            }
        }
        force = DetachRear(force, target, stage);
        switch (ApproachPhase(force, target, stage, out var assault))
        {
            case CampaignPhase.Muster:
                foreach (var unit in force.Where(u => ctx.Grid.Distance(u.Position, target.Position) > 1 && u.Position != stage))
                    MoveWithCover(unit, stage);
                Prepare(target.Position);
                return;
            case CampaignPhase.Infiltrate:
                var beside = ctx.Grid.Neighbors(ctx.Tile(target.Position)).Where(_targets.Land)
                    .OrderByDescending(TileDefense).ThenBy(t => t.Value).Select(t => (Hex?)ctx.Grid.HexOf(t)).FirstOrDefault();
                foreach (var unit in force.Where(u => ctx.Grid.Distance(u.Position, target.Position) > 1))
                    MoveWithCover(unit, beside ?? stage);
                Prepare(target.Position);
                return;
            case CampaignPhase.Close:
                foreach (var unit in force.Where(u => ctx.Grid.Distance(u.Position, target.Position) > 1 && u.Position != assault!.Value))
                    ctx.MoveToward(unit, assault!.Value);
                Prepare(target.Position);
                if (!force.Any(u => ctx.Alive(u) && ctx.Grid.Distance(u.Position, target.Position) == 1 && u.MovesLeft > 0)) return;
                var adjacent = force.Where(u => ctx.Alive(u) && ctx.Grid.Distance(u.Position, target.Position) == 1).ToList();
                if (ShouldHoldForBombard(adjacent, force, target, Defenders(target))) return;
                Assault(force, target.Position);
                return;
        }
    }

    /// <summary><see cref="CampaignPhase.Siege"/> while bombarding should come first, <see cref="CampaignPhase.Storm"/>
    /// when the front can take the city (no defenders, ready odds, or outnumbering them with a full force), else
    /// <see cref="CampaignPhase.Muster"/>: the front holds and the force carries on approaching.</summary>
    private CampaignPhase FrontPhase(List<Unit> front, List<Unit> force, City target)
    {
        int defenders = Defenders(target);
        if (ShouldHoldForBombard(front, force, target, defenders)) return CampaignPhase.Siege;
        bool allowSmallBypass = !PlayerRules.IsNation(ctx.Sim, target.Owner);
        bool storm = defenders == 0 || Ready(front, target)
            || (allowSmallBypass && front.Count >= MinimumForce && front.Count >= defenders + 1);
        return storm ? CampaignPhase.Storm : CampaignPhase.Muster;
    }

    /// <summary>Muster while any unit is more than two tiles off, or no assault tile is reachable and some unit is
    /// neither staged nor beside the city; infiltrate when no assault tile is reachable; otherwise close in from
    /// <paramref name="assault"/>.</summary>
    private CampaignPhase ApproachPhase(List<Unit> force, City target, Hex stage, out Hex? assault)
    {
        assault = null;
        if (force.Any(u => ctx.Grid.Distance(u.Position, target.Position) > 2)) return CampaignPhase.Muster;
        assault = AssaultTile(force, target);
        if (assault is not null) return CampaignPhase.Close;
        // Gather the whole force onto the staging tile first so fast cavalry don't outrun 1-move siege on rough terrain.
        return force.Any(u => u.Position != stage && ctx.Grid.Distance(u.Position, target.Position) > 1)
            ? CampaignPhase.Muster : CampaignPhase.Infiltrate;
    }

    /// <summary>A vanguard within four tiles that is already strong enough goes on alone, so newly trained rear units
    /// do not hold it back; the rear walks to the staging tile.</summary>
    private List<Unit> DetachRear(List<Unit> force, City target, Hex stage)
    {
        var vanguard = force.Where(u => ctx.Grid.Distance(u.Position, target.Position) <= 4).ToList();
        if (vanguard.Count == force.Count || !Ready(vanguard, target)) return force;
        foreach (var rear in force.Where(u => ctx.Grid.Distance(u.Position, target.Position) > 4 && u.Position != stage))
            MoveWithCover(rear, stage);
        return vanguard;
    }

    /// <summary>Units not beside the city move to the assault tile, or to <paramref name="fallback"/> without one.</summary>
    private void Reinforce(List<Unit> force, City target, Hex fallback)
    {
        var rear = force.Where(u => ctx.Alive(u) && ctx.Grid.Distance(u.Position, target.Position) > 1).ToList();
        var tile = AssaultTile(rear, target) ?? fallback;
        foreach (var u in rear.Where(u => u.Position != tile)) MoveWithCover(u, tile);
    }

    /// <summary>Advance toward <paramref name="goal"/>, preferring adjacent defensive terrain (hills/forests) when
    /// marching through contested or enemy territory with a unit that receives terrain defense bonuses.</summary>
    private bool MoveWithCover(Unit unit, Hex goal)
    {
        if (unit.MovesLeft <= 0 || unit.Position == goal
            || ctx.Embarked(unit) || ctx.Def(unit).NoDefensiveBonus)
            return ctx.MoveToward(unit, goal);
        int curDist = ctx.Grid.Distance(unit.Position, goal);
        bool contested = ctx.ThreatAround(unit.Position, 3) > 0
            || (ctx.Sim.State.PlotAt(unit.Position).Owner is { } o && ctx.IsEnemy(o));
        if (curDist <= 1 || !contested) return ctx.MoveToward(unit, goal);

        var direct = ctx.FindPath(unit, goal, false);
        if (direct is null || direct.Steps.Count == 0) return false;
        if (TileDefense(ctx.Tile(direct.Steps[0])) >= 25)
            return ctx.Issue(new MoveUnitPathCommand { Player = ctx.PlayerId, Unit = unit.Id, Path = direct.Steps.Select(ctx.Tile).ToArray() });

        var fromTile = ctx.Tile(unit.Position);
        int area = _targets.Area(unit.Position);
        var movement = ctx.Service<IMovementService>();
        TileId? cover = null;
        int bestDef = 0, bestThreat = int.MaxValue, bestDist = int.MaxValue;
        foreach (var n in ctx.Grid.Neighbors(fromTile))
        {
            if (!_targets.Land(n) || ctx.Sim.State.Plots[n.Value].AreaId != area) continue;
            int def = TileDefense(n);
            if (def < 25) continue;
            var hex = ctx.Grid.HexOf(n);
            int d = ctx.Grid.Distance(hex, goal);
            if (d >= curDist) continue;
            if (ctx.Sim.State.UnitsAt(hex).Any(u => ctx.IsEnemy(u.Owner) && u.Health > 0)) continue;
            if (movement.CanEnter(ctx.Sim, unit.Id, fromTile, n) is not null) continue;
            int threat = ctx.ThreatAround(hex, 1);
            if (cover is null || def > bestDef
                || (def == bestDef && threat < bestThreat)
                || (def == bestDef && threat == bestThreat && d < bestDist)
                || (def == bestDef && threat == bestThreat && d == bestDist && n.Value < cover.Value.Value))
            {
                cover = n; bestDef = def; bestThreat = threat; bestDist = d;
            }
        }
        if (cover is { } chosen)
            return ctx.Issue(new MoveUnitPathCommand { Player = ctx.PlayerId, Unit = unit.Id, Path = [chosen] });
        return ctx.Issue(new MoveUnitPathCommand { Player = ctx.PlayerId, Unit = unit.Id, Path = direct.Steps.Select(ctx.Tile).ToArray() });
    }

    private int Defenders(City target) => ctx.Sim.State.UnitsAt(target.Position).Count(u => ctx.IsEnemy(u.Owner) && u.Health > 0);

    /// <summary>When siege bombarders are adjacent or closing in (within 2 tiles), or a friendly spy is at a walled
    /// city ready to breach defenses, hold the melee assault so defenses can be stripped first — unless the adjacent
    /// force already has overwhelming odds.</summary>
    private bool ShouldHoldForBombard(List<Unit> adjacent, List<Unit> force, City target, int defenders)
    {
        if (defenders == 0) return false;
        int defense = ctx.Sim.Rules().Combat.CityDefense(ctx.Sim, target.Id);
        if (defense < 20 || (defenders < 2 && defense < 35)) return false;
        bool hasNearbyBombarder = force.Any(u => ctx.Alive(u) && ctx.Def(u).BombardRate > 0
            && ctx.Grid.Distance(u.Position, target.Position) <= 2);
        bool hasSpyAtTarget = defense >= 40 && ctx.Units.Any(u => ctx.Alive(u) && ctx.Def(u).DefaultUnitAi == "military:unitai_spy"
            && ctx.Grid.Distance(u.Position, target.Position) == 1);
        if (!hasNearbyBombarder && !hasSpyAtTarget) return false;
        // Don't delay if the adjacent stack can already crush the garrison cleanly.
        if (ExpectedWins(adjacent, target.Position) >= (long)defenders * 1_100_000 + 600_000) return false;
        return true;
    }

    /// <summary>Attack one unit at a time, choosing again after every fight. Collateral siege goes first while more than
    /// one defender stands, then the unit with the best odds against whoever defends now. The assault stops when no
    /// remaining unit clears its odds threshold, so the rest of the stack is kept.</summary>
    public void Assault(List<Unit> force, Hex target)
    {
        var pending = force.ToList();
        while (true)
        {
            pending.RemoveAll(u => !ctx.Alive(u) || ctx.MilitaryState(u).Attacked || u.MovesLeft <= 0
                || ctx.Grid.Distance(u.Position, target) > 1);
            if (pending.Count == 0) return;
            int defenders = ctx.Sim.State.UnitsAt(target).Count(u => ctx.IsEnemy(u.Owner) && u.Health > 0);
            if (defenders == 0)
            {
                // Walk in with a unit that can hold the city.
                var taker = pending.OrderBy(u => ctx.Role(u) == UnitRole.Melee ? 0 : 1).ThenBy(u => u.Id).First();
                orders.Attack(taker, target);
                return;
            }
            int cityDefense = ctx.Sim.State.CityAt(target) is { } city ? ctx.Sim.Rules().Combat.CityDefense(ctx.Sim, city.Id) : 0;
            var pick = pending.Select(u => (Unit: u, Odds: orders.Odds(u, target) ?? 0,
                    IsCollateral: defenders > 1 && ctx.Def(u).CollateralDamage > 0))
                .Where(x => x.Odds >= AssaultThreshold(x.Unit, x.IsCollateral, defenders, pending.Count, cityDefense))
                .OrderByDescending(x => x.IsCollateral)
                .ThenByDescending(x => x.Odds >= 800_000 ? 1 : 0)
                .ThenBy(x => x.Odds >= 800_000 ? ctx.Def(x.Unit).Strength : 0)
                .ThenByDescending(x => x.Odds).ThenBy(x => x.Unit.Id).FirstOrDefault();
            if (pick.Unit is null) return;
            pending.Remove(pick.Unit);
            orders.Attack(pick.Unit, target);
        }
    }

    private int AssaultThreshold(Unit unit, bool isCollateral, int defenders, int attackers, int cityDefense)
    {
        int baseThreshold = orders.ThresholdFor(unit);
        if (isCollateral && attackers > defenders)
            return Math.Min(baseThreshold, 50_000);
        if (defenders == 1 && attackers >= 3)
            return Math.Min(baseThreshold, 250_000);
        // Never lower melee assault odds against intact high walls (>= 40% defense): wait for bombardment or spy breach.
        if (cityDefense < 40 && attackers >= defenders + 2)
            return Math.Min(baseThreshold, 400_000);
        return baseThreshold;
    }

    /// <summary>All legal support fire is resolved before any close combat, including opportunistic stack attacks.</summary>
    public void Prepare(Hex target)
    {
        var support = ctx.Units.Where(u => ctx.Alive(u) && u.MovesLeft > 0 && ctx.MilitaryState(u).TransportId is null && !ctx.Embarked(u))
            .OrderBy(u => u.Id).ToArray();
        foreach (var fire in ctx.Sim.Rules().SupportFire)
            foreach (var unit in support)
                if (fire.Aim(ctx.Sim, unit, target) is { } command) Fire(unit, command);
    }

    private void Fire(Unit unit, GameCommand command)
    {
        if (ctx.Issue(command)) ctx.Done.Add(unit.Id);
    }

    private Hex? AssaultTile(List<Unit> force, City target)
    {
        // Enemy strength next to a tile, not counting the city itself, then the tile's own defense, then distance.
        int garrison = ctx.ThreatAround(target.Position, 0);
        var tiles = ctx.Grid.Neighbors(ctx.Tile(target.Position)).Where(_targets.Land)
            .OrderBy(t => ctx.ThreatAround(ctx.Grid.HexOf(t), 1) - garrison - TileDefense(t) / 10)
            .ThenByDescending(TileDefense)
            .ThenBy(t => force.Sum(u => ctx.Grid.Distance(u.Position, ctx.Grid.HexOf(t)))).ThenBy(t => t.Value).ToArray();
        return FirstReachable(tiles, force, CanReachThisTurn);
    }

    /// <summary>The first tile in the given order that every unit of the force can reach. Tiles are tried in that
    /// order, so no tile after the chosen one is searched; the units of one tile are checked in parallel.</summary>
    private Hex? FirstReachable(TileId[] tiles, List<Unit> force, Func<Unit, Hex, bool> reaches)
    {
        foreach (var tile in tiles)
        {
            var hex = ctx.Grid.HexOf(tile);
            if (ParallelScoring.All(ctx.Sim, force, ParallelUnits, u => reaches(u, hex))) return hex;
        }
        return null;
    }

    private bool CanReachThisTurn(Unit unit, Hex hex)
    {
        if (unit.Position == hex) return true;
        var path = ctx.FindPath(unit, hex);
        // A slow unit may finish beside the city; the wave then waits until the next turn.
        return path is not null && path.Cost <= unit.MovesLeft;
    }

    private Hex StagingTile(List<Unit> force, City target)
    {
        var leader = force[0];
        var tiles = ctx.Grid.Ring(ctx.Tile(target.Position), 2).Where(_targets.Land)
            .Where(t => ctx.Sim.State.Plots[t.Value].AreaId == _targets.Area(leader.Position))
            .OrderBy(t => StagingCost(t, leader)).ThenBy(t => t.Value).ToArray();
        return FirstReachable(tiles, force, (u, hex) => u.Position == hex || ctx.FindPath(u, hex) is not null)
            ?? leader.Position;
    }

    /// <summary>Lower is better: exposure to enemy field units dominates, then defense against 15 points per hex of travel.</summary>
    private long StagingCost(TileId tile, Unit leader) => ctx.ThreatAround(ctx.Grid.HexOf(tile), 1) * 1000L - TileDefense(tile)
        + 15L * ctx.Grid.Distance(ctx.Tile(leader.Position), tile);

    /// <summary>Defense percent any unit gets from the tile, as combat counts it: its feature's or else its terrain's,
    /// plus the hills bonus.</summary>
    public int TileDefense(TileId tile)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        int defense = plot.Feature is { } feature ? ctx.Sim.Content.Get<FeatureDef>(feature).DefensePercent
            : ctx.Sim.Content.Get<TerrainDef>(plot.Terrain).DefensePercent;
        return defense + (plot.Kind == PlotKind.Hills ? ctx.Sim.Content.Get<RuleConstantsDef>().All.Single().Values.HillsExtraDefense : 0);
    }
}
