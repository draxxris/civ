using System.Collections.Immutable;
using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

internal sealed class VisibilityService : IVisibilityService, ITurnSystem
{
    public string Id => "world:visibility";
    public int Order => TurnPhase.Visibility;
    public void Run(Simulation sim) => Recompute(sim);

    /// <summary>Bring every team's sight up to date with the state, exactly as if computed from scratch: a plot is
    /// visible to a team when any of its units, cities or reconnaissance sees it, every plot a team sees is revealed to
    /// it, and each team's memory of every plot it saw before or sees now records what it sees of the plot now. The kept
    /// <see cref="SightLedger"/> tests sight only from observers that changed. The memories of plots a team saw before
    /// are captured again only when something a memory records may have been written since the last recompute
    /// (<see cref="MemoryWatch"/>); otherwise the last recompute captured them from what is still the same state.</summary>
    public void Recompute(Simulation sim)
    {
        using var scope = sim.Profiler.Measure(ProfileKind.Rule, "world:sight_recompute");
        var ledger = SightLedger.For(sim);
        bool kept = ledger.Begin(sim);
        // Capture before changing sight: visible edits since acquisition are still observations, even when the observer
        // has just moved, died, or lost its city.
        bool current = kept && MemoryWatch.Unchanged(sim, ledger.MemoryMark);
        if (!current) RememberVisible(sim);
        else if (sim.VerifyWrites) CheckMemories(sim);
        ledger.Update(sim);
        var plots = sim.State.Plots;
        bool startedOver = ledger.StartedOver;
        int span = ledger.Span;
        int blocks = ledger.Blocks;
        foreach (int i in ledger.Touched)
        {
            var plot = plots[i];
            var visible = plot.Visible;
            if (startedOver)
            {
                if (!visible.IsEmpty)
                    foreach (int team in visible.ToArray())
                        if (team >= span) visible.Remove(team);
                for (int team = 0; team < span; team++)
                {
                    if (!ledger.Sees(team, i)) visible.Remove(team);
                    else if (visible.Add(team)) RevealPlot(sim, new TileId(i), team);
                    else Reveal(sim, plot, team);
                }
            }
            else
            {
                for (int b = 0; b < blocks; b++)
                {
                    for (ulong bits = ledger.TouchedTeams(i, b); bits != 0; bits &= bits - 1)
                    {
                        int team = (b << 6) + System.Numerics.BitOperations.TrailingZeroCount(bits);
                        if (team >= span) break;
                        if (!ledger.Sees(team, i)) visible.Remove(team);
                        else if (visible.Add(team)) RevealPlot(sim, new TileId(i), team);
                        // The team saw the plot before this recompute, and its memory is already what it sees now.
                        else Reveal(sim, plot, team);
                    }
                }
            }
        }
        ledger.Commit(sim);
        ledger.MemoryMark = MemoryWatch.Mark(sim);
        if (sim.VerifyWrites) SightLedger.Verify(sim);
    }

    /// <summary>Capture every team's memory of every plot it sees now. What every team sees of a plot alike is read once
    /// per plot (<see cref="PlotLook"/>).</summary>
    private static void RememberVisible(Simulation sim)
    {
        var plots = sim.State.Plots;
        for (int i = 0; i < plots.Length; i++)
        {
            var plot = plots[i];
            var visible = plot.Visible;
            if (visible.IsEmpty) continue;
            var tile = new TileId(i);
            PlotLook? look = null;
            int blockCount = visible.BlockCount;
            for (int b = 0; b < blockCount; b++)
            {
                for (ulong bits = visible.Block(b); bits != 0; bits &= bits - 1)
                {
                    int teamId = (b << 6) + System.Numerics.BitOperations.TrailingZeroCount(bits);
                    Remember(sim, plot, look ??= PlotLook.Of(sim, tile), teamId);
                }
            }
        }
    }

    /// <summary>Under verification, when nothing a memory records was written since the last recompute: throw unless
    /// every team's memory of every plot it sees still records exactly what it sees of the plot now.</summary>
    private static void CheckMemories(Simulation sim)
    {
        var plots = sim.State.Plots;
        for (int i = 0; i < plots.Length; i++)
        {
            var plot = plots[i];
            if (plot.Visible.IsEmpty) continue;
            foreach (var team in sim.State.Teams)
            {
                if (!plot.Visible.Contains(team.Id)) continue;
                var previous = plot.RevealedSnapshots.GetValueOrDefault(team.Id);
                if (!ReferenceEquals(Capture(sim, new TileId(i), team.Id, previous), previous))
                    throw new InvalidOperationException($"Team {team.Id}'s memory of plot {i} went stale on turn {sim.State.Turn} "
                        + "with no write to what plot memories record: a writer wrote what they record without declaring it, "
                        + "or the memory reader declares unread a domain they record.");
            }
        }
    }

    /// <summary>What plot memories record (<see cref="Capture(Simulation, TileId, int, RevealedPlotSnapshot?)"/>): plots' terrain, relief, features, resources,
    /// improvements, routes, owners, rivers and cliffs; cities' ids, owners, names, sizes, buildings and places, and their
    /// owners' eras; and teams' technologies, which hide resources. None of these lies in a domain listed here, and every
    /// other domain counts as read. Plot owners follow plot culture only through the widening its writers make before an
    /// owner changes (<see cref="CityStateDomains.PlotCulture"/>).</summary>
    private sealed class MemoryReader : IStateReader
    {
        private static readonly IReadOnlyList<string> Unread = [UnitStateDomains.Units, UnitStateDomains.Sight,
            UnitStateDomains.Revealed, UnitStateDomains.WorkerOrders, CityStateDomains.Work, CityStateDomains.Queue,
            CityStateDomains.Culture, CityStateDomains.PlotCulture, CityStateDomains.Production, CityStateDomains.ConscriptAnger,
            EconomyStateDomains.Treasury, EconomyStateDomains.HurryAnger];
        public IReadOnlyList<string> UnreadDomains(ContentDb content) => Unread;
    }

    /// <summary>Whether anything plot memories record may have been written since the last recompute. Sight and memories
    /// themselves count as unread: only this service writes them, and only with what a team sees now.</summary>
    private static readonly StateWatch MemoryWatch = new(new MemoryReader());

    /// <summary>What the unit's promotions add to its sight, asking only the promotions that change sight, so a unit
    /// whose promotions do not enumerates nothing.</summary>
    internal static int SightChange(Simulation sim, Unit unit) => SightChange(unit, SightPromotions(sim.Content));

    /// <summary><see cref="SightChange(Simulation, Unit)"/> with the content's <see cref="SightPromotions"/> already in
    /// hand, for a caller that asks it of every unit.</summary>
    internal static int SightChange(Unit unit, S.PromotionDef[] sightPromotions)
    {
        if (unit.Promotions.Count == 0) return 0;
        int change = 0;
        foreach (var promotion in sightPromotions)
            if (unit.Promotions.Contains(promotion.Id)) change += promotion.VisibilityChange;
        return change;
    }

    /// <summary>The content's promotions that change sight.</summary>
    internal static S.PromotionDef[] SightPromotions(ContentDb content) => SightPromotionTable.GetValue(content,
        db => new(db.Get<S.PromotionDef>().All.Where(p => p.VisibilityChange != 0).ToArray())).Value;
    private sealed class PromotionList(S.PromotionDef[] value) { public readonly S.PromotionDef[] Value = value; }
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<ContentDb, PromotionList> SightPromotionTable = new();

    public bool CanSeePlot(Simulation sim, TileId observer, TileId target, int team, int range, bool aerial = false) =>
        SightGeometry.CanSee(sim, observer, target, team, range, aerial, null);

    public RevealedPlotSnapshot? SnapshotOf(Simulation sim, TileId tile, int team)
    {
        var plot = sim.State.Plots[tile.Value];
        if (plot.Visible.Contains(team)) return Capture(sim, tile, team);
        // Older saves can lack memory. Never manufacture an observation from unseen state.
        return plot.Revealed.Contains(team) ? plot.RevealedSnapshots.GetValueOrDefault(team) : null;
    }

    public void RevealPlot(Simulation sim, TileId tile, int team)
    {
        var plot = sim.State.Plots[tile.Value];
        Reveal(sim, plot, team);
        Remember(sim, plot, PlotLook.Of(sim, tile), team);
    }

    /// <summary>Mark the plot revealed to the team. A first reveal widens the open window by
    /// <see cref="UnitStateDomains.Revealed"/>: a move declares sight but not reveals, which the resource network reads.</summary>
    private static void Reveal(Simulation sim, Plot plot, int team)
    {
        if (plot.Revealed.Contains(team)) return;
        sim.WidenWriteWindow(UnitStateDomains.RevealedOnly);
        plot.Revealed.Add(team);
    }

    /// <summary>Store what the team sees of the plot now. Sight recomputes after every move step, and most plots look
    /// as they did at the last one, so a memory that already holds exactly this is kept rather than copied again;
    /// memories are immutable records, compared and saved by value.</summary>
    private static void Remember(Simulation sim, Plot plot, in PlotLook look, int team)
    {
        var previous = plot.RevealedSnapshots.GetValueOrDefault(team);
        var now = Capture(sim, plot, look, team, previous);
        if (!ReferenceEquals(now, previous)) plot.RevealedSnapshots[team] = now;
    }

    /// <summary>What every team that sees a plot sees of it alike: its city and the era of the city's owner, the
    /// technology a team needs to see its resource, and its cliff lifts.</summary>
    private readonly record struct PlotLook(City? City, string? Era, string? RevealTech, byte Lifts)
    {
        internal static PlotLook Of(Simulation sim, TileId tile)
        {
            var city = sim.State.CityAtTile(tile);
            string? era = city is null ? null
                : sim.State.PlayerById(city.Owner).Extensions.TryGet<CityPlayerState>(sim.Content)?.CurrentEra;
            string? tech = sim.State.Plots[tile.Value].Bonus is { } id ? sim.Content.Get<S.BonusDef>(id).RevealTech : null;
            return new(city, era, tech, sim.State.CliffLifts(tile));
        }
    }

    /// <summary>What the team sees of the plot now; <paramref name="previous"/> itself when it holds exactly that.</summary>
    private static RevealedPlotSnapshot Capture(Simulation sim, TileId tile, int team, RevealedPlotSnapshot? previous = null) =>
        Capture(sim, sim.State.Plots[tile.Value], PlotLook.Of(sim, tile), team, previous);

    private static RevealedPlotSnapshot Capture(Simulation sim, Plot plot, in PlotLook look, int team, RevealedPlotSnapshot? previous)
    {
        var memory = look.City is { } city ? CityMemory(city, look.Era, previous?.City) : null;
        string? bonus = plot.Bonus;
        if (bonus is not null && look.RevealTech is { } tech && !sim.State.TeamById(team).Techs.Contains(tech)) bonus = null;
        byte lifts = look.Lifts;
        if (previous is not null && ReferenceEquals(previous.City, memory) && previous.Terrain == plot.Terrain
            && previous.Kind == plot.Kind && previous.IsLake == plot.IsLake && previous.Height == plot.Height
            && previous.Feature == plot.Feature && previous.Bonus == bonus && previous.Improvement == plot.Improvement
            && previous.Route == plot.Route && previous.Owner == plot.Owner && previous.RiverEdges == plot.RiverEdges
            && previous.CliffEdges == plot.CliffEdges && previous.CliffLiftEdges == lifts
            && previous.Disrepair == plot.Disrepair) return previous;
        return new(plot.Terrain, plot.Kind, plot.IsLake, plot.Height, plot.Feature, bonus,
            plot.Improvement, plot.Route, plot.Owner, plot.RiverEdges, memory, plot.CliffEdges, lifts, plot.Disrepair);
    }

    private static RevealedCitySnapshot CityMemory(City city, string? era, RevealedCitySnapshot? previous)
    {
        if (previous is not null && previous.Id == city.Id && previous.Owner == city.Owner && previous.Name == city.Name
            && previous.Population == city.Population && previous.Era == era && previous.Buildings.SequenceEqual(city.Buildings))
            return previous;
        return new(city.Id, city.Owner, city.Name, city.Population, city.Buildings.ToImmutableArray(), era);
    }

    public bool IsUnitVisible(Simulation sim, int unitId, int observerTeam)
    {
        var unit = sim.State.FindUnit(unitId);
        if (unit is null || unit.Health <= 0) return false;
        if (sim.TeamOf(unit.Owner).Id == observerTeam) return true;
        if (!sim.State.PlotAt(unit.Position).Visible.Contains(observerTeam)) return false;
        if (unit.Extensions.Get<MilitaryUnitState>(sim.Content)?.TransportId is not null) return false;
        return Detected(sim, unit, observerTeam);
    }

    private static bool Detected(Simulation sim, Unit unit, int observerTeam)
    {
        var def = sim.Content.Get<S.UnitDef>(unit.Type);
        if (def.Invisibility is null && !def.Invisible) return true;
        return sim.State.Units.Any(detector => detector.Health > 0 && sim.TeamOf(detector.Owner).Id == observerTeam
            && Detects(sim, detector, unit, def));
    }

    private static bool Detects(Simulation sim, Unit detector, Unit target, S.UnitDef targetDef)
    {
        int distance = sim.State.Grid.Distance(detector.Position, target.Position);
        int sight = Math.Max(1, Geography.Tuning(sim.Content).UnitSight
            + detector.Promotions.Sum(p => sim.Content.Get<S.PromotionDef>(p).VisibilityChange));
        if (distance > sight) return false;
        var def = sim.Content.Get<S.UnitDef>(detector.Type);
        return targetDef.Invisibility is { } kind
            ? def.VisibleInvisibilityTypes.Contains(kind, StringComparer.Ordinal)
            : distance <= 1 && !def.OnlyDefensive;
    }

}
