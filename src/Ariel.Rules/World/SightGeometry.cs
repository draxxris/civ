using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>Line of sight over terrain: how high each plot lets an observer see from and see through, and whether one
/// tile sees another within a range. Every test is a pure function of the plots' terrain, relief and features, the
/// rule constants and the team's water sight; <see cref="SightLevels"/> keeps those levels between tests.</summary>
internal static class SightGeometry
{
    /// <summary>Whether <paramref name="team"/> sees <paramref name="target"/> from <paramref name="observer"/> with
    /// <paramref name="range"/>: aircraft see every tile in range, others any tile within one step, and beyond that
    /// along a clear ray, with one more ring over lower ground. With <paramref name="levels"/> the plots' levels come
    /// from it, which must be in step with the state; without, from the state itself.</summary>
    internal static bool CanSee(Simulation sim, TileId observer, TileId target, int team, int range, bool aerial,
        SightLevels? levels)
    {
        if (range < 0) return false;
        var grid = sim.State.Grid;
        int distance = grid.Distance(observer, target);
        if (aerial) return distance <= range;
        if ((long)distance > (long)range + 1) return false;
        if (distance <= 1) return true;
        int level = SeeFrom(sim, observer, team, levels);
        bool outer = distance > range;
        return SightLine.Clear(grid, observer, target, new SightStep(sim, levels, level, outer, target, team));
    }

    /// <summary>One sight test's rule for a tile on the ray: terrain no higher than the observer's level passes, and
    /// a target one beyond range is seen only over lower ground or when it stands higher than the observer.</summary>
    private readonly struct SightStep(Simulation sim, SightLevels? levels, int level, bool outer, TileId target, int team) : ISightStep
    {
        public bool Passable(TileId tile, bool last)
        {
            int through = SeeThrough(sim, tile, levels);
            if (level < through) return false;
            return !outer || !last || level > through || SeeFrom(sim, target, team, levels) > level;
        }
    }

    private static int SeeFrom(Simulation sim, TileId tile, int team, SightLevels? levels)
    {
        if (levels is not null) return levels.SeeFrom(sim, tile, team);
        var (level, water) = SeeFromTerrainLevel(sim, tile);
        return level + (water && HasWaterSight(sim, team) ? 1 : 0);
    }

    private static int SeeThrough(Simulation sim, TileId tile, SightLevels? levels) =>
        levels is not null ? levels.SeeThrough(sim, tile) : SeeThroughLevel(sim, tile);

    /// <summary>The level a plot's own terrain and relief see from, and whether it is water, where a team with water
    /// sight sees one level higher.</summary>
    internal static (int Level, bool Water) SeeFromTerrainLevel(Simulation sim, TileId tile)
    {
        var plot = sim.State.Plots[tile.Value];
        var terrain = sim.Content.Get<S.TerrainDef>(plot.Terrain);
        int level = ElevationLevel(sim, plot, terrain.SeeFrom, from: true);
        if (terrain.IsWater) level += WorldTurnMath.Raw(sim, "SEAWATER_SEE_FROM_CHANGE", 0);
        return (level, terrain.IsWater);
    }

    /// <summary>The level a plot blocks sight at: its terrain and relief, raised by its feature.</summary>
    internal static int SeeThroughLevel(Simulation sim, TileId tile)
    {
        var plot = sim.State.Plots[tile.Value];
        var terrain = sim.Content.Get<S.TerrainDef>(plot.Terrain);
        int level = ElevationLevel(sim, plot, terrain.SeeThrough, from: false);
        if (plot.Feature is { } feature) level += sim.Content.Get<S.FeatureDef>(feature).SeeThrough;
        if (terrain.IsWater) level += WorldTurnMath.Raw(sim, "SEAWATER_SEE_THROUGH_CHANGE", 0);
        return level;
    }

    /// <summary>Whether the team knows a technology that lets it see one level higher from water.</summary>
    internal static bool HasWaterSight(Simulation sim, int team)
    {
        var techs = sim.State.TeamById(team).Techs;
        foreach (var tech in WaterSightTechs(sim.Content))
            if (techs.Contains(tech)) return true;
        return false;
    }

    private static string[] WaterSightTechs(ContentDb content) => WaterSightTable.GetValue(content,
        db => new(db.Get<S.TechDef>().All.Where(t => t.ExtraWaterSeeFrom).Select(t => t.Id).ToArray())).Value;
    private sealed class TechList(string[] value) { public readonly string[] Value = value; }
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<ContentDb, TechList> WaterSightTable = new();

    /// <summary>Terrain's own see level plus what standing on this tile's tier adds: a raised flat and a hill see one
    /// level further, a peak two, and water or flat ground adds nothing. Mountain terrain keeps its own level rather
    /// than a special case for relief, so the tier alone says how far a tile sees.</summary>
    private static int ElevationLevel(Simulation sim, Plot plot, int level, bool from) =>
        plot.Height >= Levels.Peak
            ? level + WorldTurnMath.Raw(sim, from ? "PEAK_SEE_FROM_CHANGE" : "PEAK_SEE_THROUGH_CHANGE", 2)
            : plot.Height >= Levels.Hills
                ? level + WorldTurnMath.Raw(sim, from ? "HILLS_SEE_FROM_CHANGE" : "HILLS_SEE_THROUGH_CHANGE", 1)
                : level;
}

/// <summary>One simulation's sight levels, kept between recomputes: each plot's see-from and see-through level,
/// computed when first asked, and each team's water sight. <see cref="Sync"/> brings them in step with the state before
/// each use and reports what changed, since the sight a team was given from them changes with it: a plot whose terrain,
/// relief or feature changed forgets its levels, and a team whose water sight changed is named. Levels also follow the
/// content's rule constants, which a simulation never changes.</summary>
internal sealed class SightLevels
{
    private const byte KnowsFrom = 1, KnowsThrough = 2;
    private string[] _terrain = [];
    private string?[] _feature = [];
    private sbyte[] _height = [];
    private byte[] _known = [];
    private int[] _from = [], _through = [];
    private bool[] _fromWater = [];
    private bool[] _waterSight = [];

    internal SightLevels Clone() => new()
    {
        _terrain = (string[])_terrain.Clone(),
        _feature = (string?[])_feature.Clone(),
        _height = (sbyte[])_height.Clone(),
        _known = (byte[])_known.Clone(),
        _from = (int[])_from.Clone(),
        _through = (int[])_through.Clone(),
        _fromWater = (bool[])_fromWater.Clone(),
        _waterSight = (bool[])_waterSight.Clone(),
    };

    /// <summary>Forget every level and size the tables for <paramref name="plots"/> plots, keeping the buffers when
    /// they already fit.</summary>
    internal void Reset(Plot[] plots)
    {
        int count = plots.Length;
        if (_terrain.Length != count)
        {
            _terrain = new string[count]; _feature = new string?[count]; _height = new sbyte[count];
            _known = new byte[count]; _from = new int[count]; _through = new int[count]; _fromWater = new bool[count];
        }
        else Array.Clear(_known);
        for (int i = 0; i < count; i++)
        {
            var plot = plots[i];
            _terrain[i] = plot.Terrain; _feature[i] = plot.Feature; _height[i] = plot.Height;
        }
    }

    /// <summary>Whether plot <paramref name="tile"/>'s terrain, relief and feature are as the levels last saw them; if
    /// not, the plot forgets its levels and is seen as it is now.</summary>
    internal bool Sync(Plot plot, int tile)
    {
        if (string.Equals(plot.Terrain, _terrain[tile], StringComparison.Ordinal) && plot.Height == _height[tile]
            && string.Equals(plot.Feature, _feature[tile], StringComparison.Ordinal)) return true;
        _terrain[tile] = plot.Terrain; _feature[tile] = plot.Feature; _height[tile] = plot.Height;
        _known[tile] = 0;
        return false;
    }

    /// <summary>Read every team's water sight; add to <paramref name="changed"/> each team whose water sight differs
    /// from what the levels last read for it (every team, after <paramref name="span"/> grew).</summary>
    internal void SyncWaterSight(Simulation sim, int span, List<int> changed)
    {
        if (_waterSight.Length != span) _waterSight = new bool[span];
        foreach (var team in sim.State.Teams)
        {
            bool sees = SightGeometry.HasWaterSight(sim, team.Id);
            if (sees == _waterSight[team.Id]) continue;
            _waterSight[team.Id] = sees;
            changed.Add(team.Id);
        }
    }

    internal int SeeFrom(Simulation sim, TileId tile, int team)
    {
        int i = tile.Value;
        if ((_known[i] & KnowsFrom) == 0)
        {
            (_from[i], _fromWater[i]) = SightGeometry.SeeFromTerrainLevel(sim, tile);
            _known[i] |= KnowsFrom;
        }
        if (!_fromWater[i]) return _from[i];
        bool sees = team >= 0 && team < _waterSight.Length ? _waterSight[team] : SightGeometry.HasWaterSight(sim, team);
        return _from[i] + (sees ? 1 : 0);
    }

    internal int SeeThrough(Simulation sim, TileId tile)
    {
        int i = tile.Value;
        if ((_known[i] & KnowsThrough) == 0)
        {
            _through[i] = SightGeometry.SeeThroughLevel(sim, tile);
            _known[i] |= KnowsThrough;
        }
        return _through[i];
    }
}
