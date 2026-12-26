using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

public sealed class WorkerOrder
{
    public string? Build { get; set; }
    public TileId Tile { get; set; }
}

internal sealed class WorkerBuildService(IWaterService water) : IWorkerBuildService, IPlayerTurnSystem
{
    private readonly BuildEligibility _eligibility = new(water);
    private readonly PlotYieldService _yields = new(water);
    public string Id => "world:workers";
    public int Order => TurnPhase.Units;
    /// <summary>A worker's turn adds build progress, spends the worker's moves and drops an order it can no longer
    /// follow: plot work, units and worker orders. A build that completes widens first, since it changes the plot.</summary>
    public IReadOnlyList<string>? WriteDomains => WorldStateDomains.WorkerTurnWrites;
    public string? Validate(Simulation sim, int player, int unit, string build) => _eligibility.Validate(sim, player, unit, build);
    public string? ValidateCancel(Simulation sim, int player, int unitId)
    {
        var unit = sim.State.FindUnit(unitId);
        if (unit is null || unit.Owner != player) return "Worker is not owned by this player";
        if (!IsWorking(sim, unitId)) return "Worker is not building";
        return null;
    }
    public string? ValidateAt(Simulation sim, int player, int unit, TileId tile, string build) =>
        _eligibility.ValidateAt(sim, player, unit, tile, build);
    public string? ValidatePlot(Simulation sim, int player, TileId tile, string build) =>
        _eligibility.ValidatePlot(sim, player, tile, build);
    public string? ValidateWorker(Simulation sim, int player, int unit, TileId tile, string build) =>
        _eligibility.ValidateWorker(sim, player, unit, tile, build);
    public string? ValidateUnmanned(Simulation sim, int player, TileId tile, string build) =>
        _eligibility.ValidateUnmanned(sim, player, tile, build);
    public void Lay(Simulation sim, TileId tile, string build)
    {
        var made = Projected(sim, tile, build);
        var plot = sim.State.Plots[tile.Value];
        (plot.Feature, plot.Improvement, plot.Route, plot.Disrepair) = (made.Feature, made.Improvement, made.Route, made.Disrepair);
        plot.ImprovementTurns = 0;
    }
    public WorkerBuildPreview Preview(Simulation sim, int player, int unit, TileId tile, string build)
    {
        var error = _eligibility.ValidateAt(sim, player, unit, tile, build);
        return error is not null ? new(error, default, 0) : PreviewAllowed(sim, player, tile, build);
    }
    public WorkerBuildPreview PreviewAllowed(Simulation sim, int player, TileId tile, string build)
    {
        var proposed = Projected(sim, tile, build);
        var yields = _yields.CalculatePlot(sim, player, tile, proposed).Yields;
        return new(null, yields, RequiredWork(sim, tile, build));
    }
    /// <summary>Projected yields and whether the build clears the plot's feature, without computing work time.</summary>
    internal YieldVector PreviewYields(Simulation sim, int player, TileId tile, string build, out bool clearsFeature)
    {
        var plot = sim.State.Plots[tile.Value];
        var proposed = Projected(sim, tile, build);
        clearsFeature = plot.Feature is not null && proposed.Feature is null;
        return _yields.CalculatePlot(sim, player, tile, proposed).Yields;
    }
    public Plot Projected(Simulation sim, TileId tile, string buildId)
    {
        var plot = sim.State.Plots[tile.Value];
        var build = sim.Content.Get<S.BuildDef>(buildId);
        bool remove = plot.Feature is { } feature && build.FeatureEffects.GetValueOrDefault(feature)?.Remove == true;
        string? improvement = build.Dismantles == PlotPart.Improvement
            ? plot.Improvement is { } standing ? sim.Content.Get<S.ImprovementDef>(standing).ImprovementPillage : null
            : build.ImprovementType ?? plot.Improvement;
        string? route = build.Dismantles == PlotPart.Route ? null : build.RouteType ?? plot.Route;
        // What the build lays, replaces or repairs is sound; what it leaves keeps its disrepair.
        var renewed = (build.ImprovementType is not null || build.Dismantles == PlotPart.Improvement ? PlotDisrepair.Improvement : PlotDisrepair.None)
            | (build.RouteType is null ? PlotDisrepair.None : PlotDisrepair.Route)
            | (build.Repairs is { } repaired ? repaired.Disrepair() : PlotDisrepair.None);
        return new Plot
        {
            Terrain = build.TerrainChange ?? plot.Terrain, Kind = plot.Kind, Height = plot.Height, IsLake = plot.IsLake,
            RiverEdges = plot.RiverEdges, Bonus = plot.Bonus, Owner = plot.Owner, AreaId = plot.AreaId,
            Improvement = improvement, Route = route,
            Feature = build.FeatureChange ?? (remove ? null : plot.Feature),
            Disrepair = plot.Disrepair & ~renewed,
        };
    }
    public bool IsWorking(Simulation sim, int unitId)
    {
        var unit = sim.State.FindUnit(unitId);
        var order = unit?.Extensions.TryGet<WorkerOrder>(sim.Content);
        if (unit is null || order?.Build is not { } build) return false;
        return sim.State.Grid.TileAt(unit.Position) == order.Tile
            && _eligibility.Validate(sim, unit.Owner, unit.Id, build, continuing: true) is null;
    }
    public void Start(Simulation sim, int player, int unitId, string buildId)
    {
        var unit = sim.State.UnitById(unitId);
        var build = sim.Content.Get<S.BuildDef>(buildId);
        sim.State.PlayerById(player).Treasury -= build.Cost;
        if (unit.Extensions.TryGet<MilitaryUnitState>(sim.Content) is { Activity: not UnitActivity.Awake } state)
        {
            sim.WidenWriteWindow();
            state.BreakActivity();
        }
        unit.Extensions.Set(sim.Content, new WorkerOrder { Build = buildId, Tile = sim.State.Grid.TileAt(unit.Position) });
    }
    public void Cancel(Simulation sim, int player, int unitId)
    {
        var unit = sim.State.FindUnit(unitId);
        if (unit is null || unit.Owner != player) return;
        var order = unit.Extensions.TryGet<WorkerOrder>(sim.Content);
        if (order is { Build: not null }) order.Build = null;
    }
    public int RequiredWork(Simulation sim, TileId tile, string buildId)
    {
        var build = sim.Content.Get<S.BuildDef>(buildId);
        var plot = sim.State.Plots[tile.Value];
        long time = build.Time;
        if (plot.Feature is { } f) time += build.FeatureEffects.GetValueOrDefault(f)?.Time ?? 0;
        if (plot.Kind == PlotKind.Peak)
            time = time * Math.Max(0, 100 + Raw(sim, "PEAK_BUILD_TIME_MODIFIER", 100)) / 100;
        if (build.RouteType is { } route && plot.Route is { } existingRoute
            && Raw(sim, "ROUTES_UPGRADE", 1) != 0
            && sim.Content.Get<S.RouteDef>(route).Value > sim.Content.Get<S.RouteDef>(existingRoute).Value)
        {
            var existingBuild = sim.Content.Get<S.BuildDef>().All.FirstOrDefault(b => b.RouteType == existingRoute);
            if (existingBuild is not null) time = Math.Max(1, time - existingBuild.Time);
        }
        time = time * Math.Max(0, 100 + sim.Content.Get<S.TerrainDef>(plot.Terrain).BuildModifier) / 100;
        time = time * sim.Content.Get<S.GameSpeedDef>(sim.Settings.GameSpeed).BuildPercent / 100;
        time = time * sim.Content.Get<S.EraDef>(sim.Settings.StartingEra).BuildPercent / 100;
        return checked((int)Math.Max(1, time));
    }
    private static int Raw(Simulation sim, string key, int fallback) =>
        sim.Content.Get<S.RuleConstantsDef>().All.Single().Int(key, fallback);
    public void Run(Simulation sim, int player)
    {
        List<Unit>? workers = null;
        bool sorted = true;
        int prevId = int.MinValue;
        var units = sim.State.Units;
        for (int i = 0; i < units.Count; i++)
        {
            var u = units[i];
            if (u.Owner != player) continue;
            if (u.Extensions.TryGet<WorkerOrder>(sim.Content)?.Build is null) continue;
            if (u.Id < prevId) sorted = false;
            prevId = u.Id;
            (workers ??= []).Add(u);
        }
        if (workers is null) return;
        if (!sorted) workers.Sort(static (a, b) => a.Id.CompareTo(b.Id));
        for (int i = 0; i < workers.Count; i++) Work(sim, workers[i]);
    }
    private void Work(Simulation sim, Unit unit)
    {
        var order = unit.Extensions.TryGet<WorkerOrder>(sim.Content);
        if (order?.Build is not { } id) return;
        if (sim.State.Grid.TileAt(unit.Position) != order.Tile || _eligibility.Validate(sim, unit.Owner, unit.Id, id, continuing: true) is not null)
        { order.Build = null; return; }
        var plot = sim.State.Plots[order.Tile.Value];
        plot.BuildProgress[id] = plot.BuildProgress.GetValueOrDefault(id) + WorkRate(sim, unit);
        unit.MovesLeft = 0;
        if (plot.BuildProgress[id] < RequiredWork(sim, order.Tile, id)) return;
        Complete(sim, unit, order.Tile, sim.Content.Get<S.BuildDef>(id));
        plot.BuildProgress.Remove(id);
        order.Build = null;
    }
    private static int WorkRate(Simulation sim, Unit unit)
    {
        int modifier = sim.TeamOf(unit.Owner).Techs.Sum(t => sim.Content.Get<S.TechDef>(t).WorkerSpeedModifier);
        modifier += (int)ModifierSink.Collect(new(sim, ModifierScope.Player, unit.Owner)).Total("world:worker_speed_percent");
        if (sim.State.PlayerById(unit.Owner).Ai is not null) modifier += sim.Content.Get<S.HandicapDef>(sim.Settings.Handicap).AiWorkRateModifier;
        return Math.Max(0, sim.Content.Get<S.UnitDef>(unit.Type).WorkRate * (100 + modifier) / 100);
    }
    private static void Complete(Simulation sim, Unit worker, TileId tile, S.BuildDef build)
    {
        // A finished build changes the plot (its feature, improvement, route or terrain), the worker and sight.
        sim.WidenWriteWindow();
        var plot = sim.State.Plots[tile.Value];
        if (plot.Feature is { } feature && build.FeatureEffects.TryGetValue(feature, out var effect) && effect.Remove)
        {
            plot.Feature = null;
            bool gainsProduction = sim.Content.Requirements.Passes(effect.Requirements, new(sim, worker.Owner, Plot: tile, Unit: worker));
            FeatureProduction(sim, worker.Owner, tile, gainsProduction ? effect.Production : 0);
        }
        if (build.Dismantles is { } part)
        {
            var removal = sim.Rules().PlotClearance.Remove(sim, tile, part);
            sim.Events.Publish(new PlotDismantled(worker.Id, worker.Owner, tile, removal.Improvement, removal.Replacement, removal.Route));
        }
        if (build.Repairs is { } repaired)
        {
            plot.Disrepair &= ~repaired.Disrepair();
            sim.Events.Publish(new PlotRepaired(worker.Id, worker.Owner, tile, repaired));
        }
        if (build.ImprovementType is { } improvement) { plot.Improvement = improvement; plot.ImprovementTurns = 0; }
        if (build.RouteType is { } route) plot.Route = route;
        if (build.TerrainChange is { } terrain)
        {
            bool reshapes = Geography.ChangesAreas(sim.Content, plot.Terrain, terrain);
            plot.Terrain = terrain;
            if (reshapes) Geography.AssignAreas(sim.State.Grid, sim.State.Plots, sim.Content);
        }
        if (build.FeatureChange is { } newFeature) plot.Feature = newFeature;
        if (build.Kill) sim.State.RemoveUnit(worker.Id);
        sim.Rules().Visibility.Recompute(sim);
    }
    private static void FeatureProduction(Simulation sim, int player, TileId tile, int production)
    {
        if (production <= 0) return;
        var city = sim.State.Cities.Where(c => c.Owner == player)
            .OrderBy(c => sim.State.Grid.Distance(tile, sim.State.Grid.TileAt(c.Position))).ThenBy(c => c.Id).FirstOrDefault();
        production = production * sim.Content.Get<S.GameSpeedDef>(sim.Settings.GameSpeed).FeatureProductionPercent / 100;
        int techModifier = sim.TeamOf(player).Techs.Sum(t => sim.Content.Get<S.TechDef>(t).FeatureProductionModifier);
        production = production * Math.Max(0, 100 + techModifier) / 100;
        sim.Events.Publish(new FeatureProduction(player, tile, city?.Id, production));
    }
}

internal sealed class ImprovementTurnSystem : ITurnSystem
{
    public string Id => "world:improvements";
    public int Order => TurnPhase.Map;
    /// <summary>Improvements grow toward their upgrades: plot work. A feature that grows or disappears, a resource found
    /// or exhausted and an upgrade that completes change the plot itself, and each widens first.</summary>
    public IReadOnlyList<string>? WriteDomains => WorldStateDomains.PlotWorkOnly;
    public void Run(Simulation sim)
    {
        // Bit 1 = worked, bit 2 = productive worked (not in disorder), bit 4 = city center.
        var tileWork = new byte[sim.State.Plots.Length];
        foreach (var city in sim.State.Cities)
        {
            byte mask = GovernmentStatus.IsDisorder(sim, city) ? (byte)1 : (byte)3;
            int center = sim.State.Grid.TileAt(city.Position).Value;
            tileWork[center] |= (byte)(mask | 4);
            foreach (var w in city.Worked) tileWork[w.Value] |= mask;
        }
        var features = new FeatureTurnRules(sim, tileWork);
        var resources = new ResourceTurnRules(sim);
        for (int i = 0; i < tileWork.Length; i++)
        {
            var tile = new TileId(i);
            byte flags = tileWork[i];
            features.Advance(tile, flags);
            bool productive = (flags & 2) != 0;
            resources.Advance(tile, productive);
            Upgrade(sim, tile, assigned: (flags & 1) != 0, productive);
        }
    }
    private static void Upgrade(Simulation sim, TileId tile, bool assigned, bool productive)
    {
        // Outside-border targets can grow without assignment, never through a disordered assignment.
        if (assigned && !productive) return;
        var plot = sim.State.Plots[tile.Value];
        if (plot.ActiveImprovement is not { } id || plot.Owner is null) return;
        var improvement = sim.Content.Get<S.ImprovementDef>(id);
        if (improvement.ImprovementUpgrade is not { } next) return;
        var target = sim.Content.Get<S.ImprovementDef>(next);
        if (target.PrereqTech is { } tech && !sim.KnowsTech(plot.Owner.Value, tech)) return;
        if (!productive && !target.OutsideBorders) return;
        AdvanceUpgrade(sim, plot, improvement, next);
    }
    private static void AdvanceUpgrade(Simulation sim, Plot plot, S.ImprovementDef improvement, string next)
    {
        int time = improvement.UpgradeTime * sim.Content.Get<S.GameSpeedDef>(sim.Settings.GameSpeed).ImprovementPercent / 100;
        time = time * sim.Content.Get<S.EraDef>(sim.Settings.StartingEra).ImprovementPercent / 100;
        int modifier = (int)ModifierSink.Collect(new(sim, ModifierScope.Player, plot.Owner!.Value)).Total("world:improvement_upgrade_percent");
        time = time * 100 / Math.Max(1, 100 + modifier);
        plot.ImprovementTurns++;
        if (plot.ImprovementTurns < Math.Max(1, time)) return;
        sim.WidenWriteWindow();
        plot.Improvement = next;
        plot.ImprovementTurns = 0;
    }
}
