using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>CvPlot::calculateNatureYield / calculateImprovementYieldChange / calculateYield.
/// Nature clamps before improvement changes; final yields clamp after modifier percentages.</summary>
internal sealed class PlotYieldService(IWaterService water) : IPlotYieldService
{
    // Every work choice weighs each plot of its city's radius, about three times a city a turn, and every city yield
    // asks its worked plots; between those asks the game writes assignments, queues, the treasury and unit moves, which
    // no part of a plot calculation reads. A player's yields of a plot are kept across them.
    private static readonly KeptQuery<(int Player, int Tile), PlotYieldResult> Kept = new("world:plot_yields", new Reader(), new ResultEquality());

    public PlotYieldResult Calculate(Simulation sim, int player, TileId tile) =>
        Kept.Get(sim, (player, tile.Value), () => CalculatePlot(sim, player, tile, sim.State.Plots[tile.Value]));

    /// <summary>What a plot calculation never reads: what this service never reads itself
    /// (<see cref="WorldStateDomains.NeverReadByPlotYields"/>), as far as every modifier source that contributes to
    /// plots, every finalizer and irrigation declare the same (<see cref="IPlotStateReader"/>).</summary>
    private sealed class Reader : IStateReader
    {
        public IReadOnlyList<string>? UnreadDomains(ContentDb content) => StateDomainRegistry.UnreadByAll(WorldStateDomains.NeverReadByPlotYields,
            content.Services.Get<IModifierSource>().Where(s => s.ContributesTo(ModifierScope.Plot))
                .Concat<object>(content.Services.Get<IPlotYieldFinalizer>()).Concat(content.Services.Get<IWaterService>()),
            part => (part as IPlotStateReader)?.UnreadForPlots(content));
    }

    /// <summary>The same yields from the same lines in the same order, for verifying a kept result.</summary>
    private sealed class ResultEquality : IEqualityComparer<PlotYieldResult>
    {
        public bool Equals(PlotYieldResult? x, PlotYieldResult? y) => ReferenceEquals(x, y)
            || x is not null && y is not null && x.Yields == y.Yields && x.Ledger.Lines.SequenceEqual(y.Ledger.Lines);
        public int GetHashCode(PlotYieldResult obj) => obj.Yields.GetHashCode();
    }
    internal PlotYieldResult CalculatePlot(Simulation sim, int player, TileId tile, Plot plot)
    {
        var sink = new ModifierSink();
        if (Unworkable(sim, player, plot)) return new(default, sink);
        AddNature(sim, player, plot, plot.Feature, worked: true, sink);
        var nature = Clamp(sink.FlatYield);
        sink.AddYield("world:nature_clamp", Difference(nature, sink.FlatYield));
        if (plot.ActiveImprovement is { } id) AddImprovement(sim, player, tile, plot, sim.Content.Get<S.ImprovementDef>(id), sink);
        if (plot.ActiveRoute is { } route) sink.AddYield(route, sim.Content.Get<S.RouteDef>(route).Yields);
        // Every source sees the same subject, so one context serves them all.
        var context = new ModifierContext(sim, ModifierScope.Plot, player, Plot: tile, ProposedPlot: plot);
        sink.AddSources(context);
        AddThresholds(sim, sink);
        var total = Clamp(sink.FlatYield.WithPercent(sink.PercentYield));
        foreach (var finalizer in sim.Content.Services.Get<IPlotYieldFinalizer>())
            total = Clamp(finalizer.Adjust(sim, player, tile, plot, total, sink));
        sink.Add("world:total", "world:food", total.Food);
        sink.Add("world:total", "world:production", total.Production);
        sink.Add("world:total", "world:commerce", total.Commerce);
        return new(total, sink);
    }
    private static void AddThresholds(Simulation sim, ModifierSink sink)
    {
        // The smallest positive threshold under each key; none leaves the extra yield out of reach.
        long food = long.MaxValue, production = long.MaxValue, commerce = long.MaxValue;
        foreach (var line in sink.Lines)
        {
            if (line.Amount <= 0) continue;
            switch (line.Key)
            {
                case "world:extra_food_threshold": food = Math.Min(food, line.Amount); break;
                case "world:extra_production_threshold": production = Math.Min(production, line.Amount); break;
                case "world:extra_commerce_threshold": commerce = Math.Min(commerce, line.Amount); break;
            }
        }
        long Extra(long threshold, long value) =>
            value >= threshold ? int.Parse(sim.Content.Get<S.RuleConstantsDef>().All.Single().Raw.GetValueOrDefault("EXTRA_YIELD", "1"), System.Globalization.CultureInfo.InvariantCulture) : 0;
        var flat = sink.FlatYield;
        sink.AddYield("peoples:yield_threshold", new(Extra(food, flat.Food), Extra(production, flat.Production), Extra(commerce, flat.Commerce)));
    }
    public PlotYieldResult CalculateNature(Simulation sim, int? player, TileId tile, bool ignoreFeature = false)
        => Nature(sim, player, tile, ignoreFeature);

    private static PlotYieldResult Nature(Simulation sim, int? player, TileId tile, bool ignoreFeature)
    {
        var plot = sim.State.Plots[tile.Value];
        var sink = new ModifierSink();
        if (Unworkable(sim, player, plot)) return new(default, sink);
        AddNature(sim, player, plot, ignoreFeature ? null : plot.Feature, worked: false, sink);
        var total = Clamp(sink.FlatYield);
        sink.AddYield("world:nature_clamp", Difference(total, sink.FlatYield));
        return new(total, sink);
    }
    private static bool Unworkable(Simulation sim, int? player, Plot plot)
    {
        if (plot.Kind == PlotKind.Peak) return player is { } owner && !TeamCapabilities.Any(sim, owner, static t => t.CanPassPeaks);
        return Geography.Impassable(sim.Content, plot);
    }
    /// <summary>The plot's nature: its terrain, elevation, <paramref name="feature"/> (the plot's own, or none when the
    /// question ignores it), revealed resource and river. A <paramref name="worked"/> plot's improvement and route may
    /// suppress the river; the bare nature of <see cref="Nature"/> has neither.</summary>
    private static void AddNature(Simulation sim, int? player, Plot plot, string? feature, bool worked, ModifierSink sink)
    {
        var terrain = sim.Content.Get<S.TerrainDef>(plot.Terrain);
        sink.AddYield(terrain.Id, plot.Kind == PlotKind.Peak ? default : terrain.Yields);
        sink.AddYield("world:elevation", Elevation(sim.Content, plot));
        if (feature is { } id) sink.AddYield(id, sim.Content.Get<S.FeatureDef>(id).YieldChanges);
        if (player is { } owner && RevealedBonus(sim, owner, plot) is { } bonus) sink.AddYield(bonus.Id, bonus.YieldChanges);
        if (plot.RiverEdges == 0) return;
        var river = feature is { } riverFeature ? sim.Content.Get<S.FeatureDef>(riverFeature).RiverYieldChange : terrain.RiverYieldChange;
        // Native route synergy suppresses the river contribution per yield when it is at least as large.
        if (worked && plot.ActiveImprovement is { } improvement && plot.ActiveRoute is { } route)
            river = SuppressRiver(river, sim.Content.Get<S.ImprovementDef>(improvement).RouteYieldChanges.GetValueOrDefault(route));
        sink.AddYield("world:river", river);
    }
    private static YieldVector SuppressRiver(YieldVector river, YieldVector route) =>
        new(route.Food >= river.Food ? 0 : river.Food, route.Production >= river.Production ? 0 : river.Production, route.Commerce >= river.Commerce ? 0 : river.Commerce);
    private static YieldVector Elevation(ContentDb db, Plot plot)
    {
        long Change(string id)
        {
            var yield = db.Get<S.YieldDef>(id);
            int elevation = plot.Kind switch { PlotKind.Hills => yield.HillsChange, PlotKind.Peak => yield.PeakChange, _ => 0 };
            return elevation + (plot.IsLake ? yield.LakeChange : 0);
        }
        return new(Change("foundation:yield_food"), Change("foundation:yield_production"), Change("foundation:yield_commerce"));
    }
private void AddImprovement(Simulation sim, int player, TileId tile, Plot plot, S.ImprovementDef improvement, ModifierSink sink)
    {
        // A zero vector adds no ledger line, so a part that adds nothing is not asked: irrigation floods the player's
        // carriers. Each part's source name is built once per improvement.
        sink.AddYield(improvement.Id, improvement.YieldChanges);
        var sources = ImprovementSources.Of(improvement);
        if (plot.RiverEdges != 0 && improvement.RiverSideYieldChange != default) sink.AddYield(sources.River, improvement.RiverSideYieldChange);
        if (improvement.IrrigatedYieldChange != default && water.IsIrrigated(sim, player, tile))
            sink.AddYield(sources.Irrigation, improvement.IrrigatedYieldChange);
        if (plot.ActiveRoute is { } route && improvement.RouteYieldChanges.GetValueOrDefault(route) is var routeYields && routeYields != default)
            sink.AddYield(sources.Route, routeYields);
        if (RevealedBonus(sim, player, plot) is { } bonus && improvement.BonusEffects.TryGetValue(bonus.Id, out var effect) && effect.Yields != default)
            sink.AddYield(sources.Bonus, effect.Yields);
        foreach (var tech in sim.TeamOf(player).Techs)
            if (improvement.TechYieldChanges.TryGetValue(tech, out var yields)) sink.AddYield(tech, yields);
    }
    /// <summary>The ledger source names of an improvement's parts (<c>&lt;id&gt;:river</c> and so on).</summary>
    private sealed record ImprovementSources(string River, string Irrigation, string Route, string Bonus)
    {
        private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<S.ImprovementDef, ImprovementSources> Table = new();
        public static ImprovementSources Of(S.ImprovementDef improvement) => Table.GetValue(improvement,
            static i => new(i.Id + ":river", i.Id + ":irrigation", i.Id + ":route", i.Id + ":bonus"));
    }
    internal static S.BonusDef? RevealedBonus(Simulation sim, int player, Plot plot)
    {
        if (plot.Bonus is not { } id) return null;
        var bonus = sim.Content.Get<S.BonusDef>(id);
        if (bonus.RevealTech is { } reveal && !sim.KnowsTech(player, reveal)) return null;
        if (bonus.ObsoleteTech is { } obsolete && sim.KnowsTech(player, obsolete)) return null;
        return bonus;
    }
    private static YieldVector Difference(YieldVector a, YieldVector b) => new(a.Food - b.Food, a.Production - b.Production, a.Commerce - b.Commerce);
    private static YieldVector Clamp(YieldVector y) => new(Math.Max(0, y.Food), Math.Max(0, y.Production), Math.Max(0, y.Commerce));
}
