using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>CvPlayer::findStartingPlot / foundValue: food, production, coast, fresh water and distance pressure, on a
/// landmass of at least StartMinArea tiles.</summary>
internal sealed class StartingPositions(IWaterService water) : IStartingPositionService
{
    public IReadOnlyList<TileId> Select(Simulation sim, int count)
    {
        using var trace = Ariel.Modding.StartupTrace.Phase("world starting positions");
        var tuning = Geography.Tuning(sim.Content);
        // Selection reads an unchanged map. Reuse each tile's potential across overlapping start ranges.
        var potentials = sim.State.Grid.Tiles.Select(t => TilePotential(sim, t, tuning)).ToArray();
        var areas = sim.State.Plots.GroupBy(p => p.AreaId).ToDictionary(g => g.Key, g => g.Count());
        var candidates = sim.State.Grid.Tiles
            .Where(t => areas[sim.State.Plots[t.Value].AreaId] >= tuning.StartMinArea)
            .Where(t => CanStart(sim, t))
            .Select(t => (Tile: t, Score: Score(sim, t, tuning, potentials)))
            .OrderByDescending(c => c.Score).ThenBy(c => c.Tile.Value).ToArray();
        if (candidates.Length == 0) throw new InvalidOperationException("Map has no habitable starts");

        var tiles = candidates.Select(c => c.Tile).ToArray();
        var homes = Homes(sim, count);
        if (homes.Any(h => h is not null)) return Historical(sim.State.Grid, tiles, homes, tuning.StartSpacing);
        var starts = Separated(sim.State.Grid, tiles, count, tuning.StartSpacing);
        if (starts is not null) return starts;
        throw new InvalidOperationException("Map cannot supply fair separated starts for this player count; use a larger world or another seed");
    }

    /// <summary>Each player's homeland on this map, by player id, where the map generator starts peoples where they come
    /// from (<see cref="IMapGenerator.Homeland"/>); null for every other player.</summary>
    private static TileId?[] Homes(Simulation sim, int count)
    {
        var homes = new TileId?[count];
        if (!sim.Content.MapGenerators.TryGet(sim.Settings.MapGenerator, out var generator)) return homes;
        var options = new Ariel.Content.MapOptionValues(sim.Settings.MapOptions);
        foreach (var player in sim.State.Players.Where(p => p.Id < count))
            homes[player.Id] = generator.Homeland(sim.State.Grid, player.Civilization, options);
        return homes;
    }

    /// <summary>Historical starts: each player with a homeland, in player order, takes the best start within
    /// <see cref="HomeReach"/> tiles of it, or else the nearest, at least <see cref="HistoricalSpacingPercent"/> of the usual
    /// spacing from those taken (peoples lived closer than a fair game spaces them: Germany and France, England and
    /// Scotland). The rest take the best starts left at the usual spacing, or at the closer one when the map is too
    /// crowded.</summary>
    private static List<TileId> Historical(HexGrid grid, TileId[] candidates, TileId?[] homes, int spacing)
    {
        var starts = new TileId?[homes.Length];
        int close = Math.Max(3, spacing * HistoricalSpacingPercent / 100);
        for (int player = 0; player < homes.Length; player++)
        {
            if (homes[player] is not { } home) continue;
            var open = candidates.Where(t => starts.All(s => s is not { } taken || grid.Distance(taken, t) >= close)).ToArray();
            // Candidates come best first, so the first within reach is the best there.
            var near = open.Where(t => grid.Distance(home, t) <= HomeReach).Cast<TileId?>().FirstOrDefault();
            starts[player] = near ?? open.OrderBy(t => grid.Distance(home, t)).Cast<TileId?>().FirstOrDefault()
                ?? throw new InvalidOperationException("Map has no start left near a homeland; use a larger world");
        }
        foreach (int gap in new[] { spacing, close })
            for (int player = 0; player < homes.Length; player++)
                if (starts[player] is null)
                    starts[player] = candidates.Where(t => starts.All(s => s is not { } taken || grid.Distance(taken, t) >= gap))
                        .Cast<TileId?>().FirstOrDefault();
        if (starts.Any(s => s is null))
            throw new InvalidOperationException("Map cannot supply separated starts for this player count; use a larger world or another seed");
        return starts.Select(s => s!.Value).ToList();
    }

    /// <summary>How far from its homeland, in tiles, a historical start looks for the best land before settling for the
    /// nearest.</summary>
    private const int HomeReach = 2;
    /// <summary>How close, in percent of the usual start spacing, historical starts may stand.</summary>
    private const int HistoricalSpacingPercent = 40;
    private static List<TileId>? Separated(HexGrid grid, IEnumerable<TileId> candidates, int count, int spacing)
    {
        var starts = new List<TileId>();
        foreach (var tile in candidates)
        {
            if (starts.Any(t => grid.Distance(t, tile) < spacing)) continue;
            starts.Add(tile);
            if (starts.Count == count) return starts;
        }
        return null;
    }

    // CvGame::normalizeStartingPlots: improve weak starts without changing land shape or existing bonuses.
    public void Normalize(Simulation sim, IReadOnlyList<TileId> starts)
    {
        using var trace = Ariel.Modding.StartupTrace.Phase("world normalize starts");
        var tuning = Geography.Tuning(sim.Content);
        int minimum = starts.Max(t => Score(sim, t, tuning)) * tuning.StartQualityPercent / 100;
        bool opened = false;
        foreach (var start in starts)
        {
            NormalizeStart(sim, start, minimum, tuning);
            opened |= CliffRules.EnsureAccess(sim.State, sim.Content, start);
        }
        // Opening a start can take away the raise that joined two cliffs into one mass, leaving them too close.
        if (opened) CliffGenerator.Tidy(sim.State, sim.Content);
    }
    private void NormalizeStart(Simulation sim, TileId center, int minimum, S.HexOverridesDef tuning)
    {
        foreach (var tile in sim.State.Grid.Range(center, tuning.StartRadius)
            .OrderBy(t => TilePotential(sim, t, tuning)).ThenBy(t => t.Value))
        {
            if (Score(sim, center, tuning) >= minimum) return;
            var plot = sim.State.Plots[tile.Value];
            if (Geography.Water(sim.Content, plot) || plot.Kind == PlotKind.Peak || plot.Bonus is not null) continue;
            plot.Terrain = "world:grass";
            plot.Feature = null;
            var forest = sim.Content.Get<S.FeatureDef>("world:forest");
            if (tile != center && Placement.FeatureValid(sim.State.Grid, sim.State.Plots, sim.Content, tile, forest)) plot.Feature = forest.Id;
        }
    }
    private static bool CanStart(Simulation sim, TileId tile)
    {
        var plot = sim.State.Plots[tile.Value];
        var terrain = sim.Content.Get<S.TerrainDef>(plot.Terrain);
        if (Geography.Water(sim.Content, plot) || Geography.Impassable(sim.Content, plot)) return false;
        if (plot.Feature is { } feature && sim.Content.Get<S.FeatureDef>(feature).NoCity) return false;
        return terrain.CanFoundCity || (terrain.FoundCoast && Geography.Coast(sim.State.Grid, sim.State.Plots, sim.Content, tile))
            || (terrain.FoundFreshWater && sim.Rules().Water.IsFreshWater(sim, tile));
    }
    private static int TilePotential(Simulation sim, TileId tile, S.HexOverridesDef tuning)
    {
        var plot = sim.State.Plots[tile.Value];
        if (Geography.Impassable(sim.Content, plot)) return 0;
        var potential = sim.Content.Get<S.TerrainDef>(plot.Terrain).Yields;
        if (plot.Feature is { } feature) potential += sim.Content.Get<S.FeatureDef>(feature).YieldChanges;
        if (plot.Kind == PlotKind.Hills) potential += new Ariel.Content.YieldVector(sim.Content.Get<S.YieldDef>("foundation:yield_food").HillsChange,
            sim.Content.Get<S.YieldDef>("foundation:yield_production").HillsChange, 0);
        return checked((int)(Math.Max(0, potential.Food) * tuning.StartFoodWeight + Math.Max(0, potential.Production) * tuning.StartProductionWeight));
    }
    private int Score(Simulation sim, TileId center, S.HexOverridesDef tuning, int[]? potentials = null)
    {
        int total = 0;
        foreach (var tile in sim.State.Grid.Range(center, tuning.StartOuterRadius))
        {
            int score = potentials is null ? TilePotential(sim, tile, tuning) : potentials[tile.Value];
            total += sim.State.Grid.Distance(center, tile) <= tuning.StartRadius ? score * 2 : score;
        }
        if (Geography.Coast(sim.State.Grid, sim.State.Plots, sim.Content, center)) total += tuning.StartCoastWeight;
        if (water.IsFreshWater(sim, center)) total += tuning.StartFreshWaterWeight;
        return total;
    }
}
