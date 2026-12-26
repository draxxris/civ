namespace Ariel.Game;

/// <summary>Explicit lifecycle state of deferred turn execution on a <see cref="Simulation"/>.</summary>
public enum TurnExecutionState
{
    /// <summary>No deferred turn work is pending or running.</summary>
    Idle = 0,
    /// <summary>AI turns or turn rollover are waiting to run via <see cref="Simulation.RunPendingTurnWork"/> or
    /// <see cref="Simulation.BeginTurnWork"/>.</summary>
    PendingWork = 1,
    /// <summary>A background <see cref="TurnWork"/> fork is currently in flight.</summary>
    RunningBackground = 2,
}

/// <summary>
/// The rule work a command left waiting under <see cref="Simulation.DeferTurnWork"/>, run on a private copy of the
/// simulation so it can take as long as it needs on another thread: AI players moving and, once everyone has ended,
/// the turn rolling over and the next turn's leading AI moving. Nothing reads or writes the original while it runs.
/// <see cref="Simulation.CompleteTurnWork"/> takes the result back, which is exactly what running the work in place
/// would have produced.
/// </summary>
public sealed class TurnWork
{
    private readonly CancellationTokenSource _cts = new();

    internal TurnWork(Simulation fork, long version)
    {
        Fork = fork;
        Version = version;
    }

    internal Simulation Fork { get; }
    /// <summary>The original's command count when the copy was made; the result only fits that state.</summary>
    internal long Version { get; }
    /// <summary>Whether <see cref="Run"/> finished, so the result can be taken back.</summary>
    public bool Done { get; private set; }
    /// <summary>Whether cooperative cancellation has been requested for this background work.</summary>
    public bool IsCancellationRequested => _cts.IsCancellationRequested;

    /// <summary>Request cooperative cancellation so a background worker stops cleanly when abandoned.</summary>
    public void Cancel()
    {
        try { _cts.Cancel(); }
        catch (ObjectDisposedException) { }
    }

    /// <summary>Do the work. Call it once, from any thread.</summary>
    public void Run()
    {
        if (Done) throw new InvalidOperationException("Turn work already ran");
        try
        {
            Fork.RunPendingTurnWork(_cts.Token);
            Done = true;
        }
        finally
        {
            _cts.Dispose();
        }
    }
}

public sealed partial class Simulation
{
    private long _version;
    private bool _runningPendingTurnWork;
    private TurnWork? _activeTurnWork;

    /// <summary>When set, a command that ends a turn or hands a player to the AI only records that the turn must move
    /// on, and <see cref="HasPendingTurnWork"/> turns true; the AI moves and the turn rollover wait for
    /// <see cref="RunPendingTurnWork"/> or a <see cref="TurnWork"/>. A front end sets it to keep that work off its
    /// frame loop. The next command still applies after the work, so the game plays out the same either way. Not part
    /// of the rules: it is not saved, and a save made while work waits holds everything needed to do it. Lockstep
    /// peers hash between commands, so they must all agree on it.</summary>
    public bool DeferTurnWork { get; set; }

    private bool ShouldDeferTurnWork => DeferTurnWork && !_runningPendingTurnWork;

    /// <summary>Current lifecycle state of deferred turn execution on this simulation.</summary>
    public TurnExecutionState TurnExecutionState =>
        _activeTurnWork is not null ? TurnExecutionState.RunningBackground
        : HasPendingTurnWork ? TurnExecutionState.PendingWork
        : TurnExecutionState.Idle;

    /// <summary>Whether the turn can move on without a human: an AI player is due to move, or every player has ended
    /// and the turn can roll over. Only true between commands with <see cref="DeferTurnWork"/>, or after loading a
    /// save made then.</summary>
    public bool HasPendingTurnWork
    {
        get
        {
            // Front ends ask every frame, so this walks the order without allocating.
            var order = State.TurnOrder;
            if (order.Finished)
            {
                foreach (var player in State.Players)
                    if (!player.EndedTurn) return false;
                return true;
            }
            for (int s = order.Active; s < order.Segments.Count; s++)
            {
                bool human = false;
                foreach (int id in order.Segments[s])
                {
                    var player = State.PlayerById(id);
                    if (player.Ai == null) human = true;
                    else if (!player.EndedTurn) return true;
                }
                if (human) return false; // AiDue stops at the first segment with a human.
            }
            return false;
        }
    }

    /// <summary>Do the pending turn work in place, on this thread.</summary>
    public void RunPendingTurnWork() => RunPendingTurnWork(CancellationToken.None);

    internal void RunPendingTurnWork(CancellationToken cancellationToken)
    {
        using var kernel = EnterKernel();
        bool wasRunning = _runningPendingTurnWork;
        _runningPendingTurnWork = true;
        try { Proceed(mayAdvance: true, defer: false, cancellationToken: cancellationToken); }
        finally { _runningPendingTurnWork = wasRunning; }
        _activeTurnWork = null;
        _version++;
    }

    /// <summary>Copy the simulation for its pending turn work. Apply no command until the work is complete or
    /// abandoned: the result replaces the state wholesale.</summary>
    public TurnWork BeginTurnWork()
    {
        if (!HasPendingTurnWork) throw new InvalidOperationException("No turn work is pending");
        // Shared immutable geometry: materialize its lazy cache before two threads read it.
        _ = State.Grid.MaximumDistance;
        var (a, b, c, d) = Rng.State;
        var fork = new Simulation(Content, Settings, State.Clone(), DeterministicRng.Restore(a, b, c, d))
        {
            AiWaveLimit = AiWaveLimit,
            VerifyReadEpochs = VerifyReadEpochs,
            VerifyWrites = VerifyWrites,
            Profiler = Profiler,
        };
        fork.Events.CopyFrom(Events);
        var work = new TurnWork(fork, _version);
        _activeTurnWork = work;
        return work;
    }

    /// <summary>Cancel and forget an in-flight <see cref="TurnWork"/> fork (e.g. on save load or resync).</summary>
    public void AbandonTurnWork(TurnWork work)
    {
        work.Cancel();
        if (ReferenceEquals(_activeTurnWork, work)) _activeTurnWork = null;
    }

    /// <summary>Take the finished work's state, random stream and events. Throws if a command applied since
    /// <see cref="BeginTurnWork"/>, since the result would erase it.</summary>
    public void CompleteTurnWork(TurnWork work)
    {
        if (!work.Done) throw new InvalidOperationException("Turn work has not run");
        if (work.Version != _version) throw new InvalidOperationException("The simulation changed while its turn work ran");
        if (ReferenceEquals(_activeTurnWork, work)) _activeTurnWork = null;
        EndReadEpoch();
        State.RestoreFrom(work.Fork.State);
        NoteStateReplaced();
        Rng.Set(work.Fork.Rng.State);
        Events.CopyFrom(work.Fork.Events);
        _version++;
    }
}
