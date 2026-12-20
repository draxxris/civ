using Ariel.Content;

namespace Ariel.Game;

/// <summary>Ruleset-owned map geometry: which heights and cliffs the contract allows, and which ones a map breaks.
/// Nothing in the game calls it; <c>mise run validate</c> and the tests do, so a map is never corrected or refused.</summary>
public interface IMapGeometry
{
    /// <summary>The height a plot's terrain, lake flag and relief imply before any cliff raises it.</summary>
    sbyte HeightOf(Simulation sim, Plot plot);
    /// <summary>Every rule the map breaks, one line each, naming the tile, the direction and the rule. Never mutates
    /// the map, consumes no RNG and publishes no events.</summary>
    IReadOnlyList<string> Report(Simulation sim);
}

/// <summary>Explainable integer plot yields for a player's team knowledge.</summary>
public sealed class PlotYieldResult
{
    private readonly ModifierSink? _sink;
    private Ledger? _ledger;
    /// <summary>Yields with the finished sink that explains them. Most readers want only the yields, so the ledger
    /// snapshot is built on first read; nothing adds to the sink afterwards.</summary>
    internal PlotYieldResult(YieldVector yields, ModifierSink sink) { Yields = yields; _sink = sink; }
    /// <summary>Final plot yields.</summary>
    public YieldVector Yields { get; }
    /// <summary>Every contribution line, in calculation order.</summary>
    public Ledger Ledger => _ledger ??= _sink!.Ledger;
}
/// <summary>Read-only, RNG-free plot calculation owned by World.</summary>
public interface IPlotYieldService
{
    /// <summary>Final plot yields, including registered modifier sources and final integer rounding. Inside kernel work
    /// a player's yields of a plot are kept across writes that no part of the calculation reads: the modifier sources
    /// that contribute to plots, the finalizers (<see cref="IPlotYieldFinalizer"/>) and irrigation
    /// (<see cref="IWaterService"/>) each declare what they never read there (<see cref="IPlotStateReader"/>). The
    /// result is shared by every caller and thread.</summary>
    PlotYieldResult Calculate(Simulation sim, int player, TileId tile);
    /// <summary>Natural potential for worker validation; excludes improvements and modifier sources. With no
    /// <paramref name="player"/> it uses no team's knowledge: no resource counts, and peaks are not unworkable.</summary>
    PlotYieldResult CalculateNature(Simulation sim, int? player, TileId tile, bool ignoreFeature = false);
}
/// <summary>Final yield adjustments, after ordinary modifiers. The supplied sink contains the plot ledger. A finalizer
/// that is also an <see cref="IPlotStateReader"/> lets plot yields be kept across writes it never reads
/// (<see cref="WorldStateDomains.NeverReadByPlotYields"/>); one that declares nothing keeps them only across private
/// writes.</summary>
public interface IPlotYieldFinalizer
{
    YieldVector Adjust(Simulation sim, int player, TileId tile, Plot plot, YieldVector yields, ModifierSink sink);
}
/// <summary>Read-only fresh-water and team-gated irrigation queries. Plot yields ask irrigation, so an implementation
/// declares what it never reads as an <see cref="IPlotStateReader"/>, as a finalizer does.</summary>
public interface IWaterService
{
    /// <summary>Fresh water on a land plot from rivers, adjacent lakes or water-supplying features.</summary>
    bool IsFreshWater(Simulation sim, TileId tile);
    /// <summary>Fresh water or access through owned irrigation carriers and team capabilities.</summary>
    bool IsIrrigated(Simulation sim, int player, TileId tile);
}
/// <summary>Read-only resource access through a player's physical trade network.</summary>
public interface IResourceNetwork
{
    /// <summary>Physical connected copies, after reveal, trade and obsolescence gates; excludes traded allocations.</summary>
    int ConnectedCount(Simulation sim, int player, int city, string bonus);
    /// <summary>Tiles reachable through the actual physical network, before resource allocations.</summary>
    IReadOnlySet<TileId> ConnectedTiles(Simulation sim, int player, int city);
    /// <summary>All physical copies in one network traversal.</summary>
    IReadOnlyDictionary<string, int> ConnectedCounts(Simulation sim, int player, int city);
    /// <summary>Whether the resource on a tile reaches the player's cities and, if not, the first rule that stops it, in
    /// the order the count applies them. Null where the tile has no resource the player can see. Floods each of the
    /// player's networks once at most, so ask it for one tile at a time (a hover), not across the map.</summary>
    ResourceLink? Link(Simulation sim, int player, TileId tile);
}

/// <summary>Why a tile's resource does or does not reach a player's cities (<see cref="IResourceNetwork.Link"/>).</summary>
public enum ResourceLinkState
{
    /// <summary>The tile lies outside the player's borders.</summary>
    OutsideBorders,
    /// <summary>The player lacks <see cref="ResourceLink.Tech"/>, the technology that lets the resource be traded.</summary>
    NeedsTech,
    /// <summary>No city and no improvement that collects the resource stands on the tile.</summary>
    NeedsImprovement,
    /// <summary>A collecting improvement stands on the tile but does not work: it is pillaged or in disrepair.</summary>
    ImprovementInactive,
    /// <summary>The resource is collected, but no route, river or sea lane links the tile to one of the player's cities.</summary>
    NotLinked,
    /// <summary>The resource reaches <see cref="ResourceLink.Cities"/>.</summary>
    Connected,
}

/// <summary>A tile resource's link to its player's cities. <see cref="Improvements"/> names the improvements that
/// would collect it (for <see cref="ResourceLinkState.NeedsImprovement"/>) or the one that stands idle (for
/// <see cref="ResourceLinkState.ImprovementInactive"/>); <see cref="Cities"/> the cities it reaches, in id order.</summary>
public sealed record ResourceLink(ResourceLinkState State, string? Tech = null, IReadOnlyList<string>? Improvements = null,
    IReadOnlyList<int>? Cities = null);
/// <summary>Physical city connection through routes, rivers and unlocked water trade.</summary>
public interface ICityConnectionService
{
    bool Connected(Simulation sim, int firstCity, int secondCity);
    /// <summary>The cities split into groups in their given order: a city joins the first group whose first member is
    /// <see cref="Connected"/> to it, otherwise it starts a group. The default asks <see cref="Connected"/> pair by
    /// pair; the network answers with one flood per group.</summary>
    IReadOnlyList<IReadOnlyList<int>> Groups(Simulation sim, IReadOnlyList<int> cities)
    {
        var groups = new List<List<int>>();
        foreach (int city in cities)
        {
            var group = groups.FirstOrDefault(g => Connected(sim, g[0], city));
            if (group is null) groups.Add([city]);
            else group.Add(city);
        }
        return groups;
    }
    /// <summary>The player's own cities in id order, split into groups as <see cref="Groups"/> splits them. The
    /// network keeps the answer across writes that leave its plots, cities and techs alone.</summary>
    IReadOnlyList<IReadOnlyList<int>> PlayerGroups(Simulation sim, int player) =>
        Groups(sim, sim.State.Cities.Where(c => c.Owner == player).OrderBy(c => c.Id).Select(c => c.Id).ToArray());
    /// <summary>For each of <paramref name="others"/>, in order, whether <see cref="Connected"/> from
    /// <paramref name="city"/> to it holds. The default asks pair by pair; the network answers with one flood.</summary>
    bool[] ConnectedFrom(Simulation sim, int city, IReadOnlyList<int> others)
    {
        var result = new bool[others.Count];
        for (int i = 0; i < result.Length; i++) result[i] = Connected(sim, city, others[i]);
        return result;
    }
    bool IsTileBlockaded(Simulation sim, TileId tile, int team);
    bool IsCityBlockaded(Simulation sim, int city);
}
/// <summary>Authoritative team sight updates, owned by World.</summary>
public interface IVisibilityService
{
    bool IsUnitVisible(Simulation sim, int unit, int observerTeam);
    /// <summary>Terrain-limited sight, including high-ground outer-ring sight; aircraft bypass occlusion.</summary>
    bool CanSeePlot(Simulation sim, TileId observer, TileId target, int team, int range, bool aerial = false);
    /// <summary>Live observed state, last observed state in fog, or null when no observation exists.</summary>
    RevealedPlotSnapshot? SnapshotOf(Simulation sim, TileId tile, int team);
    /// <summary>Record an explicit map reveal without granting current sight.</summary>
    void RevealPlot(Simulation sim, TileId tile, int team);
    /// <summary>Military calls this after movement; founding and turn boundaries also refresh sight.</summary>
    void Recompute(Simulation sim);
}
/// <summary>The World module's state domains for work on plots (<see cref="Ariel.Content.StateDomain"/>); sight,
/// reveals and worker orders are in <see cref="UnitStateDomains"/>.</summary>
public static class WorldStateDomains
{
    /// <summary>Work under way on plots: workers' build progress and the turns an improvement has grown toward its
    /// upgrade. Private: no modifier source or kept query reads either; workers, the improvement step and the computer
    /// player's worker planning do. A build or an upgrade that completes changes the plot itself, and its writer widens
    /// first.</summary>
    public const string PlotWork = "world:plot_work";
    /// <summary>Declarations, one list each, so the kernel resolves each once.</summary>
    public static readonly IReadOnlyList<string> PlotWorkOnly = [PlotWork],
        WorkerTurnWrites = [PlotWork, UnitStateDomains.Units, UnitStateDomains.WorkerOrders];
    /// <summary>What a rule that follows a plot (its terrain, feature, resource, improvement, route, rivers and owner),
    /// its neighbours' fresh water and irrigation carriers, and the player's techs, civics, traits, timers and golden
    /// age never reads while it computes the plot's yields: who works cities and what they build, a turn's tallies
    /// (<see cref="CityStateDomains.Tallies"/>), units, sight, worker orders, and which teams have revealed each plot
    /// (<see cref="UnitStateDomains.Revealed"/>). Plot culture counts as unread for a part that sees it only through
    /// plot owners (<see cref="CityStateDomains.PlotCulture"/>). A part of the plot calculation that reads no more may
    /// declare it (<see cref="IPlotStateReader"/>).</summary>
    public static readonly IReadOnlyList<string> NeverReadByPlotYields =
        [..CityStateDomains.Tallies, ..UnitStateDomains.MoveWrites, UnitStateDomains.Revealed];
}
/// <summary>World's entry point for a rule that reshapes plots once the map exists, such as a mod's environmental
/// change. World keeps the map consistent: heights and cliffs, features that no longer fit, areas and lake flags.</summary>
public interface ITerrainChanges
{
    /// <summary>Whether <paramref name="feature"/> may stand on the plot as it is now: its terrain, relief, rivers and
    /// neighbours. Read-only and RNG-free.</summary>
    bool FeatureFits(Simulation sim, TileId tile, string feature);
    /// <summary>Start a pass of changes. Areas and lake flags are rebuilt once, when the pass is disposed, if a change in
    /// it turned land to water or back; until then they describe the map before the pass.</summary>
    ITerrainChangePass Begin(Simulation sim);
}

/// <summary>A pass of plot changes, from <see cref="ITerrainChanges.Begin"/>.</summary>
public interface ITerrainChangePass : IDisposable
{
    /// <summary>Give a plot this terrain and feature. Returns false, and does nothing, when it already has both.
    /// Otherwise it settles the plot's and its neighbours' heights and cliffs, drops a feature that no longer fits, and
    /// then publishes <see cref="TerrainChanged"/>. The caller settles anything else the change means for the plot (its
    /// improvement or route, say) before calling.</summary>
    bool Change(TileId tile, string terrain, string? feature);
}

/// <summary>The parts of a plot that can be taken off it: its route and its improvement.</summary>
[System.Text.Json.Serialization.JsonConverter(typeof(Ariel.Content.CamelCaseEnumConverter<PlotPart>))]
public enum PlotPart : byte { Route, Improvement }

public static class PlotParts
{
    /// <summary>The disrepair bit of a part.</summary>
    public static PlotDisrepair Disrepair(this PlotPart part) =>
        part == PlotPart.Route ? PlotDisrepair.Route : PlotDisrepair.Improvement;
}

/// <summary>World's rule for taking a route or an improvement off a plot, which pillage, bombing and a worker's
/// dismantling share. An improvement steps down to the one it leaves when pillaged
/// (<c>ImprovementDef.ImprovementPillage</c>, often nothing); a route goes entirely.</summary>
public interface IPlotClearance
{
    /// <summary>Why the part cannot come off the plot, or null: there is none, the plot is a city's, or the improvement
    /// is a goody hut or permanent. Read-only.</summary>
    string? Refusal(Simulation sim, TileId tile, PlotPart part);
    /// <summary>Take the part off the plot and drop the plot's build progress. The caller has validated and widened its
    /// write window; it settles sight when <see cref="PlotRemoval.ActedAsCity"/> says the plot stopped counting as one.
    /// Publishes nothing: the caller knows why the part went.</summary>
    PlotRemoval Remove(Simulation sim, TileId tile, PlotPart part);
}
/// <summary>What <see cref="IPlotClearance.Remove"/> took off a plot: the improvement and what replaced it, or the
/// route; and whether the improvement had counted as a city.</summary>
public sealed record PlotRemoval(string? Improvement, string? Replacement, string? Route, bool ActedAsCity);

/// <summary>Start evaluation and setup-only normalization.</summary>
public interface IStartingPositionService
{
    /// <summary>Select separated habitable locations without changing state or consuming RNG.</summary>
    IReadOnlyList<TileId> Select(Simulation sim, int count);
    /// <summary>Setup-only mutation: improve natural potential near weak starts without moving resources.</summary>
    void Normalize(Simulation sim, IReadOnlyList<TileId> starts);
}
/// <summary>Feature production is a pending city grant; Cities owns the overflow mutation.</summary>
public sealed record FeatureProduction(int Player, TileId Plot, int? City, int Production) : DomainEvent;

/// <summary>A rule changed a plot's terrain or feature through <see cref="ITerrainChangePass.Change"/>. The plot is
/// settled when this is published; areas and lake flags are rebuilt when the pass ends.</summary>
public sealed record TerrainChanged(TileId Plot, string PreviousTerrain, string NewTerrain, string? PreviousFeature, string? NewFeature) : DomainEvent;
/// <summary>A player took a route or improvement off their own plot, by a worker's build or a unit's pillage, for no gold.
/// The improvement may leave a replacement, as pillage does.</summary>
public sealed record PlotDismantled(int Unit, int Player, TileId Plot, string? Improvement, string? ReplacementImprovement, string? Route) : DomainEvent;
/// <summary>A worker brought a plot's route or improvement back from disrepair.</summary>
public sealed record PlotRepaired(int Unit, int Player, TileId Plot, PlotPart Part) : DomainEvent;
public sealed record FeatureChanged(TileId Plot, string? PreviousFeature, string? NewFeature) : DomainEvent;
public sealed record BonusDiscovered(TileId Plot, string Bonus, int Player) : DomainEvent;
public sealed record BonusDepleted(TileId Plot, string Bonus, int Player) : DomainEvent;
public sealed record MineDepleted(TileId Plot, string PreviousImprovement, string ReplacementImprovement, int Player) : DomainEvent;
