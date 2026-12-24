namespace Ariel.Client;

/// <summary>This computer's preferences while the client runs, with one owner (<see cref="Main"/>, which stores them)
/// and any number of screens that show or change them (the setup screen, the in-game settings). A change reaches every
/// listener through <see cref="Changed"/>.</summary>
internal sealed class ClientSettings(ClientPreferences preferences, GraphicsPreferences? fixedGraphics, bool rememberSetup = true)
{
    public ClientPreferences Current { get; private set; } = preferences;

    /// <summary>The graphics the client draws with: the player's, or, for an unattended run (captures, benchmarks,
    /// probes), fixed ones that do not depend on what this computer's player chose.</summary>
    public GraphicsPreferences Graphics => fixedGraphics ?? Current.Graphics;

    /// <summary>Whether the graphics in effect are fixed for an unattended run.</summary>
    public bool GraphicsFixed => fixedGraphics is not null;

    /// <summary>The pace units move at (<see cref="ClientPreferences.MoveTimeScale"/>): the player's, or the default for an
    /// unattended run.</summary>
    public float MoveTimeScale => (rememberSetup ? Current : new()).MoveTimeScale;

    /// <summary>Raised after a change with the preferences before it.</summary>
    public event Action<ClientPreferences>? Changed;

    public void Set(ClientPreferences preferences)
    {
        if (preferences == Current) return;
        var before = Current;
        Current = preferences;
        Changed?.Invoke(before);
    }

    public void Set(Func<ClientPreferences, ClientPreferences> change) => Set(change(Current));

    /// <summary>The world choices the setup screens start from: the remembered ones, or none for an unattended run,
    /// whose captures must not depend on what this computer's player last chose.</summary>
    public MapSetupPreferences MapSetup => rememberSetup ? Current.MapSetup : new();

    /// <summary>What the minimap starts out showing; the defaults for an unattended run.</summary>
    public MinimapOptions Minimap => rememberSetup ? Current.Minimap : new();

    public void RememberMinimap(MinimapOptions options)
    {
        if (rememberSetup) Set(p => p with { Minimap = options });
    }

    /// <summary>Remember a world choice for the next setup; an unattended run remembers nothing.</summary>
    public void RememberMapSetup(Func<MapSetupPreferences, MapSetupPreferences> change)
    {
        if (rememberSetup) Set(p => p with { MapSetup = change(p.MapSetup) });
    }
}
