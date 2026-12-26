using Ariel.Client;
using Ariel.Game;
using Ariel.Net;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The pre-game lobby over the in-memory hub, through to a started game on every peer.</summary>
public sealed class LobbyTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private GameCatalog Catalog() => mods.Catalog;

    private static void Settle(params Lobby[] lobbies)
    {
        for (int i = 0; i < 10; i++) foreach (var l in lobbies) l.Poll();
    }

    private static void AssertSame(LobbyState a, LobbyState b) =>
        Assert.Equal(System.Text.Json.JsonSerializer.Serialize(a), System.Text.Json.JsonSerializer.Serialize(b));

    private (Lobby Host, Lobby Guest) Pair(GameCatalog catalog)
    {
        var hub = new InProcessHub();
        var setup = LobbySetup.Default(catalog) with { WorldSize = "foundation:worldsize_duel", Seed = 9 };
        var host = Lobby.Host(catalog, hub.CreateEndpoint(), "Ada", setup);
        var guest = Lobby.Join(catalog, hub.CreateEndpoint(), "Bo");
        Settle(host, guest);
        return (host, guest);
    }

    [Fact]
    public void A_guest_sees_the_hosts_state_and_can_take_an_open_seat()
    {
        var (host, guest) = Pair(Catalog());

        AssertSame(host.State, guest.State);
        Assert.Contains(guest.State.Peers, p => p.Name == "Bo" && p.ContentMatches);
        guest.TakeSeat(0); // taken by the host
        guest.TakeSeat(1);
        Settle(host, guest);

        Assert.Equal(0, host.State.Seats[0].Peer);
        Assert.Equal(1, host.State.Seats[1].Peer);
        AssertSame(host.State, guest.State);
        Assert.Null(host.State.StartProblem());
    }

    [Fact]
    public void Only_the_host_changes_the_setup_and_starting_needs_every_human_seat_filled()
    {
        var (host, guest) = Pair(Catalog());
        guest.SetSeatKind(1, SeatKind.Ai); // ignored: not the host
        Settle(host, guest);
        Assert.Equal(SeatKind.Human, host.State.Seats[1].Kind);

        Assert.NotNull(host.Start());
        host.AddSeat();
        Settle(host, guest);
        Assert.Equal(3, guest.State.Seats.Count);
        Assert.Equal(SeatKind.Ai, guest.State.Seats[2].Kind);
    }

    [Fact]
    public void A_departing_guest_frees_its_seat()
    {
        var hub = new InProcessHub();
        var catalog = Catalog();
        var host = Lobby.Host(catalog, hub.CreateEndpoint(), "Ada", LobbySetup.Default(catalog));
        var link = hub.CreateEndpoint();
        var guest = Lobby.Join(catalog, link, "Bo");
        Settle(host, guest);
        guest.TakeSeat(1);
        Settle(host, guest);

        link.Dispose();
        Settle(host);

        Assert.Null(host.State.Seats[1].Peer);
        Assert.DoesNotContain(host.State.Peers, p => p.Peer == 1);
        Assert.Contains(host.Chat.Lines, l => l.Text == "Bo left.");
    }

    [Fact]
    public void Chat_reaches_every_peer_with_the_senders_name()
    {
        var (host, guest) = Pair(Catalog());

        guest.Say("hello");
        Settle(host, guest);

        Assert.Equal(new ChatLine(1, "Bo", "hello"), host.Chat.Lines.Last());
        Assert.Equal(new ChatLine(1, "Bo", "hello"), guest.Chat.Lines.Last());
    }

    /// <summary>The host's map settings reach every peer in the lobby state and in the settings the game starts from,
    /// with the generator's defaults filled in; a new generator starts from its own defaults.</summary>
    [Fact]
    public void Map_options_reach_every_peer_and_the_started_settings()
    {
        var catalog = Catalog();
        var (host, guest) = Pair(catalog);
        Assert.Contains(catalog.MapOptionsOf("world:continents"), o => o.Id == "continents");
        host.SetSetup(host.State.Setup with { MapGenerator = "world:continents", MapOptions = new Dictionary<string, string> { ["continents"] = "5" } });
        guest.TakeSeat(1);
        Settle(host, guest);

        Assert.Equal("5", guest.State.Setup.MapOptions!["continents"]);
        AssertSame(host.State, guest.State);
        var settings = guest.State.ToSettings(catalog);
        Assert.Equal(new SortedDictionary<string, string> { ["continent_distance"] = "4", ["continents"] = "5", ["moisture"] = "normal" }, settings.MapOptions);
        Assert.Null(host.Start());
        Settle(host, guest);
        Assert.Equal("5", guest.Starting!.Settings!.MapOptions["continents"]);
        Assert.Equal(SaveGame.SaveSettings(host.Starting!.Settings!), SaveGame.SaveSettings(guest.Starting.Settings));

        // Defaults when the host never touched them; a value the generator does not accept stops the settings.
        var plain = LobbySetup.Default(catalog) with { MapGenerator = "world:continents" };
        Assert.Equal("3", (host.State with { Setup = plain }).ToSettings(catalog).MapOptions["continents"]);
        var wrong = plain with { MapOptions = new Dictionary<string, string> { ["continents"] = "8" } };
        Assert.Throws<ArgumentException>(() => (host.State with { Setup = wrong }).ToSettings(catalog));
        // Another generator gets only the options it declares itself.
        Assert.Equal(new SortedDictionary<string, string> { ["moisture"] = "normal" },
            (host.State with { Setup = plain with { MapGenerator = "world:inland_sea" } }).ToSettings(catalog).MapOptions);
    }

    /// <summary>A loaded save puts its map settings back into the lobby setup.</summary>
    [Fact]
    public void A_loaded_save_keeps_its_map_options()
    {
        var catalog = Catalog();
        var (host, _) = Pair(catalog);
        var options = catalog.DefaultOptions() with
        {
            MapGenerator = "world:continents", WorldSize = "foundation:worldsize_duel", Opponents = 1,
            MapOptions = new Dictionary<string, string> { ["continents"] = "6" },
        };
        var sim = new Simulation(catalog.Content, options.ToSettings(catalog));
        Assert.Equal("6", sim.Settings.MapOptions["continents"]);

        Assert.Null(host.LoadSave(SaveGame.Save(sim)));
        Assert.Equal("6", host.State.Setup.MapOptions!["continents"]);
    }

    [Fact]
    public void Starting_gives_every_peer_the_same_world_and_a_seat_to_play()
    {
        var catalog = Catalog();
        var (host, guest) = Pair(catalog);
        host.SetSeatKind(1, SeatKind.Human);
        host.AddSeat(SeatKind.Ai);
        guest.TakeSeat(1);
        guest.ChooseLeader("peoples:leader_julius_caesar");
        Settle(host, guest);

        Assert.Null(host.Start());
        Settle(host, guest);
        Assert.NotNull(host.Starting);
        Assert.NotNull(guest.Starting);
        Assert.Equal(SaveGame.SaveSettings(host.Starting!.Settings), SaveGame.SaveSettings(guest.Starting!.Settings));
        Assert.Equal([0, 1], guest.Starting.Peers);
        Assert.Equal(1, guest.Starting.LocalSeat);

        using var a = MultiplayerGame.Create(catalog, host.Release(), host.Starting, host.Chat);
        using var b = MultiplayerGame.Create(catalog, guest.Release(), guest.Starting, guest.Chat);
        Assert.Equal(a.Session.Sim.ComputeHash(), b.Session.Sim.ComputeHash());
        Assert.Equal("peoples:leader_julius_caesar", b.Session.Me.Leader);
        Assert.NotNull(b.Session.Sim.State.PlayerById(2).Ai);
        Assert.Equal(TurnMode.Dynamic, b.Session.Sim.Settings.TurnMode);

        a.Session.EndTurn();
        b.Session.EndTurn();
        var deadline = DateTime.UtcNow.AddSeconds(60); // Turns run on pool threads.
        while (DateTime.UtcNow < deadline && (a.Session.Sim.State.Turn < 2 || b.Session.Sim.State.Turn < 2))
        {
            a.Session.Pump();
            b.Session.Pump();
            Thread.Sleep(1);
        }
        Assert.Equal(2, b.Session.Sim.State.Turn);
        Assert.Null(a.Session.ConnectionProblem);
        Assert.Equal(a.Session.Sim.ComputeHash(), b.Session.Sim.ComputeHash());
    }

    [Fact]
    public void Taking_a_seat_by_id_is_not_shifted_when_an_earlier_seat_is_removed()
    {
        var catalog = Catalog();
        var (host, guest) = Pair(catalog);
        // Seats: [0:Host, 1:Open, 2:Open(Team 5), 3:Open(Team 9)]
        host.AddSeat(SeatKind.Human);
        host.AddSeat(SeatKind.Human);
        int seat1Id = host.State.Seats[1].Id;
        int seat2Id = host.State.Seats[2].Id;
        int seat3Id = host.State.Seats[3].Id;
        host.SetTeam(seat2Id, 5);
        host.SetTeam(seat3Id, 9);
        Settle(host, guest);

        // Guest requests seat 2 while host concurrently removes seat 1 (shifting indices left).
        guest.TakeSeat(seat2Id);
        host.RemoveSeat(seat1Id);
        Settle(host, guest);

        var assigned = Assert.Single(host.State.Seats, s => s.Peer == guest.LocalPeer);
        Assert.Equal(seat2Id, assigned.Id);
        Assert.Equal(5, assigned.Team);

        // If the host removes the very seat the guest requested, the request is ignored instead of taking another seat.
        guest.LeaveSeat();
        Settle(host, guest);
        guest.TakeSeat(seat2Id);
        host.RemoveSeat(seat2Id);
        Settle(host, guest);

        Assert.Null(host.State.SeatOf(guest.LocalPeer));
    }

    [Fact]
    public void Guest_with_mismatched_content_cannot_take_a_seat()
    {
        var catalog = Catalog();
        var hub = new InProcessHub();
        var host = Lobby.Host(catalog, hub.CreateEndpoint(), "Ada", LobbySetup.Default(catalog));
        var mismatchedLink = hub.CreateEndpoint();
        // Send Hello with a mismatched content hash, then attempt to take seat 1.
        mismatchedLink.SendTo(0, NetMessage.OfText(NetMessageKind.Lobby, mismatchedLink.LocalPeer,
            "{\"Type\":0,\"Name\":\"Evil\",\"ContentHash\":\"different-hash\"}"));
        mismatchedLink.SendTo(0, NetMessage.OfText(NetMessageKind.Lobby, mismatchedLink.LocalPeer,
            $"{{\"Type\":1,\"SeatId\":{host.State.Seats[1].Id}}}"));
        Settle(host);

        Assert.Contains(host.State.Peers, p => p.Name == "Evil" && !p.ContentMatches);
        Assert.Null(host.State.Seats[1].Peer);
        Assert.Contains(host.Chat.Lines, l => l.Text.Contains("different mods"));
    }

    [Fact]
    public void Unseated_peer_is_refused_when_host_starts()
    {
        var catalog = Catalog();
        var hub = new InProcessHub();
        var setup = LobbySetup.Default(catalog) with { WorldSize = "foundation:worldsize_duel", Seed = 11 };
        var host = Lobby.Host(catalog, hub.CreateEndpoint(), "Ada", setup);
        var player = Lobby.Join(catalog, hub.CreateEndpoint(), "Bo");
        var spectator = Lobby.Join(catalog, hub.CreateEndpoint(), "Cy");
        Settle(host, player, spectator);

        player.TakeSeat(host.State.Seats[1].Id);
        Settle(host, player, spectator);

        Assert.Null(host.Start());
        Settle(host, player, spectator);

        Assert.Equal(LobbyPhase.Starting, host.Phase);
        Assert.Equal(LobbyPhase.Starting, player.Phase);
        Assert.Equal(LobbyPhase.Closed, spectator.Phase);
        Assert.Null(spectator.Starting);
        Assert.Equal("The game started without you.", spectator.Closed);
        Assert.Throws<InvalidOperationException>(() => spectator.Release());
    }

    [Fact]
    public void Host_disconnect_closes_guest_lobby()
    {
        var catalog = Catalog();
        var hub = new InProcessHub();
        var hostLink = hub.CreateEndpoint();
        var host = Lobby.Host(catalog, hostLink, "Ada", LobbySetup.Default(catalog));
        var guest = Lobby.Join(catalog, hub.CreateEndpoint(), "Bo");
        Settle(host, guest);

        hostLink.Dispose();
        Settle(guest);

        Assert.Equal(LobbyPhase.Closed, guest.Phase);
        Assert.Equal("The host left.", guest.Closed);
        Assert.Throws<InvalidOperationException>(() => guest.Release());
    }

    [Fact]
    public void LoadSave_rejects_corrupt_json_and_non_host_ChooseLeader_ignored_and_ClearSave_resets()
    {
        var catalog = Catalog();
        var (host, guest) = Pair(catalog);

        Assert.Equal("Only the host loads a game.", guest.LoadSave("{}"));
        var corruptError = host.LoadSave("{ not valid save json");
        Assert.NotNull(corruptError);
        Assert.StartsWith("Can't load:", corruptError);

        var options = catalog.DefaultOptions() with { WorldSize = "foundation:worldsize_duel", Opponents = 1 };
        var sim = new Simulation(catalog.Content, options.ToSettings(catalog));
        Assert.Null(host.LoadSave(SaveGame.Save(sim)));
        Settle(host, guest);
        Assert.NotNull(host.State.SavedTurn);

        // ChooseLeader is ignored when a save is loaded.
        string originalLeader = host.State.Seats[0].Leader;
        host.ChooseLeader("peoples:leader_julius_caesar");
        Settle(host, guest);
        Assert.Equal(originalLeader, host.State.Seats[0].Leader);

        // ClearSave resets back to a 2-seat new game with the host in the first seat.
        host.ClearSave();
        Settle(host, guest);
        Assert.Null(host.State.SavedTurn);
        Assert.Equal(2, host.State.Seats.Count);
        Assert.Equal(SeatKind.Human, host.State.Seats[0].Kind);
        Assert.Equal(0, host.State.Seats[0].Peer);
        Assert.Equal(SeatKind.Human, host.State.Seats[1].Kind);
        Assert.Null(host.State.Seats[1].Peer);
    }

    [Fact]
    public void Lobby_phase_guards_release_and_terminal_transitions()
    {
        var catalog = Catalog();
        var (host, guest) = Pair(catalog);
        Assert.Equal(LobbyPhase.Open, host.Phase);
        Assert.Throws<InvalidOperationException>(() => host.Release());

        guest.TakeSeat(host.State.Seats[1].Id);
        Settle(host, guest);
        Assert.Null(host.Start());
        Settle(host, guest);

        Assert.Equal(LobbyPhase.Starting, host.Phase);
        Assert.Equal(LobbyPhase.Starting, guest.Phase);
        using var hostTransport = host.Release();
        using var guestTransport = guest.Release();
        Assert.Equal(LobbyPhase.Released, host.Phase);
        Assert.Equal(LobbyPhase.Released, guest.Phase);
        Assert.Throws<InvalidOperationException>(() => host.Release());
    }
}
