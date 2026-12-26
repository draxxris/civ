using System.Runtime.InteropServices;
using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

internal sealed class SightForkListener : ISpeculativeForkListener
{
    public void OnFork(Simulation source, Simulation fork) => SightLedger.CloneTo(source, fork);
}

/// <summary>One simulation's sight, kept between recomputes so that a recompute does only what changed: who observes
/// (each distinct team, tile, radius and kind of sight among units, cities and reconnaissance), the plots each observer
/// sees, and for every team and plot how many observers see it. A recompute (<see cref="Update"/>) lists the observers
/// in the state, withdraws those that are gone, tests sight only from new ones and from those whose terrain or water
/// sight changed, and reports the plots whose count rose from or fell to zero for some team. One unit's move is thus
/// two observers: the one it left and the one it reached.
/// <para>The ledger trusts nothing it did not see. It describes the plots' sight as it last left them, and
/// <see cref="Begin"/> checks every plot's visible teams and the team ids against that before use, so a host that edits
/// sight, replaces the state or adds a team, a save loaded or a forked simulation, makes it start over from the state.
/// Observers are listed afresh each time, so units created, killed, captured, promoted, embarked or upgraded, cities
/// founded, captured or lost, and reconnaissance cleared need no notice. Levels follow terrain, relief and features
/// plot by plot (<see cref="SightLevels"/>). The kept sight is therefore always what a recompute from scratch would
/// give, which <see cref="Verify"/> checks under <see cref="Simulation.VerifyWrites"/>.</para></summary>
internal sealed class SightLedger
{
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Simulation, SightLedger> Ledgers = new();

    /// <summary>The simulation's ledger; an empty one, which starts over at its first use, for a new simulation.</summary>
    internal static SightLedger For(Simulation sim) => Ledgers.GetValue(sim, static _ => new());

    /// <summary>Copy a warm ledger from <paramref name="source"/> to a speculative <paramref name="fork"/> so the
    /// fork's first sight recompute stays incremental instead of scanning the whole map. Observer <see cref="Observer.Sees"/>
    /// arrays are never mutated after creation and are shared safely.</summary>
    internal static void CloneTo(Simulation source, Simulation fork)
    {
        if (!Ledgers.TryGetValue(source, out var src) || src._fresh || src._plots is null) return;
        var dst = new SightLedger
        {
            _plots = fork.State.Plots,
            _span = src._span,
            _blocks = src._blocks,
            _visible = (ulong[])src._visible.Clone(),
            _counts = new ushort[src._counts.Length][],
            _levels = src._levels.Clone(),
            _update = src._update,
            _fresh = false,
            _touchMark = new int[fork.State.Plots.Length],
            _touchedTeams = new ulong[fork.State.Plots.Length * src._blocks],
        };
        for (int i = 0; i < src._counts.Length; i++)
            dst._counts[i] = (ushort[])src._counts[i].Clone();
        foreach (var (key, obs) in src._observers)
            dst._observers[key] = new Observer(key) { Sees = obs.Sees, Seen = obs.Seen };
        Ledgers.AddOrUpdate(fork, dst);
    }

    /// <summary>One distinct observer: a team seeing from a tile with a radius, from the air or over terrain.</summary>
    private readonly record struct ObserverKey(int Team, int Tile, int Radius, bool Aerial);

    private sealed class Observer(ObserverKey key)
    {
        public readonly ObserverKey Key = key;
        /// <summary>The plots it sees, while it holds its share of their counts; null until then.</summary>
        public int[]? Sees;
        /// <summary>The last update that found it in the state.</summary>
        public int Seen;
    }

    private Plot[]? _plots;
    private int _span, _blocks;
    // Each plot's visible teams as the ledger last left them, _blocks 64-team blocks per plot.
    private ulong[] _visible = [];
    // Observers seeing each plot, by team id and then plot.
    private ushort[][] _counts = [];
    private SightLevels _levels = new();
    private readonly Dictionary<ObserverKey, Observer> _observers = new();
    private readonly List<Observer> _arrived = new();
    private readonly List<int> _relevelled = new(), _waterChanged = new();
    // Plots some team sees but has not revealed: only a host's edit leaves one, and a recompute reveals it again.
    private readonly List<int> _unrevealed = new();
    private int _update;
    private bool _fresh = true;
    // Plots whose count crossed zero for a team in this update, once each.
    private readonly List<int> _touched = new();
    private int[] _touchMark = [];
    // Per touched plot, bitmask of teams whose count crossed zero in this update (_blocks ulongs per plot).
    private ulong[] _touchedTeams = [];
    private readonly List<int> _seen = new();
    // Each index of the state's unit list as the last update listed it: the unit there, its type's sight (UnitSightKind),
    // and the observer it was noted under, or null when it observes nothing. Valid below _listed only.
    private Unit?[] _unitAt = [];
    private byte[] _unitKind = [];
    private Observer?[] _unitObserver = [];
    private int _listed;
    // Each player's team for this update, by player id; -1 for an id no player has.
    private int[] _teamOf = [];
    private const byte NoSight = 0, GroundSight = 1, AirSight = 2;

    /// <summary>The team id bound: every team id in the state is below it.</summary>
    internal int Span => _span;

    /// <summary>Number of 64-team bitmask blocks per plot.</summary>
    internal int Blocks => _blocks;

    /// <summary>Bitmask of teams whose sight of <paramref name="tile"/> may have changed in block <paramref name="block"/>.</summary>
    internal ulong TouchedTeams(int tile, int block) => _touchedTeams[tile * _blocks + block];

    /// <summary>Whether this update started over from the state, so that every plot is touched and none of the plots'
    /// sight was what the ledger last left.</summary>
    internal bool StartedOver { get; private set; }

    /// <summary>The plots whose visible teams this update may change, ascending only when starting over.</summary>
    internal IReadOnlyList<int> Touched => _touched;

    /// <summary>The state's plot memories were current when this mark was taken (<see cref="StateWatch.Mark"/>), and the
    /// plots' sight is as the ledger left it.</summary>
    internal long MemoryMark { get; set; }

    /// <summary>Whether any observer of <paramref name="team"/> sees plot <paramref name="tile"/>.</summary>
    internal bool Sees(int team, int tile) => team < _span && _counts[team][tile] > 0;

    /// <summary>Check the ledger against the state before a recompute: the same plots, the same team id bound, and every
    /// plot's visible teams as the ledger last left them. Plots whose terrain, relief or feature changed since forget
    /// their levels. Returns false, and starts over, emptied, when anything else differs. The plot by plot check is
    /// left out while <see cref="RecordWatch"/> says nothing it compares can have changed since the last
    /// <see cref="Commit"/>; under <see cref="Simulation.VerifyWrites"/> it runs then too, and throws if it finds a
    /// difference.</summary>
    internal bool Begin(Simulation sim)
    {
        var state = sim.State;
        var plots = state.Plots;
        int span = 0;
        foreach (var team in state.Teams) span = Math.Max(span, team.Id + 1);
        _relevelled.Clear();
        _unrevealed.Clear();
        bool kept = !_fresh && ReferenceEquals(plots, _plots) && span == _span;
        if (kept && RecordWatch.Unchanged(sim, _recordMark))
        {
            if (sim.VerifyWrites && (!Matches(plots) || _unrevealed.Count > 0 || _relevelled.Count > 0))
                throw new InvalidOperationException($"Plot sight, reveals or terrain changed on turn {state.Turn} with no write "
                    + "the sight ledger's record reads: a writer changed them without declaring it, or the ledger's reader "
                    + "declares unread a domain that holds them.");
        }
        else if (kept) kept = Matches(plots);
        StartedOver = !kept;
        if (!kept) StartOver(plots, span);
        return kept;
    }

    /// <summary>Whether every plot's visible teams are as the ledger last left them, noting the plots some team sees but
    /// has not revealed and those whose levels changed.</summary>
    private bool Matches(Plot[] plots)
    {
        for (int i = 0; i < plots.Length; i++)
        {
            var plot = plots[i];
            var visible = plot.Visible;
            if (visible.BlockCount > _blocks) return false;
            var revealed = plot.Revealed;
            bool unrevealed = false;
            for (int b = 0; b < _blocks; b++)
            {
                ulong block = visible.Block(b);
                if (block != _visible[i * _blocks + b]) return false;
                unrevealed |= (revealed.Block(b) & block) != block;
            }
            if (unrevealed) _unrevealed.Add(i);
            if (!_levels.Sync(plot, i)) _relevelled.Add(i);
        }
        return true;
    }

    /// <summary>What <see cref="Begin"/>'s plot by plot check compares: each plot's visible teams and reveals, and its
    /// terrain, relief and feature. Terrain, relief and features lie in no state domain, so only an undeclared or
    /// widened window writes them. Inside kernel work only a recompute writes visible teams, and it commits what it
    /// wrote, while reveals only grow, which cannot leave a plot seen but unrevealed. A host's edits fall outside
    /// kernel work, where no mark holds. Every other domain listed here holds none of these; a domain not listed, such
    /// as one a mod adds, counts as read.</summary>
    private sealed class RecordReader : IStateReader
    {
        private static readonly IReadOnlyList<string> Unread = [UnitStateDomains.Units, UnitStateDomains.Sight,
            UnitStateDomains.Revealed, UnitStateDomains.WorkerOrders, WorldStateDomains.PlotWork, CityStateDomains.Work,
            CityStateDomains.Queue, CityStateDomains.Growth, CityStateDomains.Culture, CityStateDomains.Production,
            CityStateDomains.PlotCulture, CityStateDomains.ConscriptAnger, CityStateDomains.Occupation,
            CityStateDomains.Drafts, CityStateDomains.Defense, EconomyStateDomains.Treasury, EconomyStateDomains.HurryAnger,
            ResearchStateDomains.Progress, KernelStateDomains.TurnProgress, KernelStateDomains.UnitOrder];
        public IReadOnlyList<string> UnreadDomains(ContentDb content) => Unread;
    }

    private static readonly StateWatch RecordWatch = new(new RecordReader());
    // The mark taken when the last recompute committed (RecordWatch).
    private long _recordMark;

    private void StartOver(Plot[] plots, int span)
    {
        _fresh = false;
        int blocks = (span + 63) / 64;
        if (_plots?.Length != plots.Length || blocks != _blocks)
        {
            _visible = new ulong[plots.Length * blocks];
            _touchedTeams = new ulong[plots.Length * blocks];
        }
        if (_touchMark.Length != plots.Length) _touchMark = new int[plots.Length];
        if (_counts.Length != span) Array.Resize(ref _counts, span);
        for (int team = 0; team < span; team++)
            if (_counts[team]?.Length != plots.Length) _counts[team] = new ushort[plots.Length];
            else Array.Clear(_counts[team]);
        _plots = plots;
        _span = span;
        _blocks = blocks;
        _observers.Clear();
        _listed = 0;
        _levels.Reset(plots);
        _relevelled.Clear();
    }

    /// <summary>Bring the counts in step with the observers in the state, after <see cref="Begin"/>, and list the plots
    /// whose visible teams may change (<see cref="Touched"/>): every plot after starting over.</summary>
    internal void Update(Simulation sim)
    {
        var state = sim.State;
        _touched.Clear();
        unchecked { _update++; }
        if (_update == 0) { Array.Clear(_touchMark); _update = 1; }
        _waterChanged.Clear();
        _levels.SyncWaterSight(sim, _span, _waterChanged);
        if (StartedOver) _waterChanged.Clear();

        _arrived.Clear();
        var grid = state.Grid;
        int unitSight = Geography.Tuning(sim.Content).UnitSight;
        ListUnits(sim, unitSight);
        int citySight = Geography.Tuning(sim.Content).CitySight;
        foreach (var city in state.Cities)
            Note(new(sim.TeamOf(city.Owner).Id, grid.TileAt(city.Position).Value, citySight, false));
        if (state.Extensions.Get<MilitaryGameState>(sim.Content) is { } military)
            foreach (var sight in military.ReconSights) Note(new(sight.Team, grid.TileAt(sight.Center).Value, sight.Radius, true));

        // Leave first, then look again from where the terrain or water sight changed, then arrive: each step moves only
        // the counts the observer itself holds.
        foreach (var (key, observer) in _observers)
        {
            if (observer.Seen != _update) { Withdraw(observer); _observers.Remove(key); }
            else if (observer.Sees is not null && Relevelled(grid, observer.Key)) { Withdraw(observer); _arrived.Add(observer); }
        }
        foreach (var observer in _arrived) Deposit(sim, observer);
        foreach (int tile in _unrevealed) TouchAll(tile);
        if (StartedOver)
        {
            _touched.Clear();
            for (int i = 0; i < _plots!.Length; i++) _touched.Add(i);
        }
    }

    /// <summary>Record the plots' visible teams as the recompute left them, for the next <see cref="Begin"/>.</summary>
    internal void Commit(Simulation sim)
    {
        foreach (int tile in _touched)
        {
            var visible = _plots![tile].Visible;
            for (int b = 0; b < _blocks; b++) _visible[tile * _blocks + b] = visible.Block(b);
        }
        _recordMark = RecordWatch.Mark(sim);
    }

    /// <summary>Note every unit's observer, in the state's unit order. A unit's type and owner never change, so the same
    /// unit object at the same index of the list as at the last update keeps its type's sight; and when its key is the
    /// one it was noted under then, that observer, which the last update saw and so kept, is marked seen without a
    /// lookup. Every other unit is looked up and noted as it would be from scratch.</summary>
    private void ListUnits(Simulation sim, int unitSight)
    {
        var state = sim.State;
        var units = state.Units;
        var grid = state.Grid;
        int players = 0;
        foreach (var player in state.Players) players = Math.Max(players, player.Id + 1);
        if (_teamOf.Length != players) _teamOf = new int[players];
        Array.Fill(_teamOf, -1);
        foreach (var player in state.Players) _teamOf[player.Id] = player.TeamId;
        var sightPromotions = VisibilityService.SightPromotions(sim.Content);
        if (_unitAt.Length < units.Count)
        {
            int size = Math.Max(units.Count, _unitAt.Length * 2);
            Array.Resize(ref _unitAt, size); Array.Resize(ref _unitKind, size); Array.Resize(ref _unitObserver, size);
        }
        for (int i = 0; i < units.Count; i++)
        {
            var unit = units[i];
            bool same = i < _listed && ReferenceEquals(_unitAt[i], unit);
            if (!same)
            {
                var def = sim.Content.Get<S.UnitDef>(unit.Type);
                _unitAt[i] = unit;
                _unitKind[i] = def.NoRevealMap ? NoSight : def.Domain == "military:domain_air" ? AirSight : GroundSight;
            }
            byte kind = _unitKind[i];
            if (kind == NoSight || unit.Health <= 0) { _unitObserver[i] = null; continue; }
            int radius = Math.Max(0, unitSight + VisibilityService.SightChange(unit, sightPromotions));
            int owner = unit.Owner;
            int team = owner >= 0 && owner < _teamOf.Length && _teamOf[owner] >= 0 ? _teamOf[owner] : sim.TeamOf(owner).Id;
            var key = new ObserverKey(team, grid.TileAt(unit.Position).Value, radius, kind == AirSight);
            if (same && _unitObserver[i] is { } last && last.Key == key) last.Seen = _update;
            else _unitObserver[i] = Note(key);
        }
        for (int i = units.Count; i < _listed; i++) { _unitAt[i] = null; _unitObserver[i] = null; }
        _listed = units.Count;
    }

    private Observer Note(ObserverKey key)
    {
        ref var observer = ref CollectionsMarshal.GetValueRefOrAddDefault(_observers, key, out bool exists);
        if (!exists)
        {
            observer = new Observer(key);
            _arrived.Add(observer);
        }
        observer!.Seen = _update;
        return observer;
    }

    /// <summary>Whether what the observer sees may have changed with the terrain or the team's water sight: a plot
    /// within one step past its radius changed its levels, which is every plot its tests read. Aircraft read no levels.</summary>
    private bool Relevelled(HexGrid grid, ObserverKey key)
    {
        if (key.Aerial) return false;
        if (_waterChanged.Contains(key.Team)) return true;
        foreach (int tile in _relevelled)
            if ((long)grid.Distance(new TileId(key.Tile), new TileId(tile)) <= (long)key.Radius + 1) return true;
        return false;
    }

    private void Withdraw(Observer observer)
    {
        if (observer.Sees is not { } sees) return;
        int team = observer.Key.Team;
        var counts = _counts[team];
        foreach (int tile in sees)
            if (--counts[tile] == 0) Touch(tile, team);
        observer.Sees = null;
    }

    private void Deposit(Simulation sim, Observer observer)
    {
        var key = observer.Key;
        var origin = new TileId(key.Tile);
        _seen.Clear();
        foreach (var tile in sim.State.Grid.Range(origin, key.Radius + (key.Aerial ? 0 : 1)))
            if (SightGeometry.CanSee(sim, origin, tile, key.Team, key.Radius, key.Aerial, _levels)) _seen.Add(tile.Value);
        var sees = _seen.ToArray();
        var counts = _counts[key.Team];
        foreach (int tile in sees)
            if (checked(counts[tile]++) == 0) Touch(tile, key.Team);
        observer.Sees = sees;
    }

    private void Touch(int tile, int team)
    {
        int baseIdx = tile * _blocks;
        if (_touchMark[tile] != _update)
        {
            _touchMark[tile] = _update;
            _touched.Add(tile);
            for (int b = 0; b < _blocks; b++) _touchedTeams[baseIdx + b] = 0;
        }
        _touchedTeams[baseIdx + (team >> 6)] |= 1UL << (team & 63);
    }

    private void TouchAll(int tile)
    {
        int baseIdx = tile * _blocks;
        if (_touchMark[tile] != _update)
        {
            _touchMark[tile] = _update;
            _touched.Add(tile);
        }
        for (int b = 0; b < _blocks; b++) _touchedTeams[baseIdx + b] = ~0UL;
    }

    /// <summary>Under verification: throw unless every plot's visible teams are exactly those a recompute from scratch,
    /// testing every observer against the state itself, would give.</summary>
    internal static void Verify(Simulation sim)
    {
        var state = sim.State;
        var plots = state.Plots;
        int span = 0;
        foreach (var team in state.Teams) span = Math.Max(span, team.Id + 1);
        var expected = new bool[plots.Length * Math.Max(span, 1)];
        var grid = state.Grid;
        var tuning = Geography.Tuning(sim.Content);
        void See(int team, Hex position, int radius, bool aerial)
        {
            var origin = grid.TileAt(position);
            foreach (var tile in grid.Range(origin, radius + (aerial ? 0 : 1)))
                if (SightGeometry.CanSee(sim, origin, tile, team, radius, aerial, null)) expected[tile.Value * span + team] = true;
        }
        foreach (var unit in state.Units)
        {
            var def = sim.Content.Get<S.UnitDef>(unit.Type);
            if (def.NoRevealMap || unit.Health <= 0) continue;
            See(sim.TeamOf(unit.Owner).Id, unit.Position, Math.Max(0, tuning.UnitSight + VisibilityService.SightChange(sim, unit)),
                def.Domain == "military:domain_air");
        }
        foreach (var city in state.Cities) See(sim.TeamOf(city.Owner).Id, city.Position, tuning.CitySight, false);
        if (state.Extensions.Get<MilitaryGameState>(sim.Content) is { } military)
            foreach (var sight in military.ReconSights) See(sight.Team, sight.Center, sight.Radius, true);
        for (int i = 0; i < plots.Length; i++)
        {
            var visible = plots[i].Visible;
            for (int team = 0; team < span; team++)
                if (visible.Contains(team) != expected[i * span + team])
                    throw new InvalidOperationException($"Kept sight differs from a recompute on turn {state.Turn}: team {team} "
                        + $"{(expected[i * span + team] ? "should" : "should not")} see plot {i}.");
            if (visible.BlockCount > (span + 63) / 64 || visible.Any(team => team >= span))
                throw new InvalidOperationException($"Kept sight leaves an unknown team seeing plot {i} on turn {state.Turn}.");
        }
    }
}
