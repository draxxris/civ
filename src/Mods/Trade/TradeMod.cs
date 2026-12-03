using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Rules;

namespace Ariel.Mods.Trade;

public sealed class TradeMod : IPreparableMod
{
    private static readonly ModJsonFile<CivicTradeDef[]> Civics = new("data/civic-trade.json");
    private static readonly ModJsonFile<BuildingTradeDef[]> Buildings = new("data/building-trade.json");
    private static readonly ModJsonFile<TechTradeDef[]> Techs = new("data/tech-trade.json");
    private static readonly ModJsonFile<YieldTradeDef[]> Yields = new("data/yield-trade.json");
    private static readonly ModJsonFile<WorldSizeTradeDef[]> WorldSizes = new("data/world-size-trade.json");
    private static readonly ModJsonFile<RuleConstantsTradeDef[]> Constants = new("data/rule-constants-trade.json");
    public IReadOnlyList<ModJsonFile> PreparationFiles => [Civics, Buildings, Techs, Yields, WorldSizes, Constants];

    public void Register(IModContext context)
    {
        ContentRegistration.Load(context, Civics);
        ContentRegistration.Load(context, Buildings);
        ContentRegistration.Load(context, Techs);
        ContentRegistration.Load(context, Yields);
        ContentRegistration.Load(context, WorldSizes);
        ContentRegistration.Load(context, Constants);
        var service = new TradeRouteService();
        context.RegisterService<ITradeRouteService>("routes", service);
        context.RegisterService<Ariel.Presentation.ICityPanel>("city", new TradeCityPanel());
        context.RegisterService<IModifierSource>("route_yields", new TradeEffects(service));
        context.RegisterService<ICityTradeLinks>("trade_links", service);
        context.RegisterService<Ariel.Ai.IAiValuer<Ariel.Ai.CivicSubject>>("civic_valuer", new TradeCivicValuer());
    }
}
internal sealed class TradeEffects(ITradeRouteService service) : IModifierSource
{
    // Routes follow cities' sizes (growth), running buildings, civics, techs, traits, relations, connections and
    // blockades, and the trade lines of the city's, its owner's and its team's other sources (TradeData.Effects).
    private static readonly IReadOnlyList<string> Own =
        CityStateDomains.NeverReadByBuildings.Where(d => d != CityStateDomains.Growth).ToArray();

    /// <summary>What the routes never read, as far as the building seams their running buildings ask, and every other
    /// source of the city, player and team calculations whose trade lines they weigh, never read it either.</summary>
    public IReadOnlyList<string>? UnreadDomains(ContentDb content)
    {
        var unread = CityStateDomains.UnreadThroughBuildings(Own, content);
        foreach (var scope in TradeData.EffectScopes) unread = ModifierSources.UnreadThroughCalculation(unread, content, scope, this);
        return unread;
    }
    /// <summary>Only city calculations.</summary>
    public bool ContributesTo(ModifierScope scope) => scope == ModifierScope.City;
    public void Contribute(ModifierContext context, ModifierSink sink)
    {
        if (context.Scope != ModifierScope.City || context.City is not { } city) return;
        var result = service.Calculate(context.Sim, city.Id);
        sink.AddYield("trade:routes", result.Yields);
    }
}
