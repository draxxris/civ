using Ariel.Game;
using Ariel.Net;

namespace Ariel.Client;

/// <summary>Lifecycle phase of a <see cref="Lobby"/>.</summary>
public enum LobbyPhase { Open, Starting, Released, Closed }

/// <summary>
/// The pre-game room. The host owns the <see cref="LobbyState"/>: clients send requests, the host applies them and
/// broadcasts the whole state, so every peer always shows the same seats. Starting freezes the setup into
/// <see cref="SimulationSettings"/> on the host, or hands out the save the host loaded, so each peer builds exactly the
/// same game. A peer that connects to a game already running is answered by that game instead, and resumes it from a
/// snapshot. Engine-free; a front end calls <see cref="Poll"/> each frame and redraws when <see cref="Revision"/> moves.
/// </summary>
public sealed class Lobby : IDisposable
{
    private readonly GameCatalog _catalog;
    private readonly List<NetMessage> _early = [];
    private ITransport? _transport;
    private string? _save;

    public bool IsHost { get; }
    public string LocalName { get; }
    public int LocalPeer { get; }
    public LobbyState State { get; private set; }
    public ChatLog Chat { get; } = new();
    /// <summary>Current lifecycle phase of this lobby.</summary>
    public LobbyPhase Phase { get; private set; } = LobbyPhase.Open;
    /// <summary>Bumps whenever anything shown changes: state, chat, or the lobby closing or starting.</summary>
    public int Revision { get; private set; }
    /// <summary>Why the lobby ended without a game (host left, refused), or null.</summary>
    public string? Closed { get; private set; }
    /// <summary>Set once the game starts; then <see cref="Release"/> hands the connection to the game.</summary>
    public GameStart? Starting { get; private set; }

    private Lobby(GameCatalog catalog, ITransport transport, string name, bool host, LobbyState state)
    {
        _catalog = catalog;
        _transport = transport;
        IsHost = host;
        LocalName = name;
        LocalPeer = transport.LocalPeer;
        State = state;
        transport.Received += OnReceived;
        transport.PeerJoined += OnPeerJoined;
        transport.PeerLeft += OnPeerLeft;
    }

    /// <summary>Open a lobby on <paramref name="transport"/> as its host (peer 0), seated in the first of
    /// <paramref name="seats"/> seats. The rest start as open human seats.</summary>
    public static Lobby Host(GameCatalog catalog, ITransport transport, string name, LobbySetup setup, int seats = 2)
    {
        if (transport.LocalPeer != 0) throw new ArgumentException("The host is peer 0", nameof(transport));
        int count = Math.Max(2, seats);
        var seatList = Enumerable.Range(0, count).Select(i => new LobbySeat(i, SeatKind.Human, i == 0 ? 0 : null)).ToList();
        var state = new LobbyState(1, setup, seatList, [new LobbyPeer(0, name, true)], NextSeatId: count);
        return new Lobby(catalog, transport, name, host: true, state);
    }

    /// <summary>Enter a host's lobby, or its running game, over a connected transport; the host answers on a later poll.</summary>
    public static Lobby Join(GameCatalog catalog, ITransport transport, string name)
    {
        var lobby = new Lobby(catalog, transport, name, host: false,
            new LobbyState(0, LobbySetup.Default(catalog), [], [new LobbyPeer(transport.LocalPeer, name, true)]));
        lobby.Request(new PeerMessage(PeerMessageType.Hello) { Name = name, ContentHash = catalog.Content.ContentHash });
        return lobby;
    }

    /// <summary>Receive what arrived. Does nothing once the game is starting: lockstep input must wait in the transport
    /// until the game exists to take it.</summary>
    public void Poll()
    {
        if (Phase == LobbyPhase.Open) _transport?.Poll();
    }

    // --- requests anyone can make ------------------------------------------------------------

    /// <summary>Sit in an open human seat identified by <paramref name="seatId"/>, leaving any other.</summary>
    public void TakeSeat(int seatId, int? expectedRevision = null) =>
        Request(new PeerMessage(PeerMessageType.Take) { SeatId = seatId, ExpectedRevision = expectedRevision });

    /// <summary>Stand up and watch until starting, when unseated peers are turned away.</summary>
    public void LeaveSeat() => Request(new PeerMessage(PeerMessageType.Leave));

    /// <summary>Choose the leader of the local player's seat; empty for random. Not for a saved game.</summary>
    public void ChooseLeader(string leader, string civilization = "") =>
        Request(new PeerMessage(PeerMessageType.Leader) { Leader = leader, Civilization = civilization });

    public void Say(string text)
    {
        text = text.Trim();
        if (text.Length == 0 || _transport == null || Phase != LobbyPhase.Open) return;
        _transport.Broadcast(NetMessage.OfText(NetMessageKind.Chat, LocalPeer, text));
        Chat.Add(new ChatLine(LocalPeer, LocalName, text));
        Revision++;
    }

    // --- host controls -----------------------------------------------------------------------

    public void SetSetup(LobbySetup setup) => HostChange(s => s.SavedTurn == null ? s with { Setup = setup }
        : s with { Setup = s.Setup with { TurnTimerSeconds = setup.TurnTimerSeconds } });

    /// <summary>Make a seat human or AI; a seat made AI frees its player.</summary>
    public void SetSeatKind(int seatId, SeatKind kind) =>
        HostChangeSeat(seatId, s => s with { Kind = kind, Peer = kind == SeatKind.Ai ? null : s.Peer });

    public void SetTeam(int seatId, int team)
    {
        if (State.SavedTurn == null) HostChangeSeat(seatId, s => s with { Team = team });
    }

    /// <summary>Set any seat's leader, typically an AI's; empty for random.</summary>
    public void SetSeatLeader(int seatId, string leader, string civilization = "")
    {
        if (State.SavedTurn == null) HostChangeSeat(seatId, s => s with { Leader = leader, Civilization = civilization });
    }

    public void AddSeat(SeatKind kind = SeatKind.Ai)
    {
        if (State.SavedTurn == null)
            HostChange(s => s with { Seats = [.. s.Seats, new LobbySeat(s.NextSeatId, kind)], NextSeatId = s.NextSeatId + 1 });
    }

    public void RemoveSeat(int seatId)
    {
        if (State.SavedTurn != null || State.Seats.Count <= 2 || State.FindSeat(seatId) is null) return;
        HostChange(s => s with { Seats = s.Seats.Where(x => x.Id != seatId).ToList() });
    }

    /// <summary>Continue a saved game: its players become the seats, with its setup. Returns why the save cannot be
    /// used, or null. The host keeps its seat if that player is human.</summary>
    public string? LoadSave(string json)
    {
        if (!IsHost) return "Only the host loads a game.";
        if (Phase != LobbyPhase.Open) return "The lobby is no longer open.";
        Simulation sim;
        try { sim = SaveGame.Load(_catalog.Content, json); }
        catch (InvalidDataException e)
        {
            return "Can't load: " + e.Message;
        }
        var settings = sim.Settings;
        var majors = sim.State.Players.Where(p => p.Id < settings.PlayerCount).OrderBy(p => p.Id).ToList();
        int nextId = State.NextSeatId;
        var seats = majors.Select((p, i) => new LobbySeat(nextId + i, p.Ai == null ? SeatKind.Human : SeatKind.Ai, null, p.Leader, p.Civilization, p.TeamId)).ToList();
        int hostSeat = seats.FindIndex(s => s.Kind == SeatKind.Human);
        if (hostSeat >= 0) seats[hostSeat] = seats[hostSeat] with { Peer = 0 };
        var setup = new LobbySetup(settings.WorldSize ?? "", settings.GameSpeed, settings.Handicap, settings.MapGenerator, settings.StartingEra,
            settings.Seed, settings.TurnMode, settings.GameOptions, State.Setup.TurnTimerSeconds, settings.MapOptions);
        _save = json;
        HostChange(s => s with { Setup = setup, Seats = seats, SavedTurn = sim.State.Turn, NextSeatId = nextId + seats.Count });
        return null;
    }

    /// <summary>Go back from a loaded save to a new game, with two seats and the host in the first.</summary>
    public void ClearSave()
    {
        if (!IsHost || _save == null || Phase != LobbyPhase.Open) return;
        _save = null;
        HostChange(s => s with
        {
            SavedTurn = null,
            Seats = [new LobbySeat(s.NextSeatId, SeatKind.Human, 0), new LobbySeat(s.NextSeatId + 1, SeatKind.Human)],
            NextSeatId = s.NextSeatId + 2,
        });
    }

    /// <summary>Freeze the setup and start everyone's game. Returns why it cannot start, or null.</summary>
    public string? Start()
    {
        if (!IsHost || _transport == null || Phase != LobbyPhase.Open) return "Only the host starts the game.";
        if (State.StartProblem() is { } problem) return problem;
        var settings = _save == null ? State.ToSettings(_catalog) : null;
        var message = new PeerMessage(PeerMessageType.Start)
        {
            Settings = settings == null ? null : SaveGame.SaveSettings(settings), Save = _save, State = State,
            TurnTimerSeconds = State.Setup.TurnTimerSeconds,
        };
        foreach (var peer in State.Peers.Where(p => p.Peer != 0 && State.SeatOf(p.Peer) == null))
            Send(peer.Peer, new PeerMessage(PeerMessageType.Refuse) { Reason = "The game started without you." });
        _transport.Broadcast(message.Encode(LocalPeer));
        Begin(settings, _save, State);
        return null;
    }

    /// <summary>Hand the connection to the game that is starting; the lobby stops listening to it.</summary>
    public ITransport Release()
    {
        if (Phase != LobbyPhase.Starting || _transport == null)
            throw new InvalidOperationException($"Cannot release lobby in phase {Phase}");
        var transport = _transport;
        transport.Received -= OnReceived;
        transport.PeerJoined -= OnPeerJoined;
        transport.PeerLeft -= OnPeerLeft;
        _transport = null;
        Phase = LobbyPhase.Released;
        return transport;
    }

    public void Dispose()
    {
        if (_transport != null)
        {
            _transport.Received -= OnReceived;
            _transport.PeerJoined -= OnPeerJoined;
            _transport.PeerLeft -= OnPeerLeft;
            _transport.Dispose();
            _transport = null;
        }
        if (Phase == LobbyPhase.Open) Phase = LobbyPhase.Closed;
    }

    // --- protocol ----------------------------------------------------------------------------

    private void Send(int peer, PeerMessage m) => _transport?.SendTo(peer, m.Encode(LocalPeer));

    /// <summary>A request goes to the host; the host applies its own directly.</summary>
    private void Request(PeerMessage m)
    {
        if (IsHost) HandleRequest(LocalPeer, m);
        else Send(0, m);
    }

    private void OnReceived(NetMessage m)
    {
        // Lockstep input from peers already playing, and anything at all once the game is starting (a poll drains the
        // whole inbox, past the start message): the game replays it.
        if (Phase == LobbyPhase.Starting || (Phase == LobbyPhase.Open && PeerMessage.IsLockstep(m)))
        {
            _early.Add(m);
            return;
        }
        if (Phase != LobbyPhase.Open) return;
        if (m.Kind == NetMessageKind.Chat && m.Text is { } text)
        {
            Chat.Add(new ChatLine(m.Peer, State.NameOf(m.Peer), text));
            Revision++;
            return;
        }
        if (PeerMessage.Decode(m) is not { } message) return;
        if (IsHost) HandleRequest(m.Peer, message);
        else if (m.Peer == 0) HandleFromHost(message);
    }

    private void HandleFromHost(PeerMessage m)
    {
        if (Phase != LobbyPhase.Open) return;
        switch (m.Type)
        {
            case PeerMessageType.State when m.State is { } state:
                State = state;
                Revision++;
                break;
            case PeerMessageType.Start when m.State is { } state:
                State = state;
                Begin(m.Settings is { } settings ? SaveGame.LoadSettings(settings) : null, m.Save, state, m.TurnTimerSeconds);
                break;
            case PeerMessageType.Resume when m.Save is { } save && m.Peers is { } peers && m.Seats is { } seats && m.Names is { } names:
                Starting = new GameStart(null, peers, m.Seat, names)
                {
                    Save = save, ResumeTick = m.Tick, Seats = seats, Early = _early, Batches = m.Batches ?? [],
                    TurnTimerSeconds = m.TurnTimerSeconds,
                };
                Phase = LobbyPhase.Starting;
                Revision++;
                break;
            case PeerMessageType.Refuse:
                Close(m.Reason ?? "The host turned you away.");
                break;
        }
    }

    private void HandleRequest(int from, PeerMessage m)
    {
        if (Phase != LobbyPhase.Open) return;
        switch (m.Type)
        {
            case PeerMessageType.Hello:
                bool matches = m.ContentHash == _catalog.Content.ContentHash;
                HostChange(s => s with { Peers = [.. s.Peers.Where(p => p.Peer != from), new LobbyPeer(from, m.Name ?? $"Player {from}", matches)] });
                if (!matches) Notice($"{m.Name} has different mods and cannot take a seat.");
                break;
            case PeerMessageType.Take:
                if (m.ExpectedRevision is int expected && expected != State.Revision) return;
                if (State.FindSeat(m.SeatId) is not { } seat) return;
                if (seat.Kind != SeatKind.Human || (seat.Peer != null && seat.Peer != from)) return;
                if (State.Peers.FirstOrDefault(p => p.Peer == from) is not { ContentMatches: true }) return;
                HostChange(s => s with
                {
                    Seats = s.Seats.Select(x => x.Id == m.SeatId ? x with { Peer = from } : x.Peer == from ? x with { Peer = null } : x).ToList(),
                });
                break;
            case PeerMessageType.Leave:
                HostChange(s => s with { Seats = s.Seats.Select(x => x.Peer == from ? x with { Peer = null } : x).ToList() });
                break;
            case PeerMessageType.Leader when State.SavedTurn == null && State.SeatIdOf(from) is int ownSeatId:
                HostChangeSeat(ownSeatId, x => x with { Leader = m.Leader ?? "", Civilization = m.Civilization ?? "" });
                break;
        }
    }

    private void OnPeerJoined(int peer)
    {
        if (IsHost && Phase == LobbyPhase.Open) Send(peer, new PeerMessage(PeerMessageType.State) { State = State });
    }

    private void OnPeerLeft(int peer)
    {
        if (Phase != LobbyPhase.Open) return;
        if (!IsHost)
        {
            if (peer != 0) return;
            Close("The host left.");
            return;
        }
        string name = State.NameOf(peer);
        HostChange(s => s with
        {
            Peers = s.Peers.Where(p => p.Peer != peer).ToList(),
            Seats = s.Seats.Select(x => x.Peer == peer ? x with { Peer = null } : x).ToList(),
        });
        Notice($"{name} left.");
    }

    private void Close(string reason)
    {
        if (Phase != LobbyPhase.Open) return;
        Closed = reason;
        Phase = LobbyPhase.Closed;
        Revision++;
    }

    private void Notice(string text)
    {
        Chat.Notice(text);
        Revision++;
    }

    private void HostChange(Func<LobbyState, LobbyState> change)
    {
        if (!IsHost || Phase != LobbyPhase.Open) return;
        State = change(State) with { Revision = State.Revision + 1 };
        Revision++;
        _transport?.Broadcast(new PeerMessage(PeerMessageType.State) { State = State }.Encode(LocalPeer));
    }

    private void HostChangeSeat(int seatId, Func<LobbySeat, LobbySeat> change)
    {
        if (State.FindSeat(seatId) is null) return;
        HostChange(s => s with { Seats = s.Seats.Select(x => x.Id == seatId ? change(x) : x).ToList() });
    }

    private void Begin(SimulationSettings? settings, string? save, LobbyState state, int? turnTimer = null)
    {
        if (Phase != LobbyPhase.Open) return;
        if (state.SeatOf(LocalPeer) is not int seat)
        {
            Close("The game started without you.");
            return;
        }
        var seats = new Dictionary<int, int>();
        foreach (int peer in state.SeatedPeers()) seats[peer] = state.SeatOf(peer)!.Value;
        Starting = new GameStart(settings, state.SeatedPeers(), seat, state.Peers.ToDictionary(p => p.Peer, p => p.Name))
        {
            Save = save, Seats = seats, Early = _early, TurnTimerSeconds = turnTimer ?? state.Setup.TurnTimerSeconds,
        };
        Phase = LobbyPhase.Starting;
        Revision++;
    }
}
