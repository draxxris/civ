namespace Ariel.Client;

/// <summary>The first screen a launch builds once the catalog has loaded.</summary>
public enum LaunchEntry
{
    /// <summary>The new-game screen, as a player sees it.</summary>
    SetupScreen,
    /// <summary>The new-game screen, captured once it has drawn.</summary>
    SetupCapture,
    /// <summary>The multiplayer screen hosting a lobby, captured once it has drawn.</summary>
    LobbyCapture,
    /// <summary>One side of a two-process multiplayer smoke check: it hosts or joins a lobby with no screen of its own
    /// and builds the game the lobby agrees on.</summary>
    MultiplayerSmoke,
    /// <summary>A generated game, built straight from the command line's options.</summary>
    Game,
}

/// <summary>What the command line asks a launch for, as facts the host reads once at boot.</summary>
/// <param name="Headless">The engine runs without a display, so nothing can answer a prompt.</param>
/// <param name="SkipModManager">The player asked to start without the mod manager (<c>--skip-mod-manager</c>).</param>
/// <param name="Unattended">The run drives itself (a capture, an FPS probe, an inspection window, a hand-made scene or a
/// multiplayer smoke check): the command line already says what to start.</param>
/// <param name="Capture">The run takes screenshots.</param>
/// <param name="Stage">The capture stage (<c>setup</c> when none is named).</param>
/// <param name="Multiplayer">The run is one side of a multiplayer smoke check (<c>--mp host|join</c>).</param>
public readonly record struct LaunchRequest(bool Headless, bool SkipModManager, bool Unattended, bool Capture, string Stage,
    bool Multiplayer);

/// <summary>How a launch reaches its first screen, decided once at boot from the command line. A player's launch opens
/// the mod manager and then the setup screen; a run that already names what to start builds only that, so a capture of
/// the map, a scenario or a multiplayer check never builds the setup screen (or renders its map preview) it would throw
/// away a frame later.</summary>
/// <param name="Entry">The first screen built once the catalog has loaded.</param>
/// <param name="ShowModManager">Whether the mod manager opens before the catalog loads, for the player to choose mods.
/// Every other launch loads the saved selection straight away.</param>
public sealed record LaunchPlan(LaunchEntry Entry, bool ShowModManager)
{
    /// <summary>Whether the catalog load can begin before the theme is installed, so the theme's textures are painted
    /// or loaded while the catalog loads on worker threads. The mod manager builds controls at once and needs the
    /// theme first.</summary>
    public bool ThemeOverlapsCatalog => !ShowModManager;

    /// <summary>Whether the entry is a screen a player can return to when a game fails to start. Every other entry
    /// has nobody to tell, so a failure ends the run.</summary>
    public bool HasSetupScreen => Entry is LaunchEntry.SetupScreen or LaunchEntry.SetupCapture;

    public static LaunchPlan For(LaunchRequest request)
    {
        if (!request.Unattended)
            return new(LaunchEntry.SetupScreen, ShowModManager: !request.Headless && !request.SkipModManager);
        // A multiplayer check also takes a capture at the end, with no stage of its own, so it is decided first.
        var entry = request.Multiplayer ? LaunchEntry.MultiplayerSmoke
            : request.Capture && request.Stage == "lobby" ? LaunchEntry.LobbyCapture
            : request.Capture && request.Stage == "setup" ? LaunchEntry.SetupCapture
            : LaunchEntry.Game;
        return new(entry, ShowModManager: false);
    }
}
