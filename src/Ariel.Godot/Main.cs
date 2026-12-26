using System.Text.Json;
using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>Godot entry point: selects mods, loads them once, then opens the screen the <see cref="LaunchPlan"/> names
/// (setup for a player, the game or a capture's screen for a run that says what to start) and the game.</summary>
public partial class Main : Node3D
{
    private enum AppScreen { None, ModManager, LoadingCatalog, Setup, MultiplayerLobby, StartingGame, InGame }

    private DebugOptions _debug = DebugOptions.Parse(OS.GetCmdlineUserArgs());
    /// <summary>How this launch reaches its first screen, decided in <see cref="_Ready"/> from the command line.</summary>
    private LaunchPlan _plan = null!;
    private AppScreen _screen;
    private readonly Queue<string> _screenshotStages = new();
    private readonly Label _status = new() { Text = "Loading mods…" };
    private Task<GameCatalog>? _loading;
    private Task<GameSession>? _starting;
    private Task<MultiplayerGame>? _startingMultiplayer;
    private Ariel.Net.ITransport? _startingTransport;
    private MultiplayerScreen? _multiplayerScreen;
    private MultiplayerGame? _multiplayer;
    private DebugMultiplayer? _debugMultiplayer;
    private GameCatalog? _catalog;
    private IconCache? _icons;
    private ViewAssets? _viewAssets;
    private readonly ShaderWarmup _shaderWarmup = new();
    private SetupScreen? _setup;
    private GameView? _game;
    /// <summary>Music and sounds for the whole run; null when audio is off (unattended runs and headless).</summary>
    private AudioDirector? _audio;
    private ISoundBoard Sounds => (ISoundBoard?)_audio ?? ISoundBoard.Silent;
    private int _framesSinceReady = -1;
    // Frames the current capture waits: --frames for the first, --pose-frames for each later --shots pose.
    private int _framesToWait = -1;
    private FpsProbe? _fpsProbe;
    private List<ShotSpec>? _shots;
    private int _shotIndex;
    private string? _shotPath;
    private string _shotName = "";
    private readonly List<Task<Error>> _pendingSaves = [];
    private Hex? _scenarioFocus;
    /// <summary>Whether the map was sized to the scenario file, so the scene is the whole world and starts blank.</summary>
    private bool _sceneWorld;
    /// <summary>How far a scene's own coordinates moved to fit the map it was sized to, so <c>--focus-tile</c> can keep
    /// using the numbers the file was written with.</summary>
    private (int Col, int Row) _sceneShift;

    public override void _Ready()
    {
        Ariel.Modding.StartupTrace.Mark("main ready");
        TerrainRenderer.Tuning = new TerrainTuning().WithOverrides(_debug.Tuning);
        TerrainRenderer.ScatterDensityScale = _debug.ScatterDensityScale;
        // The preferences first, so the command line's own switches below (scatter keeps, a probe's VSync) win.
        ScatterRenderer.SetDensity(Settings.Graphics.Scenery);
        DisplaySettings.Apply(GetWindow(), Settings.Graphics);
        Settings.Changed += OnSettingsChanged;
        if (_debug.TreeKeep is { } tree) ScatterRenderer.TreeKeep = tree;
        if (_debug.OtherKeep is { } other) ScatterRenderer.OtherKeep = other;
        if (_debug.FpsProbe)
        {
            if (DisplayServer.GetName() == "headless")
            {
                GD.PushError("--fps-probe needs a rendered display, not --headless.");
                GetTree().Quit(2);
                return;
            }
            GetWindow().Size = new Vector2I(1600, 900);
            DisplayServer.WindowSetVsyncMode(DisplayServer.VSyncMode.Disabled);
            GD.Print($"FPS probe: 1600x900, {RenderingServer.GetVideoAdapterName()}, VSync disabled.");
        }
        if (OS.GetCmdlineUserArgs().Contains("--screenshots"))
        {
            foreach (var stage in new[] { "setup", "map", "city", "civics", "research", "path", "world", "terrain", "rivers" }) _screenshotStages.Enqueue(stage);
            _debug = _debug.ForScreenshot(_screenshotStages.Dequeue());
            GetWindow().Size = new Vector2I(1600, 900);
            DisplayServer.WindowSetVsyncMode(DisplayServer.VSyncMode.Disabled);
        }
        _plan = PlanLaunch();
        StartAudio();
        var layer = new CanvasLayer();
        _status.AddThemeFontSizeOverride("font_size", 24);
        _status.Position = new Vector2(40, 40);
        layer.AddChild(_status);
        AddChild(layer);
        // Without the mod manager the catalog load starts first and the theme is painted while it runs on its worker
        // threads. Headless takes the same branch but waits for the load inside BeginModStartup, so it stays serial.
        if (_plan.ThemeOverlapsCatalog)
        {
            BeginModStartup();
            // A startup that already failed has queued its own quit; painting the theme would only delay the exit.
            if (_loading is not null) Ui.InstallTheme(GetWindow());
        }
        else
        {
            Ui.InstallTheme(GetWindow());
            BeginModStartup();
        }
        RenderingServer.SetDefaultClearColor(new Color(0.05f, 0.07f, 0.1f));
    }

    /// <summary>Music and sounds, except where nobody listens: headless, and unattended runs (captures, probes, smoke
    /// tests) unless <c>ARIEL_AUDIO=1</c> asks for it, to check or time audio in those runs. Until the mods load, only the
    /// client's own sounds (clicks, the menu theme) are found.</summary>
    private void StartAudio()
    {
        if (DisplayServer.GetName() == "headless") return;
        if (_debug.Unattended && System.Environment.GetEnvironmentVariable("ARIEL_AUDIO") != "1") return;
        _audio = new AudioDirector(new Audio.AudioLibrary(ClientSoundRoot, new Dictionary<string, string>()), Settings.Current);
        AddChild(_audio);
    }

    /// <summary>The client's own sounds and music (docs/AUDIO.md): plain files the engine does not import.</summary>
    private static string ClientSoundRoot => ClientFiles.Path("Sound");

    /// <summary>Stable bundled candidate order. User installations and ARIEL_MODS take priority per ID. An exported build
    /// has one place: its assemblies' folder also holds published manifests and data, but no art.</summary>
    private static IEnumerable<string> BundledRoots() => ClientFiles.Exported ? [ClientFiles.Root] :
    [
        System.IO.Path.GetDirectoryName(typeof(Main).Assembly.Location) ?? "",
        AppContext.BaseDirectory,
        ClientFiles.Root,
    ];

    private static IEnumerable<string> BundledModsRoots() =>
        BundledRoots().Select(root => System.IO.Path.Combine(root, Ariel.Composition.GameContent.ModsFolder));

    /// <summary>The optional mods the game ships beside the main ones: installed, but off until the player enables them.</summary>
    private static IEnumerable<string> BundledOptionalModsRoots() =>
        BundledRoots().Select(root => System.IO.Path.Combine(root, Ariel.Composition.GameContent.OptionalModsFolder));

    /// <summary>The first bundled location that holds the base modules. They ship with the game and are never
    /// replaced from user or environment mod folders.</summary>
    private static string RulesRoot()
    {
        var candidates = BundledRoots().Select(root => System.IO.Path.Combine(root, Ariel.Composition.GameContent.RulesFolder)).ToArray();
        return candidates.FirstOrDefault(System.IO.Directory.Exists) ?? candidates[0];
    }

    public override void _Process(double delta)
    {
        try
        {
            PollLoading();
            _audio?.Follow(_game?.Session);
            if (_debugMultiplayer?.Tick() is { } lobby) StartMultiplayer(lobby);
            PollStarting();
            // While a world generates the main thread only waits, so it compiles the game view's shaders. Not during the
            // catalog load: the compile competes with the load's worker threads and delays it.
            if (_screen == AppScreen.StartingGame) _shaderWarmup.Step();
            if (_game is { } shown && !shown.CanShow(shown.Session.Sim)) RebuildGameView(shown);
            if (_debugMultiplayer != null && _multiplayer != null && _framesSinceReady < 0 && _debugMultiplayer.Drive(_multiplayer))
            {
                GD.Print(_debugMultiplayer.Report);
                if (_debug.ScreenshotPath != null) _framesSinceReady = 0;
                else GetTree().Quit();
            }
            if (_fpsProbe is not null && _fpsProbe.Tick()) GetTree().Quit();
            if (_framesSinceReady >= 0)
            {
                if (++_framesSinceReady == 2 && _debug.Stage == "research")
                {
                    _game!.Ui.DebugShowResearchTooltip();
                }
                // A loaded game is shown by a new view, built after the capture's dialog opened on the old one.
                if (_framesSinceReady == 2 && _debug.Stage == "civics" && !_game!.Ui.DialogsOpen) OpenDebugPanel();
                if (_framesSinceReady >= (_framesToWait < 0 ? _debug.Frames : _framesToWait)) TakeScreenshot();
            }
        }
        catch (Exception error) when (_debug.Unattended)
        {
            GD.PrintErr(error.ToString());
            GetTree().Quit(1);
        }
    }

    private void PollLoading()
    {
        if (_loading is not { IsCompleted: true } task) return;
        _loading = null;
        if (task.IsFaulted)
        {
            GD.PrintErr(task.Exception?.ToString()); // the trace, for a bug report; the screen shows the message
            ModLoadFailed("Could not load mods:\n" + task.Exception?.GetBaseException().Message);
            return;
        }
        _catalog = task.Result;
        if (SetupError(_catalog) is { } error) { ModLoadFailed(error); return; }
        GD.Print($"Loaded {_catalog.Mods.Count} mods; content frozen.");
        _icons = new IconCache(_catalog);
        _audio?.Use(new Audio.AudioLibrary(ClientSoundRoot, _catalog.ModRoots));
        _viewAssets = null; // a reloaded catalog prepares its own when its first game starts
        _status.Visible = false;
        Enter();
    }

    private LaunchPlan PlanLaunch() => LaunchPlan.For(_debug.Launch(headless: DisplayServer.GetName() == "headless",
        skipModManager: OS.GetCmdlineUserArgs().Contains("--skip-mod-manager")));

    /// <summary>Build the plan's first screen. Only a player's launch and a capture of the setup stage build the setup
    /// screen; the other entries go straight to what the command line names.</summary>
    private void Enter()
    {
        switch (_plan.Entry)
        {
            case LaunchEntry.SetupScreen:
                ShowSetup();
                break;
            case LaunchEntry.SetupCapture:
                ShowSetup();
                if (_debug.SetupTab == "map")
                    _setup!.ShowMapTab(_debug.MapGenerator.Length == 0 ? null : ResolveMapGenerator(_debug.MapGenerator));
                else if (_debug.SetupTab.Length > 0) throw new ArgumentException($"Unknown setup tab '{_debug.SetupTab}'; use map.");
                // The map picture renders on a worker; the capture counts its frames once it shows.
                _setup!.PreviewShown += () => { if (_framesSinceReady < 0) _framesSinceReady = 0; };
                break;
            case LaunchEntry.LobbyCapture:
                ShowMultiplayer();
                _multiplayerScreen!.DebugHost();
                _framesSinceReady = 0;
                break;
            case LaunchEntry.MultiplayerSmoke:
                _debugMultiplayer = new DebugMultiplayer(_catalog!, _debug);
                break;
            case LaunchEntry.Game:
                Start(DebugGame());
                break;
        }
    }

    private ClientSettings? _settings;
    /// <summary>This computer's preferences, read once from the user data folder (see <see cref="ClientPreferences"/>).
    /// An unattended run draws with the default graphics and neither reads nor stores the remembered world choices, so a
    /// player's choices never change a capture or a benchmark; ARIEL_GRAPHICS names a preferences file whose graphics such a run uses instead, to capture a setting.</summary>
    private ClientSettings Settings => _settings ??= new ClientSettings(ClientPreferences.Load(PreferencesPath),
        !_debug.Unattended ? null
        : System.Environment.GetEnvironmentVariable("ARIEL_GRAPHICS") is { Length: > 0 } file ? ClientPreferences.Load(file).Graphics
        : new GraphicsPreferences(), rememberSetup: !_debug.Unattended);
    private ClientPreferences Preferences => Settings.Current;
    private static string PreferencesPath => System.IO.Path.Combine(OS.GetUserDataDir(), "preferences.json");

    /// <summary>A preference changed, from the setup screen or the in-game settings: store it and apply what belongs to
    /// the whole client. The game view applies its own graphics (<see cref="GameView"/>).</summary>
    private void OnSettingsChanged(ClientPreferences before)
    {
        var preferences = Settings.Current;
        _audio?.Apply(preferences);
        try { preferences.Save(PreferencesPath); }
        catch (Exception error) when (error is System.IO.IOException or UnauthorizedAccessException)
        {
            GD.PrintErr("Could not save the preferences: " + error.Message);
        }
        if (Settings.GraphicsFixed || before.Graphics == preferences.Graphics) return;
        DisplaySettings.Apply(GetWindow(), Settings.Graphics);
        if (before.Graphics.Scenery == preferences.Graphics.Scenery) return;
        ScatterRenderer.SetDensity(preferences.Graphics.Scenery);
        // The scenery is planted when the map is built, so a game on screen is built again; not from inside the
        // settings control's own signal, which belongs to the view being replaced.
        if (_game is not null) Callable.From(() =>
        {
            if (_game is not { } shown) return;
            RebuildGameView(shown, keepCamera: true);
            _game!.Ui.OpenSettings();
        }).CallDeferred();
    }

    /// <summary>Deterministically tears down the previous screen before entering <paramref name="next"/>.</summary>
    private void TransitionTo(AppScreen next)
    {
        _modManager?.QueueFree();
        _modManager = null;
        _setup?.QueueFree();
        _setup = null;
        _multiplayerScreen?.QueueFree();
        _multiplayerScreen = null;
        if (_game is { } shown)
        {
            _game = null;
            RemoveChild(shown);
            shown.QueueFree();
        }
        _multiplayer?.Dispose();
        _multiplayer = null;
        _status.Visible = next is AppScreen.LoadingCatalog or AppScreen.StartingGame;
        _screen = next;
    }

    private void ShowSetup()
    {
        using var trace = Ariel.Modding.StartupTrace.Phase("setup screen");
        TransitionTo(AppScreen.Setup);
        _setup = new SetupScreen(_catalog!, Settings);
        _setup.StartRequested += Start;
        _setup.ModsRequested += () => ShowModManager();
        _setup.MultiplayerRequested += ShowMultiplayer;
        AddChild(_setup);
    }

    private NewGameOptions DebugGame()
    {
        var defaults = _catalog!.DefaultOptions();
        var mapGenerator = _debug.MapGenerator.Length == 0 ? defaults.MapGenerator : ResolveMapGenerator(_debug.MapGenerator);
        if (_debug.FpsProbe) return defaults with
        {
            WorldSize = _catalog.WorldSizes.First(w => w.Name.Equals("Huge", StringComparison.OrdinalIgnoreCase)).Id,
            MapGenerator = mapGenerator, Seed = _debug.Seed,
        };
        var size = _debug.World.Length == 0 ? defaults.WorldSize : _catalog.WorldSizes.First(w =>
            w.Id == _debug.World || w.Name.Equals(_debug.World, StringComparison.OrdinalIgnoreCase)).Id;
        var options = defaults with { WorldSize = size, MapGenerator = mapGenerator, Opponents = _debug.Opponents, Seed = _debug.Seed };
        if (_debug.ScenarioFile is { } file && _debug.World.Length == 0 && DebugScenario.Frame(file) is { } scene)
        {
            // A hand-made scene gets a world of its own: the map is the scene plus a margin and does not wrap, and there is
            // nobody to play against, because the tiles outside the scene are cleared before it lands.
            _sceneWorld = true;
            _sceneShift = (scene.ShiftCol, scene.ShiftRow);
            GD.Print($"scene world {scene.Width} x {scene.Height} tiles, scene shifted by ({scene.ShiftCol}, {scene.ShiftRow})");
            options = options with { MapOverride = new MapSpec(scene.Width, scene.Height), Opponents = 0 };
        }
        return options;
    }

    private string ResolveMapGenerator(string value)
    {
        var generators = _catalog!.MapGenerators;
        var choice = generators.FirstOrDefault(g => string.Equals(g.Id, value, StringComparison.Ordinal))
            ?? generators.FirstOrDefault(g => string.Equals(ShortId(g.Id), value, StringComparison.Ordinal))
            ?? generators.FirstOrDefault(g => string.Equals(g.Name, value, StringComparison.OrdinalIgnoreCase));
        return choice?.Id ?? throw new ArgumentException($"Unknown map generator '{value}'.");
    }

    private static string ShortId(string id)
    {
        int separator = id.IndexOf(':');
        return separator < 0 ? id : id[(separator + 1)..];
    }

    private void Start(NewGameOptions options)
    {
        if (_screen == AppScreen.StartingGame) return;
        TransitionTo(AppScreen.StartingGame);
        _status.Text = "Generating world…";
        var catalog = _catalog!;
        int waveLimit = Preferences.AiWaveLimit;
        PrepareViewAssets();
        _starting = Task.Run(() =>
        {
            using var trace = Ariel.Modding.StartupTrace.Phase("game session start");
            return GameSession.Start(catalog, options, backgroundTurns: true, aiWaveLimit: waveLimit);
        });
    }

    public override void _Notification(int what)
    {
        // The scene tree is being deleted at exit: settle the view-asset jobs, free the game and release its dropped
        // engine wrappers while the engine is whole, not on the finalizer thread during teardown (docs/OPTIMIZE.md,
        // Pass S13).
        if (what != NotificationPredelete) return;
        _viewAssets?.Dispose();
        WrapperRelease.Run(this);
    }

    public override void _ExitTree()
    {
        _multiplayer?.Dispose();
        _multiplayer = null;
        if (_startingMultiplayer is { } starting)
        {
            _startingMultiplayer = null;
            var transport = _startingTransport;
            _startingTransport = null;
            transport?.Dispose();
            _ = starting.ContinueWith(static t =>
            {
                if (t.IsCompletedSuccessfully) t.Result.Dispose();
            }, TaskScheduler.Default);
        }
        WorkerPoolDrain.Wait();
    }

    /// <summary>Leave setup for the multiplayer screen; Back returns to setup.</summary>
    private void ShowMultiplayer()
    {
        TransitionTo(AppScreen.MultiplayerLobby);
        _multiplayerScreen = new MultiplayerScreen(_catalog!, Settings.MapSetup);
        _multiplayerScreen.Back += ShowSetup;
        _multiplayerScreen.Starting += StartMultiplayer;
        AddChild(_multiplayerScreen);
    }

    /// <summary>The lobby agreed on a game: build the same world as every other peer, off the game thread.</summary>
    private void StartMultiplayer(Lobby lobby)
    {
        if (_screen == AppScreen.StartingGame) { lobby.Dispose(); return; }
        TransitionTo(AppScreen.StartingGame);
        _status.Text = "Generating world…";
        var catalog = _catalog!;
        var start = lobby.Starting!;
        var transport = lobby.Release();
        _startingTransport = transport;
        int waveLimit = Preferences.AiWaveLimit;
        PrepareViewAssets();
        _startingMultiplayer = Task.Run(() =>
        {
            try { return MultiplayerGame.Create(catalog, transport, start, lobby.Chat, waveLimit); }
            catch
            {
                transport.Dispose();
                throw;
            }
        });
    }

    /// <summary>The content's view assets, started on worker threads by the first game to start so they overlap its
    /// world generation. Not when the catalog loads: on the setup screen the jobs would fill every core while the screen
    /// builds and draws its first frame, and a player may sit there for minutes.</summary>
    private ViewAssets PrepareViewAssets() => _viewAssets ??= new ViewAssets(_catalog!);

    private void PollStarting()
    {
        if (_startingMultiplayer is { IsCompleted: true } multiplayer)
        {
            _startingMultiplayer = null;
            _startingTransport = null;
            if (multiplayer.IsFaulted)
            {
                StartFailed(multiplayer.Exception);
                return;
            }
            var game = multiplayer.Result;
            game.DesyncDirectory = ProjectSettings.GlobalizePath("user://desync");
            Launch(game.Session, game);
            return;
        }
        if (_starting is not { IsCompleted: true } task) return;
        _starting = null;
        if (task.IsFaulted)
        {
            StartFailed(task.Exception);
            return;
        }
        Launch(task.Result, null);
    }

    /// <summary>Report a game that could not start. A launch with a setup screen returns to it; any other has nobody to
    /// tell and would wait forever on the message, so it fails.</summary>
    private void StartFailed(AggregateException? error)
    {
        string message = "Could not start the game:\n" + error?.GetBaseException().Message;
        if (_plan.HasSetupScreen)
        {
            ShowSetup();
            _status.Text = message;
            _status.Visible = true;
            return;
        }
        _status.Text = message;
        _status.Visible = true;
        GD.PrintErr(error?.ToString() ?? message);
        GetTree().Quit(1);
    }

    /// <summary>A loaded save of another map or seed: build the in-game screen again for it, before anything draws the
    /// new world with renderers sized and seeded for the old one.</summary>
    /// <param name="keepCamera">The same map is drawn again (new scenery), so the camera stays where it was.</param>
    private void RebuildGameView(GameView shown, bool keepCamera = false)
    {
        var pose = keepCamera ? shown.CameraPose : (CameraRig.Pose?)null;
        RemoveChild(shown);
        shown.QueueFree();
        _game = NewGameView(shown.Session, _multiplayer, pose);
        AddChild(_game);
    }

    private GameView NewGameView(GameSession session, MultiplayerGame? multiplayer, CameraRig.Pose? pose = null)
    {
        var view = new GameView(session, _icons!, PrepareViewAssets(), Sounds, Settings, multiplayer) { CarriedPose = pose };
        view.ExitRequested += ExitToSetup;
        return view;
    }

    /// <summary>Leave the game on screen for the setup screen: a networked game is left (the others carry on), and the
    /// session is dropped with any background turn it was running, which works on a copy of its own.</summary>
    private void ExitToSetup()
    {
        if (_screen != AppScreen.InGame) return;
        ShowSetup();
    }

    private void Launch(GameSession session, MultiplayerGame? multiplayer)
    {
        TransitionTo(AppScreen.InGame);
        _multiplayer = multiplayer;
        using (Ariel.Modding.StartupTrace.Phase("debug stage"))
            if (multiplayer == null) PrepareDebugStage(session); // debug stages edit the state directly, which would desync
        MapRenderer.LogTimings = _debug.Unattended || OS.GetCmdlineUserArgs().Contains("--trace-performance");
        TerrainRenderer.DebugMode = _debug.Unattended ? _debug.TerrainDebug : 0;
        _game = NewGameView(session, multiplayer);
        using (Ariel.Modding.StartupTrace.Phase("game view"))
            AddChild(_game);
        if (_debug.SaveToFile is { } saveTo && !session.SaveGame(saveTo)) GD.PrintErr(session.Message);
        if (_debug.LoadSaveFile is { } load && !session.LoadGame(load)) GD.PrintErr(session.Message);
        if (_debug.Zoom != 0) _game.DebugZoom(_debug.Zoom);
        FocusTerrainScreenshot(session);
        ApplyCaptureOptions(session);
        if (_debug.Stage == "path") _game.ForceHover(PathTarget(session));
        OpenDebugPanel();
        if (_debug.ScreenshotPath != null && multiplayer == null) _framesSinceReady = 0;
        if (_debug.AnimationFile is { } script) AddChild(new DebugAnimation(script, _game, session));
        if (_debug.Stats) RenderingServer.ViewportSetMeasureRenderTime(GetViewport().GetViewportRid(), true);
        if (_debug.FpsProbe)
        {
            var focus = TerrainShowcase.Focus(session);
            _game.DebugFocus(MapRenderer.PositionOf(focus));
            GD.Print($"FPS probe focus: {focus}; revealed huge map, seed {_debug.Seed}.");
            _fpsProbe = new FpsProbe(() => _game.DebugZoom(100));
        }
    }

    /// <summary>Command-line scene options: clean view, focus, camera pose, wireframe and the shot list.</summary>
    private void ApplyCaptureOptions(GameSession session)
    {
        if (!_debug.Unattended) return;
        if (_debug.Clean) _game!.SetClean();
        if (_scenarioFocus is { } scene) _game!.DebugFocus(MapRenderer.PositionOf(scene));
        if (FocusHex(session, _debug.Focus, _debug.FocusTile is { } t ? new[] { t.Col, t.Row } : null) is { } focus) _game!.DebugFocus(MapRenderer.PositionOf(focus));
        _game!.DebugView(_debug.Pitch, _debug.Yaw, _debug.Distance);
        if (_debug.Minimap is { } minimap) _game.Minimap.SetOptions(minimap);
        if (_debug.MinimapLarge) _game.Minimap.ToggleLarge();
        if (_debug.MinimapResources) _game.Minimap.TogglePicker();
        if (_debug.Wireframe) _game.Terrain.SetWireframe(true);
        if (_debug.ScreenshotPath == null) return;
        _shotPath = _debug.ScreenshotPath;
        _shotName = System.IO.Path.GetFileNameWithoutExtension(_shotPath);
        if (_debug.ShotsFile == null) return;
        _shots = ShotSpec.Load(_debug.ShotsFile);
        _shotIndex = 0;
        ApplyShot(session, _shots[0]);
    }

    private Hex? FocusHex(GameSession session, string? kind, int[]? tile)
    {
        var grid = session.Sim.State.Grid;
        if (tile is { Length: 2 })
        {
            // A scene-sized world moved the scene, so the flag keeps the coordinates the file was written with.
            int col = tile[0] + _sceneShift.Col, row = tile[1] + _sceneShift.Row;
            if (grid.TryTile(col, row, out var id)) return grid.HexOf(id);
            GD.PushWarning($"--focus-tile {tile[0]},{tile[1]} is off this {grid.Spec.Width} x {grid.Spec.Height} map; keeping the scene's own focus.");
            return null;
        }
        if (kind == null) return null;
        var hex = DebugFocusFinder.Find(session, kind);
        if (hex == null) GD.PushWarning($"--focus {kind}: nothing of that kind on this map; try another --seed or a --scenario.");
        else GD.Print($"focus {kind}: {hex}");
        return hex;
    }

    private void ApplyShot(GameSession session, ShotSpec shot)
    {
        _shotName = shot.Name;
        _shotPath = _debug.PathFor(shot.Name);
        if (FocusHex(session, shot.Focus, shot.FocusTile) is { } focus) _game!.DebugFocus(MapRenderer.PositionOf(focus));
        _game!.DebugView(shot.Pitch, shot.Yaw, shot.Distance);
        if (shot.TerrainDebug != null) _game.Terrain.SetDebugMode(DebugOptions.ParseTerrainDebug(shot.TerrainDebug));
        if (shot.Wireframe is { } wire) _game.Terrain.SetWireframe(wire);
    }

    private void WriteStats(string path)
    {
        var terrain = _game!.Terrain;
        var stats = new Dictionary<string, object?>
        {
            ["name"] = _shotName, ["seed"] = _debug.Seed, ["fps"] = Engine.GetFramesPerSecond(),
            // GPU time of the last measured frame; steadier than the FPS of a capture run.
            ["gpu_ms"] = Math.Round(RenderingServer.ViewportGetMeasuredRenderTimeGpu(GetViewport().GetViewportRid()), 2),
            ["tuning_overrides"] = _debug.Tuning, ["scatter"] = RenderStats.Scatter(),
            ["triangles"] = _game.Map.TriangleCounts(), ["heights"] = RenderStats.Heights(terrain.Snapshot, terrain.Field),
        };
        var json = JsonSerializer.Serialize(stats, new JsonSerializerOptions { WriteIndented = true });
        System.IO.File.WriteAllText(System.IO.Path.ChangeExtension(path, ".json"), json);
        GD.Print($"stats {_shotName}: {JsonSerializer.Serialize(stats)}");
    }

    /// <summary>Terrain inspection views: a mountain close-up or the actual east-west wrap line at x = 0.</summary>
    private void FocusTerrainScreenshot(GameSession session)
    {
        if (!_debug.Unattended) return;
        var state = session.Sim.State;
        if (_debug.Stage == "terrain")
        {
            // Offset the ridge from the left-hand unit panel and leave the coast in the close-up.
            _game!.DebugFocus(MapRenderer.PositionOf(TerrainShowcase.Focus(session)) + new Vector3(-1.5f, 0, 0.75f));
        }
        else if (_debug.Stage == "rivers")
        {
            _game!.DebugFocus(MapRenderer.PositionOf(TerrainShowcase.RiverFocus(session)));
        }
        else if (_debug.Stage == "peak")
        {
            int peak = Array.FindIndex(state.Plots, plot => plot.Kind == Ariel.Game.PlotKind.Peak);
            if (peak >= 0) _game!.DebugFocus(MapRenderer.PositionOf(state.Grid.HexOf(new TileId(peak))));
        }
        else if (_debug.Stage == "wrap")
        {
            _game!.DebugFocus(new Vector3(0, 0, (state.Map.Height - 1) * 0.75f));
        }
    }

    private void OpenDebugPanel()
    {
        if (_debug.Stage == "civics") _game!.Ui.ToggleGovernment();
        if (_debug.Stage == "research") _game!.Ui.ToggleResearch();
        bool dialog = _debug.ScreenshotPath != null && _game!.Ui.OpenDebugPanel(_debug.Stage);
        if (_debug.OpenScreen is { } name && !OpenScreen(name)) GetTree().Quit(1);
        // A stage that names no base dialog may name a registered screen (`--stage diplomacy`), the way the screens'
        // committed captures are taken.
        else if (_debug.OpenScreen is null && !dialog && _debug.ScreenshotPath != null && ScreenNamed(_debug.Stage) is { } screen)
            _game!.Ui.ToggleScreen(screen.Id);
        // On the civics dialog a press proposes a civic, so a capture can show what changing to it would do.
        foreach (var id in _debug.Press)
            if (_debug.Stage == "civics") _game!.Ui.ProposeCivic(id);
            else PressInScreen(id);
    }

    /// <summary>Screenshot runs can advance turns and open the city screen before the first frame.</summary>
    private void PrepareDebugStage(GameSession session)
    {
        if (_debug.FpsProbe) { RevealEverything(session); return; }
        if (!_debug.Unattended) return;
        PrepareCaptureScene(session);
        if (_debug.ScreenshotPath == null) return;
        Input.WarpMouse(new Vector2(700, 10));
        // A screen about other players needs someone to have met.
        if (_debug.OpenScreen != null || ScreenNamed(_debug.Stage, session) != null)
            foreach (var rival in session.Sim.State.Players.Where(p => p.Id != session.LocalPlayer))
                session.Sim.Rules().Relations.EstablishContact(session.Sim, session.Me.TeamId, rival.TeamId);
        if (_debug.Stage is "city" or "map-city" or "conquest" or "civics") FoundScreenshotCity(session);
        if (_debug.Stage == "conquest" && session.Sim.State.Cities.FirstOrDefault() is { } captured)
            captured.Extensions.Set(session.Sim.Content, new CityRuleState { Governance = CityGovernance.PendingConquest });
        for (int i = 0; i < _debug.Turns; i++)
        {
            session.EndTurn();
            session.WaitForOtherPlayers();
        }
        if (_debug.Stage == "city") OpenScreenshotCity(session);
    }

    private void PrepareCaptureScene(GameSession session)
    {
        if (_debug.Overlays is { } overlays) session.Overlays = overlays;
        if (_debug.Reveal) RevealEverything(session);
        if (_debug.ScenarioFile != null) _scenarioFocus = DebugScenario.Apply(session, _debug.ScenarioFile, _sceneWorld);
        else if (_debug.CustomScene) foreach (var plot in session.Sim.State.Plots) plot.Visible.Add(session.Me.TeamId);
        if (_debug.Stage == "terrain") TerrainShowcase.Prepare(session);
        if (_debug.Stage == "rivers")
        {
            RevealEverything(session);
            foreach (var plot in session.Sim.State.Plots) plot.Visible.Add(session.Me.TeamId);
        }
        if (_debug.DumpScenarioFile is { } dump) DebugScenario.Write(session, dump);
    }

    private static void FoundScreenshotCity(GameSession session)
    {
        var settler = session.Sim.State.Units.FirstOrDefault(u => u.Owner == session.LocalPlayer && session.DefOf(u).CanFoundCity);
        if (settler == null) return;
        session.SelectUnit(settler.Id);
        session.RunAction("found");
    }

    private static void OpenScreenshotCity(GameSession session)
    {
        var city = session.Sim.State.Cities.FirstOrDefault(c => c.Owner == session.LocalPlayer);
        if (city == null) return;
        session.SelectCity(city.Id);
        foreach (var choice in session.ProductionChoices(city).Where(p => p.Available).Take(3))
            session.Enqueue(city, choice.Kind, choice.Id, append: true);
    }

    /// <summary>A tile a few steps from the selected unit, to show the route preview.</summary>
    private static Hex? PathTarget(GameSession session)
    {
        if (session.Unit is not { } unit) return null;
        var grid = session.Sim.State.Grid;
        foreach (var hex in grid.Range(unit.Position, 6).OrderByDescending(h => grid.Distance(h, unit.Position)))
            if (session.PreviewAt(hex) is { } p && p.Path.Count >= 4) return hex;
        return null;
    }

    /// <summary>Screenshot aid: explore the whole map for the human team so terrain rendering can be inspected.</summary>
    private static void RevealEverything(GameSession session)
    {
        var visibility = session.Sim.Rules().Visibility;
        foreach (var tile in session.Sim.State.Grid.Tiles) visibility.RevealPlot(session.Sim, tile, session.Me.TeamId);
    }

    /// <summary>Opens a registered screen for a capture: by its id, or by its mod's id when that mod has one screen.
    /// An unknown name lists the screens this content has and fails the run.</summary>
    private bool OpenScreen(string name)
    {
        if (ScreenNamed(name) is { } match) { _game!.Ui.ToggleScreen(match.Id); return true; }
        GD.PrintErr($"--open-screen {name}: no such screen; registered: {string.Join(", ", _game!.Session.Screens.Screens.Select(s => s.Id))}");
        return false;
    }

    private IGameScreen? ScreenNamed(string name) => ScreenNamed(name, _game!.Session);

    /// <summary>The screen with this id, or the only screen of the mod with this id.</summary>
    private static IGameScreen? ScreenNamed(string name, GameSession session)
    {
        var screens = session.Screens.Screens;
        var byMod = screens.Where(s => s.Id.StartsWith(name + ":", StringComparison.Ordinal)).ToList();
        return screens.FirstOrDefault(s => s.Id == name) ?? (byMod.Count == 1 ? byMod[0] : null);
    }

    /// <summary>Presses the control with this id in the open screen, as a click would, for a capture of a state the
    /// screen only reaches through its own controls (a selected row, a chosen tab).</summary>
    private void PressInScreen(string id)
    {
        var screens = _game!.Session.Screens;
        var action = screens.View is { } view ? ViewWalk.ActionOf(view, id) : null;
        if (action is null || !screens.Press(action)) GD.PrintErr($"--press {id}: nothing to press with that id in {screens.OpenId ?? "no open screen"}");
    }

    private void TakeScreenshot()
    {
        _framesSinceReady = -1;
        var image = GetViewport().GetTexture().GetImage();
        var path = System.IO.Path.GetFullPath(_shotPath ?? _debug.ScreenshotPath!);
        System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path)!);
        if (_debug.Stats && _game != null) WriteStats(path);
        // Encode and write PNG on a background thread so multi-pose captures overlap PNG compression with the next pose's render.
        _pendingSaves.Add(Task.Run(() =>
        {
            using (image)
            {
                var error = image.SavePng(path);
                GD.Print($"screenshot {path}: {error}");
                return error;
            }
        }));
        if (AdvanceShotPose() || AdvanceStageTour()) return;
        int exitCode = 0;
        foreach (var save in _pendingSaves)
            if (save.GetAwaiter().GetResult() != Error.Ok) exitCode = 1;
        _pendingSaves.Clear();
        GetTree().Quit(exitCode);
    }

    private bool AdvanceShotPose()
    {
        if (_shots is null || ++_shotIndex >= _shots.Count) return false;
        ApplyShot(_game!.Session, _shots[_shotIndex]);
        _framesSinceReady = 0;
        _framesToWait = _debug.PoseFrames;
        return true;
    }

    private bool AdvanceStageTour()
    {
        if (_screenshotStages.Count == 0) return false;
        TransitionTo(AppScreen.None);
        _debug = _debug.ForScreenshot(_screenshotStages.Dequeue());
        _plan = PlanLaunch();
        Enter();
        return true;
    }
}
