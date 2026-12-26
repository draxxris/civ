using Ariel.BaseGame;
using Ariel.Game;
using Ariel.Net;
using Xunit;

namespace Ariel.Tests;

public class LockstepTests
{
    private static (LockstepSession a, LockstepSession b, Simulation simA, Simulation simB) Pair()
    {
        var hub = new InProcessHub();
        var simA = TestGame.Sim(); var simB = TestGame.Sim();
        var a = new LockstepSession(simA, new CommandCodec(simA.Content), hub.CreateEndpoint(), [0, 1], 0);
        var b = new LockstepSession(simB, new CommandCodec(simB.Content), hub.CreateEndpoint(), [0, 1], 1);
        return (a, b, simA, simB);
    }

    // Lockstep never goes idle on its own (empty batches keep ticks flowing), so pump a bounded number of rounds.
    private static void PumpAll(LockstepSession a, LockstepSession b, int rounds = 8)
    {
        for (int i = 0; i < rounds; i++) { a.Pump(); b.Pump(); }
    }

    [Fact]
    public void TwoPeersStayInSyncAndConverge()
    {
        var (a, b, simA, simB) = Pair();
        bool desync = false;
        a.Desync += _ => desync = true;
        b.Desync += _ => desync = true;

        var land = TestGame.FindLand(simA);
        a.Enqueue(new FoundCityCommand { Player = 0, Position = land });
        b.Enqueue(new SetResearchCommand { Player = 1, Tech = "base:mining" });
        PumpAll(a, b);
        a.Enqueue(new EndTurnCommand { Player = 0 });
        b.Enqueue(new EndTurnCommand { Player = 1 });
        PumpAll(a, b, 20);

        Assert.False(desync);
        Assert.Single(simA.State.Cities);
        Assert.Equal(2, simA.State.Turn);
        Assert.Equal(simA.ComputeHash(), simB.ComputeHash());
        Assert.True(a.Tick > 2);
    }

    [Fact]
    public void ContentMismatchFailsHandshakeBeforeAnyTickExecutes()
    {
        var hub = new InProcessHub();
        var simA = TestGame.Sim();
        var changed = Ariel.Modding.ModLoader.FromAssembly(
            new Ariel.Modding.ModManifest { Id = "base", Version = "different" },
            typeof(TestRulesetMod).Assembly, AppContext.BaseDirectory);
        var simB = new Simulation(Ariel.Modding.ModLoader.Build([changed]), new SimulationSettings());
        var a = new LockstepSession(simA, new CommandCodec(simA.Content), hub.CreateEndpoint(), [0, 1], 0);
        var b = new LockstepSession(simB, new CommandCodec(simB.Content), hub.CreateEndpoint(), [0, 1], 1);
        a.Pump();
        Assert.Contains("content mismatch", Assert.Throws<InvalidDataException>(() => b.Pump()).Message);
        Assert.Throws<InvalidDataException>(() => a.Pump());
        Assert.Equal(0, a.Tick);
        Assert.Equal(0, b.Tick);
    }

    [Fact]
    public void DivergentStateRaisesDesync()
    {
        var (a, b, simA, _) = Pair();
        bool desync = false;
        a.Desync += _ => desync = true;
        simA.State.Turn = 99; // simulate a nondeterminism bug
        a.Enqueue(new EndTurnCommand { Player = 0 }); // only ticks that apply commands are hashed
        PumpAll(a, b, 10);
        Assert.True(desync);
    }

    [Theory]
    [InlineData("{\"type\":\"no:such\",\"data\":{}}")]
    [InlineData("{ not json")]
    [InlineData("null")]
    public void AnUndecodableCommandIsRefusedAndNeverReplaysTheCommandsBeforeIt(string bad)
    {
        var hub = new InProcessHub();
        var sim = TestGame.Sim();
        var a = new LockstepSession(sim, new CommandCodec(sim.Content), hub.CreateEndpoint(), [0, 1], 0);
        a.Deliver(new NetMessage(NetMessageKind.Handshake, 0, 1, [], 0, sim.Content.ContentHash));
        a.Enqueue(new FoundCityCommand { Player = 0, Position = TestGame.FindLand(sim) });
        a.Pump(); // runs the agreed empty ticks and submits the city for tick 2
        Assert.Equal(2, a.Tick);
        // Peer 1's batch for tick 2 applies after peer 0's city and cannot be decoded; a null batch follows.
        a.Deliver(new NetMessage(NetMessageKind.Commands, 2, 1, [bad], 0));
        a.Deliver(new NetMessage(NetMessageKind.Commands, 3, 1, null!, 0));

        a.Pump(maxTicks: 1);
        long applied = a.Applied;
        a.Pump(maxTicks: 1);

        Assert.Equal(4, a.Tick);
        Assert.Equal(applied, a.Applied);
        Assert.Single(sim.State.Cities);
    }

    /// <summary>Peer 0's session, with peer 1 played by hand through raw messages.</summary>
    private static (LockstepSession a, Simulation sim, CommandCodec codec) WithScriptedPeer()
    {
        var hub = new InProcessHub();
        var sim = TestGame.Sim();
        var codec = new CommandCodec(sim.Content);
        var a = new LockstepSession(sim, codec, hub.CreateEndpoint(), [0, 1], 0);
        a.Deliver(new NetMessage(NetMessageKind.Handshake, 0, 1, [], 0, sim.Content.ContentHash));
        a.Pump(); // runs the agreed empty ticks; tick 2 waits for peer 1
        Assert.Equal(2, a.Tick);
        return (a, sim, codec);
    }

    [Fact]
    public void A_peers_first_batch_for_a_tick_stands_and_a_different_second_one_is_a_fault()
    {
        var (a, sim, codec) = WithScriptedPeer();
        var land = TestGame.FindLand(sim);
        string found = codec.Encode(new FoundCityCommand { Player = 1, Position = land });
        a.Deliver(new NetMessage(NetMessageKind.Commands, 2, 1, [], 0));
        a.Deliver(new NetMessage(NetMessageKind.Commands, 2, 1, [found], 0));
        a.Deliver(new NetMessage(NetMessageKind.Commands, 2, 1, [], 0)); // an identical repeat is harmless

        a.Pump(maxTicks: 1);

        Assert.Equal(3, a.Tick);
        Assert.Empty(sim.State.Cities);
        Assert.Contains("second, different batch for tick 2", a.LastFault);
    }

    [Fact]
    public void A_relayed_batch_claiming_to_be_the_local_peers_is_ignored()
    {
        var (a, sim, codec) = WithScriptedPeer();
        string found = codec.Encode(new FoundCityCommand { Player = 0, Position = TestGame.FindLand(sim) });
        a.Deliver(new NetMessage(NetMessageKind.Commands, 4, 0, [found], 0)); // before peer 0 submits tick 4 itself
        for (int t = 2; t <= 4; t++) a.Deliver(new NetMessage(NetMessageKind.Commands, t, 1, [], 0));

        a.Pump();

        Assert.Equal(5, a.Tick);
        Assert.Empty(sim.State.Cities);
    }

    [Fact]
    public void A_far_future_batch_cannot_keep_a_departed_peer_a_member()
    {
        var (a, _, _) = WithScriptedPeer();
        a.Deliver(new NetMessage(NetMessageKind.Commands, 2, 1, [], 0));
        a.Deliver(new NetMessage(NetMessageKind.Commands, int.MaxValue - 1, 1, [], 0));
        Assert.Equal(2, a.LastBatchTick(1));
        Assert.Contains("beyond", a.LastFault);

        a.RemovePeer(1, a.LastBatchTick(1));
        a.Pump(maxTicks: 10); // alone, the session would run ticks forever: bound it

        Assert.Equal(12, a.Tick);
    }

    [Fact]
    public void A_late_handshake_and_a_revised_hash_cannot_stop_or_desync_the_game()
    {
        var (a, sim, codec) = WithScriptedPeer();
        bool desync = false;
        a.Desync += _ => desync = true;
        a.Deliver(new NetMessage(NetMessageKind.Handshake, 0, 1, [], 0, "some other content"));
        a.Enqueue(new SetResearchCommand { Player = 0, Tech = "base:mining" }); // goes out for tick 4
        for (int t = 2; t <= 4; t++) a.Deliver(new NetMessage(NetMessageKind.Commands, t, 1, [], 0));
        a.Pump(maxTicks: 3);
        Assert.Equal(5, a.Tick);
        var copy = SaveGame.Load(sim.Content, SaveGame.Save(sim));

        a.Deliver(new NetMessage(NetMessageKind.Hash, 4, 1, [], copy.ComputeHash()));
        a.Deliver(new NetMessage(NetMessageKind.Hash, 4, 1, [], 12345));

        Assert.False(desync);
    }

    [Fact]
    public void InProcessHub_stamps_true_sender_on_broadcast_and_direct_send()
    {
        var hub = new InProcessHub();
        var host = hub.CreateEndpoint();
        var guest = hub.CreateEndpoint();
        var received = new List<NetMessage>();
        host.Received += received.Add;

        guest.Broadcast(NetMessage.OfText(NetMessageKind.Chat, peer: 99, "broadcast"));
        guest.SendTo(0, NetMessage.OfText(NetMessageKind.Chat, peer: 99, "direct"));
        host.Poll();

        Assert.Equal(2, received.Count);
        Assert.All(received, m => Assert.Equal(1, m.Peer));
        Assert.Equal(NetMessage.Everyone, received[0].To);
        Assert.Equal(0, received[1].To);
    }

    [Fact]
    public void Phase_transitions_from_AwaitingHandshake_to_Running_and_Faulted()
    {
        var (a, b, _, _) = Pair();
        Assert.Equal(LockstepPhase.AwaitingHandshake, a.Phase);
        Assert.Equal(LockstepPhase.AwaitingHandshake, b.Phase);

        PumpAll(a, b, 2);

        Assert.Equal(LockstepPhase.Running, a.Phase);
        Assert.Equal(LockstepPhase.Running, b.Phase);
        Assert.Null(a.FaultReason);

        var hub = new InProcessHub();
        var sim = TestGame.Sim();
        var c = new LockstepSession(sim, new CommandCodec(sim.Content), hub.CreateEndpoint(), [0, 1], 0);
        c.Deliver(new NetMessage(NetMessageKind.Handshake, 0, 1, [], 0, "wrong-hash"));
        Assert.Equal(LockstepPhase.Faulted, c.Phase);
        Assert.Contains("content mismatch", c.FaultReason);
    }

    [Fact]
    public void Rejoining_peer_retains_prior_membership_interval_for_late_hashes()
    {
        var (a, sim, _) = WithScriptedPeer();
        var desyncs = new List<int>();
        a.Desync += desyncs.Add;

        int cmdTick = a.NextSubmit;
        a.Enqueue(new SetResearchCommand { Player = 0, Tech = "base:mining" });
        for (int t = a.Tick; t <= cmdTick; t++) a.Deliver(new NetMessage(NetMessageKind.Commands, t, 1, [], 0));
        a.Pump(maxTicks: cmdTick - a.Tick + 1);
        Assert.Equal(cmdTick + 1, a.Tick);

        // Peer 1 leaves after cmdTick and later rejoins at tick 10 (without erasing its prior [0, cmdTick] interval).
        a.RemovePeer(1, cmdTick);
        a.Pump(maxTicks: 10 - a.Tick);
        Assert.Equal(10, a.Tick);
        a.AddPeer(1, fromTick: 10);

        // A command for tick 7 (the gap between memberships) is rejected.
        a.Deliver(new NetMessage(NetMessageKind.Commands, 7, 1, [], 0));
        Assert.Equal(cmdTick, a.LastBatchTick(1));
        Assert.Empty(desyncs);
    }

    [Fact]
    public void Multiple_SnapshotBefore_callbacks_for_same_tick_all_run_in_order()
    {
        var (a, _, _) = WithScriptedPeer();
        var order = new List<int>();
        int targetTick = a.NextSubmit;

        a.SnapshotBefore(targetTick, () => order.Add(1));
        a.SnapshotBefore(targetTick, () => order.Add(2));
        a.SnapshotBefore(targetTick, () => order.Add(3));

        for (int t = a.Tick; t < targetTick; t++) a.Deliver(new NetMessage(NetMessageKind.Commands, t, 1, [], 0));
        a.Pump();

        Assert.Equal([1, 2, 3], order);
    }

    [Fact]
    public void Departed_peer_does_not_suppress_desync_detection_among_remaining_peers()
    {
        var hub = new InProcessHub();
        var sim = TestGame.Sim();
        var codec = new CommandCodec(sim.Content);
        var a = new LockstepSession(sim, codec, hub.CreateEndpoint(), [0, 1, 2], 0);
        var desyncs = new List<int>();
        a.Desync += desyncs.Add;

        a.Deliver(new NetMessage(NetMessageKind.Handshake, 0, 1, [], 0, sim.Content.ContentHash));
        a.Deliver(new NetMessage(NetMessageKind.Handshake, 0, 2, [], 0, sim.Content.ContentHash));
        a.Pump(); // runs ticks 0, 1
        Assert.Equal(2, a.Tick);

        int cmdTick = a.NextSubmit;
        a.Enqueue(new SetResearchCommand { Player = 0, Tech = "base:mining" });
        for (int t = a.Tick; t <= cmdTick; t++)
        {
            a.Deliver(new NetMessage(NetMessageKind.Commands, t, 1, [], 0));
            a.Deliver(new NetMessage(NetMessageKind.Commands, t, 2, [], 0));
        }
        a.Pump(maxTicks: cmdTick - a.Tick + 1);
        Assert.Equal(cmdTick + 1, a.Tick);

        // Peer 1 reports a divergent hash for cmdTick; peer 2 disconnects without ever reporting its hash.
        a.Deliver(new NetMessage(NetMessageKind.Hash, cmdTick, 1, [], sim.ComputeHash() ^ 0xFF));
        Assert.Empty(desyncs); // still waiting on peer 2 while connected

        a.RemovePeer(2, lastTick: cmdTick);

        Assert.Equal([cmdTick], desyncs);
    }

    [Fact]
    public void Spurious_early_hash_for_empty_tick_is_pruned_when_tick_runs()
    {
        var (a, _, _) = WithScriptedPeer();
        var desyncs = new List<int>();
        a.Desync += desyncs.Add;

        // Peer 1 sends a spurious hash for tick 2 (which will have no commands) before tick 2 runs.
        a.Deliver(new NetMessage(NetMessageKind.Hash, 2, 1, [], 0xDEADBEEF));
        a.Deliver(new NetMessage(NetMessageKind.Commands, 2, 1, [], 0));
        a.Pump(maxTicks: 1); // runs empty tick 2 and prunes the spurious hash entry

        Assert.Equal(3, a.Tick);
        Assert.Empty(desyncs);
    }
}
