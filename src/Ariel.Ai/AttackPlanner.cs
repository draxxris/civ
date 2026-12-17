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

    internal const int MinimumForce = 3, CollateralCredit = 500_000, DefenderNeed = 800_000, ReserveNeed = 1_000_000, UnknownOdds = 500_000;

    /// <summary>A force launches when its expected wins clear the defending stack: each unit counts its success odds
    /// against the current best defender, and siege adds credit for the collateral and bombard damage it deals first.</summary>
    public bool Ready(List<Unit> force, City target)
    {
        int defenders = ctx.Sim.State.UnitsAt(target.Position).Count(u => ctx.IsEnemy(u.Owner) && u.Health > 0);
        if (defenders == 0 && force.Count >= 1) return true;
        if (defenders == 1 && force.Count >= 2 && ExpectedWins(force, target.Position) >= 1_400_000) return true;
        if (force.Count < MinimumForce) return false;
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

    private void Campaign(List<Unit> force, City target)
    {
        var stage = StagingTile(force, target);
        foreach (var unit in force) ctx.Done.Add(unit.Id);
        // If front-line units are already adjacent to the target city, never walk them backwards or sideways:
        // bombard and assault immediately if strong enough, while rear reinforcements march up.
        var adjacent = force.Where(u => ctx.Grid.Distance(u.Position, target.Position) == 1).ToList();
        if (adjacent.Count > 0)
        {
            Prepare(target.Position);
            int defenders = ctx.Sim.State.UnitsAt(target.Position).Count(u => ctx.IsEnemy(u.Owner) && u.Health > 0);
            bool holdForBombard = ShouldHoldForBombard(adjacent, target, defenders);
            if (!holdForBombard && (defenders == 0 || Ready(adjacent, target) || (adjacent.Count >= MinimumForce && adjacent.Count >= defenders + 1)))
            {
                Assault(adjacent, target.Position);
                var rear = force.Where(u => ctx.Alive(u) && ctx.Grid.Distance(u.Position, target.Position) > 1).ToList();
                var reinforceTile = AssaultTile(rear, target) ?? stage;
                foreach (var u in rear.Where(u => u.Position != reinforceTile)) ctx.MoveToward(u, reinforceTile);
                return;
            }
            if (holdForBombard)
            {
                var rear = force.Where(u => ctx.Alive(u) && ctx.Grid.Distance(u.Position, target.Position) > 1).ToList();
                var reinforceTile = AssaultTile(rear, target) ?? adjacent[0].Position;
                foreach (var u in rear.Where(u => u.Position != reinforceTile)) ctx.MoveToward(u, reinforceTile);
                return;
            }
        }
        // Don't let newly spawned rear reinforcements paralyze a front-line vanguard that is already strong enough.
        var vanguard = force.Where(u => ctx.Grid.Distance(u.Position, target.Position) <= 4).ToList();
        if (vanguard.Count < force.Count && Ready(vanguard, target))
        {
            foreach (var rear in force.Where(u => ctx.Grid.Distance(u.Position, target.Position) > 4 && u.Position != stage))
                ctx.MoveToward(rear, stage);
            force = vanguard;
        }
        // Units at staging wait for rear units and slow siege pieces, but units already adjacent hold their ground.
        if (force.Any(u => ctx.Grid.Distance(u.Position, target.Position) > 2))
        {
            foreach (var unit in force.Where(u => ctx.Grid.Distance(u.Position, target.Position) > 1 && u.Position != stage))
                ctx.MoveToward(unit, stage);
            Prepare(target.Position);
            return;
        }
        var assault = AssaultTile(force, target);
        if (assault is null)
        {
            if (force.Any(u => u.Position != stage && ctx.Grid.Distance(u.Position, target.Position) > 1))
            {
                // Gather the whole force onto the staging tile first so fast cavalry don't outrun 1-move siege on rough terrain.
                foreach (var unit in force.Where(u => ctx.Grid.Distance(u.Position, target.Position) > 1 && u.Position != stage))
                    ctx.MoveToward(unit, stage);
                Prepare(target.Position);
                return;
            }
            // Fall back to advancing non-adjacent units individually toward the best land tile beside the city.
            var fallback = ctx.Grid.Neighbors(ctx.Tile(target.Position)).Where(_targets.Land)
                .OrderByDescending(TileDefense).ThenBy(t => t.Value).Select(ctx.Grid.HexOf).FirstOrDefault();
            foreach (var unit in force.Where(u => ctx.Grid.Distance(u.Position, target.Position) > 1))
                ctx.MoveToward(unit, fallback != default ? fallback : stage);
            Prepare(target.Position);
            return;
        }
        foreach (var unit in force.Where(u => ctx.Grid.Distance(u.Position, target.Position) > 1 && u.Position != assault.Value))
            ctx.MoveToward(unit, assault.Value);
        Prepare(target.Position);
        var readyAdjacent = force.Where(u => ctx.Alive(u) && ctx.Grid.Distance(u.Position, target.Position) == 1 && u.MovesLeft > 0).ToList();
        if (readyAdjacent.Count == 0)
            return;
        int currentDefenders = ctx.Sim.State.UnitsAt(target.Position).Count(u => ctx.IsEnemy(u.Owner) && u.Health > 0);
        if (ShouldHoldForBombard(force.Where(u => ctx.Alive(u) && ctx.Grid.Distance(u.Position, target.Position) == 1).ToList(), target, currentDefenders))
            return;
        Assault(force, target.Position);
    }

    /// <summary>When siege bombarders are adjacent and the city still has substantial defenses, hold the melee assault
    /// so bombarders can strip walls first — unless the adjacent force already has overwhelming odds.</summary>
    private bool ShouldHoldForBombard(List<Unit> adjacent, City target, int defenders)
    {
        if (defenders == 0) return false;
        int defense = ctx.Sim.Rules().Combat.CityDefense(ctx.Sim, target.Id);
        if (defense < 20 || (defenders < 2 && defense < 35)) return false;
        bool hasAdjacentBombarder = adjacent.Any(u => ctx.Alive(u) && ctx.Def(u).BombardRate > 0);
        if (!hasAdjacentBombarder) return false;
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
            var pick = pending.Select(u => (Unit: u, Odds: orders.Odds(u, target) ?? 0,
                    IsCollateral: defenders > 1 && ctx.Def(u).CollateralDamage > 0))
                .Where(x => x.Odds >= AssaultThreshold(x.Unit, x.IsCollateral, defenders, pending.Count))
                .OrderByDescending(x => x.IsCollateral)
                .ThenByDescending(x => x.Odds >= 800_000 ? 1 : 0)
                .ThenBy(x => x.Odds >= 800_000 ? ctx.Def(x.Unit).Strength : 0)
                .ThenByDescending(x => x.Odds).ThenBy(x => x.Unit.Id).FirstOrDefault();
            if (pick.Unit is null) return;
            pending.Remove(pick.Unit);
            orders.Attack(pick.Unit, target);
        }
    }

    private int AssaultThreshold(Unit unit, bool isCollateral, int defenders, int attackers)
    {
        int baseThreshold = orders.ThresholdFor(unit);
        if (isCollateral && attackers > defenders)
            return Math.Min(baseThreshold, 50_000);
        if (defenders == 1 && attackers >= 3)
            return Math.Min(baseThreshold, 250_000);
        if (attackers >= defenders + 2)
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
            .OrderBy(t => ctx.ThreatAround(ctx.Grid.HexOf(t), 1) - garrison).ThenByDescending(TileDefense)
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
