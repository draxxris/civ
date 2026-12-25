using Ariel.Game;

namespace Ariel.Rules.Relations;

/// <summary>One simulation's contact scans (<see cref="RelationsService.DiscoverContacts"/>), kept between calls so that a
/// scan visits only the tiles where a contact may have become possible since the last one.
/// <para>Teams meet on a tile: a team that occupies it (a unit's or the plot owner's) meets every team that observes it
/// (one that sees it, or occupies it or a neighbour). Only a team that has yet to meet another it could meet
/// (<see cref="RelationsService.EstablishContact"/>: both negotiate, they have no relation) can make a contact, and only
/// if it takes part in the scan, as the owner of a unit or a plot or as a team that sees a plot; teams of players who are
/// gone hold and see nothing. Such pairs are "unmet pairs", and only their teams are gathered as occupants and
/// observers. Each target is offered to each observer in ascending team order, tile by tile in ascending order.</para>
/// <para>A full scan meets every unmet pair that shares a tile. So if every pair unmet now was unmet at the last scan, a
/// pair can only meet now on a tile where an occupant arrived (a unit that is new, moved or changed team, or a plot
/// whose owner's team changed), next to which an observer arrived, or which a team newly sees; on every other tile each
/// pair that meets there now met there then. A scan therefore visits only those tiles, in the same order, with the same
/// test, and gives what a full scan would. It visits every tile when it has nothing to compare with, when the plots or
/// team ids changed, and when a pair is unmet now that was not at the last scan (a team appeared, began to negotiate,
/// or lost a relation). Its records describe the state the last scan saw, whoever changed it since; a handler of
/// <see cref="TeamsMet"/> that moved units, owners or sight in the middle of a scan would be seen by a full scan's later
/// tiles and not by these, so none may. Under <see cref="Simulation.VerifyWrites"/> each scan that compared is followed by a
/// full one that must find nothing left to meet.</para></summary>
internal sealed class ContactScan
{
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<Simulation, ContactScan> Scans = new();

    /// <summary>The simulation's scan, with nothing to compare with until its first.</summary>
    internal static ContactScan For(Simulation sim) => Scans.GetValue(sim, static _ => new());

    private int _span, _blocks;
    private Plot[]? _plots;
    private bool _compared;
    private int[] _playerTeam = [];
    // The team owning each plot (-1: none), and each plot's sight, as the last scan saw them.
    private int[] _plotTeam = [];
    private ulong[] _visible = [];
    // Where each unit stood and for which team at the last scan, and the same now.
    private Dictionary<int, (int Tile, int Team)> _units = new(), _unitsNow = new();
    // Unmet pairs, by team pair, at the last scan and now.
    private bool[] _unmetPairs = [], _unmetPairsNow = [];
    // Met pairs stamped per FindUnmet call to avoid string key allocations.
    private int[] _metMark = [];
    private int _metRound;
    // Per team: unmet, occupying or observing the tile visited, present, and present and negotiating (FindUnmet).
    private bool[] _unmet = [], _occupant = [], _observer = [], _present = [], _negotiates = [];
    private bool _meets;
    private readonly List<int> _unmetTeams = new();
    private readonly List<int> _arrivals = new();
    private int[] _arrivalMark = [];
    private int _round;

    /// <summary>Meet every unmet pair that shares a tile.</summary>
    internal void Run(Simulation sim, RelationsService relations)
    {
        var state = sim.State;
        var grid = state.Grid;
        bool compare = Prepare(sim);
        if (!FindUnmet(sim, relations))
        {
            (_unmetPairs, _unmetPairsNow) = (_unmetPairsNow, _unmetPairs);
            _compared = true;
            return;
        }
        compare &= Subset(_unmetPairsNow, _unmetPairs);
        (_unmetPairs, _unmetPairsNow) = (_unmetPairsNow, _unmetPairs);
        _compared = true;
        if (!compare)
        {
            for (int i = 0; i < grid.Count; i++) Visit(sim, relations, new TileId(i));
            return;
        }
        _arrivals.Sort();
        foreach (int tile in _arrivals) Visit(sim, relations, new TileId(tile));
        // Verification: a full scan would now find nothing left to meet.
        if (sim.VerifyWrites)
            for (int i = 0; i < grid.Count; i++) Visit(sim, relations, new TileId(i), check: true);
    }

    /// <summary>Read the state's plots and units, record them for the next scan, and note the tiles where an occupant
    /// or observer arrived since the last. Returns whether there is a last scan to compare with.</summary>
    private bool Prepare(Simulation sim)
    {
        var state = sim.State;
        var grid = state.Grid;
        var plots = state.Plots;
        int span = 0, players = 0;
        foreach (var team in state.Teams) span = Math.Max(span, team.Id + 1);
        foreach (var player in state.Players) players = Math.Max(players, player.Id + 1);
        bool compare = _compared && ReferenceEquals(plots, _plots) && span == _span;
        if (!compare) Resize(plots, span);
        if (_playerTeam.Length != players) _playerTeam = new int[players];
        foreach (var player in state.Players) _playerTeam[player.Id] = player.TeamId;
        Array.Clear(_present);
        _arrivals.Clear();
        if (++_round == int.MaxValue) { Array.Clear(_arrivalMark); _round = 1; }

        _unitsNow.Clear();
        foreach (var unit in state.Units)
        {
            int team = _playerTeam[unit.Owner], tile = grid.TileAt(unit.Position).Value;
            _present[team] = true;
            _unitsNow[unit.Id] = (tile, team);
            if (compare && (!_units.TryGetValue(unit.Id, out var was) || was != (tile, team))) Arrive(grid, tile);
        }
        (_units, _unitsNow) = (_unitsNow, _units);

        for (int i = 0; i < plots.Length; i++)
        {
            var plot = plots[i];
            int team = plot.Owner is { } owner ? _playerTeam[owner] : -1;
            if (team >= 0) _present[team] = true;
            if (team != _plotTeam[i])
            {
                if (compare) Arrive(grid, i);
                _plotTeam[i] = team;
            }
            var visible = plot.Visible;
            if (visible.IsEmpty)
            {
                for (int b = 0; b < _blocks; b++) _visible[i * _blocks + b] = 0;
                continue;
            }
            bool seen = false;
            for (int b = 0; b < _blocks; b++)
            {
                ulong now = visible.Block(b);
                ref ulong was = ref _visible[i * _blocks + b];
                seen |= (now & ~was) != 0;
                was = now;
                for (ulong bits = now; bits != 0; bits &= bits - 1)
                {
                    int seer = b * 64 + System.Numerics.BitOperations.TrailingZeroCount(bits);
                    if (seer < _span) _present[seer] = true;
                }
            }
            if (compare && seen) Mark(i);
        }
        return compare;
    }

    private void Resize(Plot[] plots, int span)
    {
        int blocks = (span + 63) / 64;
        if (_plotTeam.Length != plots.Length) { _plotTeam = new int[plots.Length]; _arrivalMark = new int[plots.Length]; }
        Array.Fill(_plotTeam, -1);
        if (_visible.Length != plots.Length * blocks) _visible = new ulong[plots.Length * blocks];
        else Array.Clear(_visible);
        if (_span != span)
        {
            _unmet = new bool[span]; _occupant = new bool[span]; _observer = new bool[span]; _present = new bool[span];
            _negotiates = new bool[span];
            _unmetPairs = new bool[span * span]; _unmetPairsNow = new bool[span * span];
            _metMark = new int[span * span]; _metRound = 0;
        }
        _units.Clear();
        (_plots, _span, _blocks) = (plots, span, blocks);
    }

    /// <summary>An occupant arrived on the tile: it may meet there, and observe each neighbour.</summary>
    private void Arrive(HexGrid grid, int tile)
    {
        Mark(tile);
        foreach (var neighbor in grid.Neighbors(new TileId(tile))) Mark(neighbor.Value);
    }

    private void Mark(int tile)
    {
        if (_arrivalMark[tile] == _round) return;
        _arrivalMark[tile] = _round;
        _arrivals.Add(tile);
    }

    /// <summary>Find the unmet pairs among the present teams. Returns whether there is any. Whether each present team
    /// negotiates is asked once, not once per pair.</summary>
    private bool FindUnmet(Simulation sim, RelationsService relations)
    {
        var teams = sim.State.Teams;
        Array.Clear(_unmet);
        Array.Clear(_unmetPairsNow);
        _unmetTeams.Clear();
        foreach (var team in teams) _negotiates[team.Id] = _present[team.Id] && PlayerRules.TeamNegotiates(sim, team.Id);
        if (++_metRound == int.MaxValue) { Array.Clear(_metMark); _metRound = 1; }
        foreach (var r in RelationsService.Read(sim).Relations.Values)
            if (r.First < _span && r.Second < _span)
                _metMark[r.First * _span + r.Second] = _metMark[r.Second * _span + r.First] = _metRound;
        bool any = false;
        for (int i = 0; i < teams.Count; i++)
        {
            int a = teams[i].Id;
            if (!_negotiates[a]) continue;
            int row = a * _span;
            for (int j = i + 1; j < teams.Count; j++)
            {
                int b = teams[j].Id;
                if (a == b || !_negotiates[b] || _metMark[row + b] == _metRound) continue;
                _unmet[a] = _unmet[b] = true;
                _unmetPairsNow[row + b] = _unmetPairsNow[b * _span + a] = true;
                any = true;
            }
        }
        for (int team = 0; team < _span; team++)
            if (_unmet[team]) _unmetTeams.Add(team);
        return any;
    }

    private static bool Subset(bool[] now, bool[] then)
    {
        for (int i = 0; i < now.Length; i++)
            if (now[i] && !then[i]) return false;
        return true;
    }

    /// <summary>Meet the unmet pairs on one tile: each occupant that could still meet anyone, with each such observer. With
    /// <paramref name="check"/>, throw instead if any of them has yet to meet.</summary>
    private void Visit(Simulation sim, RelationsService relations, TileId tile, bool check = false)
    {
        var state = sim.State;
        var grid = state.Grid;
        int i = tile.Value;
        bool units = state.HasUnitsAt(tile);
        int owner = _plotTeam[i];
        if (!units && owner < 0) return;
        Array.Clear(_occupant);
        Array.Clear(_observer);
        _meets = false;
        if (units) foreach (var unit in state.UnitsAt(grid.HexOf(tile))) Occupant(_playerTeam[unit.Owner]);
        if (owner >= 0) Occupant(owner);
        if (!_meets) return;
        var visible = state.Plots[i].Visible;
        if (!visible.IsEmpty)
            foreach (int team in _unmetTeams)
                if (visible.Contains(team)) _observer[team] = true;
        foreach (var neighbor in grid.Neighbors(tile))
        {
            if (_plotTeam[neighbor.Value] is var p and >= 0) _observer[p] = true;
            if (state.HasUnitsAt(neighbor))
                foreach (var unit in state.UnitsAt(grid.HexOf(neighbor))) _observer[_playerTeam[unit.Owner]] = true;
        }
        for (int target = 0; target < _occupant.Length; target++)
        {
            if (!_occupant[target] || !_unmet[target]) continue;
            for (int observer = 0; observer < _observer.Length; observer++)
            {
                if (!_observer[observer] || !_unmet[observer]) continue;
                if (!check) relations.EstablishContact(sim, observer, target);
                else if (observer != target && PlayerRules.TeamNegotiates(sim, observer) && PlayerRules.TeamNegotiates(sim, target)
                    && !relations.HasMet(sim, observer, target))
                    throw new InvalidOperationException($"The contact scan passed over teams {observer} and {target} meeting on "
                        + $"plot {tile.Value} on turn {state.Turn}.");
            }
        }
    }

    private void Occupant(int team)
    {
        _occupant[team] = _observer[team] = true;
        _meets |= _unmet[team];
    }
}
