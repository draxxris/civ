using Ariel.Content;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>What the difference between two civic forecasts is worth to the computer player: the gold left over, the
/// other commerce, food surplus and production in <see cref="PlannerPoints"/>, and each city's room to grow before it
/// turns unhappy or unhealthy. Gold that no commerce rate can make up counts several times more.</summary>
internal static class CivicValue
{
    /// <summary>A civic is kept for many turns, so what it yields each turn is weighed several times over against the
    /// thresholds, which are on the scale of <see cref="CivicPlanner.Score"/>.</summary>
    private const int Weight = 3;

    /// <summary>Spare happiness or health beyond this adds nothing: the city will not grow into it soon.</summary>
    private const int Headroom = 2;

    /// <summary>Gold a turn that not even every coin of commerce covers ends in unpaid and disbanded units, so closing
    /// such a shortfall is worth this many times more than the same gold as surplus.</summary>
    private const int ShortfallWeight = 4;

    /// <summary>Added for ending a shortfall altogether, on the scale of the thresholds: it outweighs a leader's taste for
    /// a civic, however small the shortfall, since units go on disbanding until it ends.</summary>
    private const int SolvencyPoints = 300;

    private const int HappyPoints = 10, HealthPoints = 4, AngryPoints = 10, StarvingPoints = 30;

    public static int Of(ContentDb content, CivicSnapshot from, CivicSnapshot to)
    {
        long points = (to.NetGold - from.NetGold) * PlannerPoints.Gold(content);
        foreach (var type in content.Commerce)
            if (type.Key != FoundationCommerce.GoldKey)
                points += (to.CommerceHundredths[type] - from.CommerceHundredths[type]) * PlannerPoints.Of(type) / 100;
        points += (to.FoodSurplus - from.FoodSurplus) * PlannerPoints.Food + (to.Production - from.Production) * PlannerPoints.Production;
        points += Mood(to) - Mood(from);
        points += (Shortfall(from) - Shortfall(to)) * PlannerPoints.Gold(content) * ShortfallWeight;
        points *= Weight;
        if (Shortfall(from) > 0 && Shortfall(to) == 0) points += SolvencyPoints;
        else if (Shortfall(from) == 0 && Shortfall(to) > 0) points -= SolvencyPoints;
        return (int)Math.Clamp(points, -AiValuation.Limit, AiValuation.Limit);
    }

    private static long Shortfall(CivicSnapshot snapshot) => Math.Max(0, -snapshot.NetGoldAtFullRate);

    private static long Mood(CivicSnapshot snapshot)
    {
        long points = -(long)snapshot.AngryCitizens * AngryPoints - (long)snapshot.StarvingCities * StarvingPoints;
        foreach (var city in snapshot.Cities)
            points += Math.Min(Headroom, city.Happy - city.Unhappy) * HappyPoints + Math.Min(Headroom, city.Healthy - city.Unhealthy) * HealthPoints;
        return points;
    }
}
