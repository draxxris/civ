using Ariel.Client;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The launch plan: a player's launch opens the mod manager and the setup screen, and a run whose command line
/// already names what to start builds only that.</summary>
public sealed class LaunchPlanTests
{
    private static LaunchPlan Plan(bool unattended = false, bool capture = false, string stage = "setup",
        bool multiplayer = false, bool headless = false, bool skipModManager = false) =>
        LaunchPlan.For(new LaunchRequest(headless, skipModManager, unattended, capture, stage, multiplayer));

    [Fact]
    public void A_player_launch_opens_the_mod_manager_then_the_setup_screen()
    {
        var plan = Plan();
        Assert.Equal(LaunchEntry.SetupScreen, plan.Entry);
        Assert.True(plan.ShowModManager);
        Assert.False(plan.ThemeOverlapsCatalog);
        Assert.True(plan.HasSetupScreen);
    }

    [Theory]
    [InlineData(true, false)]
    [InlineData(false, true)]
    public void Headless_or_skipping_the_mod_manager_still_builds_the_setup_screen(bool headless, bool skip)
    {
        var plan = Plan(headless: headless, skipModManager: skip);
        Assert.Equal(LaunchEntry.SetupScreen, plan.Entry);
        Assert.False(plan.ShowModManager);
        Assert.True(plan.ThemeOverlapsCatalog);
    }

    [Theory]
    [InlineData("map")]
    [InlineData("city")]
    [InlineData("terrain")]
    [InlineData("diplomacy")]
    public void A_capture_of_a_game_stage_goes_straight_to_the_game(string stage)
    {
        var plan = Plan(unattended: true, capture: true, stage: stage);
        Assert.Equal(LaunchEntry.Game, plan.Entry);
        Assert.False(plan.ShowModManager);
        Assert.False(plan.HasSetupScreen);
    }

    [Fact]
    public void A_capture_of_the_setup_stage_builds_the_setup_screen() =>
        Assert.Equal(LaunchEntry.SetupCapture, Plan(unattended: true, capture: true).Entry);

    [Fact]
    public void A_capture_of_the_lobby_builds_the_lobby_and_no_setup_screen()
    {
        var plan = Plan(unattended: true, capture: true, stage: "lobby");
        Assert.Equal(LaunchEntry.LobbyCapture, plan.Entry);
        Assert.False(plan.HasSetupScreen);
    }

    /// <summary>The smoke check captures each side at the end with no stage named, which would otherwise read as a
    /// capture of the setup stage.</summary>
    [Fact]
    public void A_multiplayer_check_outranks_its_closing_capture() =>
        Assert.Equal(LaunchEntry.MultiplayerSmoke, Plan(unattended: true, capture: true, multiplayer: true).Entry);

    /// <summary>An FPS probe, an inspection window or a hand-made scene leaves the stage at its default and takes no
    /// capture of the setup screen, so it starts the game.</summary>
    [Fact]
    public void An_unattended_run_without_a_capture_starts_the_game() =>
        Assert.Equal(LaunchEntry.Game, Plan(unattended: true).Entry);
}
