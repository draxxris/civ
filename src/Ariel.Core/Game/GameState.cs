using System.Text.Json.Serialization;

namespace Ariel.Game;

/// <summary>Player-owned state; research and diplomacy live on Team.</summary>
public sealed class Player
{
    /// <summary>Stable player id.</summary>
    public int Id { get; init; }
    /// <summary>Display name.</summary>
    public string Name { get; init; } = "";
    /// <summary>Civilization definition id.</summary>
    public string Civilization { get; init; } = "";
    /// <summary>Selected leader id, or empty when the ruleset has no leaders.</summary>
    public string Leader { get; init; } = "";
    /// <summary>Initial location selected by the ruleset setup, or null when it selects none.</summary>
    public TileId? StartingPlot { get; set; }
    /// <summary>Controlling AI service id, or null for a human. Changes mid-game only through
    /// <see cref="SetPlayerControlCommand"/>, when a multiplayer seat is handed to the AI or back.</summary>
    public string? Ai { get; set; }
    /// <summary>Owning team id.</summary>
    public int TeamId { get; set; }
    /// <summary>Accumulated culture.</summary>
    public long Culture { get; set; }
    /// <summary>Treasury in integer gold.</summary>
    public long Treasury { get; set; }
    /// <summary>Held civic per category.</summary>
    public SortedDictionary<string, string> Civics { get; set; } = new(StringComparer.Ordinal);
    /// <summary>Whether this player finished the current turn.</summary>
    public bool EndedTurn { get; set; }
    /// <summary>Mod-owned typed state.</summary>
    public ExtensionState Extensions { get; set; } = new();
    internal Player Clone() => new()
    {
        Id = Id, Name = Name, Civilization = Civilization, Leader = Leader, StartingPlot = StartingPlot, Ai = Ai, TeamId = TeamId,
        Culture = Culture, Treasury = Treasury, Civics = new(Civics, Civics.Comparer), EndedTurn = EndedTurn,
        Extensions = GameState.CloneExtensions(Extensions),
    };
}

/// <summary>City data. Position is canonical axial; indexes resolve it through the grid.</summary>
public sealed class City
{
    /// <summary>Stable city id.</summary>
    public int Id { get; set; }
    /// <summary>Owner player id.</summary>
    public int Owner { get; init; }
    /// <summary>Display name.</summary>
    public string Name { get; init; } = "";
    /// <summary>Canonical map position.</summary>
    public Hex Position { get => _position; init => _position = value; }
    private Hex _position;
    internal void SetPosition(Hex position) => _position = position;
    /// <summary>Completed building ids.</summary>
    public List<string> Buildings { get; set; } = new();
    /// <summary>Next unique production order id for this city.</summary>
    public int NextOrderId { get; set; } = 1;
    /// <summary>Ordered production queue.</summary>
    public List<ProductionOrder> ProductionQueue { get; set; } = new();

    /// <summary>Finds an active production order by its canonical identifier, or null if not present. Pure read.</summary>
    public ProductionOrder? FindOrder(int orderId) => ProductionQueue.FirstOrDefault(o => o.Id == orderId);

    /// <summary>Returns the index of an order by its canonical identifier, or -1 if not present. Pure read.</summary>
    public int IndexOfOrder(int orderId) => ProductionQueue.FindIndex(o => o.Id == orderId);

    /// <summary>Appends a production order to the queue, assigning an order ID if none is set.</summary>
    public ProductionOrder EnqueueOrder(string kind, string contentId, long progress = 0, int id = 0)
    {
        if (NextOrderId < 1) NextOrderId = 1;
        int orderId = id > 0 ? id : NextOrderId++;
        if (orderId >= NextOrderId) NextOrderId = checked(orderId + 1);
        var order = new ProductionOrder(orderId, kind, contentId, progress);
        ProductionQueue.Add(order);
        return order;
    }

    /// <summary>Ensures all orders in the queue have unique, positive IDs and advances <see cref="NextOrderId"/>
    /// monotonically past all existing order IDs.</summary>
    public void NormalizeOrderIds()
    {
        if (NextOrderId < 1) NextOrderId = 1;
        HashSet<int>? seen = ProductionQueue.Count > 1 ? new HashSet<int>() : null;
        for (int i = 0; i < ProductionQueue.Count; i++)
        {
            int id = ProductionQueue[i].Id;
            if (id <= 0) continue;
            if (seen is not null && !seen.Add(id))
                throw new InvalidDataException($"Duplicate production order id {id} in city {Id}");
            if (id >= NextOrderId) NextOrderId = checked(id + 1);
        }
        for (int i = 0; i < ProductionQueue.Count; i++)
        {
            if (ProductionQueue[i].Id <= 0)
                ProductionQueue[i] = ProductionQueue[i] with { Id = NextOrderId++ };
        }
    }
    /// <summary>Citizen count.</summary>
    public int Population { get; set; } = 1;
    /// <summary>Stored food.</summary>
    public long FoodStored { get; set; }
    /// <summary>Worked plots in canonical ascending TileId order; center is worked for free.</summary>
    public List<TileId> Worked { get; set; } = new();

    /// <summary>Whether this city is working the specified plot.</summary>
    public bool IsWorking(TileId tile) => Worked.Contains(tile);

    /// <summary>Sorts worked plots in canonical ascending TileId order and removes duplicates.</summary>
    public void NormalizeWorked()
    {
        if (Worked.Count <= 1) return;
        Worked.Sort();
        for (int i = Worked.Count - 1; i > 0; i--)
            if (Worked[i] == Worked[i - 1]) Worked.RemoveAt(i);
    }

    /// <summary>Specialist counts by id.</summary>
    public SortedDictionary<string, int> Specialists { get; set; } = new(StringComparer.Ordinal);
    /// <summary>Accumulated city culture.</summary>
    public long Culture { get; set; }
    /// <summary>Mod-owned typed state.</summary>
    public ExtensionState Extensions { get; set; } = new();
    // Production orders are immutable records, so the queue copy can share them.
    internal City Clone() => new()
    {
        Id = Id, Owner = Owner, Name = Name, Position = Position, Buildings = new(Buildings), NextOrderId = NextOrderId,
        ProductionQueue = new(ProductionQueue), Population = Population, FoodStored = FoodStored, Worked = new(Worked),
        Specialists = new(Specialists, Specialists.Comparer), Culture = Culture, Extensions = GameState.CloneExtensions(Extensions),
    };
}

/// <summary>Unit data. Use GameState.MoveUnit when changing position.</summary>
public sealed class Unit
{
    /// <summary>Stable unit id.</summary>
    public int Id { get; set; }
    /// <summary>Owner player id.</summary>
    public int Owner { get; init; }
    /// <summary>Unit definition id.</summary>
    public string Type { get; init; } = "";
    /// <summary>Canonical position. Runtime changes must go through MoveUnit.</summary>
    public Hex Position { get => _position; init => _position = value; }
    private Hex _position;
    internal void SetPosition(Hex position) => _position = position;
    /// <summary>Combat experience.</summary>
    public int Experience { get; set; }
    /// <summary>Integer health points.</summary>
    public int Health { get; set; } = 100;
    /// <summary>Remaining movement points.</summary>
    public int MovesLeft { get; set; }
    /// <summary>Promotion ids.</summary>
    public SortedSet<string> Promotions { get; set; } = new(StringComparer.Ordinal);
    /// <summary>Mod-owned typed state.</summary>
    public ExtensionState Extensions { get; set; } = new();
    internal Unit Clone() => new()
    {
        Id = Id, Owner = Owner, Type = Type, Position = Position, Experience = Experience, Health = Health, MovesLeft = MovesLeft,
        Promotions = new(Promotions, Promotions.Comparer), Extensions = GameState.CloneExtensions(Extensions),
    };
}

/// <summary>Plain authoritative data with rebuildable, non-serialized lookup caches.
/// Use Add/Remove/Move methods for runtime entity edits; rebuild after bulk loading.</summary>
public sealed class GameState
{
    /// <summary>Current turn, starting at one.</summary>
    public int Turn { get; set; } = 1;
    /// <summary>Map topology.</summary>
    public MapSpec Map { get; set; } = new(1, 1);
    /// <summary>Plot array indexed by TileId.Value.</summary>
    public Plot[] Plots { get; set; } = [];
    /// <summary>Players in id order.</summary>
    public List<Player> Players { get; set; } = new();
    /// <summary>Teams in id order.</summary>
    public List<Team> Teams { get; set; } = new();
    /// <summary>Cities in id order. Bulk edits require RebuildIndexes.</summary>
    public List<City> Cities { get; set; } = new();
    /// <summary>Next monotonic city id.</summary>
    public int NextCityId { get; set; } = 1;
    /// <summary>Units in the order they were added: new units get rising ids, but an upgrade removes its unit and adds
    /// it again under the same id, at the end (<see cref="Ariel.Content.KernelStateDomains.UnitOrder"/>). Bulk edits require
    /// RebuildIndexes.</summary>
    public List<Unit> Units { get; set; } = new();
    /// <summary>Next monotonic unit id.</summary>
    public int NextUnitId { get; set; } = 1;
    /// <summary>Game-wide mod state.</summary>
    public ExtensionState Extensions { get; set; } = new();
    /// <summary>Who moves when within the current turn.</summary>
    public TurnOrder TurnOrder { get; set; } = new();
    private HexGrid? _grid;
    private readonly Dictionary<int, Player> _players = new();
    private Dictionary<int, Team> _teams = new();
    private Dictionary<int, Unit> _units = new();
    private readonly Dictionary<int, City> _cities = new();
    private readonly Dictionary<TileId, City> _cityPlots = new();
    private Dictionary<TileId, SortedDictionary<int, Unit>> _unitPlots = new();
    /// <summary>Geometry derived from the map specification.</summary>
    [JsonIgnore] public HexGrid Grid => _grid ??= new HexGrid(Map);
    private AreaSizes? _areaSizes;
    private sealed record AreaSizes(long Revision, Plot[] Plots, Dictionary<int, int> Counts);
    /// <summary>Number of plots in a connected area, or zero for an unknown area. Derived from <see cref="Plot.AreaId"/>
    /// and rebuilt only after an area id changes, so repeated queries do not scan the map.</summary>
    public int AreaSize(int areaId)
    {
        var cache = _areaSizes;
        long revision = Plot.AreaRevision;
        if (cache is null || cache.Revision != revision || !ReferenceEquals(cache.Plots, Plots))
        {
            // Read the revision before counting: a write during the count leaves this entry stale and it is rebuilt.
            var counts = new Dictionary<int, int>();
            foreach (var plot in Plots) counts[plot.AreaId] = counts.GetValueOrDefault(plot.AreaId) + 1;
            _areaSizes = cache = new(revision, Plots, counts);
        }
        return cache.Counts.GetValueOrDefault(areaId);
    }
    /// <summary>Get a player by id.</summary>
    public Player PlayerById(int id) => _players[id];
    /// <summary>Find a player without throwing.</summary>
    public Player? FindPlayer(int id) => _players.GetValueOrDefault(id);
    /// <summary>Get a team by id.</summary>
    public Team TeamById(int id) => _teams[id];
    /// <summary>Find a team without throwing.</summary>
    public Team? FindTeam(int id) => _teams.GetValueOrDefault(id);
    /// <summary>Get the team owning a player.</summary>
    public Team TeamOf(int playerId) => TeamById(PlayerById(playerId).TeamId);
    /// <summary>Get a unit by id.</summary>
    public Unit UnitById(int id) => _units[id];
    /// <summary>Find a unit without throwing.</summary>
    public Unit? FindUnit(int id) => _units.GetValueOrDefault(id);
    /// <summary>Get a city by id.</summary>
    public City CityById(int id) => _cities[id];
    /// <summary>Find a city without throwing.</summary>
    public City? FindCity(int id) => _cities.GetValueOrDefault(id);
    /// <summary>Find the city on a valid tile.</summary>
    public City? CityAtTile(TileId tile) => _cityPlots.GetValueOrDefault(tile);
    /// <summary>Find the city on a valid axial coordinate, including wrap images.</summary>
    public City? CityAt(Hex pos) => Grid.TryTile(pos, out var t) ? _cityPlots.GetValueOrDefault(t) : null;
    /// <summary>Find the city working this plot, if any. City center tiles are not counted as worked plots.</summary>
    public City? WorkingCity(TileId tile)
    {
        for (int i = 0; i < Cities.Count; i++)
            if (Cities[i].Worked.Contains(tile)) return Cities[i];
        return null;
    }
    /// <summary>Whether this plot is worked by any city.</summary>
    public bool IsPlotWorked(TileId tile) => WorkingCity(tile) is not null;
    /// <summary>Units on a plot, in ascending id order.</summary>
    /// <summary>Whether any unit stands on <paramref name="tile"/>, without enumerating them.</summary>
    public bool HasUnitsAt(TileId tile) => _unitPlots.ContainsKey(tile);
    public IEnumerable<Unit> UnitsAt(Hex pos) => Grid.TryTile(pos, out var t) && _unitPlots.TryGetValue(t, out var units) ? units.Values : [];
    /// <summary>Mutable plot at a valid axial coordinate.</summary>
    public Plot PlotAt(Hex pos) => Plots[Grid.TileAt(pos).Value];
    /// <summary>Upper bound on team and player ids to keep dense bitsets and sight tables bounded.</summary>
    public const int MaxTeamId = 1024;
    /// <summary>Upper bound on player ids to keep dense sight tables bounded.</summary>
    public const int MaxPlayerId = 1024;

    /// <summary>Add a team to the state and update indexes. Duplicate or out-of-range ids throw before any state changes.</summary>
    public void AddTeam(Team team)
    {
        if (team.Id < 0 || team.Id > MaxTeamId)
            throw new ArgumentOutOfRangeException(nameof(team), $"Team id {team.Id} must be in [0, {MaxTeamId}]");
        if (_teams.ContainsKey(team.Id)) throw new ArgumentException($"Team id {team.Id} is already in use", nameof(team));
        _teams.Add(team.Id, team);
        Teams.Add(team);
    }
    /// <summary>Add a player and register them with their team. Missing teams, out-of-range, or duplicate ids throw before state changes.</summary>
    public void AddPlayer(Player player)
    {
        if (player.Id < 0 || player.Id > MaxPlayerId)
            throw new ArgumentOutOfRangeException(nameof(player), $"Player id {player.Id} must be in [0, {MaxPlayerId}]");
        if (_players.ContainsKey(player.Id)) throw new ArgumentException($"Player id {player.Id} is already in use", nameof(player));
        if (!_teams.TryGetValue(player.TeamId, out var team))
            throw new ArgumentException($"Team id {player.TeamId} does not exist", nameof(player));
        _players.Add(player.Id, player);
        team.Members.Add(player.Id);
        Players.Add(player);
    }
    /// <summary>Change a player's team and synchronize bidirectional team membership atomically.</summary>
    public void SetPlayerTeam(int playerId, int newTeamId)
    {
        if (!_players.TryGetValue(playerId, out var player))
            throw new ArgumentException($"Player id {playerId} does not exist", nameof(playerId));
        if (player.TeamId == newTeamId) return;
        if (!_teams.TryGetValue(newTeamId, out var newTeam))
            throw new ArgumentException($"Target team id {newTeamId} does not exist", nameof(newTeamId));
        if (_teams.TryGetValue(player.TeamId, out var oldTeam))
            oldTeam.Members.Remove(playerId);
        player.TeamId = newTeamId;
        newTeam.Members.Add(playerId);
    }
    /// <summary>Add a city and update its indexes. Duplicate ids, unknown owners, or occupied plots throw before any state changes.
    /// Unassigned ids (&lt;= 0) are allocated from NextCityId; explicit ids advance NextCityId monotonically.</summary>
    public void AddCity(City city)
    {
        if (!_players.ContainsKey(city.Owner))
            throw new ArgumentException($"City owner {city.Owner} does not exist", nameof(city));
        var position = Grid.Normalize(city.Position);
        var tile = Grid.TileAt(position);
        if (city.Id > 0 && _cities.ContainsKey(city.Id))
            throw new ArgumentException($"City id {city.Id} is already in use", nameof(city));
        if (_cityPlots.ContainsKey(tile))
            throw new ArgumentException($"Plot {tile.Value} already has a city", nameof(city));
        city.NormalizeOrderIds();
        if (NextCityId < 1) NextCityId = 1;
        if (city.Id <= 0)
            city.Id = NextCityId++;
        else if (city.Id >= NextCityId)
            NextCityId = checked(city.Id + 1);
        city.SetPosition(position);
        IndexCity(city);
        Cities.Add(city);
    }
    private void IndexCity(City city) { _cities.Add(city.Id, city); _cityPlots.Add(Grid.TileAt(city.Position), city); }
    /// <summary>Remove a city and its indexes.</summary>
    public void RemoveCity(int id) { var c = _cities[id]; _cities.Remove(id); _cityPlots.Remove(Grid.TileAt(c.Position)); Cities.Remove(c); }
    /// <summary>Add a unit at a canonicalized position. Duplicate ids or unknown owners throw before any state changes.
    /// Unassigned ids (&lt;= 0) are allocated from NextUnitId; explicit ids advance NextUnitId monotonically.</summary>
    public void AddUnit(Unit unit)
    {
        if (!_players.ContainsKey(unit.Owner))
            throw new ArgumentException($"Unit owner {unit.Owner} does not exist", nameof(unit));
        var position = Grid.Normalize(unit.Position);
        if (unit.Id > 0 && _units.ContainsKey(unit.Id))
            throw new ArgumentException($"Unit id {unit.Id} is already in use", nameof(unit));
        if (NextUnitId < 1) NextUnitId = 1;
        if (unit.Id <= 0)
            unit.Id = NextUnitId++;
        else if (unit.Id >= NextUnitId)
            NextUnitId = checked(unit.Id + 1);
        unit.SetPosition(position);
        IndexUnit(unit);
        Units.Add(unit);
    }
    private void IndexUnit(Unit unit)
    {
        _units.Add(unit.Id, unit);
        AddUnitPlot(Grid.TileAt(unit.Position), unit);
    }
    private void AddUnitPlot(TileId tile, Unit unit)
    {
        if (!_unitPlots.TryGetValue(tile, out var units)) _unitPlots[tile] = units = new();
        units.Add(unit.Id, unit);
    }
    /// <summary>Remove a unit and all its indexes.</summary>
    public void RemoveUnit(int id)
    {
        var u = _units[id]; _units.Remove(id); RemoveUnitPlot(u); Units.Remove(u);
    }
    private void RemoveUnitPlot(Unit u)
    {
        var t = Grid.TileAt(u.Position); var units = _unitPlots[t]; units.Remove(u.Id);
        if (units.Count == 0) _unitPlots.Remove(t);
    }
    /// <summary>Move a unit and update the spatial index. Unknown units and off-map targets throw before any state changes.</summary>
    public void MoveUnit(int id, Hex to)
    {
        var u = _units[id];
        var position = Grid.Normalize(to);
        var tile = Grid.TileAt(position);
        RemoveUnitPlot(u);
        u.SetPosition(position);
        AddUnitPlot(tile, u);
    }
    /// <summary>Set a symmetric war/peace relation. Self-war is invalid.</summary>
    public void SetWar(int a, int b, bool war)
    {
        if (a == b) throw new ArgumentException("A team cannot be at war with itself");
        var x = TeamById(a); var y = TeamById(b);
        if (war) { x.Wars.Add(b); y.Wars.Add(a); } else { x.Wars.Remove(b); y.Wars.Remove(a); }
    }
    /// <summary>Set a river bit and its opposite on the neighboring plot. Off-map edges have no neighbor, so they never carry a river.</summary>
    public void SetRiver(TileId tile, int direction, bool present)
    {
        int mirror = HexGrid.OppositeDirection(direction);
        void Set(TileId t, int d, bool on) { var p = Plots[t.Value]; p.RiverEdges = (byte)(on ? p.RiverEdges | (1 << d) : p.RiverEdges & ~(1 << d)); }
        if (Grid.Neighbor(tile, direction) is not { } neighbor) { Set(tile, direction, false); return; } // clears any stale off-map bit
        Set(tile, direction, present);
        Set(neighbor, mirror, present);
    }
    /// <summary>Set a cliff on one edge and its mirror on the neighboring plot, raising the named plot to stand one tier
    /// above the other. A height is only ever raised and never lowered by a cliff, so a peak stays at the top tier and
    /// clearing a cliff leaves both heights alone: another cliff on the same side may still justify them. Off-map edges
    /// never carry a cliff, and water never stands on the high side, which is a world rule callers keep.</summary>
    public void SetCliff(TileId high, int direction, bool present)
    {
        int mirror = HexGrid.OppositeDirection(direction);
        void Bit(TileId t, int d, bool on)
        {
            var p = Plots[t.Value];
            p.CliffEdges = (byte)(on ? p.CliffEdges | (1 << d) : p.CliffEdges & ~(1 << d));
        }
        if (Grid.Neighbor(high, direction) is not { } low)
        {
            Bit(high, direction, false);
            return;
        }
        Bit(high, direction, present);
        Bit(low, mirror, present);
        if (!present) return;
        var raised = Plots[high.Value];
        int oneTierAboveLow = Math.Min(Plots[low.Value].Height + 1, Levels.Peak);
        if (raised.Height < oneTierAboveLow) raised.Height = (sbyte)oneTierAboveLow;
    }
    /// <summary>Six bits in Hex.Directions order, bit d set when this plot is the higher side of the cliff on edge d.
    /// Derived from the two plots' heights, so it can never disagree with them, and never set on an off-map edge.</summary>
    public byte CliffLifts(TileId tile)
    {
        int height = Plots[tile.Value].Height;
        byte lifts = 0;
        for (int direction = 0; direction < 6; direction++)
        {
            if ((Plots[tile.Value].CliffEdges & (1 << direction)) == 0) continue;
            if (Grid.Neighbor(tile, direction) is not { } next) continue;
            if (Plots[next.Value].Height < height) lifts |= (byte)(1 << direction);
        }
        return lifts;
    }
    /// <summary>Whether a river runs along the specified edge direction of a tile.</summary>
    public bool HasRiver(TileId tile, int direction)
    {
        if (direction < 0 || direction >= 6) return false;
        if ((Plots[tile.Value].RiverEdges & (1 << direction)) != 0) return true;
        if (Grid.Neighbor(tile, direction) is { } next)
            return (Plots[next.Value].RiverEdges & (1 << HexGrid.OppositeDirection(direction))) != 0;
        return false;
    }
    /// <summary>Whether a river runs along the shared edge between two tiles.</summary>
    public bool HasRiver(TileId a, TileId b) => Grid.DirectionTo(a, b) is { } d && HasRiver(a, d);
    /// <summary>Whether an impassable cliff stands on the specified edge direction of a tile.</summary>
    public bool HasCliff(TileId tile, int direction)
    {
        if (direction < 0 || direction >= 6) return false;
        if ((Plots[tile.Value].CliffEdges & (1 << direction)) != 0) return true;
        if (Grid.Neighbor(tile, direction) is { } next)
            return (Plots[next.Value].CliffEdges & (1 << HexGrid.OppositeDirection(direction))) != 0;
        return false;
    }
    /// <summary>Whether an impassable cliff stands on the shared edge between two tiles.</summary>
    public bool HasCliff(TileId a, TileId b) => Grid.DirectionTo(a, b) is { } d && HasCliff(a, d);
    /// <summary>Independent in-memory copy of all authoritative state with rebuilt lookup indexes. It hashes like the
    /// source; immutable data (map geometry, revealed plot memories, production orders) is shared, everything else is copied.</summary>
    public GameState Clone()
    {
        var copy = new GameState
        {
            Turn = Turn, Map = Map, NextCityId = NextCityId, NextUnitId = NextUnitId,
            Plots = Array.ConvertAll(Plots, p => p.Clone()),
            Players = Players.ConvertAll(p => p.Clone()),
            Teams = Teams.ConvertAll(t => t.Clone()),
            Cities = Cities.ConvertAll(c => c.Clone()),
            Units = Units.ConvertAll(u => u.Clone()),
            Extensions = CloneExtensions(Extensions),
            TurnOrder = TurnOrder.Clone(),
            _grid = Grid,
        };
        copy.IndexEntities();
        return copy;
    }
    /// <summary>Shallow copy for single-player previews (such as policy forecasting) that only mutate the named player
    /// and its cities; plots, teams, units, game-wide extensions, turn order, and every other player and city are
    /// shared by reference. Do not mutate any shared entity or add/remove teams or units on the copy.</summary>
    internal GameState CloneForPlayer(int playerId)
    {
        var players = new List<Player>(Players.Count);
        for (int i = 0; i < Players.Count; i++)
        {
            var p = Players[i];
            players.Add(p.Id == playerId ? p.Clone() : p);
        }
        var cities = new List<City>(Cities.Count);
        for (int i = 0; i < Cities.Count; i++)
        {
            var c = Cities[i];
            cities.Add(c.Owner == playerId ? c.Clone() : c);
        }
        var copy = new GameState
        {
            Turn = Turn, Map = Map, NextCityId = NextCityId, NextUnitId = NextUnitId,
            Plots = Plots,
            Players = players,
            Teams = Teams,
            Cities = cities,
            Units = Units,
            Extensions = Extensions,
            TurnOrder = TurnOrder,
            _grid = Grid,
            _teams = _teams,
            _units = _units,
            _unitPlots = _unitPlots,
            _areaSizes = _areaSizes,
        };
        foreach (var p in players) copy._players.Add(p.Id, p);
        foreach (var c in cities) copy.IndexCity(c);
        return copy;
    }
    /// <summary>Take over the contents of an unshared copy made by <see cref="Clone"/>. Entity objects are replaced by
    /// the copy's objects, so references held from before the call no longer belong to this state.</summary>
    internal void RestoreFrom(GameState copy)
    {
        Turn = copy.Turn; Map = copy.Map; NextCityId = copy.NextCityId; NextUnitId = copy.NextUnitId;
        Plots = copy.Plots; Players = copy.Players; Teams = copy.Teams; Cities = copy.Cities; Units = copy.Units;
        Extensions = copy.Extensions;
        TurnOrder = copy.TurnOrder;
        _grid = copy.Grid;
        IndexEntities();
    }
    private void IndexEntities()
    {
        _players.Clear(); _teams.Clear(); _units.Clear(); _cities.Clear(); _cityPlots.Clear(); _unitPlots.Clear();
        foreach (var t in Teams) _teams.Add(t.Id, t);
        foreach (var p in Players) _players.Add(p.Id, p);
        foreach (var c in Cities) IndexCity(c);
        foreach (var u in Units) IndexUnit(u);
    }
    internal static ExtensionState CloneExtensions(ExtensionState state) => state.Values.Count == 0 ? new() : state.Clone();
    /// <summary>Rebuild caches after deserialization or setup. Restores ordinal collection comparers and validates
    /// structural, relational, and spatial invariants.</summary>
    public void RebuildIndexes()
    {
        _grid = new HexGrid(Map);
        if (Plots.Length != Grid.Count) throw new InvalidDataException("Plot count does not match map dimensions");
        _players.Clear(); _teams.Clear(); _units.Clear(); _cities.Clear(); _cityPlots.Clear(); _unitPlots.Clear();
        foreach (var t in Teams)
        {
            if (t.Id < 0 || t.Id > MaxTeamId)
                throw new InvalidDataException($"Team id {t.Id} is out of valid range [0, {MaxTeamId}]");
            t.Techs = new(t.Techs, StringComparer.Ordinal);
            t.Research = new(t.Research, StringComparer.Ordinal);
            t.Wars = new(t.Wars);
            t.Members = new(t.Members);
            if (!_teams.TryAdd(t.Id, t)) throw new InvalidDataException($"Duplicate team id {t.Id}");
        }
        foreach (var t in Teams)
        {
            foreach (int enemy in t.Wars)
            {
                if (enemy == t.Id) throw new InvalidDataException($"Team {t.Id} cannot be at war with itself");
                if (!_teams.TryGetValue(enemy, out var other))
                    throw new InvalidDataException($"Team {t.Id} is at war with nonexistent team {enemy}");
                if (!other.Wars.Contains(t.Id))
                    throw new InvalidDataException($"Asymmetric war between team {t.Id} and team {enemy}");
            }
        }
        foreach (var p in Players)
        {
            if (p.Id < 0 || p.Id > MaxPlayerId)
                throw new InvalidDataException($"Player id {p.Id} is out of valid range [0, {MaxPlayerId}]");
            p.Civics = new(p.Civics, StringComparer.Ordinal);
            if (!_teams.TryGetValue(p.TeamId, out var team))
                throw new InvalidDataException($"Player {p.Id} references nonexistent team {p.TeamId}");
            if (p.StartingPlot is { } start && (start.Value < 0 || start.Value >= Grid.Count))
                throw new InvalidDataException($"Player {p.Id} has out-of-range starting plot {start.Value}");
            if (!_players.TryAdd(p.Id, p)) throw new InvalidDataException($"Duplicate player id {p.Id}");
            team.Members.Add(p.Id);
        }
        foreach (var t in Teams)
        {
            t.Members.RemoveWhere(id => !_players.TryGetValue(id, out var p) || p.TeamId != t.Id);
        }
        (TurnOrder ?? throw new InvalidDataException("Missing turn order")).Validate(_players.ContainsKey);
        for (int i = 0; i < Plots.Length; i++)
        {
            var plot = Plots[i];
            if (plot.HasBuildProgress) plot.BuildProgress = new(plot.BuildProgress, StringComparer.Ordinal);
            if (plot.Owner is { } owner && !_players.ContainsKey(owner))
                throw new InvalidDataException($"Plot {i} references nonexistent owner {owner}");
            if (plot.HasCulture)
            {
                plot.Culture = new(plot.Culture);
                foreach (int playerId in plot.Culture.Keys)
                    if (!_players.ContainsKey(playerId))
                        throw new InvalidDataException($"Plot {i} culture references nonexistent player {playerId}");
            }
            if (!plot.Visible.IsEmpty)
                foreach (int teamId in plot.Visible)
                    if (!_teams.ContainsKey(teamId))
                        throw new InvalidDataException($"Plot {i} visible mask references nonexistent team {teamId}");
            if (!plot.Revealed.IsEmpty)
                foreach (int teamId in plot.Revealed)
                    if (!_teams.ContainsKey(teamId))
                        throw new InvalidDataException($"Plot {i} revealed mask references nonexistent team {teamId}");
            if (plot.HasRevealedSnapshots)
                foreach (int teamId in plot.RevealedSnapshots.Keys)
                    if (!_teams.ContainsKey(teamId))
                        throw new InvalidDataException($"Plot {i} revealed snapshot references nonexistent team {teamId}");
            if (plot.RiverEdges != 0 || plot.CliffEdges != 0)
            {
                var tile = new TileId(i);
                for (int d = 0; d < 6; d++)
                {
                    int bit = 1 << d;
                    if ((plot.RiverEdges & bit) != 0)
                    {
                        if (Grid.Neighbor(tile, d) is not { } next)
                            throw new InvalidDataException($"Plot {i} has a river on off-map edge {d}");
                        if ((Plots[next.Value].RiverEdges & (1 << HexGrid.OppositeDirection(d))) == 0)
                            throw new InvalidDataException($"Plot {i} river on edge {d} is not mirrored on plot {next.Value}");
                    }
                    if ((plot.CliffEdges & bit) != 0)
                    {
                        if (Grid.Neighbor(tile, d) is not { } next)
                            throw new InvalidDataException($"Plot {i} has a cliff on off-map edge {d}");
                        if ((Plots[next.Value].CliffEdges & (1 << HexGrid.OppositeDirection(d))) == 0)
                            throw new InvalidDataException($"Plot {i} cliff on edge {d} is not mirrored on plot {next.Value}");
                    }
                }
            }
        }
        if (NextCityId < 1) NextCityId = 1;
        foreach (var c in Cities)
            if (c.Id > 0 && c.Id >= NextCityId) NextCityId = checked(c.Id + 1);
        foreach (var c in Cities)
        {
            if (!_players.ContainsKey(c.Owner))
                throw new InvalidDataException($"City {c.Id} references nonexistent owner {c.Owner}");
            c.Specialists = new(c.Specialists, StringComparer.Ordinal);
            c.NormalizeOrderIds();
            if (c.Id <= 0) c.Id = NextCityId++;
            if (!_cities.TryAdd(c.Id, c)) throw new ArgumentException($"Duplicate city id {c.Id}");
            var tile = Grid.TileAt(c.Position);
            c.SetPosition(Grid.HexOf(tile));
            if (!_cityPlots.TryAdd(tile, c)) throw new ArgumentException($"Plot {tile.Value} already has a city");
        }
        if (NextUnitId < 1) NextUnitId = 1;
        foreach (var u in Units)
            if (u.Id > 0 && u.Id >= NextUnitId) NextUnitId = checked(u.Id + 1);
        foreach (var u in Units)
        {
            if (!_players.ContainsKey(u.Owner))
                throw new InvalidDataException($"Unit {u.Id} references nonexistent owner {u.Owner}");
            u.Promotions = new(u.Promotions, StringComparer.Ordinal);
            if (u.Id <= 0) u.Id = NextUnitId++;
            if (!_units.TryAdd(u.Id, u)) throw new ArgumentException($"Duplicate unit id {u.Id}");
            var tile = Grid.TileAt(u.Position);
            u.SetPosition(Grid.HexOf(tile));
            AddUnitPlot(tile, u);
        }
        ValidateCityWork();
    }

    private void ValidateCityWork()
    {
        if (Cities.Count == 0) return;
        var workedTiles = new HashSet<TileId>();
        foreach (var c in Cities)
        {
            if (c.Population < 1)
                throw new InvalidDataException($"City {c.Id} has invalid population {c.Population}");
            long specialists = 0;
            foreach (var (kind, count) in c.Specialists)
            {
                if (count < 0)
                    throw new InvalidDataException($"City {c.Id} has negative specialist count {count} for {kind}");
                specialists += count;
            }
            if (c.Worked.Count + specialists > c.Population)
                throw new InvalidDataException($"City {c.Id} assigns {c.Worked.Count + specialists} citizens exceeding population {c.Population}");
            foreach (var tile in c.Worked)
            {
                if (tile.Value < 0 || tile.Value >= Plots.Length)
                    throw new InvalidDataException($"City {c.Id} works out-of-range plot {tile.Value}");
                if (_cityPlots.ContainsKey(tile))
                    throw new InvalidDataException($"City {c.Id} works city plot {tile.Value}");
                if (Plots[tile.Value].Owner != c.Owner)
                    throw new InvalidDataException($"City {c.Id} works plot {tile.Value} not owned by player {c.Owner}");
                if (!workedTiles.Add(tile))
                    throw new InvalidDataException($"Plot {tile.Value} is worked more than once");
            }
        }
    }
}
