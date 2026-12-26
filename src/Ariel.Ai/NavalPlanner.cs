using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Coastal reconnaissance, warship support and transport pickup/delivery through normal commands.</summary>
internal sealed class NavalPlanner(AiContext ctx, UnitOrders orders, AttackPlanner attack)
{
    private readonly CampaignTargets _targets = new(ctx);
    private readonly ExplorerPlanner _explorer = new(ctx);
    private readonly HashSet<int> _embarking = new();
    private IUnitService Units => ctx.Service<IUnitService>();

    public void Support()
    {
        foreach (var city in _targets.Enemies.OrderBy(c => c.Id)) attack.Prepare(city.Position);
    }

    public List<Unit> Sealift(List<Unit> free)
    {
        bool embarkMod = ctx.Sim.Rules().EmbarkRules.Count > 0;
        bool hasTransport = ctx.CountUnits(UnitRole.NavalTransport) > 0;
        var coastalTarget = hasTransport || (embarkMod && free.Count >= 3)
            ? WeakCoastalTarget(maxDefenders: hasTransport ? 2 : 1) : null;
        int raidAssigned = 0;
        var remaining = new List<Unit>();
        foreach (var unit in free)
        {
            int area = _targets.Area(unit.Position);
            var overseas = _targets.OverseasTarget(area);
            var target = !_targets.HasPrimaryTarget(area) ? overseas : null;
            bool isCoastalRaid = false;
            if (target is null && coastalTarget is not null && raidAssigned < 4
                && ctx.Grid.Distance(unit.Position, coastalTarget.Position) is > 4 and <= 10)
            {
                target = coastalTarget;
                isCoastalRaid = true;
            }
            if (target is null) { remaining.Add(unit); continue; }
            if (embarkMod && ctx.CanEmbark(unit))
            {
                ctx.Done.Add(unit.Id);
                ctx.MoveToward(unit, target.Position);
                if (isCoastalRaid) raidAssigned++;
                continue;
            }
            if (_targets.Port(area) is not { } port) { remaining.Add(unit); continue; }
            ctx.Done.Add(unit.Id);
            if (unit.Position != port.Position) ctx.MoveToward(unit, port.Position);
            if (unit.Position == port.Position) _embarking.Add(unit.Id);
            if (isCoastalRaid) raidAssigned++;
        }
        return remaining;
    }

    private City? WeakCoastalTarget(int maxDefenders) => _targets.Enemies
        .Where(c => _targets.Beaches(c).Any()
            && ctx.Sim.State.UnitsAt(c.Position).Count(u => ctx.IsEnemy(u.Owner) && u.Health > 0) <= maxDefenders)
        .OrderBy(c => ctx.Sim.State.UnitsAt(c.Position).Count(u => ctx.IsEnemy(u.Owner) && u.Health > 0))
        .ThenByDescending(c => c.Population)
        .ThenBy(c => c.Id)
        .FirstOrDefault();

    public void Plan()
    {
        foreach (var transport in ctx.UnitsWithRole(UnitRole.NavalTransport).Where(Ready).OrderBy(u => u.Id).ToArray()) Transport(transport);
        foreach (var ship in ctx.Units.Where(u => ctx.Role(u) is UnitRole.NavalCombat or UnitRole.NavalExplorer).Where(Ready).OrderBy(u => u.Id).ToArray()) Warship(ship);
    }

    private bool Ready(Unit unit) => ctx.Alive(unit) && unit.Health > 0 && unit.MovesLeft > 0 && !ctx.Done.Contains(unit.Id);

    private void Transport(Unit transport)
    {
        ctx.Done.Add(transport.Id);
        if (Units.CargoUnits(ctx.Sim, transport.Id).Count == 0 && !Pickup(transport) && !PickupColony(transport)) return;
        var cargo = Units.CargoUnits(ctx.Sim, transport.Id).Select(ctx.Sim.State.UnitById).ToArray();
        if (cargo.Length == 0) return;
        if (cargo.Any(u => ctx.Role(u) == UnitRole.Settler))
        {
            DeliverColony(transport, cargo);
            return;
        }
        // Loaded ships have a water area id. Cargo must use the enemy land area rather than the ship's area.
        var target = _targets.Enemies.Where(c => _targets.Beaches(c).Any())
            .OrderBy(c => ctx.Sim.State.UnitsAt(c.Position).Count(u => ctx.IsEnemy(u.Owner) && u.Health > 0) * 10
                + ctx.Grid.Distance(transport.Position, c.Position) - c.Population)
            .ThenBy(c => c.Id).FirstOrDefault()
            ?? _targets.Enemies.OrderBy(c => ctx.Grid.Distance(transport.Position, c.Position)).ThenBy(c => c.Id).FirstOrDefault();
        if (target is null) { ReturnCargo(transport, cargo); return; }
        Deliver(transport, cargo, target);
    }

    private bool Pickup(Unit transport)
    {
        foreach (var port in ctx.Cities.Where(_targets.PortAccess)
            .Where(c => _targets.OverseasTarget(_targets.Area(c.Position)) is not null || Waiting(c).Any())
            .OrderByDescending(c => Waiting(c).Count()).ThenBy(c => ctx.Grid.Distance(transport.Position, c.Position)).ThenBy(c => c.Id))
        {
            if (!Waiting(port).Any()) continue;
            if (transport.Position != port.Position && !ctx.MoveToward(transport, port.Position)) continue;
            if (transport.Position != port.Position) return false;
            foreach (var unit in Waiting(port).OrderBy(u => ctx.Role(u) == UnitRole.Siege ? 1 : 0).ThenBy(u => u.Id).ToArray())
            {
                if (Units.CargoUnits(ctx.Sim, transport.Id).Count >= Units.CargoCapacity(ctx.Sim, transport.Id)) break;
                if (ctx.Issue(new LoadUnitCommand { Player = ctx.PlayerId, Unit = unit.Id, Transport = transport.Id })) ctx.Done.Add(unit.Id);
            }
            return Units.CargoUnits(ctx.Sim, transport.Id).Count > 0;
        }
        return false;
    }

    private bool PickupColony(Unit transport)
    {
        if (!ctx.Sites.HasOverseasSite()) return false;
        foreach (var port in ctx.Cities.Where(_targets.PortAccess).Where(p => WaitingSettlers(p).Any())
            .OrderBy(c => ctx.Grid.Distance(transport.Position, c.Position)).ThenBy(c => c.Id))
        {
            if (transport.Position != port.Position && !ctx.MoveToward(transport, port.Position)) continue;
            if (transport.Position != port.Position) return false;
            var settler = WaitingSettlers(port).OrderBy(u => u.Id).FirstOrDefault();
            if (settler is null) continue;
            if (!ctx.Issue(new LoadUnitCommand { Player = ctx.PlayerId, Unit = settler.Id, Transport = transport.Id })) continue;
            ctx.Done.Add(settler.Id);
            // Bring one spare escort if the ship has room and the port still keeps at least one defender.
            if (Units.CargoUnits(ctx.Sim, transport.Id).Count < Units.CargoCapacity(ctx.Sim, transport.Id))
            {
                var defenders = ctx.Sim.State.UnitsAt(port.Position)
                    .Where(u => u.Owner == ctx.PlayerId && ctx.Alive(u) && u.Health > 0
                        && ctx.Role(u) == UnitRole.Melee && ctx.MilitaryState(u).TransportId is null)
                    .OrderBy(u => u.Id).ToList();
                if (defenders.Count >= 2 && defenders[0].MovesLeft > 0
                    && ctx.Issue(new LoadUnitCommand { Player = ctx.PlayerId, Unit = defenders[0].Id, Transport = transport.Id }))
                    ctx.Done.Add(defenders[0].Id);
            }
            return Units.CargoUnits(ctx.Sim, transport.Id).Count > 0;
        }
        return false;
    }

    private IEnumerable<Unit> WaitingSettlers(City port) => ctx.Units.Where(u => ctx.Alive(u) && u.Position == port.Position
        && ctx.Role(u) == UnitRole.Settler && ctx.MilitaryState(u).TransportId is null && u.MovesLeft > 0);

    private void DeliverColony(Unit transport, Unit[] cargo)
    {
        var site = ctx.Sites.OverseasSites()
            .OrderByDescending(s => s.Score - 4 * ctx.Grid.Distance(transport.Position, ctx.Grid.HexOf(s.Tile)))
            .ThenBy(s => s.Tile.Value).FirstOrDefault();
        if (site is null) { ReturnCargo(transport, cargo); return; }
        var landing = ColonyLanding(transport, site);
        if (landing is null) { ReturnCargo(transport, cargo); return; }
        if (transport.Position != landing.Value.Sea) ctx.MoveToward(transport, landing.Value.Sea);
        if (transport.Position != landing.Value.Sea) return;
        foreach (var unit in cargo)
        {
            if (!ctx.Alive(unit)) continue;
            ctx.Done.Add(unit.Id);
            ctx.Issue(new UnloadUnitCommand { Player = ctx.PlayerId, Unit = unit.Id, Destination = ctx.Tile(landing.Value.Land) });
        }
    }

    private (Hex Sea, Hex Land)? ColonyLanding(Unit transport, Site site)
    {
        var options = new List<(Hex Sea, Hex Land, long Cost)>();
        var targetHex = ctx.Grid.HexOf(site.Tile);
        foreach (var tile in ctx.Grid.Range(site.Tile, 3)
            .Where(t => _targets.Land(t) && ctx.Sim.State.Plots[t.Value].AreaId == site.Area && _targets.BeachWater(t).Any()))
        {
            var beach = ctx.Grid.HexOf(tile);
            if (ctx.Sim.State.CityAt(beach) is { } city && city.Owner != ctx.PlayerId) continue;
            if (ctx.Sim.State.UnitsAt(beach).Any(u => ctx.IsEnemy(u.Owner))) continue;
            foreach (var water in _targets.BeachWater(tile))
            {
                var sea = ctx.Grid.HexOf(water);
                if (Units.CargoUnits(ctx.Sim, transport.Id).Any(id =>
                    ctx.Service<IMovementService>().CanEnter(ctx.Sim, id, water, tile) is not null)) continue;
                var path = ctx.FindPath(transport, sea);
                if (path is not null) options.Add((sea, beach, path.Cost));
            }
        }
        if (options.Count == 0) return null;
        var best = options.OrderBy(o => o.Cost + ctx.Grid.Distance(o.Land, targetHex) * 100L)
            .ThenBy(o => ctx.Tile(o.Sea).Value).ThenBy(o => ctx.Tile(o.Land).Value).First();
        return (best.Sea, best.Land);
    }

    private IEnumerable<Unit> Waiting(City port) => ctx.Units.Where(u => ctx.Alive(u) && u.Position == port.Position
        && ctx.Role(u) is UnitRole.Melee or UnitRole.Siege && ctx.MilitaryState(u).TransportId is null
        && _embarking.Contains(u.Id) && u.MovesLeft > 0);

    private void Deliver(Unit transport, Unit[] cargo, City target)
    {
        cargo = AssaultFromSea(transport, cargo, target);
        if (cargo.Length == 0) return;
        if (Landing(transport, target) is not { } landing) return;
        if (transport.Position != landing.Sea) ctx.MoveToward(transport, landing.Sea);
        if (transport.Position != landing.Sea) return;
        attack.Prepare(target.Position);
        foreach (var unit in cargo)
        {
            if (!ctx.Alive(unit)) continue;
            ctx.Done.Add(unit.Id);
            if (ctx.Grid.Distance(unit.Position, target.Position) == 1 && Assault(unit, target)) continue;
            ctx.Issue(new UnloadUnitCommand { Player = ctx.PlayerId, Unit = unit.Id, Destination = ctx.Tile(landing.Land) });
        }
    }

    private Unit[] AssaultFromSea(Unit transport, Unit[] cargo, City target)
    {
        if (ctx.Grid.Distance(transport.Position, target.Position) != 1) return cargo;
        attack.Prepare(target.Position);
        foreach (var unit in cargo.Where(u => ctx.Alive(u)))
            if (Assault(unit, target)) ctx.Done.Add(unit.Id);
        return cargo.Where(u => ctx.Alive(u) && ctx.MilitaryState(u).TransportId == transport.Id).ToArray();
    }

    private bool Assault(Unit unit, City target)
    {
        if (ctx.MilitaryState(unit).Attacked) return false;
        var odds = orders.Odds(unit, target.Position);
        return (odds is null || odds >= orders.ThresholdFor(unit)) && orders.Attack(unit, target.Position);
    }

    private (Hex Sea, Hex Land)? Landing(Unit transport, City target)
    {
        var options = new List<(Hex Sea, Hex Land, long Cost)>();
        foreach (var beach in _targets.Beaches(target))
        {
            if (ctx.Sim.State.CityAt(beach) is { } city && city.Owner != ctx.PlayerId) continue;
            if (ctx.Sim.State.UnitsAt(beach).Any(u => ctx.IsEnemy(u.Owner))) continue;
            foreach (var tile in _targets.BeachWater(ctx.Tile(beach)))
            {
                var sea = ctx.Grid.HexOf(tile);
                if (Units.CargoUnits(ctx.Sim, transport.Id).Any(id =>
                    ctx.Service<IMovementService>().CanEnter(ctx.Sim, id, tile, ctx.Tile(beach)) is not null)) continue;
                var path = ctx.FindPath(transport, sea);
                if (path is not null) options.Add((sea, beach, path.Cost));
            }
        }
        if (options.Count == 0) return null;
        var best = options.OrderBy(o => o.Cost + ctx.Grid.Distance(o.Land, target.Position) * 100L)
            .ThenBy(o => ctx.Tile(o.Sea).Value).ThenBy(o => ctx.Tile(o.Land).Value).First();
        return (best.Sea, best.Land);
    }

    private void ReturnCargo(Unit transport, Unit[] cargo)
    {
        foreach (var port in ctx.Cities.Where(_targets.PortAccess).OrderBy(c => ctx.Grid.Distance(transport.Position, c.Position)).ThenBy(c => c.Id))
        {
            if (transport.Position != port.Position && !ctx.MoveToward(transport, port.Position)) continue;
            if (transport.Position == port.Position)
                foreach (var unit in cargo) ctx.Issue(new UnloadUnitCommand { Player = ctx.PlayerId, Unit = unit.Id });
            return;
        }
    }

    private void Warship(Unit ship)
    {
        ctx.Done.Add(ship.Id);
        if (Hunt(ship)) return;
        foreach (var city in _targets.Enemies.Where(_targets.Coastal).OrderBy(c => ctx.Grid.Distance(ship.Position, c.Position)).ThenBy(c => c.Id))
        {
            attack.Prepare(city.Position);
            if (ctx.MilitaryState(ship).Attacked) return;
        }
        var transport = ctx.UnitsWithRole(UnitRole.NavalTransport).Where(ctx.CarriesCargo)
            .OrderBy(u => ctx.Grid.Distance(ship.Position, u.Position)).ThenBy(u => u.Id).FirstOrDefault();
        if (transport is not null) { ctx.MoveToward(ship, transport.Position); return; }
        if (ApproachCoastalTarget(ship)) return;
        if (Blockade(ship)) return;
        if (_explorer.Explore(ship)) return;
        foreach (var port in ctx.Cities.Where(_targets.PortAccess).OrderBy(c => ctx.Grid.Distance(ship.Position, c.Position)).ThenBy(c => c.Id))
            if (ctx.MoveToward(ship, port.Position)) return;
    }

    private readonly HashSet<int> _blockaded = new();

    /// <summary>In war, one warship holds a blockade beside each reachable enemy coastal city: it sails to a sea tile
    /// next to the city and sets the blockade activity once it has moves left there. A ship already blockading stays.</summary>
    private bool Blockade(Unit ship)
    {
        if (!ctx.AtWarWithPlayers) return false;
        var blockading = ctx.MilitaryState(ship).Activity == UnitActivity.Blockade;
        foreach (var city in _targets.Enemies.Where(c => _targets.Coastal(c) && PlayerRules.IsNation(ctx.Sim, c.Owner))
            .OrderBy(c => ctx.Grid.Distance(ship.Position, c.Position)).ThenBy(c => c.Id))
        {
            if (_blockaded.Contains(city.Id)) continue;
            bool beside = ctx.Grid.Distance(ship.Position, city.Position) == 1;
            if (blockading && beside) { _blockaded.Add(city.Id); return true; }
            if (HeldByOther(ship, city)) { _blockaded.Add(city.Id); continue; }
            foreach (var tile in ctx.Grid.Neighbors(ctx.Tile(city.Position)).Where(t => _targets.Water(t) && !ctx.Sim.State.Plots[t.Value].IsLake)
                .OrderBy(t => ctx.Grid.Distance(ship.Position, ctx.Grid.HexOf(t))).ThenBy(t => t.Value))
            {
                var hex = ctx.Grid.HexOf(tile);
                if (ship.Position != hex && !ctx.MoveToward(ship, hex)) continue;
                _blockaded.Add(city.Id);
                if (ctx.Alive(ship) && ship.Position == hex && ship.MovesLeft > 0)
                    ctx.Issue(new SetUnitActivityCommand { Player = ctx.PlayerId, Unit = ship.Id, Activity = UnitActivity.Blockade });
                return true;
            }
        }
        return false;
    }

    private bool HeldByOther(Unit ship, City city) => ctx.Units.Any(u => u.Id != ship.Id && ctx.Alive(u)
        && ctx.MilitaryState(u).Activity == UnitActivity.Blockade && ctx.Grid.Distance(u.Position, city.Position) == 1);

    private bool ApproachCoastalTarget(Unit ship)
    {
        if (ctx.Def(ship).BombardRate <= 0 && ctx.Def(ship).BombRange <= 0) return false;
        foreach (var city in _targets.Enemies.Where(_targets.Coastal).OrderBy(c => ctx.Grid.Distance(ship.Position, c.Position)).ThenBy(c => c.Id))
            foreach (var tile in ctx.Grid.Neighbors(ctx.Tile(city.Position)).Where(_targets.Water).OrderBy(t => t.Value))
            {
                var hex = ctx.Grid.HexOf(tile);
                if (ship.Position != hex && !ctx.MoveToward(ship, hex)) continue;
                attack.Prepare(city.Position);
                return true;
            }
        return false;
    }

    /// <summary>Intercept embarked enemy land units and transports within 8 tiles, or hunt enemy warships within
    /// 4 tiles. Embarked units with no sea-combat defender are sunk even when <c>BestDefender</c> is null.</summary>
    private bool Hunt(Unit ship)
    {
        var targets = ctx.Enemies.Where(e => ctx.Alive(e)
            && ctx.MilitaryState(e).TransportId is null
            && ctx.Sim.State.PlotAt(e.Position).Visible.Contains(ctx.Team.Id)
            && _targets.Water(ctx.Tile(e.Position))
            && (ctx.Def(e).Domain == "military:domain_sea" || ctx.Embarked(e)))
            .Select(e =>
            {
                bool highValue = ctx.Embarked(e) || ctx.Role(e) == UnitRole.NavalTransport;
                int dist = ctx.Grid.Distance(ship.Position, e.Position);
                return (Enemy: e, HighValue: highValue, Dist: dist);
            })
            .Where(x => x.Dist <= (x.HighValue ? 8 : 4))
            .OrderByDescending(x => x.HighValue)
            .ThenBy(x => x.Dist)
            .ThenBy(x => x.Enemy.Id);

        foreach (var (enemy, _, dist) in targets)
        {
            var odds = orders.Odds(ship, enemy.Position);
            bool defencelessAtSea = odds is null && ctx.Embarked(enemy);
            if (!defencelessAtSea && (odds is not { } o || o < orders.Threshold)) continue;
            if (dist > 1) orders.Approach(ship, enemy.Position);
            if (!ctx.Alive(ship) || ship.MovesLeft <= 0) return true;
            if (ctx.Grid.Distance(ship.Position, enemy.Position) > 1) return true;
            var postOdds = orders.Odds(ship, enemy.Position);
            if ((postOdds is null && ctx.Embarked(enemy)) || postOdds >= orders.Threshold)
                if (orders.Attack(ship, enemy.Position)) return true;
        }
        return false;
    }
}
