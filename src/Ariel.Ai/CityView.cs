using Ariel.Content;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Per-turn read-only snapshot of one city's economy, used to value what it should build.</summary>
internal sealed record CityView(City City, YieldVector Yields, int HappyMargin, int HealthMargin, int Threat, int Garrison)
{
    public int Production => (int)Math.Max(1, Yields.Production);
    public int Food => (int)Yields.Food;
    public int Commerce => (int)Yields.Commerce;
    public int Population => City.Population;

    public static CityView Build(AiContext ctx, City city)
    {
        var yield = ctx.Service<ICityYieldService>().Calculate(ctx.Sim, city.Id);
        var well = ctx.Service<ICityWellbeingService>().Calculate(ctx.Sim, city.Id);
        return new(city, yield.Yields, HappyMarginOf(well), well.Healthy - well.Unhealthy, ThreatOf(ctx, city), GarrisonOf(ctx, city));
    }
    /// <summary><see cref="HappyMargin"/> from the city's wellbeing alone, for a caller that reads nothing else of the
    /// view: it does not work out the city's yields.</summary>
    public static int HappyMarginOf(AiContext ctx, City city) => HappyMarginOf(ctx.Service<ICityWellbeingService>().Calculate(ctx.Sim, city.Id));
    private static int HappyMarginOf(CityWellbeing well) => well.Happy - well.Unhappy - well.Angry;
    public static int ThreatOf(AiContext ctx, City city) => ctx.ThreatAround(city.Position, 3);
    public static int GarrisonOf(AiContext ctx, City city) =>
        ctx.Sim.State.UnitsAt(city.Position).Count(u => u.Owner == ctx.PlayerId && ctx.Role(u) == UnitRole.Melee);
}

/// <summary>What a city is best at, from its yields compared with the empire's other cities.</summary>
internal enum CityFocus { General, Production, Military, Science, Commerce }

internal static class CityFocusRules
{
    /// <summary>A city leads with production when it has well above the empire's average production, and becomes the
    /// military city when it also has the empire's top production. High-commerce cities follow the leader's gold or science preference.
    /// Small empires (fewer than three cities) keep a general focus.</summary>
    public static CityFocus Focus(CityView v, IReadOnlyList<CityView> all, bool favorGold)
    {
        if (all.Count < 3) return CityFocus.General;
        long production = all.Sum(c => (long)c.Production), commerce = all.Sum(c => (long)Math.Max(0, c.Commerce));
        bool productive = v.Production * 100L * all.Count >= production * 130;
        bool rich = v.Commerce * 100L * all.Count >= commerce * 130;
        if (productive)
        {
            var top = all.OrderByDescending(c => c.Production).ThenBy(c => c.City.Id).First();
            return top.City.Id == v.City.Id ? CityFocus.Military : CityFocus.Production;
        }
        if (rich) return favorGold ? CityFocus.Commerce : CityFocus.Science;
        return CityFocus.General;
    }
}
