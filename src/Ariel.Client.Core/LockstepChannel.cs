using Ariel.Game;
using Ariel.Net;

namespace Ariel.Client;

/// <summary>Lifecycle phase of a <see cref="LockstepChannel"/>.</summary>
public enum ChannelPhase { Active, Draining, Failed }

/// <summary>Explicit state of a <see cref="LockstepChannel"/>: <see cref="ChannelPhase.Active"/>,
/// <see cref="ChannelPhase.Draining"/> (draining held ticks before failing), or <see cref="ChannelPhase.Failed"/>.</summary>
public readonly record struct ChannelState(ChannelPhase Phase, string? Reason = null);

/// <summary>
/// A networked game: commands are checked here for an immediate answer, then queued in lockstep and applied, with every
/// other peer's, when the ticks that carry them complete. A pump stops after a tick that started a new turn, so the
/// session reads each turn's events before the event bus moves on, and after a tick that left turn work pending (see
/// <see cref="Simulation.DeferTurnWork"/>), which the session must finish first. A failed handshake stops the game and becomes
/// <see cref="Problem"/>; so does losing a peer, once the ticks already held have run (<see cref="FailAfterHeldTicks"/>);
/// a desync is the owner's to resolve (see <see cref="MultiplayerGame"/>).
/// </summary>
public sealed class LockstepChannel : ICommandChannel
{
    /// <summary>Most ticks one pump runs, so a frame never stalls.</summary>
    public const int MaxTicksPerPump = 64;

    private readonly LockstepSession _lockstep;

    public LockstepChannel(LockstepSession lockstep) => _lockstep = lockstep;

    public bool PlaysAbsentHumans => false;

    public ChannelState State { get; private set; } = new(ChannelPhase.Active);

    public string? Problem => State.Phase == ChannelPhase.Failed ? State.Reason : null;

    /// <summary>Report a problem once every tick that can still complete has run: a peer whose input every tick needs
    /// is gone, but the batches it sent before it went are held and still apply, so this peer ends where it did. Local
    /// commands are refused from now, since they could only go into ticks that never run.</summary>
    public void FailAfterHeldTicks(string problem)
    {
        if (State.Phase == ChannelPhase.Active)
            State = new ChannelState(ChannelPhase.Draining, problem);
    }

    public Submission Submit(Simulation sim, GameCommand command)
    {
        if (State.Phase != ChannelPhase.Active) return Submission.Rejected(State.Reason!);
        // The same checks run again when the command applies; the state may have moved on by then.
        if (!command.OutOfTurn && !sim.MayAct(command.Player)) return Submission.Rejected("Not your turn");
        if (command.Validate(sim) is { } error) return Submission.Rejected(error);
        _lockstep.Enqueue(command);
        return Submission.Queued;
    }

    public bool Pump(Simulation sim)
    {
        if (State.Phase == ChannelPhase.Failed) return false;
        long applied = _lockstep.Applied;
        int turn = sim.State.Turn;
        try
        {
            // Turn work a tick left pending must finish before the next tick: keep receiving, but run nothing.
            if (sim.HasPendingTurnWork) { _lockstep.Pump(maxTicks: 0); return false; }
            // Bounded: a peer left alone in lockstep needs nobody else's input and could run ticks forever.
            bool stalled = false;
            for (int i = 0; i < MaxTicksPerPump && State.Phase != ChannelPhase.Failed && sim.State.Turn == turn && !sim.HasPendingTurnWork; i++)
                if (_lockstep.Pump(maxTicks: 1) == 0) { stalled = true; break; }
            // Nothing more arrives from a lost peer, so a tick that cannot run now never will.
            if (stalled && State.Phase == ChannelPhase.Draining)
                State = new ChannelState(ChannelPhase.Failed, State.Reason);
        }
        catch (InvalidDataException e) { State = new ChannelState(ChannelPhase.Failed, e.Message); }
        // A rule that throws while a tick applies stops this game here, once, rather than on every frame.
        catch (Exception e) when (e is not OutOfMemoryException) { State = new ChannelState(ChannelPhase.Failed, $"The game stopped: {e.Message}"); }
        return _lockstep.Applied != applied;
    }
}
