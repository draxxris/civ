using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>The job a promotion should serve: holding a city, taking one, softening a stack, or scouting.</summary>
internal enum PromotionRole { General, Defender, Attacker, Siege, Scout }

/// <summary>Soldier orders in priority order: garrisons, healing, escorting settlers, hunting nearby enemies, the war
/// effort, gathering for a prepared war, exploring, then resting in cities.</summary>
internal sealed class MilitaryPlanner(AiContext ctx, ArmyPlan army, CityPlanner cities, AttackPlanner attack)
{
    private const int ParallelPaths = 4;
    private readonly UnitOrders _orders = new(ctx);
    private readonly ExplorerPlanner _explorer = new(ctx);
    private IReadOnlyList<CityView> Views => cities.Views;

    public void Plan()
    {
        PromoteAll();
        AssignGarrisons();

        var navy = new NavalPlanner(ctx, _orders, attack);
        navy.Support();
        var free = Soldiers().Where(u => !ctx.Done.Contains(u.Id) && u.MovesLeft > 0).ToList();
        free = Heal(free);
        free = Escort(free);
        free = Hunt(free);
        free = SnipeCivilians(free);
        free = attack.Plan(free, Views);
        free = Pillage(free);
        free = Stage(free);
        free = navy.Sealift(free);
        navy.Plan();
        SupportMedics();
        free = ExploreWith(free);
        foreach (var unit in free) Rest(unit);
        foreach (var scout in ctx.UnitsWithRole(UnitRole.Explorer).Where(u => !ctx.Done.Contains(u.Id)).ToList()) Scout(scout);
        Upgrades();
        // Fights this turn can earn another level: spend it now rather than leave it waiting a turn.
        PromoteAll(onlyNewXp: true);
    }

    private Dictionary<int, int>? _xpChecked;

    /// <summary>Promote every unit in play. The count of healers (<see cref="NeedsMedic"/>) is taken once per pass and
    /// kept up to date as promotions are bought, rather than recounted over every unit for every promotion.</summary>
    private void PromoteAll(bool onlyNewXp = false)
    {
        _medics = null;
        if (!onlyNewXp) _xpChecked = new Dictionary<int, int>();
        foreach (var unit in Promotable().ToList())
        {
            if (unit.MovesLeft <= 0 || unit.Experience <= 0) continue;
            if (onlyNewXp && _xpChecked is not null && _xpChecked.TryGetValue(unit.Id, out int prev) && unit.Experience <= prev)
                continue;
            Promote(unit);
            if (!onlyNewXp && _xpChecked is not null) _xpChecked[unit.Id] = unit.Experience;
        }
    }

    private int? _medics;
    private (bool Known, Hex? Hex) _staging;

    /// <summary>The tile where the army gathers for the war being prepared (<see cref="WarPlanner.StagingHex"/>),
    /// or null when none is. Chosen once per pass and shared with supporting medics.</summary>
    private Hex? StagingHex()
    {
        if (!_staging.Known)
            _staging = (true, AiIntent.Read(ctx).War is { } war ? new WarPlanner(ctx, army).StagingHex(war.Target) : null);
        return _staging.Hex;
    }

    /// <summary>Every unit still in play for this player: alive, not dead on health, and not loaded as cargo.</summary>
    private IEnumerable<Unit> Promotable() => ctx.Units.Where(u => ctx.Alive(u) && u.Health > 0
        && ctx.MilitaryState(u).TransportId is null);

    private IEnumerable<Unit> Soldiers() => Promotable().Where(u => ctx.Role(u) is UnitRole.Melee or UnitRole.Siege);

    private void AssignGarrisons()
    {
        var prioritized = Views.OrderByDescending(v => v.Threat).ThenBy(v => v.City.Id).ToArray();
        foreach (var view in prioritized)
        {
            int want = army.DesiredGarrison(view);
            var here = ctx.Sim.State.UnitsAt(view.City.Position).Where(u => u.Owner == ctx.PlayerId && ctx.Role(u) == UnitRole.Melee && ctx.MilitaryState(u).TransportId is null)
                .OrderByDescending(u => AiOptions.DefenderQuality(ctx.Def(u)) * u.Health).ThenBy(u => u.Id).Take(want).ToArray();
            foreach (var unit in here) { ctx.Done.Add(unit.Id); _orders.Fortify(unit); }
        }
        // Reserve all existing garrisons before choosing reinforcements: never steal a city's last defender.
        foreach (var view in prioritized)
        {
            int here = ctx.Sim.State.UnitsAt(view.City.Position).Count(u => u.Owner == ctx.PlayerId && ctx.Role(u) == UnitRole.Melee && ctx.MilitaryState(u).TransportId is null);
            for (int have = here; have < army.DesiredGarrison(view); have++)
                if (!Reinforce(view)) break;
        }
    }

    private bool Reinforce(CityView view)
    {
        var city = ctx.Sim.State.PlotAt(view.City.Position);
        var candidates = Soldiers().Where(u => ctx.Role(u) == UnitRole.Melee && !ctx.Done.Contains(u.Id) && u.MovesLeft > 0 && u.Position != view.City.Position)
            .Where(u => ctx.Reach(u).Reaches(city)).ToArray();
        var pick = BestReinforcement(view, candidates);
        if (pick.Unit is null) return false;
        ctx.Done.Add(pick.Unit.Id);
        // No mutation separates reachability, cost selection and this command: carry the selected route too.
        ctx.Issue(new MoveUnitPathCommand { Player = ctx.PlayerId, Unit = pick.Unit.Id, Path = pick.Path!.Steps.Select(ctx.Tile).ToArray() });
        return true;
    }

    /// <summary>The candidate whose threat gain (<see cref="ThreatGain"/>) less its path's cost is highest, ties to the
    /// lowest id, with its path; none when no candidate has one. Once one candidate's value is known, another can only
    /// match it along a path costing at most its own gain less that value: the most promising candidates (greatest
    /// gain, then nearest) are searched in full until one has a path, and every other only as far as that bound
    /// (<see cref="AiContext.FindPathWithin"/>). Whatever the bound leaves out cannot win, and a path found within it is
    /// the one the full search finds, so the choice is the full comparison's.</summary>
    private (Unit? Unit, UnitPath? Path) BestReinforcement(CityView view, Unit[] candidates)
    {
        var gains = candidates.Select(u => ThreatGain(u, view)).ToArray();
        var order = Enumerable.Range(0, candidates.Length).OrderByDescending(i => gains[i])
            .ThenBy(i => ctx.Grid.Distance(candidates[i].Position, view.City.Position)).ThenBy(i => candidates[i].Id).ToArray();
        (Unit? Unit, UnitPath? Path) best = default;
        long bestValue = 0;
        for (int next = 0; next < order.Length;)
        {
            bool bounded = best.Unit is not null;
            var batch = order.AsSpan(next, bounded ? order.Length - next : Math.Min(ParallelPaths, order.Length - next)).ToArray();
            long floor = bestValue;
            var paths = ParallelScoring.Select(ctx.Sim, batch, ParallelPaths, i => bounded
                ? ctx.FindPathWithin(candidates[i], view.City.Position, gains[i] - floor)
                : ctx.FindPath(candidates[i], view.City.Position));
            for (int k = 0; k < batch.Length; k++)
            {
                if (paths[k] is not { } path) continue;
                var unit = candidates[batch[k]];
                long value = gains[batch[k]] - path.Cost;
                if (best.Unit is null || value > bestValue || value == bestValue && unit.Id < best.Unit.Id)
                    (best, bestValue) = ((unit, path), value);
            }
            next += batch.Length;
        }
        return best;
    }

    /// <summary>What a reinforcement gains before its path's cost: the threat it moves toward less the threat it leaves,
    /// weighed far above the cost.</summary>
    private long ThreatGain(Unit unit, CityView target)
    {
        int sourceThreat = Views.FirstOrDefault(v => v.City.Position == unit.Position)?.Threat ?? 0;
        return (target.Threat - sourceThreat) * 1000L;
    }

    /// <summary>Spend every promotion the unit has earned. Every unit is asked, not just soldiers: a scout earns
    /// experience exploring, and leaving it unspent wastes the level it paid for. Each promotion raises the
    /// experience the next one needs, so the unit is re-checked until nothing qualifies, and a rejected
    /// command ends the loop.</summary>
    private void Promote(Unit unit)
    {
        var service = ctx.Service<IUnitService>();
        var promotions = ctx.Sim.Content.Get<PromotionDef>().All;
        // A promotion is open only to its combat types, and never to a unit without moves left: such a unit fails every
        // validation, so the experience it needs (a unit ledger) is not asked. A promotion keeps the unit's type.
        if (ctx.Def(unit).CombatType is not { } combat) return;
        while (ctx.Alive(unit) && unit.MovesLeft > 0 && unit.Experience >= service.ExperienceNeeded(ctx.Sim, unit.Id))
        {
            var role = PromotionRoleOf(unit);
            bool wantMedic = ctx.AtWarWithPlayers && role == PromotionRole.Attacker && NeedsMedic();
            // The other combat types' promotions are not validated: each validation recomputes the experience the unit
            // needs from its modifiers.
            var best = promotions.Where(p => p.CombatTypes.GetValueOrDefault(combat)
                    && service.CanPromote(ctx.Sim, ctx.PlayerId, unit.Id, p.Id))
                .OrderByDescending(p => Value(p, role) + (wantMedic ? (p.SameTileHealChange + p.AdjacentTileHealChange) * 8 : 0))
                .ThenBy(p => p.Id, StringComparer.Ordinal).FirstOrDefault();
            bool wasMedic = _medics is not null && IsMedic(unit);
            if (best is null || !ctx.Issue(new PromoteMilitaryUnitCommand { Player = ctx.PlayerId, Unit = unit.Id, Promotion = best.Id })) return;
            if (_medics is not null && !wasMedic && IsMedic(unit)) _medics++;
        }
    }

    /// <summary>Whether too few units heal others: under one per ten soldiers in an army of ten or more.</summary>
    private bool NeedsMedic()
    {
        if (army.Soldiers < 10) return false;
        _medics ??= Promotable().Count(IsMedic);
        return _medics < army.Soldiers / 10;
    }

    private bool IsMedic(Unit unit) => unit.Promotions.Any(id =>
    {
        var p = ctx.Sim.Content.Get<PromotionDef>(id);
        return p.SameTileHealChange > 0 || p.AdjacentTileHealChange > 0;
    });

    /// <summary>Tiles where some unit of ours heals others: its own tile when it heals there, and its neighbours when
    /// it heals beside it. Built once per <see cref="Heal"/> pass instead of scanning every unit per wounded unit.</summary>
    private HashSet<Hex> MedicCover()
    {
        var cover = new HashSet<Hex>();
        foreach (var unit in ctx.Units)
        {
            if (!ctx.Alive(unit) || unit.Health <= 0) continue;
            bool same = false, adjacent = false;
            foreach (var id in unit.Promotions)
            {
                var p = ctx.Sim.Content.Get<PromotionDef>(id);
                same |= p.SameTileHealChange > 0;
                adjacent |= p.AdjacentTileHealChange > 0;
            }
            if (same) cover.Add(unit.Position);
            if (adjacent)
                foreach (var tile in ctx.Grid.Neighbors(ctx.Tile(unit.Position))) cover.Add(ctx.Grid.HexOf(tile));
        }
        return cover;
    }

    /// <summary>Dedicated zero-strength medics accompany wounded or campaigning soldier stacks and retreat to safety
    /// when unescorted.</summary>
    private void SupportMedics()
    {
        var medics = ctx.UnitsWithRole(UnitRole.Medic)
            .Where(u => ctx.Alive(u) && u.Health > 0 && !ctx.Done.Contains(u.Id) && u.MovesLeft > 0
                && ctx.MilitaryState(u).TransportId is null)
            .OrderBy(u => u.Id).ToList();
        if (medics.Count == 0) return;

        var soldiers = Soldiers().ToList();
        var claimedTiles = new HashSet<Hex>();
        foreach (var medic in medics)
        {
            ctx.Done.Add(medic.Id);
            if (ctx.Embarked(medic)) { Retreat(medic); continue; }
            bool escortedHere = soldiers.Any(s => s.Position == medic.Position);
            if (!escortedHere && ctx.CityAtUnit(medic) is null && ctx.ThreatAround(medic.Position, 2) > 0)
            {
                if (!MoveToNearestEscort(medic, soldiers)) Retreat(medic);
                continue;
            }
            var target = BestMedicAnchor(medic, soldiers, claimedTiles);
            if (target is not { } anchor)
            {
                if (ctx.CityAtUnit(medic) is null) Retreat(medic);
                continue;
            }
            claimedTiles.Add(anchor);
            if (medic.Position != anchor) ctx.MoveToward(medic, anchor);
        }
    }

    private bool MoveToNearestEscort(Unit medic, List<Unit> soldiers)
    {
        var reach = ctx.Reach(medic);
        var nearest = soldiers.Select(s => s.Position).Distinct()
            .Where(pos => reach.Reaches(ctx.Sim.State.PlotAt(pos)))
            .OrderBy(pos => ctx.Grid.Distance(medic.Position, pos))
            .Cast<Hex?>().FirstOrDefault();
        return nearest is { } hex && ctx.MoveToward(medic, hex);
    }

    private Hex? BestMedicAnchor(Unit medic, List<Unit> soldiers, HashSet<Hex> claimedTiles)
    {
        var reach = ctx.Reach(medic);
        var stacks = soldiers.GroupBy(s => s.Position)
            .Where(g => reach.Reaches(ctx.Sim.State.PlotAt(g.Key)))
            .Select(g =>
            {
                int wounded = g.Count(s => s.Health < 95);
                int missingHp = g.Sum(s => 100 - s.Health);
                bool inCity = ctx.Sim.State.CityAt(g.Key) is not null;
                int dist = ctx.Grid.Distance(medic.Position, g.Key);
                long score = missingHp * 10L + wounded * 120L + g.Count() * (inCity ? 15L : 60L) - dist * 25L;
                if (claimedTiles.Contains(g.Key)) score -= 500;
                return (Pos: g.Key, Wounded: wounded, InCity: inCity, Count: g.Count(), Score: score);
            }).ToList();

        var woundedStack = stacks.Where(s => s.Wounded > 0)
            .OrderByDescending(s => s.Score).ThenBy(s => s.Pos.Q).ThenBy(s => s.Pos.R).FirstOrDefault();
        if (woundedStack.Count > 0) return woundedStack.Pos;

        bool warActive = ctx.AtWarWithPlayers || AiIntent.Read(ctx).War is not null;
        if (warActive)
        {
            var fieldStack = stacks.Where(s => !s.InCity)
                .OrderByDescending(s => s.Score).ThenBy(s => s.Pos.Q).ThenBy(s => s.Pos.R).FirstOrDefault();
            if (fieldStack.Count > 0) return fieldStack.Pos;
            if (StagingHex() is { } stage && reach.Reaches(ctx.Sim.State.PlotAt(stage)))
                return stage;
        }
        return null;
    }

    /// <summary>The job the unit's next promotion should serve.</summary>
    public PromotionRole PromotionRoleOf(Unit unit)
    {
        var def = ctx.Def(unit);
        return ctx.Role(unit) switch
        {
            UnitRole.Siege => PromotionRole.Siege,
            UnitRole.Explorer or UnitRole.NavalExplorer => PromotionRole.Scout,
            UnitRole.Melee when def.OnlyDefensive || (AiOptions.Defends(def) && !AiOptions.Attacks(def))
                || (ctx.CityAtUnit(unit) is not null && ctx.MilitaryState(unit).Activity == UnitActivity.Fortify) => PromotionRole.Defender,
            UnitRole.Melee => PromotionRole.Attacker,
            _ => PromotionRole.General,
        };
    }

    /// <summary>What a promotion is worth to a unit with this job: combat strength always, then what the job uses.</summary>
    public static int Value(PromotionDef p, PromotionRole role)
    {
        int value = p.CombatPercent * 3 + p.ExperiencePercent / 4 + p.FirstStrikesChange * 15 + p.ChanceFirstStrikesChange * 8;
        return value + role switch
        {
            PromotionRole.Defender => p.CityDefense * 2 + p.HillsDefense + p.FirstStrikesChange * 10,
            PromotionRole.Attacker => p.CityAttack * 2 + p.HillsAttack / 2 + p.WithdrawalChange / 2 + p.MovesChange * 15,
            PromotionRole.Siege => p.CollateralDamageChange * 2 + p.BombardRateChange * 3 + p.CityAttack + p.WithdrawalChange,
            PromotionRole.Scout => p.MovesChange * 40 + p.VisibilityChange * 30 + p.WithdrawalChange / 2,
            _ => p.CityDefense / 2 + p.CityAttack / 2 + p.HillsDefense / 2 + p.MovesChange * 20,
        };
    }

    internal const int WoundedHealth = 70, HavenThreatRadius = 2, EscortReach = 4;

    /// <summary>Wounded soldiers heal where they are only when no enemy is near; otherwise they fall back to the
    /// nearest reachable own city. Either way they leave hunting and campaigns until healed.</summary>
    private List<Unit> Heal(List<Unit> free)
    {
        var remaining = new List<Unit>();
        HashSet<Hex>? cover = null;
        foreach (var unit in free)
        {
            if (!ctx.Alive(unit)) continue;
            if (unit.Health >= WoundedHealth) { remaining.Add(unit); continue; }
            ctx.Done.Add(unit.Id);
            // Afloat there is no healing in place: an embarked soldier always heads for a city.
            bool afloat = ctx.Embarked(unit);
            bool medicCover = !afloat && unit.Health >= 45
                && ctx.ThreatAround(unit.Position, 1) == 0 && (cover ??= MedicCover()).Contains(unit.Position);
            if (ctx.CityAtUnit(unit) is not null || medicCover || (!afloat && ctx.ThreatAround(unit.Position, HavenThreatRadius) == 0))
                _orders.Fortify(unit);
            else if (Retreat(unit)) cover = null; // A healer that moved takes its cover with it.
            else _orders.Fortify(unit);
        }
        return remaining;
    }

    private bool Retreat(Unit unit)
    {
        var reach = ctx.Reach(unit);
        foreach (var city in ctx.Cities.Where(c => reach.Reaches(ctx.Sim.State.PlotAt(c.Position)))
            .OrderBy(c => ctx.Grid.Distance(c.Position, unit.Position)).ThenBy(c => c.Id).Take(3).ToArray())
            if (ctx.MoveToward(unit, city.Position))
            {
                if (ctx.Alive(unit) && unit.MovesLeft > 0 && ctx.CityAtUnit(unit) is not null) _orders.Fortify(unit);
                return true;
            }
        return false;
    }

    /// <summary>Each settler that has left the cities gets one soldier on its tile. Settlers move first, so the escort
    /// follows to where the settler stopped and the pair spends the other players' turns together.</summary>
    private List<Unit> Escort(List<Unit> free)
    {
        var pool = free.Where(u => ctx.Role(u) == UnitRole.Melee).ToList();
        foreach (var settler in ctx.UnitsWithRole(UnitRole.Settler).Where(s => ctx.CityAtUnit(s) is null).OrderBy(s => s.Id).ToList())
        {
            if (ctx.Sim.State.UnitsAt(settler.Position).Any(u => u.Owner == ctx.PlayerId && u.Id != settler.Id
                && ctx.Role(u) == UnitRole.Melee && ctx.Done.Contains(u.Id))) continue;
            var guard = pool.Where(u => ctx.Alive(u) && ctx.Grid.Distance(u.Position, settler.Position) <= EscortReach)
                .OrderBy(u => ctx.Grid.Distance(u.Position, settler.Position)).ThenByDescending(u => ctx.Def(u).Strength).ThenBy(u => u.Id)
                .FirstOrDefault(u => u.Position == settler.Position || ctx.FindPath(u, settler.Position) is not null);
            if (guard is null) continue;
            pool.Remove(guard);
            ctx.Done.Add(guard.Id);
            if (guard.Position != settler.Position) ctx.MoveToward(guard, settler.Position);
            else _orders.Fortify(guard);
        }
        return free.Where(u => !ctx.Done.Contains(u.Id)).ToList();
    }

    /// <summary>Opportunistically capture undefended enemy civilians (workers/settlers) that a unit can reach on this
    /// turn without stepping into lethal counterattack threat.</summary>
    private List<Unit> SnipeCivilians(List<Unit> free)
    {
        if (!ctx.AtWarWithPlayers || free.Count == 0) return free;
        var civilians = ctx.Enemies.Where(e => ctx.Alive(e) && ctx.Defenceless(e)
            && PlayerRules.IsNation(ctx.Sim, e.Owner)
            && ctx.Sim.State.CityAt(e.Position) is null
            && !ctx.Sim.Content.Get<TerrainDef>(ctx.Sim.State.PlotAt(e.Position).Terrain).IsWater
            && ctx.Sim.State.UnitsAt(e.Position).All(u => !ctx.IsEnemy(u.Owner) || ctx.Defenceless(u)))
            .ToList();
        if (civilians.Count == 0) return free;

        var claimedCivs = new HashSet<Hex>();
        var remaining = new List<Unit>(free.Count);
        foreach (var unit in free)
        {
            if (ctx.Alive(unit) && !ctx.Embarked(unit) && unit.MovesLeft > 0
                && ctx.Role(unit) == UnitRole.Melee && !ctx.Def(unit).OnlyDefensive
                && TrySnipeCivilian(unit, civilians, claimedCivs))
            {
                ctx.Done.Add(unit.Id);
                continue;
            }
            remaining.Add(unit);
        }
        return remaining;
    }

    private bool TrySnipeCivilian(Unit unit, List<Unit> civilians, HashSet<Hex> claimed)
    {
        var def = ctx.Def(unit);
        int maxDist = def.Moves >= 2 ? 2 : 1;
        var reach = ctx.Reach(unit);
        Unit? target = null;
        int bestDist = int.MaxValue;
        foreach (var civ in civilians)
        {
            if (!ctx.Alive(civ) || claimed.Contains(civ.Position)) continue;
            int dist = ctx.Grid.Distance(unit.Position, civ.Position);
            if (dist > maxDist || dist >= bestDist) continue;
            if (!reach.Reaches(ctx.Sim.State.PlotAt(civ.Position))) continue;
            if (ctx.ThreatAround(civ.Position, 1) > def.Strength) continue;
            target = civ;
            bestDist = dist;
        }
        if (target is null) return false;
        if (bestDist == 1)
        {
            if (!_orders.Attack(unit, target.Position)) return false;
            claimed.Add(target.Position);
            return true;
        }
        var path = ctx.FindPath(unit, target.Position, attack: true);
        if (path is null || path.Steps.Count == 0 || path.Cost > unit.MovesLeft) return false;
        if (!ctx.Issue(new MoveUnitPathCommand { Player = ctx.PlayerId, Unit = unit.Id, Path = path.Steps.Select(ctx.Tile).ToArray() }))
            return false;
        claimed.Add(target.Position);
        return true;
    }

    /// <summary>During war, <c>ai:standard</c> uses spare mobile raiders to pillage undefended enemy strategic and
    /// bonus resource improvements (or any enemy improvement a spare unit is already standing on).</summary>
    private List<Unit> Pillage(List<Unit> free)
    {
        if (!ctx.AtWarWithPlayers || free.Count == 0) return free;
        var claimed = new HashSet<Hex>();
        var remaining = new List<Unit>();
        foreach (var unit in free)
        {
            if (!ctx.Alive(unit) || ctx.Embarked(unit) || unit.MovesLeft <= 0) { remaining.Add(unit); continue; }
            if (TryPillageHere(unit)) { ctx.Done.Add(unit.Id); continue; }
            if (ctx.Role(unit) == UnitRole.Melee && ctx.Def(unit).Moves >= 2 && TryRaidStrategicResource(unit, claimed))
            {
                ctx.Done.Add(unit.Id);
                continue;
            }
            remaining.Add(unit);
        }
        return remaining;
    }

    private bool TryRaidStrategicResource(Unit unit, HashSet<Hex> claimed)
    {
        var reach = ctx.Reach(unit);
        TileId? best = null;
        int bestScore = int.MinValue;
        foreach (var tile in ctx.Grid.Range(ctx.Tile(unit.Position), 6))
        {
            var plot = ctx.Sim.State.Plots[tile.Value];
            if (plot.Owner is not { } owner || !ctx.IsEnemy(owner) || !PlayerRules.IsNation(ctx.Sim, owner)) continue;
            if (plot.Bonus is null || plot.Improvement is null) continue;
            if (ctx.Sim.State.CityAtTile(tile) is not null || !reach.Reaches(plot)) continue;
            var hex = ctx.Grid.HexOf(tile);
            if (claimed.Contains(hex) || ctx.ThreatAround(hex, 1) > 0) continue;
            var bonus = ctx.Sim.Content.Get<BonusDef>(plot.Bonus);
            int strategic = ctx.Adjustment(new ResourceSubject(bonus, Held: 0, Plot: tile));
            int dist = ctx.Grid.Distance(unit.Position, hex);
            int score = (strategic > 0 ? 1000 + strategic : 400) - dist * 50;
            if (best is null || score > bestScore || (score == bestScore && tile.Value < best.Value.Value))
            {
                best = tile;
                bestScore = score;
            }
        }
        if (best is null) return false;
        var targetHex = ctx.Grid.HexOf(best.Value);
        if (!ctx.MoveToward(unit, targetHex)) return false;
        claimed.Add(targetHex);
        if (ctx.Alive(unit) && unit.Position == targetHex && unit.MovesLeft > 0) TryPillageHere(unit);
        return true;
    }

    private bool TryPillageHere(Unit unit)
    {
        var plot = ctx.Sim.State.PlotAt(unit.Position);
        if (plot.Owner is not { } owner || !ctx.IsEnemy(owner) || !PlayerRules.IsNation(ctx.Sim, owner)) return false;
        if (plot.Improvement is null) return false;
        return ctx.Issue(new PillageCommand { Player = ctx.PlayerId, Unit = unit.Id });
    }

    /// <summary>While a war is being prepared, the field army gathers at the staging tile nearest the target.</summary>
    private List<Unit> Stage(List<Unit> free)
    {
        if (ctx.AtWarWithPlayers || StagingHex() is not { } stage) return free;
        foreach (var unit in free.Where(ctx.Alive).ToList())
        {
            ctx.Done.Add(unit.Id);
            if (unit.Position == stage && !ctx.Embarked(unit)) _orders.Fortify(unit);
            else ctx.MoveToward(unit, stage);
        }
        return [];
    }

    /// <summary>Free soldiers attack enemies that stand on or near our land when the odds are good.</summary>
    private List<Unit> Hunt(List<Unit> free)
    {
        var remaining = new List<Unit>();
        foreach (var unit in free)
        {
            if (!ctx.Alive(unit)) continue;
            if (!HuntOne(unit)) remaining.Add(unit);
        }
        return remaining;
    }

    private bool HuntOne(Unit unit)
    {
        // A unit afloat cannot attack; claiming it here would only spend its turn on a refused order.
        if (ctx.Embarked(unit)) return false;
        // The odds are against a tile's best defender, so every enemy of a stack shares its tile's odds: each tile's
        // are reckoned once, not once per enemy standing on it.
        var tileOdds = new Dictionary<Hex, int?>();
        int? Odds(Hex tile) => tileOdds.TryGetValue(tile, out var odds) ? odds : tileOdds[tile] = _orders.Odds(unit, tile);
        var best = ctx.Enemies.Where(e => ctx.Alive(e) && ctx.Grid.Distance(e.Position, unit.Position) <= 3 && OnOurLand(e.Position)
            && ctx.Sim.State.CityAt(e.Position) is null)
            .Select(e => (Enemy: e, Odds: Odds(e.Position))).Where(x => x.Odds is { } o && o >= _orders.ThresholdFor(unit))
            .OrderByDescending(x => x.Odds).ThenBy(x => x.Enemy.Id).FirstOrDefault();
        if (best.Enemy is null) return false;
        ctx.Done.Add(unit.Id);
        if (ctx.Grid.Distance(unit.Position, best.Enemy.Position) > 1) _orders.Approach(unit, best.Enemy.Position);
        attack.Prepare(best.Enemy.Position);
        if (ctx.Alive(unit) && !ctx.MilitaryState(unit).Attacked && _orders.Odds(unit, best.Enemy.Position) >= _orders.ThresholdFor(unit))
            _orders.Attack(unit, best.Enemy.Position);
        return true;
    }

    private bool OnOurLand(Hex position) => ctx.Sim.State.PlotAt(position).Owner == ctx.PlayerId
        || ctx.Cities.Any(c => ctx.Grid.Distance(c.Position, position) <= 3);

    /// <summary>With no scouts alive, one spare soldier explores early in the game.</summary>
    private List<Unit> ExploreWith(List<Unit> free)
    {
        if (ctx.Turn > 80 || free.Count == 0 || ctx.UnitsWithRole(UnitRole.Explorer).Any()) return free;
        var explorer = free.Where(u => ctx.Role(u) == UnitRole.Melee).OrderBy(u => u.Id).FirstOrDefault();
        if (explorer is null || !_explorer.Explore(explorer)) return free;
        ctx.Done.Add(explorer.Id);
        return free.Where(u => u.Id != explorer.Id).ToList();
    }

    private void Scout(Unit scout)
    {
        ctx.Done.Add(scout.Id);
        if (_explorer.Explore(scout)) return;
        if (ctx.CityAtUnit(scout) is null && ctx.NearestCity(scout.Position) is { } city) ctx.MoveToward(scout, city.Position);
        else _orders.Fortify(scout);
    }

    private void Rest(Unit unit)
    {
        ctx.Done.Add(unit.Id);
        if (ctx.CityAtUnit(unit) is not null) { _orders.Fortify(unit); return; }
        if (ctx.NearestCity(unit.Position) is { } city) ctx.MoveToward(unit, city.Position);
    }

    /// <summary>Upgrade units in cities when the treasury is comfortably above the reserve: threatened cities first,
    /// then the most strength gained per gold. A threatened city does not wait for the three-turn review.</summary>
    private void Upgrades()
    {
        var threat = Views.ToDictionary(v => v.City.Id, v => v.Threat);
        bool urgent = threat.Values.Any(t => t > 0)
            || ctx.Strategy?.Posture.IsMilitary() == true;
        if (!urgent && ctx.Turn % 3 != ctx.PlayerId % 3) return;
        long spare = ctx.Self.Treasury - EconomyPlanner.Reserve(ctx.Cities.Count);
        if (spare <= 0) return;
        var service = ctx.Service<IUnitService>();
        var options = new List<(Unit Unit, string Target, long Price, int Threat, long Value)>();
        foreach (var unit in Soldiers().Concat(ctx.UnitsWithRole(UnitRole.Medic).Where(u => ctx.Alive(u) && u.Health > 0 && ctx.MilitaryState(u).TransportId is null))
            .Where(u => ctx.CityAtUnit(u) is not null).ToList())
            foreach (var target in ctx.Def(unit).Upgrades.Keys)
            {
                // An upgrade the rules must refuse is not offered: its command would change nothing, not even what a
                // speculative wave records, since it names no plot. The upgrades issued below write none of what the
                // test reads but the upgraded unit, which is offered nothing more.
                if (!service.MayUpgrade(ctx.Sim, unit.Id, target)) continue;
                long price = service.UpgradePrice(ctx.Sim, unit.Id, target);
                var toDef = ctx.Sim.Content.Get<UnitDef>(target);
                long? value = ctx.Role(unit) == UnitRole.Medic
                    ? MedicUpgradeValue(ctx.Def(unit), toDef, price)
                    : UpgradeValue(ctx.Def(unit), toDef, price);
                if (value is not { } v) continue;
                options.Add((unit, target, price, threat.GetValueOrDefault(ctx.CityAtUnit(unit)!.Id), v));
            }
        var upgraded = new HashSet<int>();
        foreach (var option in options.OrderByDescending(o => o.Threat).ThenByDescending(o => o.Value).ThenBy(o => o.Unit.Id)
            .ThenBy(o => o.Target, StringComparer.Ordinal))
        {
            if (spare <= 0) return;
            if (upgraded.Contains(option.Unit.Id) || option.Price > spare || !ctx.Alive(option.Unit)) continue;
            if (!ctx.Issue(new UpgradeUnitCommand { Player = ctx.PlayerId, Unit = option.Unit.Id, Target = option.Target })) continue;
            upgraded.Add(option.Unit.Id);
            spare -= option.Price;
        }
    }

    /// <summary>Strength gained per hundred gold (in thousandths), or null when the upgrade adds no strength.</summary>
    public static long? UpgradeValue(UnitDef from, UnitDef to, long price)
    {
        int gain = to.Strength - from.Strength;
        return gain <= 0 ? null : gain * 100_000L / Math.Max(1, price);
    }

    private long? MedicUpgradeValue(UnitDef from, UnitDef to, long price)
    {
        int HealOf(UnitDef d) => d.FreePromotions.Where(p => p.Value)
            .Select(p => ctx.Sim.Content.TryGet<PromotionDef>(p.Key, out var pr) ? pr.SameTileHealChange + pr.AdjacentTileHealChange : 0).Sum();
        int gain = (HealOf(to) - HealOf(from)) + (to.Moves - from.Moves) * 5;
        return gain <= 0 ? null : gain * 50_000L / Math.Max(1, price);
    }
}
