using System.Text.Json.Serialization;

namespace Ariel.Game;

/// <summary>Plot height tiers. Water holds its depth, land its relief, and the only height a lift writes is flat land
/// raised to <see cref="Hills"/> as the high side of a terrace cliff. Water never rises, so water is never the high side.</summary>
public static class Levels
{
    /// <summary>Ocean and slimy ocean terrain.</summary>
    public const sbyte DeepWater = -2;
    /// <summary>Coast terrain and every lake, whatever its terrain.</summary>
    public const sbyte ShallowWater = -1;
    /// <summary>Flat land, and the default for a plot nobody has assigned a height to yet.</summary>
    public const sbyte Flat = 0;
    /// <summary>Hill relief, and flat land raised by the high side of a terrace cliff.</summary>
    public const sbyte Hills = 1;
    /// <summary>Peak relief, the top tier. A peak is never raised, so it stays here.</summary>
    public const sbyte Peak = 2;
}

/// <summary>Plot data at a row-major TileId. River bits follow Hex.Directions;
/// edits must use GameState.SetRiver to update both sides of shared edges.</summary>
public sealed class Plot
{
    /// <summary>Terrain content id.</summary>
    public string Terrain { get; set; } = "";
    /// <summary>Flatland, hills or peak, independent of terrain.</summary>
    public PlotKind Kind { get; set; }
    /// <summary>Stored height in tiers, one of the <see cref="Levels"/> constants. Authoritative: which side of a cliff is
    /// high is derived by comparing two heights, so no separate lift mask is stored. Edits must use GameState.SetCliff to
    /// keep the edge and the heights agreeing.</summary>
    public sbyte Height { get; set; }
    /// <summary>Small inland water area, assigned by the world rules.</summary>
    public bool IsLake { get; set; }
    private int _improvementTurns;
    /// <summary>Worked turns toward the next improvement upgrade.</summary>
    public int ImprovementTurns
    {
        get => _improvement is not null ? _improvementTurns : 0;
        set => _improvementTurns = _improvement is not null ? value : 0;
    }
    /// <summary>Blocks mine builds until a resource discovery or reveal permits rebuilding.</summary>
    public bool DepletedMine { get; set; }
    private SortedDictionary<string, long>? _buildProgress;
    /// <summary>Shared worker progress by build id.</summary>
    public SortedDictionary<string, long> BuildProgress
    {
        get => _buildProgress ??= new(StringComparer.Ordinal);
        set => _buildProgress = value;
    }
    internal bool HasBuildProgress => _buildProgress is { Count: > 0 };
    /// <summary>Optional feature content id.</summary>
    public string? Feature { get; set; }
    /// <summary>Optional resource content id.</summary>
    public string? Bonus { get; set; }
    private string? _improvement;
    /// <summary>Optional improvement content id.</summary>
    public string? Improvement
    {
        get => _improvement;
        set
        {
            if (_improvement != value)
            {
                // Replacing or removing an improvement ends its disrepair. Building on an empty plot leaves the bit, which
                // the getter masks while nothing stands there, so a save may hold the fields in any order.
                if (_improvement is not null) _disrepair &= ~PlotDisrepair.Improvement;
                _improvement = value;
                _improvementTurns = 0;
            }
        }
    }
    private string? _route;
    /// <summary>Optional route content id.</summary>
    public string? Route
    {
        get => _route;
        set
        {
            if (_route != value)
            {
                if (_route is not null) _disrepair &= ~PlotDisrepair.Route;
                _route = value;
            }
        }
    }
    private PlotDisrepair _disrepair;
    /// <summary>Which of the plot's route and improvement are in disrepair: built, but granting nothing until a worker
    /// repairs them. A bit reads only while its route or improvement exists, and replacing or removing either clears it,
    /// so no writer has to; set a bit only on what is built. Written only when set, so a game without disrepair saves
    /// and hashes as before it existed.</summary>
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)]
    public PlotDisrepair Disrepair
    {
        // Masked on reading, not writing, so a save may hold the fields in any order.
        get => _disrepair & ((_route is null ? 0 : PlotDisrepair.Route) | (_improvement is null ? 0 : PlotDisrepair.Improvement));
        set => _disrepair = value;
    }
    /// <summary>The improvement whose effects apply here: its yields, defence, connections, irrigation, cargo and growth.
    /// Null while it is in <see cref="Disrepair"/>. Rules that grant an improvement's benefit read this;
    /// <see cref="Improvement"/> says only what stands on the plot, for building, pillaging, eligibility, memory and
    /// drawing.</summary>
    [JsonIgnore] public string? ActiveImprovement => (Disrepair & PlotDisrepair.Improvement) == 0 ? _improvement : null;
    /// <summary>The route whose effects apply here: its movement, yields and network connection. Null while it is in
    /// <see cref="Disrepair"/>. Rules that grant a route's benefit read this; <see cref="Route"/> says only what is laid on
    /// the plot, for building, upgrading, pillaging, memory and drawing.</summary>
    [JsonIgnore] public string? ActiveRoute => (Disrepair & PlotDisrepair.Route) == 0 ? _route : null;
    /// <summary>Six river-edge bits, mirrored on adjacent plots. Prefer GameState.SetRiver and GameState.HasRiver.</summary>
    public byte RiverEdges
    {
        get => _riverEdges;
        set
        {
            if (value > 63) throw new ArgumentOutOfRangeException(nameof(value), "River masks use only six bits");
            _riverEdges = value;
        }
    }
    private byte _riverEdges;
    /// <summary>Whether a river edge bit is set in the given direction [0..5].</summary>
    public bool HasRiverEdge(int direction) => direction >= 0 && direction < 6 && (_riverEdges & (1 << direction)) != 0;

    /// <summary>Six cliff-edge bits in Hex.Directions order, mirrored on adjacent plots. A cliff stands on the edge
    /// between two on-map plots, at least one of them land, and names one side as lifted. Edits must use
    /// GameState.SetCliff. The world rules own which edges are legal.</summary>
    public byte CliffEdges
    {
        get => _cliffEdges;
        set
        {
            if (value > 63) throw new ArgumentOutOfRangeException(nameof(value), "Cliff masks use only six bits");
            _cliffEdges = value;
        }
    }
    private byte _cliffEdges;
    /// <summary>Controlling player, or null.</summary>
    public int? Owner { get; set; }
    private SortedDictionary<int, long>? _culture;
    /// <summary>Accumulated culture by player id.</summary>
    public SortedDictionary<int, long> Culture
    {
        get => _culture ??= new();
        set => _culture = value;
    }
    /// <summary>Compact team-id bitset for explored plots.</summary>
    public TeamMask Revealed { get; set; }
    /// <summary>Compact team-id bitset for current sight.</summary>
    public TeamMask Visible { get; set; }
    private SortedDictionary<int, RevealedPlotSnapshot>? _revealedSnapshots;
    /// <summary>Last observed state per team. Missing memory stays unknown until observation.</summary>
    public SortedDictionary<int, RevealedPlotSnapshot> RevealedSnapshots
    {
        get => _revealedSnapshots ??= new();
        set => _revealedSnapshots = value;
    }
    /// <summary>Connected land or water area id, assigned by the world rules: the smallest TileId in the area, so a
    /// change to one area never renumbers another. An area is all land or all water.</summary>
    public int AreaId
    {
        get => _areaId;
        set
        {
            if (_areaId == value) return;
            _areaId = value;
            Interlocked.Increment(ref s_areaRevision);
        }
    }
    private int _areaId;
    private static long s_areaRevision;
    /// <summary>Bumped by every AreaId change on any plot, so derived area caches can tell when to rebuild.</summary>
    internal static long AreaRevision => Interlocked.Read(ref s_areaRevision);
    /// <summary>Create an empty plot with initialized collections.</summary>
    public Plot()
    {
        Revealed = new();
        Visible = new();
    }

    private Plot(Plot other)
    {
        Terrain = other.Terrain; Kind = other.Kind; Height = other.Height; IsLake = other.IsLake;
        DepletedMine = other.DepletedMine;
        _buildProgress = other._buildProgress is { Count: > 0 } bp ? new(bp, bp.Comparer) : null;
        Feature = other.Feature; Bonus = other.Bonus;
        _improvement = other._improvement; _improvementTurns = other._improvementTurns;
        _route = other._route; _disrepair = other._disrepair;
        _riverEdges = other._riverEdges; _cliffEdges = other._cliffEdges;
        Owner = other.Owner;
        _culture = other._culture is { Count: > 0 } c ? new(c, c.Comparer) : null;
        Revealed = TeamMask.FromWords(other.Revealed.Words);
        Visible = TeamMask.FromWords(other.Visible.Words);
        _revealedSnapshots = other._revealedSnapshots is { Count: > 0 } rs ? new(rs, rs.Comparer) : null;
        _areaId = other._areaId;
    }

    // Revealed snapshots are immutable records, so the memory copy can share them.
    internal Plot Clone() => new(this);
}

/// <summary>Immutable plot memory; rivers, cliffs and city marks must not use unseen live data either.</summary>
/// <param name="CliffLiftEdges">Derived when the memory was captured: bit d is set when this plot stood higher than its
/// neighbour across the cliff on edge d. Stored so a memory of a cliff still says which way it drops.</param>
public sealed record RevealedPlotSnapshot(
    string Terrain, PlotKind Kind, bool IsLake, sbyte Height, string? Feature,
    string? Bonus, string? Improvement, string? Route, int? Owner,
    byte RiverEdges = 0, RevealedCitySnapshot? City = null, byte CliffEdges = 0, byte CliffLiftEdges = 0,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingDefault)] PlotDisrepair Disrepair = PlotDisrepair.None);

/// <summary>Only the city fields used by map labels and settlement models.</summary>
/// <param name="Era">The owner's era when the city was seen, which picks its building style; null in memories saved
/// before it was recorded.</param>
public sealed record RevealedCitySnapshot(int Id, int Owner, string Name, int Population,
    System.Collections.Immutable.ImmutableArray<string> Buildings, string? Era = null);

/// <summary>Shared research and diplomacy state. Each player belongs to exactly one team.</summary>
public sealed class Team
{
    /// <summary>Stable team id.</summary>
    public int Id { get; init; }
    /// <summary>Member player ids.</summary>
    public SortedSet<int> Members { get; set; } = new();
    /// <summary>Known technology ids, ordinal.</summary>
    public SortedSet<string> Techs { get; set; } = new(StringComparer.Ordinal);
    /// <summary>Current team research target.</summary>
    public string? Researching { get; set; }
    /// <summary>Progress by technology; changing targets retains progress.</summary>
    public SortedDictionary<string, long> Research { get; set; } = new(StringComparer.Ordinal);
    /// <summary>Team ids at war. Absence means peace; GameState.SetWar keeps the matrix symmetric.</summary>
    public SortedSet<int> Wars { get; set; } = new();
    /// <summary>Whether this team includes the specified player.</summary>
    public bool HasMember(int playerId) => Members.Contains(playerId);
    /// <summary>Mod-owned typed state.</summary>
    public ExtensionState Extensions { get; set; } = new();
    internal Team Clone() => new()
    {
        Id = Id, Members = new(Members, Members.Comparer), Techs = new(Techs, Techs.Comparer), Researching = Researching,
        Research = new(Research, Research.Comparer), Wars = new(Wars, Wars.Comparer), Extensions = GameState.CloneExtensions(Extensions),
    };
    /// <summary>Progress on the selected technology.</summary>
    [System.Text.Json.Serialization.JsonIgnore]
    public long ResearchProgress
    {
        get => Researching is { } id ? Research.GetValueOrDefault(id) : 0;
        set { if (Researching is { } id) Research[id] = value; }
    }
}

/// <summary>A future production queue entry with canonical order identifier; kind is a mod-owned namespaced key.</summary>
[method: JsonConstructor]
public sealed record ProductionOrder(int Id, string Kind, string ContentId, long Progress = 0)
{
    public ProductionOrder(string kind, string contentId, long progress = 0) : this(0, kind, contentId, progress) { }
}

/// <summary>What on a plot is in disrepair (<see cref="Plot.Disrepair"/>): still built and drawn, but granting none of its
/// effects until repaired.</summary>
[Flags]
public enum PlotDisrepair : byte
{
    None = 0,
    /// <summary>The route grants no movement, yield or connection.</summary>
    Route = 1,
    /// <summary>The improvement grants no yield, defence, connection or other effect.</summary>
    Improvement = 2,
}

/// <summary>Elevation is independent of terrain and features.</summary>
public enum PlotKind
{
    /// <summary>Ordinary flat land or water.</summary>
    Flat,
    /// <summary>Hill relief on land.</summary>
    Hills,
    /// <summary>Mountain relief, gated by peak capabilities.</summary>
    Peak,
}
