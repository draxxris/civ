using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Trade;

internal sealed class TradeRouteService : ITradeRouteService
{
    private static readonly ReadEpochMemo<int, CityTradeResult> CityMemo = new();
    private static readonly ReadEpochMemo<int, int?> CapitalMemo = new();

    public int MaxRoutes(Simulation sim, int cityId)
    {
        if (TradeData.Raw(sim, "MAX_TRADE_ROUTES", 8) <= 0) return 0;
        var city = sim.State.CityById(cityId);
        return Slots(sim, city, TradeData.Effects(sim, city), OwnCivics(sim, city));
    }
    private static CivicTradeDef[] OwnCivics(Simulation sim, City city) => TradeData.Civics(sim, city.Owner).ToArray();
    private static int Slots(Simulation sim, City city, ModifierSink sink, IReadOnlyList<CivicTradeDef> civics)
    {
        sink.Add("trade:initial", "trade:slots", TradeData.Raw(sim, "INITIAL_TRADE_ROUTES", 1));
        foreach (var tech in sim.TeamOf(city.Owner).Techs)
            sink.Add(tech, "trade:slots", (sim.Content.Attachment<TechTradeDef>(tech) ?? TechTradeDef.None).TradeRoutes);
        foreach (var civic in civics) sink.Add(civic.Target, "trade:slots", civic.Routes);
        foreach (var b in TradeData.Active(sim, city)) sink.Add(b.Id, "trade:slots", TradeData.Building(sim, b.Id).TradeRoutes);
        bool coastal = TradeData.Coastal(sim, city);
        foreach (var other in sim.State.Cities.Where(c => c.Owner == city.Owner).OrderBy(c => c.Id))
            foreach (var b in TradeData.Active(sim, other))
            {
                var trade = TradeData.Building(sim, b.Id);
                sink.Add(b.Id, "trade:slots", trade.GlobalTradeRoutes);
                if (coastal) sink.Add(b.Id, "trade:slots", trade.CoastalTradeRoutes);
            }
        return (int)Math.Clamp(sink.Total("trade:slots"), 0, Math.Max(0, TradeData.Raw(sim, "MAX_TRADE_ROUTES", 8)));
    }
    public CityTradeResult Calculate(Simulation sim, int cityId) =>
        CityMemo.GetOrAdd(sim, cityId, 0, static (s, id, _) =>
        {
            var city = s.State.CityById(id);
            return Calculate(s, city, OwnCivics(s, city));
        });

    /// <summary>The city's routes as they would be if its owner's civics meant <paramref name="civics"/> to trade;
    /// partners' civics are their own. The AI asks this to weigh a civic it does not run yet.</summary>
    internal static CityTradeResult Calculate(Simulation sim, City city, IReadOnlyList<CivicTradeDef> civics)
    {
        var empty = new ModifierSink();
        if (TradeData.Raw(sim, "MAX_TRADE_ROUTES", 8) <= 0) return new(0, [], default, empty.Ledger);
        var sink = TradeData.Effects(sim, city);
        int slots = Slots(sim, city, sink, civics);
        if (slots == 0 || GovernmentStatus.IsDisorder(sim, city)) return new(slots, [], default, sink.Ledger);
        var connections = sim.Rules().CityConnections;
        if (connections.IsCityBlockaded(sim, city.Id)) return new(slots, [], default, sink.Ledger);

        bool noForeign = false;
        for (int i = 0; i < civics.Count; i++)
            if (civics[i].NoForeignTrade) { noForeign = true; break; }

        var ctx = RouteContext.Create(sim, city, sink.Ledger, civics);
        var relations = sim.Rules().Relations;
        Dictionary<int, bool>? foreignAllowedByOwner = null;
        var candidates = new List<CandidateRoute>();

        foreach (var partner in sim.State.Cities)
        {
            if (partner.Id == city.Id || GovernmentStatus.IsDisorder(sim, partner)) continue;
            if (connections.IsCityBlockaded(sim, partner.Id)) continue;
            bool foreign = ctx.SourceTeam != sim.TeamOf(partner.Owner).Id;
            if (foreign)
            {
                if (noForeign) continue;
                foreignAllowedByOwner ??= new Dictionary<int, bool>();
                if (!foreignAllowedByOwner.TryGetValue(partner.Owner, out bool allowed))
                {
                    allowed = ForeignTradeAllowed(sim, relations, ctx.SourceTeam, partner.Owner);
                    foreignAllowedByOwner[partner.Owner] = allowed;
                }
                if (!allowed) continue;
            }
            if (!connections.Connected(sim, city.Id, partner.Id)) continue;
            candidates.Add(EvaluateRoute(sim, partner, foreign, in ctx, civics));
        }

        if (candidates.Count == 0) return new(slots, [], default, sink.Ledger);

        candidates.Sort(static (a, b) =>
        {
            int cmp = b.ProfitHundredths.CompareTo(a.ProfitHundredths);
            if (cmp != 0) return cmp;
            cmp = a.Foreign.CompareTo(b.Foreign);
            return cmp != 0 ? cmp : a.Partner.Id.CompareTo(b.Partner.Id);
        });

        int count = Math.Min(slots, candidates.Count);
        var routes = new TradeRouteResult[count];
        YieldVector hundredths = default;
        for (int i = 0; i < count; i++)
        {
            var route = BuildRouteResult(sim, city, candidates[i], in ctx, civics);
            routes[i] = route;
            hundredths += route.YieldsHundredths;
            sink.Add("trade:partner:" + route.PartnerCity, "trade:profit_hundredths", route.ProfitHundredths);
        }
        var yields = new YieldVector(hundredths.Food / 100, hundredths.Production / 100, hundredths.Commerce / 100);
        sink.AddYield("trade:routes", yields);
        return new(slots, Array.AsReadOnly(routes), yields, sink.Ledger);
    }

    private static bool ForeignTradeAllowed(Simulation sim, IRelationsService relations, int mine, int partnerOwner)
    {
        // Foreign routes need contact, a trade the relations allow (peace and no embargo), and open borders or free
        // trade.
        int theirs = sim.TeamOf(partnerOwner).Id;
        foreach (var civic in TradeData.Civics(sim, partnerOwner))
            if (civic.NoForeignTrade) return false;
        return relations.MayTrade(sim, mine, theirs) && relations.HasMet(sim, mine, theirs)
            && (relations.MayEnter(sim, mine, theirs) || relations.FreeTrade(sim, mine, theirs));
    }

    public TradeRouteResult CalculateProfit(Simulation sim, int city, int partnerCity)
    {
        var source = sim.State.CityById(city);
        var partner = sim.State.CityById(partnerCity);
        var civics = OwnCivics(sim, source);
        var ctx = RouteContext.Create(sim, source, TradeData.Effects(sim, source).Ledger, civics);
        bool foreign = ctx.SourceTeam != sim.TeamOf(partner.Owner).Id;
        var candidate = EvaluateRoute(sim, partner, foreign, in ctx, civics);
        return BuildRouteResult(sim, source, candidate, in ctx, civics);
    }

    private readonly record struct ActiveBuildingTrade(string Id, BuildingTradeDef Trade);

    private readonly struct RouteContext
    {
        public readonly TileId SourceTile;
        public readonly int SourceArea;
        public readonly int SourceTeam;
        public readonly int WorldPercent;
        public readonly int TheirPopPercent;
        public readonly int TradeProfitPercent;
        public readonly long OurPopMod;
        public readonly ActiveBuildingTrade[] ActiveBuildings;
        public readonly long DomesticBaseMod;
        public readonly long ForeignExtraMod;
        public readonly bool CapitalConnected;
        public readonly int CapitalMod;
        public readonly int OverseasMod;
        public readonly int ForeignTradeMod;
        public readonly YieldVector YieldPercent;

        private RouteContext(
            TileId sourceTile, int sourceArea, int sourceTeam,
            int worldPercent, int theirPopPercent, int tradeProfitPercent,
            long ourPopMod, ActiveBuildingTrade[] activeBuildings,
            long domesticBaseMod, long foreignExtraMod,
            bool capitalConnected, int capitalMod, int overseasMod, int foreignTradeMod,
            YieldVector yieldPercent)
        {
            SourceTile = sourceTile;
            SourceArea = sourceArea;
            SourceTeam = sourceTeam;
            WorldPercent = worldPercent;
            TheirPopPercent = theirPopPercent;
            TradeProfitPercent = tradeProfitPercent;
            OurPopMod = ourPopMod;
            ActiveBuildings = activeBuildings;
            DomesticBaseMod = domesticBaseMod;
            ForeignExtraMod = foreignExtraMod;
            CapitalConnected = capitalConnected;
            CapitalMod = capitalMod;
            OverseasMod = overseasMod;
            ForeignTradeMod = foreignTradeMod;
            YieldPercent = yieldPercent;
        }

        public static RouteContext Create(Simulation sim, City city, Ledger effects, IReadOnlyList<CivicTradeDef> civics)
        {
            var sourceTile = sim.State.Grid.TileAt(city.Position);
            int sourceArea = sim.State.PlotAt(city.Position).AreaId;
            int sourceTeam = sim.TeamOf(city.Owner).Id;

            var worldSize = sim.Content.TryGet<S.WorldSizeDef>(sim.Settings.WorldSize ?? "", out var chosen) ? chosen
                : sim.Content.Get<S.WorldSizeDef>().All.FirstOrDefault();
            int worldPercent = worldSize is null ? 100
                : (sim.Content.Attachment<WorldSizeTradeDef>(worldSize.Id) ?? WorldSizeTradeDef.None).TradeProfitPercent;
            int theirPopPercent = TradeData.Raw(sim, "THEIR_POPULATION_TRADE_PERCENT", 50);
            int tradeProfitPercent = TradeData.Raw(sim, "TRADE_PROFIT_PERCENT", TradeData.Rules(sim).TradeProfitPercent);

            long ourPopMod = Math.Max(0, (city.Population + TradeData.Raw(sim, "OUR_POPULATION_TRADE_MODIFIER_OFFSET", -10))
                * TradeData.Raw(sim, "OUR_POPULATION_TRADE_MODIFIER", 5));

            var activeList = new List<ActiveBuildingTrade>();
            long buildingDomestic = 0, buildingForeign = 0;
            foreach (var b in TradeData.Active(sim, city))
            {
                var trade = TradeData.Building(sim, b.Id);
                activeList.Add(new ActiveBuildingTrade(b.Id, trade));
                buildingDomestic += trade.TradeRouteModifier;
                buildingForeign += trade.ForeignTradeRouteModifier;
            }

            int? capitalId = CapitalMemo.GetOrAdd(sim, city.Owner, 0, static (s, owner, _) =>
            {
                City? best = null;
                foreach (var c in s.State.Cities)
                {
                    if (c.Owner != owner) continue;
                    if (best is not null && c.Id >= best.Id) continue;
                    if (TradeData.Active(s, c).Any(b => b.Capital)) best = c;
                }
                return best?.Id;
            });
            int capitalMod = TradeData.Raw(sim, "CAPITAL_TRADE_MODIFIER", 25);
            bool capitalConnected = capitalId is { } cid && sim.Rules().CityConnections.Connected(sim, city.Id, cid);
            int overseasMod = TradeData.Raw(sim, "OVERSEAS_TRADE_MODIFIER", 50);
            int foreignTradeMod = TradeData.Raw(sim, "FOREIGN_TRADE_MODIFIER", 100);

            long domesticBaseMod = 100 + effects.Total("trade:profit_percent") + ourPopMod + buildingDomestic
                + (capitalConnected ? capitalMod : 0);

            long civicForeign = 0;
            for (int i = 0; i < civics.Count; i++) civicForeign += civics[i].ForeignProfitPercent;
            long foreignExtraMod = effects.Total("trade:foreign_profit_percent") + buildingForeign + foreignTradeMod + civicForeign;

            var yieldPercent = YieldModifiers(sim, city.Owner, effects, civics);

            return new RouteContext(
                sourceTile, sourceArea, sourceTeam,
                worldPercent, theirPopPercent, tradeProfitPercent,
                ourPopMod, activeList.ToArray(),
                domesticBaseMod, foreignExtraMod,
                capitalConnected, capitalMod, overseasMod, foreignTradeMod,
                yieldPercent);
        }
    }

    private readonly record struct CandidateRoute(
        City Partner, bool Foreign, bool Overseas,
        long PopulationLimit, long DistanceLimit, long BaseProfit,
        long ProfitHundredths, YieldVector YieldsHundredths);

    private static CandidateRoute EvaluateRoute(Simulation sim, City partner, bool foreign, in RouteContext ctx, IReadOnlyList<CivicTradeDef> civics)
    {
        int distance = sim.State.Grid.Distance(ctx.SourceTile, sim.State.Grid.TileAt(partner.Position));
        long population = (long)partner.Population * ctx.TheirPopPercent;
        long distanceValue = (long)distance * ctx.WorldPercent;
        long baseProfit = Math.Max(100, Math.Min(population, distanceValue) * ctx.TradeProfitPercent / 100);
        bool overseas = ctx.SourceArea != sim.State.PlotAt(partner.Position).AreaId;

        long modifier = ctx.DomesticBaseMod;
        if (overseas) modifier += ctx.OverseasMod;
        if (foreign)
        {
            modifier += ctx.ForeignExtraMod;
            var partnerCivics = sim.State.PlayerById(partner.Owner).Civics;
            for (int i = 0; i < civics.Count; i++)
            {
                var civic = civics[i];
                if (civic.SharedCivicProfitPercent != 0 && HasCivic(partnerCivics, civic.Target))
                    modifier += civic.SharedCivicProfitPercent;
            }
        }

        long profit = baseProfit * Math.Max(0, modifier) / 100;
        var percent = ctx.YieldPercent;
        var yields = new YieldVector(profit * percent.Food / 100, profit * percent.Production / 100, profit * percent.Commerce / 100);
        return new CandidateRoute(partner, foreign, overseas, population, distanceValue, baseProfit, profit, yields);
    }

    private static TradeRouteResult BuildRouteResult(Simulation sim, City city, CandidateRoute candidate, in RouteContext ctx, IReadOnlyList<CivicTradeDef> civics)
    {
        var sink = new ModifierSink();
        sink.Add("trade:population", "trade:population_limit_hundredths", candidate.PopulationLimit);
        sink.Add("trade:distance", "trade:distance_limit_hundredths", candidate.DistanceLimit);
        sink.Add("trade:base", "trade:base_profit_hundredths", candidate.BaseProfit);
        sink.Add("trade:population", "trade:profit_percent", ctx.OurPopMod);
        foreach (var b in ctx.ActiveBuildings)
        {
            sink.Add(b.Id, "trade:profit_percent", b.Trade.TradeRouteModifier);
            if (candidate.Foreign) sink.Add(b.Id, "trade:profit_percent", b.Trade.ForeignTradeRouteModifier);
        }
        if (ctx.CapitalConnected) sink.Add("trade:capital", "trade:profit_percent", ctx.CapitalMod);
        if (candidate.Overseas) sink.Add("trade:overseas", "trade:profit_percent", ctx.OverseasMod);
        if (candidate.Foreign)
        {
            sink.Add("trade:peace", "trade:profit_percent", ctx.ForeignTradeMod);
            var partnerCivics = sim.State.PlayerById(candidate.Partner.Owner).Civics;
            foreach (var civic in civics)
            {
                sink.Add(civic.Target, "trade:profit_percent", civic.ForeignProfitPercent);
                if (HasCivic(partnerCivics, civic.Target)) sink.Add(civic.Target + ":shared", "trade:profit_percent", civic.SharedCivicProfitPercent);
            }
        }
        sink.Add("trade:total", "trade:profit_hundredths", candidate.ProfitHundredths);
        sink.AddYield("trade:route_hundredths", candidate.YieldsHundredths);
        return new(candidate.Partner.Id, candidate.Foreign, candidate.Overseas, candidate.ProfitHundredths, candidate.YieldsHundredths, sink.Ledger, city.Id);
    }

    private static bool HasCivic(SortedDictionary<string, string> civics, string target)
    {
        foreach (var value in civics.Values)
            if (StringComparer.Ordinal.Equals(value, target)) return true;
        return false;
    }

    public bool HasRoute(Simulation sim, int sourceCity, int partnerCity) =>
        sim.State.FindCity(sourceCity) is not null
        && sim.State.FindCity(partnerCity) is not null
        && Calculate(sim, sourceCity).Routes.Any(r => r.PartnerCity == partnerCity);

    public bool HasBilateralRoute(Simulation sim, int cityA, int cityB) =>
        HasRoute(sim, cityA, cityB) || HasRoute(sim, cityB, cityA);

    public bool Linked(Simulation sim, int city, int other) => HasBilateralRoute(sim, city, other);

    public IReadOnlyList<TradeRouteResult> ActiveRoutes(Simulation sim, int player) =>
        sim.State.Cities
            .Where(c => c.Owner == player)
            .OrderBy(c => c.Id)
            .SelectMany(c => Calculate(sim, c.Id).Routes)
            .ToArray();

    public IReadOnlyList<TradeRouteResult> AllActiveRoutes(Simulation sim) =>
        sim.State.Cities
            .OrderBy(c => c.Id)
            .SelectMany(c => Calculate(sim, c.Id).Routes)
            .ToArray();

    private static YieldVector YieldModifiers(Simulation sim, int player, Ledger effects, IReadOnlyList<CivicTradeDef> civics)
    {
        long Rate(string id) => (sim.Content.Attachment<YieldTradeDef>("foundation:yield_" + id) ?? YieldTradeDef.None).TradeModifier
            + effects.Total("trade:yield_percent:" + id);
        var result = new YieldVector(Rate("food"), Rate("production"), Rate("commerce"));
        foreach (var civic in civics) result += civic.YieldPercent;
        foreach (var trait in TradeData.Traits(sim, player)) result += trait.TradeYieldModifiers;
        return new(Math.Max(0, result.Food), Math.Max(0, result.Production), Math.Max(0, result.Commerce));
    }
}
