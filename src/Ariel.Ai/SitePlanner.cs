using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>A scored city location.</summary>
internal sealed record Site(TileId Tile, int Score, int Area);

/// <summary>Scores city sites on the hex radius-2/3 neighborhood and decides when more cities are wanted.</summary>
internal sealed class SitePlanner
{
    private const int MinSiteScore = 100, SearchRadius = 9, ParallelPlots = 256, ParallelSites = 8;
    private readonly AiContext ctx;
    private readonly object _gate = new();
    private Segment? _segment;
    /// <summary>Whether the whole map is known, as to a survey before a game, rather than only what the player's team has
    /// revealed. A survey also keeps to the land around the player's cities.</summary>
    private readonly bool _surveying;

    /// <summary>Each plot's distance to the player's nearest city and to the nearest rival city its team has seen: only
    /// scoring a candidate reads them, so a segment without candidates never floods the map for them.</summary>
    private sealed record Distances(int[] NearestCity, int[] NearestRival);

    private sealed class Segment
    {
        public readonly int Revision;
        public readonly HashSet<int> OwnAreas;
        public readonly Lazy<int[]> TileValue;
        public readonly Lazy<bool[]> Claimed;
        /// <summary>Plots too near a city to found on.</summary>
        public readonly Lazy<bool[]> Excluded;
        public readonly Lazy<Distances> Distances;
        public readonly Lazy<IReadOnlyList<Site>> Sites;
        public readonly Lazy<IReadOnlyList<Site>> Distinct;

        public Segment(SitePlanner planner)
        {
            Revision = planner.ctx.Revision;
            OwnAreas = planner.ctx.Cities.Select(c => planner.ctx.Sim.State.PlotAt(c.Position).AreaId).ToHashSet();
            TileValue = new(() => planner._surveying ? FilledUncomputed(planner.ctx.Sim.State.Plots.Length) : BuildTileValues(planner.ctx));
            Claimed = new(() => BuildClaimed(planner.ctx));
            Excluded = new(planner.BuildExcluded);
            Distances = new(planner.BuildDistances);
            Sites = new(() => planner.FindSites(this));
            Distinct = new(() => planner.PickDistinctSites(Sites.Value));
        }
    }

    public SitePlanner(AiContext context) : this(context, surveying: false) { }

    public SitePlanner(AiContext context, bool surveying)
    {
        ctx = context;
        _surveying = surveying;
    }

    private bool Known(TileId tile) => _surveying || ctx.Sim.State.Plots[tile.Value].Revealed.Contains(ctx.Team.Id);

    /// <summary>The highest-scoring of the candidates, whatever its score; ties go to the lower tile.</summary>
    public Site? Best(IEnumerable<TileId> candidates)
    {
        var list = candidates as IReadOnlyList<TileId> ?? candidates.ToArray();
        if (list.Count == 0) return null;
        var segment = Current;
        if (_surveying) PopulateTileValues(segment.TileValue.Value, list);
        return list.Select(t => Score(t, segment)).OrderByDescending(s => s.Score).ThenBy(s => s.Tile.Value).FirstOrDefault();
    }

    private Segment Current
    {
        get
        {
            lock (_gate)
            {
                // This planner survives founding and the following city-production pass.
                if (_segment is null || _segment.Revision != ctx.Revision) _segment = new(this);
                return _segment;
            }
        }
    }

    public IReadOnlyList<Site> Sites => Current.Sites.Value;
    private int MinRange => ctx.Sim.Content.Get<RuleConstantsDef>().All.Single().Values.MinCityRange;

    public bool WantsMoreCities(int settlersInFlight, int queued)
    {
        int pending = settlersInFlight + queued;
        if (ctx.Cities.Count <= 1 && !EstablishedCapital()) return false;
        int expansionBonus = ctx.Personality.Expansion >= 70 ? 2 : 0;
        int cap = Math.Min(20, 5 + ctx.Turn / 12 + ctx.Weight("growth") / 10 + expansionBonus);
        // Late in a full map's game the site table answers "no site" in nearly every segment, and it answers more cheaply
        // than the player economy: ask it before the economy. Each part only reads.
        if (pending >= 2 || ctx.Cities.Count + pending >= cap || !TreasuryAllowsExpansion()) return false;
        return DistinctSites().Count > pending && EconomyAllowsExpansion();
    }

    internal const int CapitalGateTurn = 55, CapitalGatePopulation = 4;

    private bool EstablishedCapital()
    {
        // Do not rush free settlers while the capital cannot support growth or replace its defenders.
        bool worker = ctx.CountUnits(UnitRole.Worker) > 0;
        int soldiers = ctx.CountUnits(UnitRole.Melee);
        if (!worker || soldiers < 2) return false;
        int gateTurn = ctx.Strategy?.Posture == StrategicPosture.Expand ? CapitalGateTurn - 10 : CapitalGateTurn;
        if (ctx.Turn >= gateTurn) return true;
        // A capital that has reached a working size and its happy cap gains little from waiting for the turn gate.
        return ctx.Cities.Count == 1 && ctx.Cities[0] is var capital && capital.Population >= CapitalGatePopulation
            && ctx.HappyMargin(capital) <= 0;
    }

    // The economy gates expansion only after the opening: the treasury must hold the reserve and the balance must not
    // be negative. A game that starts with cities has no opening.
    private bool Opening => ctx.Turn <= 30 && !ctx.Sim.Rules().StartsWithCities(ctx.Sim);

    private bool TreasuryAllowsExpansion() => Opening || ctx.Self.Treasury >= EconomyPlanner.Reserve(ctx.Cities.Count);

    private bool EconomyAllowsExpansion() => Opening
        || ctx.Service<IPlayerEconomyService>().Calculate(ctx.Sim, ctx.PlayerId).NetGold >= 0;

    public Site? FirstSite(Unit settler)
    {
        var here = ctx.Tile(settler.Position);
        var nearby = Sites.Where(s => ctx.Grid.Distance(here, s.Tile) <= 1).ToArray();
        int bestValue = nearby.Select(s => s.Score).DefaultIfEmpty(0).Max();
        return nearby.Where(s => s.Score * 100 >= bestValue * 85)
            .OrderByDescending(s => ctx.Sim.State.Plots[s.Tile.Value].Kind == PlotKind.Hills)
            .ThenByDescending(s => s.Score).ThenBy(s => s.Tile.Value).FirstOrDefault();
    }

    /// <summary>Greedy non-overlapping best sites.</summary>
    internal IReadOnlyList<Site> DistinctSites() => Current.Distinct.Value;

    /// <summary>Revealed overseas sites on landmasses where this player has no city yet.</summary>
    internal IEnumerable<Site> OverseasSites()
    {
        var ownAreas = Current.OwnAreas;
        return DistinctSites().Where(s => !ownAreas.Contains(s.Area));
    }

    internal bool HasOverseasSite() => OverseasSites().Any();

    /// <summary>Whether this player can reach overseas landmasses, either by embarking settlers or via naval transports.</summary>
    internal bool CanColonizeOverseas()
    {
        if (ctx.Cities.Count == 0) return false;
        if (ctx.Sim.Rules().EmbarkRules.Count > 0
            && ctx.Units.Any(u => ctx.Role(u) is UnitRole.Settler or UnitRole.Melee && ctx.CanEmbark(u)))
            return true;
        var ports = ctx.Cities.Where(ctx.Targets.PortAccess).ToList();
        if (ports.Count == 0) return false;
        if (ctx.CountUnits(UnitRole.NavalTransport) > 0) return true;
        foreach (var unit in ctx.Catalog.Units)
            if (ctx.Catalog.Roles.GetValueOrDefault(unit.Id) == UnitRole.NavalTransport
                && (unit.CargoDomain is null or "military:domain_land")
                && ports.Any(p => ctx.CanProduce(p.Id, "cities:unit", unit.Id)))
                return true;
        return false;
    }

    private IReadOnlyList<Site> PickDistinctSites(IReadOnlyList<Site> sites)
    {
        var picked = new List<Site>();
        foreach (var site in sites)
            if (picked.All(p => ctx.Grid.Distance(p.Tile, site.Tile) > MinRange + 1)) picked.Add(site);
        return picked;
    }

    /// <summary>Recheck a retained destination without scoring or ranking all settlement sites.</summary>
    public bool LegalDestination(TileId tile) => AiIntent.OnMap(ctx, tile)
        && ctx.Sim.State.Plots[tile.Value].Revealed.Contains(ctx.Team.Id) && CanFound(tile)
        && ctx.Sim.State.Cities.All(c => ctx.Grid.Distance(ctx.Tile(c.Position), tile)
            > MinRange + (c.Owner == ctx.PlayerId ? 1 : 2));

    public bool CanFound(TileId tile)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        var terrain = ctx.Sim.Content.Get<TerrainDef>(plot.Terrain);
        if (ForbiddenPlot(plot, terrain)) return false;
        if (terrain.CanFoundCity) return true;
        if (terrain.FoundCoast && IsCoastal(tile)) return true;
        return terrain.FoundFreshWater && ctx.Service<IWaterService>().IsFreshWater(ctx.Sim, tile);
    }

    private bool ForbiddenPlot(Plot plot, TerrainDef terrain)
    {
        if (terrain.IsWater || terrain.Impassable || plot.Kind == PlotKind.Peak) return true;
        if (plot.Feature is { } f && ctx.Sim.Content.Get<FeatureDef>(f).NoCity) return true;
        return plot.Owner is { } owner && owner != ctx.PlayerId;
    }

    private bool IsCoastal(TileId tile) => ctx.Grid.Neighbors(tile).Any(n =>
        ctx.Sim.Content.Get<TerrainDef>(ctx.Sim.State.Plots[n.Value].Terrain).IsWater && !ctx.Sim.State.Plots[n.Value].IsLake);

    private IReadOnlyList<Site> FindSites(Segment segment)
    {
        var candidates = CandidateTiles(segment.Excluded.Value, segment.OwnAreas).ToArray();
        if (candidates.Length == 0) return [];
        // Build the shared tables once before scoring threads read them.
        var tileValues = segment.TileValue.Value;
        if (_surveying) PopulateTileValues(tileValues, candidates);
        _ = segment.Claimed.Value;
        _ = segment.Distances.Value;
        return ParallelScoring.Select(ctx.Sim, candidates, ParallelSites, tile => Score(tile, segment)).Where(s => s.Score >= MinSiteScore)
            .OrderByDescending(s => s.Score).ThenBy(s => s.Tile.Value).ToArray();
    }

    private IEnumerable<TileId> CandidateTiles(bool[] excluded, HashSet<int> ownAreas)
    {
        var seen = new HashSet<TileId>();
        IEnumerable<Hex> anchors = ctx.Cities.Count > 0 ? ctx.Cities.Select(c => c.Position) : ctx.Units.Select(u => u.Position);
        foreach (var anchor in anchors)
            foreach (var tile in ctx.Grid.Range(ctx.Grid.TileAt(anchor), SearchRadius))
                if (seen.Add(tile) && Eligible(tile, excluded)) yield return tile;
        if (_surveying || !CanColonizeOverseas()) yield break;
        foreach (var tile in ctx.Grid.Tiles)
        {
            if (seen.Contains(tile) || !Eligible(tile, excluded)) continue;
            int area = ctx.Sim.State.Plots[tile.Value].AreaId;
            if (ownAreas.Contains(area)) continue;
            if (!HasLandingBeach(tile, area)) continue;
            seen.Add(tile);
            yield return tile;
        }
    }

    private bool HasLandingBeach(TileId site, int area) => ctx.Grid.Range(site, 3)
        .Any(t => ctx.Targets.Land(t) && ctx.Sim.State.Plots[t.Value].AreaId == area && ctx.Targets.BeachWater(t).Any());

    private bool Eligible(TileId tile, bool[] excluded) => !excluded[tile.Value]
        && Known(tile) && CanFound(tile);

    private Site Score(TileId tile, Segment segment)
    {
        int score = 0;
        var values = segment.TileValue.Value;
        var claimed = segment.Claimed.Value;
        foreach (var t in ctx.Grid.Range(tile, 3))
        {
            var plot = ctx.Sim.State.Plots[t.Value];
            if (plot.Owner is { } o && o != ctx.PlayerId) continue;
            int value = values[t.Value];
            int dist = ctx.Grid.Distance(tile, t);
            if (claimed[t.Value]) value /= 3;
            score += dist <= 2 ? value : value / 2;
        }
        var center = ctx.Sim.State.Plots[tile.Value];
        if (IsCoastal(tile)) score += 10;
        if (ctx.Service<IWaterService>().IsFreshWater(ctx.Sim, tile)) score += 12;
        if (center.Kind == PlotKind.Hills) score += 14;
        if (ctx.Sim.State.Plots[tile.Value].Bonus is not null) score -= 6;
        var distances = segment.Distances.Value;
        int nearest = distances.NearestCity[tile.Value];
        score += ContestedValue(distances.NearestRival[tile.Value]);
        bool overseas = segment.OwnAreas.Count > 0 && !segment.OwnAreas.Contains(center.AreaId);
        int distPenalty = overseas
            ? 20 + Math.Min(48, Math.Max(0, nearest - 6) * 4)
            : Math.Max(0, nearest - 6) * 12;
        return new(tile, score - distPenalty, center.AreaId);
    }

    internal const int ContestedRange = 7, ContestedEarlyBonus = 18, ContestedLatePenalty = 12, ContestedLateTurn = 150;

    /// <summary>Land near a rival is worth claiming before the rival takes it, and costly to hold late in the game.</summary>
    public int ContestedValue(int rivalDistance)
    {
        if (rivalDistance > ContestedRange) return 0;
        int closeness = ContestedRange + 1 - rivalDistance;
        return ctx.Turn < ContestedLateTurn
            ? ContestedEarlyBonus * closeness / (ContestedRange + 1)
            : -ContestedLatePenalty * closeness / (ContestedRange + 1);
    }

    private bool[] BuildExcluded()
    {
        var excluded = new bool[ctx.Grid.Count];
        foreach (var city in ctx.Sim.State.Cities)
            foreach (var tile in ctx.Grid.Range(ctx.Tile(city.Position), MinRange + (city.Owner == ctx.PlayerId ? 1 : 2)))
                excluded[tile.Value] = true;
        return excluded;
    }

    private Distances BuildDistances()
    {
        var rivals = ctx.Sim.State.Cities.Where(c => c.Owner != ctx.PlayerId && Known(ctx.Tile(c.Position))).ToList();
        var rivalDistance = rivals.Count == 0 ? FilledDistances(int.MaxValue) : NearestCityDistances(rivals, ContestedRange + 1);
        // A survey scores only sites within reach of a city. Play also scores far and overseas sites, which need the
        // true distance.
        return new(NearestCityDistances(ctx.Cities, _surveying ? SearchRadius : int.MaxValue), rivalDistance);
    }

    private int[] FilledDistances(int value)
    {
        var distance = new int[ctx.Grid.Count];
        Array.Fill(distance, value);
        return distance;
    }

    private int[] NearestCityDistances(IReadOnlyList<City> cities, int maxDistance)
    {
        var distance = new int[ctx.Grid.Count];
        if (cities.Count == 0) return distance;
        Array.Fill(distance, int.MaxValue);
        var frontier = new Queue<TileId>();
        foreach (var city in cities)
        {
            var tile = ctx.Tile(city.Position);
            distance[tile.Value] = 0;
            frontier.Enqueue(tile);
        }
        // Multi-source unit-cost search uses the same clipped, wrapped hex geometry as distance queries.
        while (frontier.TryDequeue(out var tile))
        {
            int nextDist = distance[tile.Value] + 1;
            if (nextDist > maxDistance) continue;
            foreach (var next in ctx.Grid.Neighbors(tile))
            {
                if (distance[next.Value] <= nextDist) continue;
                distance[next.Value] = nextDist;
                if (nextDist < maxDistance) frontier.Enqueue(next);
            }
        }
        return distance;
    }

    private static int[] FilledUncomputed(int count)
    {
        var values = new int[count];
        Array.Fill(values, -1);
        return values;
    }

    private void PopulateTileValues(int[] values, IReadOnlyList<TileId> candidates)
    {
        for (int i = 0; i < candidates.Count; i++)
            foreach (var t in ctx.Grid.Range(candidates[i], 3))
                if (values[t.Value] < 0) values[t.Value] = PlotValue(ctx, t);
    }

    internal static int[] BuildTileValues(AiContext ctx) =>
        ParallelScoring.For(ctx.Sim, ctx.Sim.State.Plots.Length, ParallelPlots, tile => PlotValue(ctx, new TileId(tile)));

    /// <summary>A plot's worth as part of a city site. A resource adds its own worth and half what resource valuers
    /// add, as plots are weighed here on half the <see cref="ResourceSubject"/> scale.</summary>
    private static int PlotValue(AiContext ctx, TileId tile)
    {
        var plot = ctx.Sim.State.Plots[tile.Value];
        var terrain = ctx.Sim.Content.Get<TerrainDef>(plot.Terrain);
        if (terrain.Impassable || plot.Kind == PlotKind.Peak) return 0;
        var y = terrain.Yields;
        int value = (int)(y.Food * 4 + y.Production * 3 + y.Commerce);
        if (plot.Feature is { } f) { var fy = ctx.Sim.Content.Get<FeatureDef>(f).YieldChanges; value += (int)(fy.Food * 4 + fy.Production * 3 + fy.Commerce); }
        if (plot.Kind == PlotKind.Hills) value += 4;
        if (plot.RiverEdges != 0) value += 2;
        if (plot.Bonus is { } b)
        {
            var bonus = ctx.Sim.Content.Get<BonusDef>(b);
            value += 12 + 5 * (bonus.Happiness + bonus.Health) + (int)(bonus.YieldChanges.Food * 4 + bonus.YieldChanges.Production * 3);
            value += ctx.ResourceAdjustment(bonus, tile) / 2;
        }
        return Math.Max(0, value);
    }

    private static bool[] BuildClaimed(AiContext ctx)
    {
        var claimed = new bool[ctx.Sim.State.Plots.Length];
        foreach (var city in ctx.Sim.State.Cities)
            foreach (var tile in ctx.Grid.Range(ctx.Grid.TileAt(city.Position), 2)) claimed[tile.Value] = true;
        return claimed;
    }
}
