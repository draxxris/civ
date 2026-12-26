using System.Collections.Immutable;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;
using Xunit;
using CivicDef = Ariel.Content.Schema.CivicDef;

namespace Ariel.Mods.Tests;

/// <summary>A civic forecast says what a change would do, so it is checked against a twin game where the change is
/// really made.</summary>
public sealed class CivicForecastTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private const string Republic = "government:republic";

    private static Simulation Game(ContentDb content, ulong seed = 3) =>
        GameFactory.CreateAi(content, seed, era: "foundation:era_industrial",
            gameOptions: new(StringComparer.Ordinal) { ["foundation:gameoption_simulated_start"] = true });

    /// <summary>Change the player's civics for real, with no anarchy, and let its citizens be reassigned.</summary>
    private static void Switch(Simulation sim, int player, params string[] civics)
    {
        sim.Rules().Government.Impose(sim, player, civics);
        sim.Rules().CityWork.AssignPlayer(sim, player);
    }

    private static void AssertSame(CivicSnapshot expected, CivicSnapshot actual)
    {
        Assert.Equal(expected.Budget.Totals.OrderBy(p => p.Key), actual.Budget.Totals.OrderBy(p => p.Key));
        Assert.Equal(expected.Modifiers.Lines, actual.Modifiers.Lines);
        Assert.Equal(expected.Cities.ToArray(), actual.Cities.ToArray());
        Assert.Equal(expected.Hurries.ToArray(), actual.Hurries.ToArray());
        Assert.Equal(expected.Costs, actual.Costs);
        Assert.Equal(expected.CommerceHundredths, actual.CommerceHundredths);
        Assert.Equal((expected.Income, expected.Expenses, expected.NetGold, expected.NetGoldAtFullRate),
            (actual.Income, actual.Expenses, actual.NetGold, actual.NetGoldAtFullRate));
    }

    /// <summary>The civics measured on a game as it stands.</summary>
    private static CivicSnapshot Now(Simulation sim, int player) => sim.Rules().Government.Forecaster(sim, player)
        .Forecast([]).Before;

    [Theory]
    [InlineData(Republic)]
    [InlineData("government:hereditary_rule")]
    [InlineData("government:mercantilism")]
    [InlineData("religion:state_church")]
    public void The_forecast_is_what_really_happens(string civic)
    {
        var sim = Game(mods.Content);
        var twin = Game(mods.Content);
        var option = sim.Content.Get<CivicDef>(civic).Option!;
        Assert.NotEqual(civic, sim.State.PlayerById(0).Civics.GetValueOrDefault(option));
        var forecast = sim.Rules().Government.Forecaster(sim, 0).Forecast([civic]);
        Switch(twin, 0, civic);
        AssertSame(forecast.After, Now(twin, 0));
        Assert.Equal(forecast.After.NetGold, twin.Rules().Economy.Calculate(twin, 0).NetGold);
    }

    [Fact]
    public void A_plain_forecast_has_the_same_figures_as_a_detailed_one()
    {
        var sim = Game(mods.Content);
        var forecaster = sim.Rules().Government.Forecaster(sim, 0);
        var plain = forecaster.Forecast([Republic], detail: false).After;
        var detailed = forecaster.Forecast([Republic]).After;
        Assert.Empty(plain.Budget.Lines);
        Assert.Equal(detailed.Cities.ToArray(), plain.Cities.ToArray());
        Assert.Equal(detailed.CommerceHundredths, plain.CommerceHundredths);
        Assert.Equal((detailed.Income, detailed.Expenses, detailed.NetGold, detailed.NetGoldAtFullRate),
            (plain.Income, plain.Expenses, plain.NetGold, plain.NetGoldAtFullRate));
    }

    [Fact]
    public void Proposing_nothing_changes_nothing_and_matches_the_live_figures()
    {
        var sim = Game(mods.Content);
        var forecast = sim.Rules().Government.Forecaster(sim, 0).Forecast([]);
        AssertSame(forecast.Before, forecast.After);
        Assert.Null(forecast.Anarchy);
        Assert.Equal(sim.Rules().Economy.Calculate(sim, 0).NetGold, forecast.Before.NetGold);
    }

    [Fact]
    public void Forecasting_and_the_review_that_uses_it_pass_the_kernels_checks()
    {
        var sim = Game(mods.Content);
        sim.State.Turn = 30;
        sim.VerifyReadEpochs = sim.VerifyWrites = true;
        // Every nation has ended its turn in a new game without a person; reopen one so that it may review.
        const int player = 0;
        sim.State.PlayerById(player).EndedTurn = false;
        var forecast = sim.Rules().Government.Forecaster(sim, player).Forecast([Republic]);
        Assert.NotEmpty(forecast.After.Cities);
        Assert.True(sim.TryApply(new Ariel.Ai.ReviewCivicGoalCommand { Player = player }, out var error), error);
    }

    [Fact]
    public void The_anarchy_it_reports_is_the_anarchy_that_follows()
    {
        var sim = Game(mods.Content);
        var twin = Game(mods.Content);
        var forecast = sim.Rules().Government.Forecaster(sim, 0).Forecast([Republic]);
        var cost = twin.Rules().Government.Calculate(twin, 0, [Republic]);
        Assert.True(cost.AnarchyTurns > 0);
        Assert.Equal((cost.AnarchyTurns, cost.CooldownTurns), (forecast.Switch.AnarchyTurns, forecast.Switch.CooldownTurns));
        twin.Rules().Government.Adopt(twin, 0, [Republic]);
        twin.Rules().CityWork.AssignPlayer(twin, 0);
        AssertSame(forecast.Anarchy!, Now(twin, 0));
        Assert.Equal(0, forecast.Anarchy!.Commerce == 0 ? 0 : forecast.Anarchy.Income);
    }

    [Fact]
    public void One_forecaster_answers_each_question_afresh()
    {
        var sim = Game(mods.Content);
        var shared = sim.Rules().Government.Forecaster(sim, 0);
        shared.Forecast([Republic]);
        AssertSame(sim.Rules().Government.Forecaster(sim, 0).Forecast(["government:hereditary_rule"]).After,
            shared.Forecast(["government:hereditary_rule"]).After);
    }

    [Fact]
    public void Asking_leaves_the_game_and_its_random_numbers_alone()
    {
        var sim = Game(mods.Content);
        ulong hash = sim.ComputeHash();
        var rng = sim.Rng.State;
        sim.Rules().Government.Forecaster(sim, 0).Forecast([Republic, "government:mercantilism"]);
        Assert.Equal(hash, sim.ComputeHash());
        Assert.Equal(rng, sim.Rng.State);
    }

    /// <summary>A mod's civic with a budget effect and an effect key no rule reads: both show, with no code for them.</summary>
    [Fact]
    public void A_mods_civic_is_forecast_without_being_named()
    {
        var republic = mods.Content.Get<CivicDef>(Republic);
        var probe = Copy(Copy(republic, nameof(ContentDef.Id), "probe:guildhall"), nameof(CivicDef.Effects),
            ImmutableArray.Create(
                new ModifierEffect { Scope = ModifierScope.Player, Key = "cities:count_maintenance_percent", Amount = -40 },
                new ModifierEffect { Scope = ModifierScope.City, Key = "probe:cheer", Amount = 3 }));
        var content = ModLoader.Build(mods.Sources.Append(new ModSource
        {
            Manifest = new() { Id = "probe", Version = "1", Dependencies = ["government"], References = ["government", "cities", "foundation", "research"] },
            Root = mods.Root, Instance = new Adds(probe),
        }));
        var sim = Game(content);
        var twin = Game(content);
        var forecast = sim.Rules().Government.Forecaster(sim, 0).Forecast(["probe:guildhall"]);
        Assert.Contains(forecast.After.Modifiers.Lines, l => l.Key == "probe:cheer" && l.Amount == 3 * forecast.After.Cities.Length);
        Assert.True(forecast.After.Budget.Total("economy:maintenance") < forecast.Before.Budget.Total("economy:maintenance"));
        Switch(twin, 0, "probe:guildhall");
        AssertSame(forecast.After, Now(twin, 0));
    }

    private static T Copy<T>(T definition, string property, object value) where T : ContentDef
    {
        var copy = (T)typeof(object).GetMethod("MemberwiseClone", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)!
            .Invoke(definition, null)!;
        typeof(T).GetProperty(property)!.SetValue(copy, value);
        return copy;
    }

    private sealed class Adds(CivicDef civic) : IMod
    {
        public void Register(IModContext context)
        {
            context.Content<ModifierKeyDef>().Register(new() { Id = "probe:cheer" });
            context.Content<CivicDef>().Register(civic);
        }
    }
}
