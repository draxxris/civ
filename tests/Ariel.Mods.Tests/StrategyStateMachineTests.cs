using Ariel.Ai;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The posture transitions of <see cref="StrategyStateMachine"/>: emergencies and wars in priority order,
/// and peacetime postures that change only on a review turn.</summary>
public sealed class StrategyStateMachineTests
{
    private static StrategySignals Peace(int cities = 4, int turn = 60, bool review = true, int limit = 3) =>
        new(AtWar: false, ThreatenedCities: 0, Cities: cities, PreparingWar: false, WarDiscouraged: false,
            Crisis: StrategicCrisis.None, Turn: turn, ExpandCityLimit: limit, ReviewDue: review);

    [Fact]
    public void Defend_outranks_a_severe_crisis_which_outranks_war()
    {
        var threatened = Peace() with { AtWar = true, ThreatenedCities = 2, Crisis = StrategicCrisis.Severe };
        Assert.Equal(StrategicPosture.Defend, StrategyStateMachine.Next(StrategicPosture.TotalWar, threatened));
        var strike = Peace() with { AtWar = true, ThreatenedCities = 1, Crisis = StrategicCrisis.Severe };
        Assert.Equal(StrategicPosture.Stabilize, StrategyStateMachine.Next(StrategicPosture.TotalWar, strike));
        var mild = Peace() with { AtWar = true, Crisis = StrategicCrisis.Mild };
        Assert.Equal(StrategicPosture.TotalWar, StrategyStateMachine.Next(StrategicPosture.Develop, mild));
    }

    [Fact]
    public void Preparing_war_yields_to_discouragement_and_then_to_a_mild_crisis()
    {
        var preparing = Peace(review: false) with { PreparingWar = true };
        Assert.Equal(StrategicPosture.PrepareWar, StrategyStateMachine.Next(StrategicPosture.Develop, preparing));
        Assert.Equal(StrategicPosture.Develop,
            StrategyStateMachine.Next(StrategicPosture.Develop, preparing with { WarDiscouraged = true }));
        Assert.Equal(StrategicPosture.Stabilize,
            StrategyStateMachine.Next(StrategicPosture.Develop, preparing with { WarDiscouraged = true, Crisis = StrategicCrisis.Mild }));
    }

    [Fact]
    public void Peacetime_posture_changes_only_on_review_turns()
    {
        // Below the city limit early on, a review picks Expand; at the limit (or late) it picks Develop.
        Assert.Equal(StrategicPosture.Expand, StrategyStateMachine.Next(null, Peace(cities: 2)));
        Assert.Equal(StrategicPosture.Develop, StrategyStateMachine.Next(StrategicPosture.Expand, Peace(cities: 3)));
        Assert.Equal(StrategicPosture.Develop, StrategyStateMachine.Next(StrategicPosture.Expand, Peace(cities: 2, turn: 90)));
        // Between reviews the current peacetime posture holds.
        Assert.Equal(StrategicPosture.Expand, StrategyStateMachine.Next(StrategicPosture.Expand, Peace(cities: 4, review: false)));
        Assert.Equal(StrategicPosture.Develop, StrategyStateMachine.Next(StrategicPosture.Develop, Peace(cities: 1, review: false)));
        // Leaving a war or emergency picks a peacetime posture at once, review or not.
        Assert.Equal(StrategicPosture.Expand, StrategyStateMachine.Next(StrategicPosture.TotalWar, Peace(cities: 2, review: false)));
    }

    [Fact]
    public void Expansion_limit_follows_personality()
    {
        Assert.Equal(3, AiPersonality.Balanced.ExpandCityLimit);
        Assert.Equal(4, AiPersonality.FromLeader(null, "expansionist").ExpandCityLimit);
        Assert.Equal(2, AiPersonality.FromLeader(null, "scientific").ExpandCityLimit);
    }

    [Fact]
    public void Posture_groupings_name_one_membership_each()
    {
        StrategicPosture? none = null;
        Assert.False(none.IsMilitary());
        Assert.True(((StrategicPosture?)StrategicPosture.Defend).IsMilitary());
        Assert.False(StrategicPosture.Defend.IsOffensive());
        Assert.True(StrategicPosture.Defend.IsFighting());
        Assert.True(StrategicPosture.Stabilize.IsEmergency());
        Assert.True(StrategicPosture.Expand.IsPeaceful());
    }
}
