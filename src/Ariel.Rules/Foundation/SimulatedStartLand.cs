using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Rules.Cities;
using Ariel.Rules.World;

namespace Ariel.Rules.Foundation;

/// <summary>Improves the land of a simulated start. It names no improvement: it chooses among the builds of whatever
/// content is loaded by the yields each would give on the tile, so a mod that replaces them needs no list of its own.
/// Cities take one tile each in turn, so none takes all the shared land.</summary>
internal static class SimulatedStartLand
{
    private enum Kind { Food, Production, Settlement }

    private readonly record struct Choice(TileId Tile, string Build, bool Clears, bool CarriesIrrigation, YieldVector After);

    private readonly record struct BuildEntry(string Id, BuildDef Build, ImprovementDef Improvement, bool IsHead);

    /// <summary>How far one city has come: the size being provided for, the largest that has held, and what it has laid.</summary>
    private sealed class Plan(City city, IReadOnlyList<TileId> workArea)
    {
        internal City City { get; } = city;
        internal IReadOnlyList<TileId> WorkArea { get; } = workArea;
        internal Plan[] Overlapping { get; set; } = [];
        internal int Ceiling { get; } = city.Population;
        internal int Size = 1, Held, Production, Settlements;
        internal bool Done, Dirty;
        internal int Laid;
    }

    /// <summary>Grow each city from size one toward its own size, which is the ceiling: lay food until a size holds, fill
    /// out to one tile a citizen, then try the next. A city is left at the largest size that held.</summary>
    internal static void Improve(Simulation sim, EraDef era, IReadOnlyList<City> cities, IReadOnlyList<string> production)
    {
        var allBuilds = Builds(sim.Content, SettlementHeads(sim.Content));
        var playerBuilds = new Dictionary<int, BuildEntry[]>();
        // What can be built on a tile changes only when it or an irrigation-carrying neighbour is built on.
        var tiles = new Dictionary<int, Choice?[]>();
        var cityWork = sim.Rules().CityWork;
        var plans = new Plan[cities.Count];
        var plansByOwner = new Dictionary<int, List<Plan>>();
        for (int i = 0; i < cities.Count; i++)
        {
            var city = cities[i];
            var plan = new Plan(city, cityWork.WorkArea(sim, city.Id));
            plans[i] = plan;
            if (!plansByOwner.TryGetValue(city.Owner, out var own)) plansByOwner[city.Owner] = own = new();
            own.Add(plan);
            Resize(sim, city, 1);
        }
        foreach (var own in plansByOwner.Values)
            for (int i = 0; i < own.Count; i++)
            {
                var tileA = sim.State.Grid.TileAt(own[i].City.Position);
                var overlaps = new List<Plan>();
                for (int j = 0; j < own.Count; j++)
                    if (i != j && sim.State.Grid.Distance(tileA, sim.State.Grid.TileAt(own[j].City.Position)) <= 6)
                        overlaps.Add(own[j]);
                own[i].Overlapping = overlaps.ToArray();
            }
        bool cleared = false;
        while (plans.Any(p => !p.Done))
            foreach (var plan in plans)
                if (!plan.Done)
                {
                    if (!playerBuilds.TryGetValue(plan.City.Owner, out var builds))
                        playerBuilds[plan.City.Owner] = builds = FilterBuilds(sim, plan.City.Owner, allBuilds);
                    cleared |= Step(sim, era, plan, builds, tiles, production);
                }
        if (cleared) sim.Rules().Visibility.Recompute(sim);
    }

    private static BuildEntry[] FilterBuilds(Simulation sim, int player, BuildEntry[] all)
    {
        var filtered = new List<BuildEntry>(all.Length);
        foreach (var entry in all)
        {
            if (entry.Build.ObsoleteTech is { } obs && sim.KnowsTech(player, obs)) continue;
            if (entry.Improvement.PrereqTech is { } req && !sim.KnowsTech(player, req)) continue;
            filtered.Add(entry);
        }
        return filtered.ToArray();
    }

    /// <summary>Lay at most one improvement for the city, or finish it. Returns whether ground was cleared.</summary>
    private static bool Step(Simulation sim, EraDef era, Plan plan, BuildEntry[] builds,
        Dictionary<int, Choice?[]> tiles, IReadOnlyList<string> production)
    {
        var city = plan.City;
        while (true)
        {
            if (plan.Dirty || city.Population != plan.Size)
            {
                Resize(sim, city, plan.Size);
                foreach (var other in plan.Overlapping) other.Dirty = true;
                plan.Dirty = false;
            }
            bool holds = SimulatedStartSizes.Holds(sim, city, out bool angry);
            if (holds && plan.Laid >= plan.Size)
            {
                plan.Held = plan.Size;
                if (plan.Size >= plan.Ceiling) break;
                plan.Size++;
                continue;
            }
            // Anger is not cured by food. A settlement comes first, then production and settlements in turn.
            Kind[] wanted = !holds
                ? angry ? [] : [Kind.Food]
                : plan.Settlements <= plan.Production
                    ? [Kind.Settlement, Kind.Production, Kind.Food] : [Kind.Production, Kind.Settlement, Kind.Food];
            if (Pick(sim, plan, builds, tiles, wanted) is not var (kind, choice))
            {
                if (!holds && plan.Held == 0 && SimulatedStartSizes.Fallback(sim, city, production))
                {
                    plan.Dirty = true;
                    continue;
                }
                if (!holds) break;
                plan.Laid = plan.Size;
                continue;
            }
            sim.Rules().WorkerBuilds.Lay(sim, choice.Tile, choice.Build);
            tiles.Remove(choice.Tile.Value);
            if (choice.CarriesIrrigation)
                foreach (var next in sim.State.Grid.Range(choice.Tile, 1)) tiles.Remove(next.Value);
            if (kind == Kind.Settlement) { Grow(sim, city.Owner, choice.Tile, era.SimulatedStartSettlementGrowth); plan.Settlements++; }
            if (kind == Kind.Production) plan.Production++;
            plan.Laid++;
            plan.Dirty = true;
            foreach (var other in plan.Overlapping) other.Dirty = true;
            return choice.Clears;
        }
        int finalSize = Math.Max(1, plan.Held);
        if (plan.Dirty || city.Population != finalSize)
        {
            Resize(sim, city, finalSize);
            foreach (var other in plan.Overlapping) other.Dirty = true;
            plan.Dirty = false;
        }
        plan.Done = true;
        return false;
    }

    private static void Resize(Simulation sim, City city, int population)
    {
        sim.Rules().CityCommands.Resize(sim, city, population);
        sim.Rules().CityWork.Assign(sim, city.Id);
    }

    /// <summary>Every build that lays an improvement and changes nothing else about the ground, and that some worker in
    /// the loaded content can perform.</summary>
    private static BuildEntry[] Builds(ContentDb content, HashSet<string> heads)
    {
        var performed = content.Get<UnitDef>().All.Where(u => u.WorkRate > 0)
            .SelectMany(u => u.Builds.Where(b => b.Value).Select(b => b.Key)).ToHashSet(StringComparer.Ordinal);
        return content.Get<BuildDef>().All
            .Where(b => b.ImprovementType is not null && b.TerrainChange is null && b.FeatureChange is null
                && b.Dismantles is null && !b.Kill && performed.Contains(b.Id))
            .OrderBy(b => b.Id, StringComparer.Ordinal)
            .Select(b =>
            {
                var improvement = content.Get<ImprovementDef>(b.ImprovementType!);
                return new BuildEntry(b.Id, b, improvement, heads.Contains(improvement.Id));
            })
            .ToArray();
    }

    /// <summary>The improvements that start a settlement line: nothing upgrades into them, they upgrade, and what they
    /// give of themselves is commerce alone. A cottage is one; a farm or mine that upgrades is not.</summary>
    private static HashSet<string> SettlementHeads(ContentDb content)
    {
        var improvements = content.Get<ImprovementDef>().All.ToArray();
        var grown = improvements.Select(i => i.ImprovementUpgrade).ToHashSet(StringComparer.Ordinal);
        return improvements.Where(i => i.ImprovementUpgrade is not null && !grown.Contains(i.Id)
                && i.YieldChanges.Food <= 0 && i.IrrigatedYieldChange.Food <= 0 && i.YieldChanges.Production <= 0
                && i.YieldChanges.Commerce > 0)
            .Select(i => i.Id).ToHashSet(StringComparer.Ordinal);
    }

    /// <summary>The best build of the first wanted kind the city has room for. Improved tiles are left alone.</summary>
    private static (Kind, Choice)? Pick(Simulation sim, Plan plan, BuildEntry[] builds,
        Dictionary<int, Choice?[]> tiles, Kind[] wanted)
    {
        if (wanted.Length == 0) return null;
        var city = plan.City;
        return CityReadScope.Run(sim, _ =>
        {
            var best = new Choice?[3];
            var area = plan.WorkArea;
            for (int i = 0; i < area.Count; i++)
            {
                var tile = area[i];
                var plot = sim.State.Plots[tile.Value];
                if (plot.Owner != city.Owner || plot.Improvement is not null
                    || sim.State.CityAtTile(tile) is not null) continue;
                if (!tiles.TryGetValue(tile.Value, out var here))
                    tiles[tile.Value] = here = On(sim, city.Owner, tile, builds);
                for (int k = 0; k < best.Length; k++)
                    if (here[k] is { } choice && (best[k] is not { } held || Better(choice, held))) best[k] = choice;
            }
            foreach (var kind in wanted)
                if (best[(int)kind] is { } choice) return ((Kind, Choice)?)(kind, choice);
            return null;
        });
    }

    /// <summary>The tile's best build of each kind. Ground that need not be cleared comes first, then the richest result,
    /// and a resource takes only what <see cref="Works"/> allows.</summary>
    private static Choice?[] On(Simulation sim, int player, TileId tile, BuildEntry[] builds)
    {
        var worker = sim.Rules().WorkerBuilds;
        var workerImpl = worker as WorkerBuildService;
        var plot = sim.State.Plots[tile.Value];
        bool isWater = Geography.Water(sim.Content, plot);
        var best = new Choice?[3];
        string? resource = PlotYieldService.RevealedBonus(sim, player, plot)?.Id;
        YieldVector? before = null;
        for (int i = 0; i < builds.Length; i++)
        {
            var entry = builds[i];
            if (entry.Improvement.IsWater != isWater) continue;
            if (resource is not null && !Works(entry.Improvement, resource)) continue;
            if (worker.ValidateUnmanned(sim, player, tile, entry.Id) is not null) continue;
            YieldVector after;
            bool clears;
            if (workerImpl is not null)
                after = workerImpl.PreviewYields(sim, player, tile, entry.Id, out clears);
            else
            {
                after = worker.PreviewAllowed(sim, player, tile, entry.Id).Yields;
                clears = plot.Feature is not null && worker.Projected(sim, tile, entry.Id).Feature is null;
            }
            before ??= sim.Rules().PlotYields.Calculate(sim, player, tile).Yields;
            var gain = before.Value;
            Kind? kind = entry.IsHead ? Kind.Settlement
                : after.Food > gain.Food ? Kind.Food
                : after.Food == gain.Food && after.Production > gain.Production ? Kind.Production : null;
            if (kind is not { } k) continue;
            var choice = new Choice(tile, entry.Id, clears, entry.Improvement.CarriesIrrigation, after);
            if (best[(int)k] is not { } held || Better(choice, held)) best[(int)k] = choice;
        }
        return best;
    }

    /// <summary>Whether an improvement may stand on a resource: one that works the resource and also stands on open
    /// ground or hills without it, as a farm or a mine does. One made for resources alone is left for the nation to build.</summary>
    private static bool Works(ImprovementDef improvement, string resource) =>
        improvement.BonusEffects.ContainsKey(resource)
        && (improvement.HillsMakesValid || improvement.ValidTerrains.Any(t => t.Value));

    private static bool Better(Choice a, Choice b) =>
        a.Clears != b.Clears ? b.Clears
        : a.After.Food != b.After.Food ? a.After.Food > b.After.Food
        : a.After.Production != b.After.Production ? a.After.Production > b.After.Production
        : a.After.Commerce > b.After.Commerce;

    /// <summary>Step a settlement up its line as play would, as far as the nation knows each stage.</summary>
    private static void Grow(Simulation sim, int player, TileId tile, int steps)
    {
        var plot = sim.State.Plots[tile.Value];
        for (int i = 0; i < steps; i++)
        {
            if (sim.Content.Get<ImprovementDef>(plot.Improvement!).ImprovementUpgrade is not { } next) return;
            if (sim.Content.Get<ImprovementDef>(next).PrereqTech is { } tech && !sim.KnowsTech(player, tech)) return;
            plot.Improvement = next;
        }
    }
}
