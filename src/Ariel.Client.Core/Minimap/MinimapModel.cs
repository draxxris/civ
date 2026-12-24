using Ariel.Game;
using Schema = Ariel.Content.Schema;

namespace Ariel.Client;

/// <summary>Whose something is, from the local player's side.</summary>
public enum MinimapSide : byte { None, Self, Ally, War, Untamed, Other }

/// <summary>A city the local team knows of.</summary>
public readonly record struct MinimapCity(int Tile, int Id, int Owner, string Name, int Population, bool Capital);

/// <summary>The one unit marker of a tile: a military unit wins over a civilian one.</summary>
public readonly record struct MinimapUnit(int Tile, int Owner, bool Military);

/// <summary>
/// Everything the minimap draws, as the local team knows it, indexed by row-major tile. Built from perceived plots and
/// visible units only, so nothing drawn from it can reveal what the team has not seen. Buffers are reused from one
/// update to the next.
/// </summary>
public sealed class MinimapModel
{
    private readonly Dictionary<(string Terrain, string? Feature, PlotKind Kind), (Rgb Color, bool Water)> _colors = new();
    private readonly Dictionary<int, int> _unitAt = new();
    private Simulation? _sim;

    public MapSpec Map { get; private set; } = null!;
    public Sight[] Sight { get; private set; } = [];
    /// <summary>Ground colour of each explored tile.</summary>
    public Rgb[] Ground { get; private set; } = [];
    public bool[] Water { get; private set; } = [];
    /// <summary>Owner player id + 1, or 0 for unowned and unexplored.</summary>
    public int[] Owner { get; private set; } = [];
    public bool[] Route { get; private set; } = [];
    /// <summary>The resource the team knows on each tile, if any.</summary>
    public string?[] Resource { get; private set; } = [];
    public List<MinimapCity> Cities { get; } = [];
    public List<MinimapUnit> Units { get; } = [];
    /// <summary>Side of each player, by player id.</summary>
    public MinimapSide[] Sides { get; private set; } = [];

    public MinimapSide SideOf(int player) => (uint)player < (uint)Sides.Length ? Sides[player] : MinimapSide.Other;

    public void Update(GameSession session)
    {
        var sim = session.Sim;
        var state = sim.State;
        if (!ReferenceEquals(sim, _sim))
        {
            if (!ReferenceEquals(sim.Content, _sim?.Content)) _colors.Clear();
            _sim = sim;
        }
        Map = state.Map;
        int count = state.Plots.Length;
        if (Sight.Length != count)
        {
            Sight = new Sight[count];
            Ground = new Rgb[count];
            Water = new bool[count];
            Owner = new int[count];
            Route = new bool[count];
            Resource = new string?[count];
        }
        UpdateSides(session);
        Cities.Clear();
        var visibility = session.Service<IVisibilityService>();
        int team = session.MyTeam.Id;
        for (int i = 0; i < count; i++)
        {
            var plot = visibility.SnapshotOf(sim, new TileId(i), team);
            Sight[i] = session.SightOf(state.Plots[i]);
            if (plot is null)
            {
                Sight[i] = Client.Sight.Hidden;
                Ground[i] = default; Water[i] = false; Owner[i] = 0; Route[i] = false; Resource[i] = null;
                continue;
            }
            var (color, water) = GroundOf(sim.Content, plot.Terrain, plot.Feature, plot.Kind);
            Water[i] = water || plot.IsLake;
            Ground[i] = color;
            Owner[i] = plot.Owner is int owner ? owner + 1 : 0;
            Route[i] = plot.Route is not null;
            Resource[i] = plot.Bonus is { } bonus && session.BonusVisible(bonus) ? bonus : null;
            if (plot.City is { } city)
                Cities.Add(new(i, city.Id, city.Owner, city.Name, city.Population, IsCapital(sim.Content, city)));
        }
        UpdateUnits(session);
    }

    private void UpdateSides(GameSession session)
    {
        var sim = session.Sim;
        int top = 0;
        foreach (var player in sim.State.Players) top = Math.Max(top, player.Id);
        if (Sides.Length != top + 1) Sides = new MinimapSide[top + 1];
        Array.Fill(Sides, MinimapSide.Other);
        var mine = session.MyTeam;
        foreach (var player in sim.State.Players)
            Sides[player.Id] = player.Id == session.LocalPlayer ? MinimapSide.Self
                : player.TeamId == mine.Id ? MinimapSide.Ally
                : PlayerRules.AlwaysAtWar(sim, player.Id) ? MinimapSide.Untamed
                : mine.Wars.Contains(player.TeamId) ? MinimapSide.War
                : MinimapSide.Other;
    }

    private void UpdateUnits(GameSession session)
    {
        Units.Clear();
        _unitAt.Clear();
        var grid = session.Sim.State.Grid;
        foreach (var unit in session.VisibleUnits())
        {
            if (!grid.TryTile(unit.Position, out var tile)) continue;
            var def = session.Sim.Content.Get<Schema.UnitDef>(unit.Type);
            // A nuclear weapon has no strength of its own; a range of -1 marks everything else.
            bool military = def.Strength > 0 || def.AirCombat > 0 || def.NukeRange > 0;
            var marker = new MinimapUnit(tile.Value, unit.Owner, military);
            if (!_unitAt.TryGetValue(tile.Value, out int at))
            {
                _unitAt[tile.Value] = Units.Count;
                Units.Add(marker);
            }
            else if (military && !Units[at].Military) Units[at] = marker;
        }
    }

    private (Rgb Color, bool Water) GroundOf(Ariel.Content.ContentDb content, string terrain, string? feature, PlotKind kind)
    {
        if (_colors.TryGetValue((terrain, feature, kind), out var ground)) return ground;
        var color = MapStyle.TerrainColor(content, terrain);
        // Hills keep a hint of the ground under them; a peak is all rock.
        if (MapStyle.ReliefColor(content, kind) is { } relief)
            color = color.Lerp(relief, kind == PlotKind.Peak ? 1f : 0.55f);
        if (feature is not null && MapStyle.FeatureOf(content, feature) is { } style)
            color = color.Lerp(style.Tint, style.TintStrength);
        return _colors[(terrain, feature, kind)] = (color, content.Get<Schema.TerrainDef>(terrain).IsWater);
    }

    private static bool IsCapital(Ariel.Content.ContentDb content, RevealedCitySnapshot city)
    {
        foreach (var id in city.Buildings)
            if (content.Get<Schema.BuildingDef>(id).Capital) return true;
        return false;
    }
}
