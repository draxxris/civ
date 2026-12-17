using System.Collections.Concurrent;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Workers improve worked/planned tiles, connect resources, then link cities with roads.
/// World previews supply legality, yields and work; queries do not move units or consume RNG.</summary>
internal sealed class WorkerPlanner(AiContext ctx)
{
    private const int CandidateBatchSize = 8, ParallelTiles = 2;
    private readonly HashSet<TileId> _claimed = new();
    private SortedDictionary<int, UnitMission> _missions = new();
    private List<WorkTile>? _tiles;
    private HashSet<TileId>? _roads;
    private readonly Dictionary<string, BuildDef[]> _builds = new(StringComparer.Ordinal);
    private int _buildRevision = -1;
    private volatile int _debtRevision = -1;
    private volatile bool _inDebt;
    // Mission evaluation (EvaluateMissions) runs on one unchanging state, inside the command's validation, and whether a
    // tile allows a build, a legal build's preview and a tile's present yields do not depend on which worker asks: every
    // worker shares them. Tiles of one batch are previewed on several threads.
    private readonly ConcurrentDictionary<(TileId Tile, string Build), bool> _plotLegal = new();
    private readonly ConcurrentDictionary<(TileId Tile, string Build), WorkerBuildPreview> _previews = new();
    private readonly ConcurrentDictionary<TileId, YieldVector> _before = new();
    private sealed record WorkTile(TileId Tile, int Priority);
    private sealed record Job(TileId Tile, string Build, long Value);

    public void Plan()
    {
        ctx.Issue(new PrepareWorkerMissionsCommand { Player = ctx.PlayerId });
        foreach (var worker in ctx.UnitsWithRole(UnitRole.Worker).OrderBy(u => u.Id).ToList())
        {
            ctx.Done.Add(worker.Id);
            if (AiIntent.EligibleUnit(ctx, worker) && worker.MovesLeft > 0) Act(worker);
        }
    }

    private void Act(Unit worker)
    {
        if (ctx.ThreatAround(worker.Position, 2) > 0) { Retreat(worker); return; }
        if (ctx.Service<IWorkerBuildService>().IsWorking(ctx.Sim, worker.Id))
        {
            _claimed.Add(ctx.Tile(worker.Position));
            return;
        }
        var mission = CurrentMission(worker);
        if (mission is null) { Retreat(worker); return; }
        var hex = ctx.Grid.HexOf(mission.Target);
        var before = worker.Position;
        if (before != hex) ctx.MoveToward(worker, hex);
        if (before != hex && worker.Position == before) { Forget(worker); Retreat(worker); return; }
        if (!ctx.Alive(worker)) { Forget(worker); return; }
        if (worker.Position != hex) return;
        ctx.Issue(new StartBuildCommand { Player = ctx.PlayerId, Unit = worker.Id, Build = mission.Build! });
        Forget(worker); // Active builds have their own saved order and no longer need a destination mission.
    }

    private UnitMission? CurrentMission(Unit worker)
    {
        var mission = AiIntent.Read(ctx).Missions.GetValueOrDefault(worker.Id);
        if (mission is null || Valid(worker, mission)) return mission;
        // An earlier worker can spend the build budget. Reassign against the live state before acting.
        ctx.Issue(new PrepareWorkerMissionsCommand { Player = ctx.PlayerId });
        return AiIntent.Read(ctx).Missions.GetValueOrDefault(worker.Id);
    }

    private void Retreat(Unit worker)
    {
        if (ctx.CityAtUnit(worker) is null && ctx.NearestCity(worker.Position) is { } city) ctx.MoveToward(worker, city.Position);
    }

    private void Forget(Unit worker) => ctx.Issue(new ForgetUnitMissionCommand { Player = ctx.PlayerId, Unit = worker.Id });

    // Command validation evaluates a detached intent value. Active builds reserve before destination assignment.
    internal SortedDictionary<int, UnitMission> EvaluateMissions()
    {
        _missions = AiIntent.CleanMissions(ctx);
        var workers = ctx.UnitsWithRole(UnitRole.Worker).OrderBy(u => u.Id).ToArray();
        foreach (var worker in workers.Where(u => AiIntent.EligibleUnit(ctx, u) && Working(u)))
            _claimed.Add(ctx.Tile(worker.Position));
        foreach (var worker in workers) Assign(worker);
        return _missions;
    }

    private bool Working(Unit worker) => ctx.Service<IWorkerBuildService>().IsWorking(ctx.Sim, worker.Id);

    private void Assign(Unit worker)
    {
        var held = _missions.GetValueOrDefault(worker.Id);
        if (held is not null && Valid(worker, held)) { _claimed.Add(held.Target); return; }
        _missions.Remove(worker.Id);
        if (!AiIntent.EligibleUnit(ctx, worker) || worker.MovesLeft <= 0 || Working(worker)) return;
        if (ctx.ThreatAround(worker.Position, 2) > 0) return;
        var job = ChooseJob(worker);
        if (job is null) return;
        _claimed.Add(job.Tile);
        _missions[worker.Id] = AiIntent.Create(ctx, worker, AiMissionKind.Improve, job.Tile, job.Build);
    }

    private bool Valid(Unit worker, UnitMission mission)
    {
        if (!AiIntent.Matches(ctx, worker, mission, AiMissionKind.Improve) || Working(worker)) return false;
        if (ctx.ThreatAround(worker.Position, 2) > 0 || !Available(mission.Target, ctx.Reach(worker))) return false;
        return LegalBuild(worker, mission) && AiIntent.Reachable(ctx, worker, mission.Target);
    }

    private bool LegalBuild(Unit worker, UnitMission mission)
    {
        var build = AvailableBuilds(worker).FirstOrDefault(b => b.Id == mission.Build);
        if (build is null || !Unfinished(build, mission.Target)) return false;
        if (!ctx.Sim.State.Plots[mission.Target.Value].Revealed.Contains(ctx.Team.Id)) return false;
        bool legalTile = RouteWork(build) ? RoadPlot(mission.Target) : Workable(mission.Target);
        return legalTile && ctx.Service<IWorkerBuildService>().ValidateAt(ctx.Sim, ctx.PlayerId, worker.Id, mission.Target, build.Id) is null;
    }

    private Job? ChooseJob(Unit worker)
    {
        var here = ctx.Tile(worker.Position);
        var reach = ctx.Reach(worker);
        var candidates = Tiles().Where(t => Available(t.Tile, reach))
            .OrderByDescending(t => t.Priority - 7 * ctx.Grid.Distance(here, t.Tile)).ThenBy(t => t.Tile.Value)
            .ToArray();
        if (candidates.Length == 0) return null;
        // Resolve the cached build list and road set before tiles are previewed on several threads.
        var builds = AvailableBuilds(worker);
        var roads = RoadTiles();
        // Unreachable high-priority jobs must not hide all usable work beyond the first batch.
        foreach (var batch in candidates.Chunk(CandidateBatchSize))
        {
            var jobs = ParallelScoring.Select(ctx.Sim, batch, ParallelTiles, t => BestBuildAt(worker, t.Tile, builds, roads));
            var reachable = jobs.FirstOrDefault(job => job is not null && AiIntent.Reachable(ctx, worker, job.Tile));
            if (reachable is not null) return reachable;
        }
        return null;
    }

    private bool Available(TileId tile, UnitReach reach) => !_claimed.Contains(tile)
        && reach.Reaches(ctx.Sim.State.Plots[tile.Value]) && ctx.ThreatAround(ctx.Grid.HexOf(tile), 2) == 0;

    private List<WorkTile> Tiles()
    {
        if (_tiles is not null) return _tiles;
        var worked = ctx.Cities.SelectMany(c => c.Worked).ToHashSet();
        var seen = new HashSet<TileId>();
        _tiles = new();
        foreach (var city in ctx.Cities)
            foreach (var tile in ctx.Service<ICityWorkService>().WorkArea(ctx.Sim, city.Id))
                if (seen.Add(tile) && Workable(tile)) _tiles.Add(new(tile, TilePriority(tile, worked.Contains(tile))));
        foreach (var road in RoadTiles())
        {
            if (seen.Add(road)) _tiles.Add(new(road, 14));
            else if (ctx.Sim.State.Plots[road.Value].Route is not null)
            {
                int index = _tiles.FindIndex(tile => tile.Tile == road);
                if (index >= 0) _tiles[index] = _tiles[index] with { Priority = Math.Max(14, _tiles[index].Priority) };
            }
        }
        return _tiles;
    }

    private bool Workable(TileId tile)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        if (plot.Owner != ctx.PlayerId || ctx.Sim.State.CityAt(ctx.Grid.HexOf(tile)) is not null) return false;
        var terrain = ctx.Sim.Content.Get<TerrainDef>(plot.Terrain);
        return !terrain.IsWater && !terrain.Impassable && plot.Kind != PlotKind.Peak;
    }

    private int TilePriority(TileId tile, bool worked)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        int priority = worked ? 25 : 8;
        // Plots rank on half the resource valuers' scale, as for city sites; a connected source gains nothing more.
        if (VisibleBonus(plot) is { } bonus) priority += 20 + (Connected(plot, bonus) ? 0 : ctx.ResourceAdjustment(bonus, tile) / 2);
        if (plot.Improvement is { } id)
            priority += NeedsRepair(plot, id) ? 15 : -18;
        if (plot.Disrepair != PlotDisrepair.None) priority += 15; // Restoring what was paid for beats building anew.
        if (plot.BuildProgress.Count > 0) priority += 100; // Finish work before starting another task.
        return priority;
    }

    private bool NeedsRepair(Plot plot, string id)
    {
        if ((plot.Disrepair & PlotDisrepair.Improvement) != 0) return true;
        if (id is "world:city_ruins" or "world:city_ruins_arcology") return true;
        var improvement = ctx.Sim.Content.Get<ImprovementDef>(id);
        var yields = improvement.YieldChanges;
        return improvement.DepletedMine || yields.Food + yields.Production + yields.Commerce < 0;
    }

    private Job? BestBuildAt(Unit worker, TileId tile, BuildDef[] builds, HashSet<TileId> roads)
    {
        var world = ctx.Service<IWorkerBuildService>();
        YieldVector? before = null;
        Job? best = null;
        foreach (var build in builds)
        {
            if (!CanPreview(build, tile, roads)) continue;
            if (!_plotLegal.GetOrAdd((tile, build.Id), static (key, arg) =>
                    arg.World.ValidatePlot(arg.Ctx.Sim, arg.Ctx.PlayerId, key.Tile, key.Build) is null, (World: world, Ctx: ctx))) continue;
            // The plot allows the build, so the worker's own checks decide the rest of ValidateAt; once both allow it,
            // the preview needs only the build's yields and work.
            if (world.ValidateWorker(ctx.Sim, ctx.PlayerId, worker.Id, tile, build.Id) is not null) continue;
            var preview = _previews.GetOrAdd((tile, build.Id), static (key, arg) =>
                arg.World.PreviewAllowed(arg.Ctx.Sim, arg.Ctx.PlayerId, key.Tile, key.Build), (World: world, Ctx: ctx));
            before ??= _before.GetOrAdd(tile, static (key, ctx) => ctx.Service<IPlotYieldService>().Calculate(ctx.Sim, ctx.PlayerId, key).Yields, ctx);
            // In hundredths of a point, so a fraction of a gold in upkeep still counts.
            long upkeep = UpkeepHundredths(build, tile);
            if (upkeep > 0 && InDebt()) continue; // Never add a cost while decay is shedding them.
            long value = Gain(build, tile, before.Value, preview.Yields) * 100 - upkeep * 5;
            if (value <= 0) continue;
            value = value * 1000 / Math.Max(100, preview.RequiredWork) / 100;
            if (best is null || value > best.Value) best = new(tile, build.Id, value);
        }
        return best;
    }

    private bool CanPreview(BuildDef build, TileId tile, HashSet<TileId> roads) => Unfinished(build, tile)
        && (!RouteWork(build) || roads.Contains(tile));

    /// <summary>Whether the build works on the plot's route, so it belongs on the planned road network.</summary>
    private static bool RouteWork(BuildDef build) => build.RouteType is not null || build.Repairs == PlotPart.Route;

    /// <summary>The upkeep a build would add, in hundredths of a gold per turn; <see cref="BestBuildAt"/> weighs it as
    /// commerce. Zero without a feature that charges for builds.</summary>
    private long UpkeepHundredths(BuildDef build, TileId tile)
    {
        long hundredths = 0;
        foreach (var source in ctx.Sim.Rules().BuildUpkeep) hundredths += source.PerTurnHundredths(ctx.Sim, ctx.PlayerId, tile, build.Id);
        return hundredths;
    }

    /// <summary>Whether the player's net gold is negative, read once per state the planner sees. Asked only of builds
    /// with upkeep, so never in a game without a feature that charges for them.</summary>
    private bool InDebt()
    {
        if (_debtRevision == ctx.Revision) return _inDebt;
        lock (_builds)
        {
            if (_debtRevision != ctx.Revision)
            {
                _inDebt = ctx.Service<IPlayerEconomyService>().Calculate(ctx.Sim, ctx.PlayerId).NetGold < 0;
                _debtRevision = ctx.Revision;
            }
            return _inDebt;
        }
    }

    private bool Unfinished(BuildDef build, TileId tile)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        if (build.ImprovementType is { } improvement && plot.Improvement == improvement) return false;
        if (build.Mine && plot.DepletedMine) return false;
        if (build.ObsoleteTech is { } obsolete && ctx.Sim.KnowsTech(ctx.PlayerId, obsolete)) return false;
        if (build.RouteType is not { } route) return true;
        return plot.Route is not { } existing
            || ctx.Sim.Content.Get<RouteDef>(existing).Value < ctx.Sim.Content.Get<RouteDef>(route).Value;
    }

    private BuildDef[] AvailableBuilds(Unit worker)
    {
        // Resolve serially before parallel tile previews. Budget and technology are fixed only in this segment.
        if (_buildRevision != ctx.Revision)
        {
            _builds.Clear();
            _buildRevision = ctx.Revision;
        }
        if (_builds.TryGetValue(worker.Type, out var builds)) return builds;
        var unit = ctx.Def(worker);
        var rc = new RequirementContext(ctx.Sim, ctx.PlayerId);
        long treasury = ctx.Self.Treasury;
        builds = ctx.Catalog.WorkerBuilds.Where(b => unit.Builds.GetValueOrDefault(b.Id) && b.Cost <= treasury
            && ctx.Sim.Content.Requirements.PassesKind(b.Requirements, rc, "tech")).ToArray();
        _builds[worker.Type] = builds;
        return builds;
    }

    private long Gain(BuildDef build, TileId tile, YieldVector before, YieldVector after)
    {
        long gain = (after.Food - before.Food) * 8 + (after.Production - before.Production) * 7 + (after.Commerce - before.Commerce) * 5;
        if (build.RouteType is not null) gain += 12;
        if (build.Repairs == PlotPart.Route) gain += 16; // A repaired road reconnects what it carried at once.
        if (build.ImprovementType is { } id) gain += ConnectionValue(id, tile);
        if (build.Repairs == PlotPart.Improvement && ctx.Sim.State.Plots[tile.Value].Improvement is { } repaired)
            gain += ConnectionValue(repaired, tile);
        if (ctx.Strategy is not null) gain += ChopValue(build, tile);
        return gain;
    }

    /// <summary>Value instant production hammers delivered by chopping a forest (or other removable feature)
    /// into the nearest city—especially during expansion or war mobilization.</summary>
    private long ChopValue(BuildDef build, TileId tile)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        if (plot.Feature is not { } feature) return 0;
        if (!build.FeatureEffects.TryGetValue(feature, out var effect) || !effect.Remove || effect.Production <= 0) return 0;
        var nearest = ctx.NearestCity(ctx.Grid.HexOf(tile));
        if (nearest is null || ctx.Grid.Distance(ctx.Grid.HexOf(tile), nearest.Position) > 4) return 0;
        long scale = ctx.Strategy?.Posture is StrategicPosture.Expand or StrategicPosture.PrepareWar
            or StrategicPosture.TotalWar or StrategicPosture.Defend ? 75 : 50;
        return effect.Production * scale / 100;
    }

    /// <summary>The leader's taste for the improvement, and the worth of a resource it would connect: the AI's own
    /// worth plus what resource valuers add (<see cref="ResourceSubject"/>, on this scale).</summary>
    private int ConnectionValue(string id, TileId tile)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        var improvement = ctx.Sim.Content.Get<ImprovementDef>(id);
        int value = (ctx.Leader?.ImprovementWeightModifiers.GetValueOrDefault(id) ?? 0) / 5;
        if (VisibleBonus(plot) is { } bonus && ConnectsBonus(improvement, plot, bonus))
            value += 30 + 8 * bonus.Happiness + 6 * bonus.Health + ctx.ResourceAdjustment(bonus, tile);
        return value;
    }

    private bool ConnectsBonus(ImprovementDef candidate, Plot plot, BonusDef bonus) =>
        !Connected(plot, bonus) && candidate.BonusEffects.GetValueOrDefault(bonus.Id)?.Connects == true;

    private bool Connected(Plot plot, BonusDef bonus) => plot.ActiveImprovement is { } existingId
        && ctx.Sim.Content.Get<ImprovementDef>(existingId).BonusEffects.GetValueOrDefault(bonus.Id)?.Connects == true;

    private BonusDef? VisibleBonus(Plot plot)
    {
        if (plot.Bonus is not { } id) return null;
        var bonus = ctx.Sim.Content.Get<BonusDef>(id);
        return bonus.RevealTech is { } tech && !ctx.Team.Techs.Contains(tech) ? null : bonus;
    }

    private HashSet<TileId> RoadTiles()
    {
        if (_roads is not null) return _roads;
        _roads = new();
        foreach (var city in ctx.Cities.Skip(1)) AddLine(city.Position, NearestOther(city)?.Position);
        foreach (var tile in ctx.Grid.Tiles.Where(t => ConnectsResource(ctx.Sim.State.Plots[t.Value])))
            AddLine(ctx.Grid.HexOf(tile), ctx.NearestCity(ctx.Grid.HexOf(tile))?.Position);
        return _roads;
    }

    private City? NearestOther(City city) => ctx.Cities.Where(c => c.Id != city.Id)
        .MinBy(c => (ctx.Grid.Distance(c.Position, city.Position), c.Id));

    private bool ConnectsResource(Plot plot)
    {
        if (plot.Owner != ctx.PlayerId || plot.ActiveRoute is not null || plot.Improvement is not { } id) return false;
        var bonus = VisibleBonus(plot);
        return bonus is not null && ctx.Sim.Content.Get<ImprovementDef>(id).BonusEffects.GetValueOrDefault(bonus.Id)?.Connects == true;
    }

    private bool RoadPlot(TileId tile)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        if (plot.Owner is { } owner && owner != ctx.PlayerId) return false;
        if (!plot.Revealed.Contains(ctx.Team.Id) || ctx.Sim.State.CityAt(ctx.Grid.HexOf(tile)) is not null) return false;
        var terrain = ctx.Sim.Content.Get<TerrainDef>(plot.Terrain);
        return !terrain.IsWater && !terrain.Impassable && plot.Kind != PlotKind.Peak;
    }

    private void AddLine(Hex from, Hex? to)
    {
        if (to is not { } end) return;
        foreach (var hex in HexLine.Between(ctx.Grid, from, end))
        {
            if (!ctx.Grid.TryTile(hex, out var tile)) continue;
            if (RoadPlot(tile) && CanBuildRouteHere(tile)) _roads!.Add(tile);
        }
    }

    private bool CanBuildRouteHere(TileId tile)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        if (plot.Route is not { } existing || (plot.Disrepair & PlotDisrepair.Route) != 0) return true;
        if (HasUnimprovedWorkedLandTile()) return false;
        int currentValue = ctx.Sim.Content.Get<RouteDef>(existing).Value;
        return ctx.UnitsWithRole(UnitRole.Worker).Any(worker => AvailableBuilds(worker).Any(build =>
            build.RouteType is { } route && ctx.Sim.Content.Get<RouteDef>(route).Value > currentValue));
    }

    // Route upgrades wait for work only on tiles a worker can improve; water and blocked land are not blockers.
    private bool HasUnimprovedWorkedLandTile() => ctx.Cities.SelectMany(city => city.Worked)
        .Where(Workable)
        .Any(tile => ctx.Sim.State.Plots[tile.Value].Improvement is null);
}
