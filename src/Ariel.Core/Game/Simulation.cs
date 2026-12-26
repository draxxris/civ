using Ariel.Content;

namespace Ariel.Game;

/// <summary>Notified when <see cref="Simulation.ForkSpeculative"/> creates an isolated fork, so modules can clone
/// warm read-only caches (such as incremental sight) instead of rebuilding them from scratch on every fork.</summary>
public interface ISpeculativeForkListener
{
    /// <summary>Copy any warm per-simulation caches from <paramref name="source"/> to <paramref name="fork"/>.
    /// Called concurrently from worker threads while <paramref name="source"/> is read-only.</summary>
    void OnFork(Simulation source, Simulation fork);
}

/// <summary>Deterministic game setup, included in versioned saves.</summary>
public sealed record SimulationSettings
{
    /// <summary>Initial RNG seed.</summary>
    public ulong Seed { get; init; } = 1;
    /// <summary>Map dimensions and wrapping.</summary>
    public MapSpec Map { get; init; } = new(21, 21);
    /// <summary>Explicit map dimensions that override the world size's own, with wrapping taken from the world size. Debug
    /// scenes use it to draw a map exactly as large as the hand-made scene they place.</summary>
    public MapSpec? MapOverride { get; init; }
    /// <summary>Registered generator id. Empty selects the loaded ruleset default.</summary>
    public string MapGenerator { get; init; } = "";
    /// <summary>Player count.</summary>
    public int PlayerCount { get; init; } = 2;
    /// <summary>Civilization per player. Missing entries cycle through content in ordinal id order.</summary>
    public string[] Civilizations { get; init; } = [];
    /// <summary>World size definition, for rulesets that size the map from content instead of <see cref="Map"/>.</summary>
    public string? WorldSize { get; init; }
    /// <summary>Speed definition for feature rules.</summary>
    public string GameSpeed { get; init; } = "";
    /// <summary>Difficulty definition for feature rules.</summary>
    public string Handicap { get; init; } = "";
    /// <summary>Initial era, used for starting grants and build-time scaling.</summary>
    public string StartingEra { get; init; } = "";
    /// <summary>One leader per player in feature rulesets.</summary>
    public string[] Leaders { get; init; } = [];
    /// <summary>AI per player; missing or null means human.</summary>
    public string?[] PlayerAis { get; init; } = [];
    /// <summary>Team id per player; missing entries default to player id.</summary>
    public int[] PlayerTeams { get; init; } = [];
    /// <summary>How players share each turn.</summary>
    public TurnMode TurnMode { get; init; } = TurnMode.Simultaneous;
    /// <summary>Per-session game option overrides. Missing options use their ruleset defaults.</summary>
    public SortedDictionary<string, bool> GameOptions { get; init; } = new(StringComparer.Ordinal);
    /// <summary>The map generator's own settings by option id (<see cref="IMapGenerator.Options"/>), as text: a whole
    /// number or a choice id. <see cref="Resolve"/> fills every declared option's default and rejects anything the
    /// generator does not accept.</summary>
    public SortedDictionary<string, string> MapOptions { get; init; } = new(StringComparer.Ordinal);

    /// <summary>Resolve omitted identities and map option defaults once, before generation. Throws an
    /// <see cref="ArgumentException"/> for a map option the chosen generator does not accept.</summary>
    public SimulationSettings Resolve(ContentDb content)
    {
        string generator = Choose(content, SetupField.MapGenerator, MapGenerator, content.MapGenerators.All.FirstOrDefault()?.Id ?? "");
        return this with
        {
            MapGenerator = generator,
            GameSpeed = Choose(content, SetupField.GameSpeed, GameSpeed),
            Handicap = Choose(content, SetupField.Handicap, Handicap),
            StartingEra = Choose(content, SetupField.StartingEra, StartingEra),
            // An unregistered generator fails where the world is generated; its options are left for that message.
            MapOptions = content.MapGenerators.TryGet(generator, out var registered)
                ? Ariel.Content.MapOptions.Resolve(registered.Options, MapOptions, generator) : MapOptions,
        };
    }

    /// <summary>Map dimensions and wrapping, as the ruleset resolves them from these settings.</summary>
    public MapSpec ResolveMap(ContentDb content) => MapOverride ?? content.Ruleset.ResolveMap(content, this);

    private static string Choose(ContentDb content, SetupField field, string value, string fallback = "") =>
        value.Length > 0 ? value : SetupPolicies.Default(content, field) ?? fallback;
}

/// <summary>Headless deterministic simulation. Rules, commands and cross-mod services come from frozen content.</summary>
public sealed partial class Simulation
{
    /// <summary>Frozen ruleset contract.</summary>
    public ContentDb Content { get; }
    /// <summary>Authoritative state.</summary>
    public GameState State { get; }
    /// <summary>Resumable deterministic RNG.</summary>
    public DeterministicRng Rng { get; }
    /// <summary>Game setup with omitted identities resolved from the loaded ruleset.</summary>
    public SimulationSettings Settings { get; }
    /// <summary>Deterministic rule notification bus and non-authoritative presentation events.</summary>
    public DomainEventBus Events { get; }
    private readonly List<ITurnSystem> _systems;
    /// <summary>Optional timing of turn systems, AI planners, commands and kernel steps, for diagnostics. Not part of
    /// the rules: not saved or hashed, and copied by reference into the forks AI turns are planned on.</summary>
    public SimulationProfiler? Profiler { get; set; }

    /// <summary>Create a new game, generate plots, initialize teams, then let AI players act.</summary>
    public Simulation(ContentDb content, SimulationSettings settings)
        : this(content, settings.Resolve(content), new GameState(), new DeterministicRng(settings.Seed))
    {
        settings = Settings;
        State.Map = settings.ResolveMap(content);
        var generator = content.MapGenerators.Get(settings.MapGenerator);
        if (!generator.Fits(State.Map))
            throw new ArgumentException($"Map generator '{generator.Id}' needs a larger world than {State.Map.Width} by {State.Map.Height}.");
        InitializePlayers();
        State.Plots = Enumerable.Range(0, State.Grid.Count).Select(_ => new Plot()).ToArray();
        generator.Generate(State.Map, State.Plots, Rng, content, settings.PlayerCount,
            new MapOptionValues(settings.MapOptions));
        Content.Ruleset.Validate(this);
        State.RebuildIndexes();
        Content.Ruleset.Complete(this);
        StartGame();
    }
    internal Simulation(ContentDb content, SimulationSettings settings, GameState state, DeterministicRng rng, List<ITurnSystem>? systems = null)
    {
        Content = content; Settings = settings; State = state; Rng = rng;
        if (systems is not null) _systems = systems;
        else
        {
            _systems = content.TurnSystems.All.OrderBy(s => s.Order).ThenBy(s => s.Id, StringComparer.Ordinal).ToList();
            if (_systems.Any(s => s.Order >= TurnPhase.PlayerBegin && s.Order < TurnPhase.Map && s is not IPlayerTurnSystem))
                throw new InvalidDataException("Player phase systems must implement IPlayerTurnSystem");
        }
        Events = new(this);
    }
    /// <summary>Run ruleset content validation and all registered extension-state validators on a loaded or authored simulation.</summary>
    internal void ValidateLoaded()
    {
        Content.Ruleset.Validate(this);
        foreach (var validator in Content.Services.Get<IStateComponentValidator>())
            validator.Validate(this);
    }
    private void InitializePlayers()
    {
        if (Settings.PlayerCount <= 0) throw new ArgumentOutOfRangeException(nameof(Settings.PlayerCount));
        Content.Ruleset.CreatePlayers(this);
        State.Teams.Sort((a, b) => a.Id.CompareTo(b.Id));
    }
    private void StartGame()
    {
        using var kernel = EnterKernel();
        using (OpenWriteWindow(null, "kernel:start")) Events.Publish(new TurnStarted(State.Turn));
        BeginTurnOrder();
    }
    /// <summary>The one service a loaded mod registered under <typeparamref name="T"/>, typically an interface of a mod's
    /// published API, or null when that mod is not loaded. Resolved once per content database; see
    /// <see cref="ServiceRegistry.Find{T}"/>.</summary>
    public T? Service<T>() where T : class => Content.Services.Find<T>();
    /// <summary>Whether a game option is enabled in this session, using its content default when unset.</summary>
    public bool IsOptionEnabled(string id) => Settings.GameOptions.TryGetValue(id, out bool enabled)
        ? enabled
        : Content.Ruleset.OptionDefault(Content, id);
    /// <summary>Team state for a player, including research and known techs.</summary>
    public Team TeamOf(int playerId) => State.TeamOf(playerId);
    /// <summary>Whether a player's team knows a technology.</summary>
    public bool KnowsTech(int playerId, string tech) => TeamOf(playerId).Techs.Contains(tech);
    /// <summary>Let every AI that has yet to move act and end its turn, in id order, ignoring turn segments. Independent
    /// players may plan concurrently, but the result is the same on every peer.</summary>
    public void RunAi()
    {
        using var kernel = EnterKernel();
        RunAi(State.Players.OrderBy(p => p.Id).Where(p => p.Ai != null && !p.EndedTurn).Select(p => p.Id).ToArray());
    }
    /// <summary>Let the given AI players act and end their turns, with the same result as running them one by one in
    /// the given order.</summary>
    private void RunAi(int[] players, CancellationToken cancellationToken = default)
    {
        if (players.Length == 0) return;
        // AI commands are the players' own top-level commands, even when an end-turn command advanced the turn.
        int depth = _commandDepth;
        _commandDepth = 0;
        using var suspended = SuspendWriteWindows();
        try
        {
            using (Profiler.Measure(ProfileKind.Kernel, SimulationProfiler.AiWaves)) AiTurnSpeculator.Run(this, players, cancellationToken);
        }
        finally { _commandDepth = depth; }
    }
    /// <summary>Plan the new turn's segments and start the first.</summary>
    private void BeginTurnOrder(CancellationToken cancellationToken = default)
    {
        using (OpenWriteWindow(KernelStateDomains.TurnProgressOnly, "kernel:turn_order"))
            State.TurnOrder = new TurnOrder { Segments = TurnOrder.Plan(State, Settings.TurnMode) };
        Proceed(mayAdvance: false, defer: false, cancellationToken: cancellationToken);
    }
    /// <summary>A player ended its turn or passed to the AI: move the turn on, or, with <see cref="DeferTurnWork"/>,
    /// leave the AI moves and the turn rollover for <see cref="RunPendingTurnWork"/> or a <see cref="TurnWork"/>.</summary>
    internal void ContinueTurn() => Proceed(mayAdvance: true, defer: ShouldDeferTurnWork);
    /// <summary>Move the turn on as far as it can go without a human: run the AI of the active segment, pass every
    /// segment whose players have all ended, and, once none is left, advance the turn when allowed. A run of segments
    /// with only AI players plans as one ordered batch, which gives the same result as one segment after another.
    /// The turn never advances from its own start, so an all-AI game does not recurse. Deferring stops before the
    /// first AI move or rollover; passing segments is cheap and still happens at once.</summary>
    private void Proceed(bool mayAdvance, bool defer, CancellationToken cancellationToken = default)
    {
        var order = State.TurnOrder;
        while (!order.Finished)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var ai = AiDue(out int last);
            if (ai.Length > 0)
            {
                if (defer) return;
                RunAi(ai, cancellationToken);
            }
            if (SegmentEnded(order))
                using (OpenWriteWindow(KernelStateDomains.TurnProgressOnly, "kernel:turn_order"))
                    while (SegmentEnded(order)) order.Active++;
            if (!order.Finished && order.Active <= last) return; // Humans of this segment still have to move.
        }
        if (mayAdvance && !defer && State.Players.All(p => p.EndedTurn))
        {
            cancellationToken.ThrowIfCancellationRequested();
            AdvanceTurn(cancellationToken);
        }
    }
    /// <summary>The AI players that move next, in order: those of the active segment and of every AI-only segment
    /// that follows it up to the next one with a human, which is <paramref name="last"/>.</summary>
    private int[] AiDue(out int last)
    {
        var order = State.TurnOrder;
        last = order.Active;
        while (last + 1 < order.Segments.Count && OnlyAi(order.Segments[last])) last++;
        return order.Segments.Skip(order.Active).Take(last - order.Active + 1)
            .SelectMany(s => s.Where(id => State.PlayerById(id) is { Ai: not null, EndedTurn: false })).ToArray();
    }
    private bool SegmentEnded(TurnOrder order) =>
        !order.Finished && order.Segments[order.Active].All(id => State.PlayerById(id).EndedTurn);
    /// <summary>The AI has played a player's turn: mark it ended, in a window that declares only the turn's progress,
    /// so that kept answers survive it.</summary>
    internal void MarkTurnEnded(int player)
    {
        using (OpenWriteWindow(KernelStateDomains.TurnProgressOnly, "kernel:end_turn")) State.PlayerById(player).EndedTurn = true;
    }
    private bool OnlyAi(int[] segment) => segment.All(id => State.PlayerById(id).Ai != null);
    /// <summary>Whether a player may issue commands now. A human acts only in its own segment; AI players are run by
    /// the simulation itself at their segment's start.</summary>
    public bool MayAct(int playerId) =>
        State.Players.All(p => p.Id != playerId) || State.PlayerById(playerId).Ai != null || State.TurnOrder.IsActing(playerId);
    /// <summary>Run one AI player's turn in place: its decisions, then any returned commands. Does not end its turn.</summary>
    internal void RunAiPlayer(int playerId)
    {
        using var kernel = EnterKernel();
        var player = State.PlayerById(playerId);
        List<GameCommand> decided;
        // An AI's read epochs end with its decisions, so nothing after them reads through a promise it made.
        try { decided = Content.PlayerAIs.Get(player.Ai!).Decide(this, player.Id).ToList(); }
        finally { EndReadEpoch(); }
        foreach (var cmd in decided) TryApply(cmd, out _);
    }
    /// <summary>Isolated copy of the state and RNG for speculative planning. It records its top-level commands.</summary>
    internal Simulation ForkSpeculative() => Fork(record: true);

    /// <summary>An isolated copy of the game for asking what a change would do: apply commands to it and query it.
    /// Nothing done to it reaches this game, its random numbers or its cached answers. Only reads this game, so it may
    /// be taken during an AI's turn. It costs a copy of the whole state.</summary>
    public Simulation ForkPreview()
    {
        var fork = Fork(record: false);
        // Whoever asks may itself be one of several threads, so the copy starts no parallel work of its own.
        fork.IsParallelAiTurn = true;
        return fork;
    }

    /// <summary>A preview copy that clones only the named player and its cities, sharing plots, units, teams, other
    /// players and cities, and sight state. Use only when commands on the copy mutate nothing outside that player and
    /// its cities (and never recompute sight).</summary>
    public Simulation ForkPlayerPreview(int playerId)
    {
        var (a, b, c, d) = Rng.State;
        return new Simulation(Content, Settings, State.CloneForPlayer(playerId), DeterministicRng.Restore(a, b, c, d), _systems)
        {
            Profiler = Profiler,
            VerifyReadEpochs = VerifyReadEpochs,
            VerifyWrites = VerifyWrites,
            IsParallelAiTurn = true,
        };
    }

    private Simulation Fork(bool record)
    {
        var (a, b, c, d) = Rng.State;
        var fork = new Simulation(Content, Settings, State.Clone(), DeterministicRng.Restore(a, b, c, d), _systems)
        {
            _recordedCommands = record ? new() : null,
            Profiler = Profiler,
            VerifyReadEpochs = VerifyReadEpochs,
            VerifyWrites = VerifyWrites,
        };
        foreach (var listener in Content.Services.Get<ISpeculativeForkListener>()) listener.OnFork(this, fork);
        return fork;
    }
    /// <summary>Top-level commands applied since recording started, with the RNG state before validation and after application.</summary>
    internal List<(GameCommand Command, (ulong, ulong, ulong, ulong) PreRng, (ulong, ulong, ulong, ulong) PostRng)>? _recordedCommands;
    /// <summary>Optional observer of top-level commands, used to measure what a speculative turn touched.</summary>
    internal ICommandObserver? CommandObserver { get; set; }
    private int _commandDepth;
    /// <summary>Whether this simulation is planning a player in a concurrent AI wave. Read-only planners should
    /// score serially in this scope to avoid nesting parallel work inside the wave. Not authoritative or saved.</summary>
    public bool IsParallelAiTurn { get; internal set; }
    /// <summary>Most AI players planned together in one speculative wave. One, the default, runs every AI strictly in
    /// turn, each planner scoring its candidates in parallel; wider waves plan later players on forks instead. A wave
    /// is specified to equal sequential play, so the width changes wall time, never results. One is the default
    /// because it was faster on every measured game (docs/OPTIMIZE.md, Pass 15): later plans conflicted and were
    /// thrown away too often. Not saved and not hashed, so each process, and each peer of a networked game, may
    /// choose its own; a host that sets it sets it again after loading. Front ends offer it as the experimental
    /// "parallel AI planning" preference and pass <see cref="AiWaveLimitFor"/>.</summary>
    public int AiWaveLimit { get; set; } = SequentialAiWaveLimit;
    /// <summary>The width that runs AI players one after another.</summary>
    public const int SequentialAiWaveLimit = 1;
    /// <summary>The wave width for the parallel AI planning preference: a quarter of the processors, from two to four.
    /// Pass 15 measured wider waves as ever slower, because later plans conflict and are discarded, so the width stays
    /// small; it is more than two only where there are cores to spare for the forks.</summary>
    public static int AiWaveLimitFor(bool parallelPlanning, int processors) =>
        parallelPlanning ? Math.Clamp(processors / 4, 2, 4) : SequentialAiWaveLimit;
    /// <summary>Apply a command a player issued, from a front end or the network: it must also be that player's move.
    /// Commands the rules issue themselves (turn systems, AI, effects) use <see cref="TryApply"/>.</summary>
    public bool TrySubmit(GameCommand cmd, out string? error)
    {
        if (!cmd.OutOfTurn && !MayAct(cmd.Player)) { error = "Not your turn"; return false; }
        return TryApply(cmd, out error);
    }
    /// <summary>Validate and apply; rejected commands must not change state.</summary>
    public bool TryApply(GameCommand cmd, out string? error)
    {
        // Only top-level commands are recorded; commands applied from inside another command replay with it.
        bool top = _commandDepth == 0;
        using var kernel = EnterKernel();
        // A command may write, so it ends any read epoch before it validates.
        EndReadEpoch();
        // A command applies after the turn work its predecessors left, exactly as if that work had not been deferred.
        if (top && ShouldDeferTurnWork && HasPendingTurnWork) RunPendingTurnWork();
        var observer = top ? CommandObserver : null;
        var preRng = Rng.State;
        // A reader may reopen its epoch after a rejection, so verification also holds rejections to their contract.
        ulong? before = VerifyReadEpochs && top ? ComputeHash() : null;
        _commandDepth++;
        try
        {
            error = cmd.Validate(this);
            if (error != null)
            {
                if (before is { } hash && ComputeHash() != hash)
                    throw new InvalidOperationException($"Rejected command {cmd.GetType().Name} changed the state");
                observer?.Rejected(this, cmd); return false;
            }
            observer?.Before(this, cmd);
            using var window = OpenWriteWindow(cmd.WriteDomains, cmd.GetType().Name);
            if (top && Profiler is { } profiler)
                using (profiler.Measure(ProfileKind.Command, cmd.GetType().Name)) cmd.Apply(this);
            else cmd.Apply(this);
        }
        finally { _commandDepth--; }
        if (top) { _recordedCommands?.Add((cmd, preRng, Rng.State)); _activeTurnWork = null; _version++; }
        observer?.After(this, cmd);
        return true;
    }
    /// <summary>Run ordered rules, end the old turn, clear presentation events, start the new turn, and run AI.</summary>
    public void AdvanceTurn() => AdvanceTurn(CancellationToken.None);

    internal void AdvanceTurn(CancellationToken cancellationToken)
    {
        EndReadEpoch();
        using var kernel = EnterKernel();
        // Inside an end-turn command, the rollover's systems open their own windows.
        using var suspended = SuspendWriteWindows();
        foreach (var system in _systems.Where(s => s.Order < TurnPhase.PlayerBegin))
        {
            cancellationToken.ThrowIfCancellationRequested();
            using (Profiler.Measure(ProfileKind.TurnSystem, system))
            using (OpenWriteWindow(system.WriteDomains, system.Id)) system.Run(this);
        }
        var playerSystems = _systems.Where(s => s.Order >= TurnPhase.PlayerBegin && s.Order < TurnPhase.Map).ToArray();
        foreach (var player in State.Players.OrderBy(p => p.Id))
            foreach (var system in playerSystems.Cast<IPlayerTurnSystem>())
            {
                cancellationToken.ThrowIfCancellationRequested();
                using (Profiler.Measure(ProfileKind.TurnSystem, system))
                using (OpenWriteWindow(system.WriteDomains, system.Id)) system.Run(this, player.Id);
            }
        foreach (var system in _systems.Where(s => s.Order >= TurnPhase.Map))
        {
            cancellationToken.ThrowIfCancellationRequested();
            using (Profiler.Measure(ProfileKind.TurnSystem, system))
            using (OpenWriteWindow(system.WriteDomains, system.Id)) system.Run(this);
        }
        cancellationToken.ThrowIfCancellationRequested();
        using (OpenWriteWindow(null, "kernel:rollover"))
        {
            Events.Publish(new TurnEnded(State.Turn));
            State.Turn++;
            foreach (var player in State.Players) player.EndedTurn = false;
            Events.BeginTurn();
            Events.Publish(new TurnStarted(State.Turn));
        }
        BeginTurnOrder(cancellationToken);
    }
    /// <summary>Hash all authoritative fields and RNG state; presentation events and caches are excluded.</summary>
    public ulong ComputeHash() => StateHasher.Hash(State, Rng);
}
