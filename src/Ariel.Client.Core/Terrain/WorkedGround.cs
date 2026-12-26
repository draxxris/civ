namespace Ariel.Client.Terrain;

/// <summary>
/// The layouts of all worked tiles of a map, engine-free: the patchwork of fields of plain farms (<see cref="FieldPlan"/>)
/// and the rows of crops (<see cref="CropPlan"/>), both kept off the sea, rivers, the routes of the tile and the tiles
/// round it and the buildings of any worked tile there; and, on a tile with a road, the buildings moved off it
/// (<see cref="YardPlan"/>) and the crop or fields set in the pieces of ground between the roads (<see cref="RoadsideRows"/>).
/// <para>
/// A layout is kept from one <see cref="Refresh"/> to the next and planned again only when something it depends on is
/// different. Nothing has to be told what changed: each refresh compares, by value, what every tile's layout was planned
/// from (the members of <see cref="WorkedTile"/>) with what is there now. It goes in stages, since a tile's layout also depends on what its
/// neighbours came to: first the buildings of every tile, then crops and patchwork, then the fields along roads. A stage
/// that comes to the same result as before leaves the tiles beside it alone.
/// </para>
/// </summary>
public sealed class WorkedGround(IWorkedModels models)
{
    /// <summary>A worked tile, the layout planned for it and what the current refresh has found out about it.</summary>
    private sealed class Entry(WorkedTile tile)
    {
        public readonly WorkedTile Tile = tile;
        public WorkedLayout Layout = new(null, [], []);
        /// <summary>The refresh the tile was last worked in.</summary>
        public int Seen;
        /// <summary>Whether the site or the free ground about it is new in this refresh, so all of its layout is.</summary>
        public bool Moved;
        /// <summary>Whether its fields are laid in this refresh.</summary>
        public bool Laid;
        /// <summary>The ground between the tile's roads, once this refresh has needed it.</summary>
        public TileGround? Ground;
    }

    private readonly Dictionary<TileId, Entry> _entries = new();
    /// <summary>The planner of bending rows, which keeps its working storage between tiles.</summary>
    private readonly ContourRows _bent = new();
    /// <summary>The entries of the current refresh, in the order the sites came: roadside fields keep off those laid
    /// before them.</summary>
    private readonly List<Entry> _order = new();
    /// <summary>The height field of the last refresh, which every layout kept still holds on.</summary>
    private TerrainField? _field;
    private bool? _sameGround;
    private int _refresh;

    /// <summary>The tiles any part of whose layout the last refresh planned, rather than kept.</summary>
    public IReadOnlyList<TileId> Planned => _planned;
    private readonly List<TileId> _planned = new();

    /// <summary>The layout of a tile worked in the last refresh.</summary>
    public WorkedLayout this[TileId tile] => _entries[tile].Layout;

    /// <summary>How many layouts are kept.</summary>
    public int Count => _entries.Count;

    /// <summary>Brings the layouts up to date with every worked tile of the map (one site each, always in the same order), every
    /// tile's routes and the terrain.</summary>
    public void Refresh(TerrainField field, IEnumerable<WorkedSite> sites, IReadOnlyDictionary<TileId, RouteTilePlan> routes)
    {
        // The field is null after a refresh that failed halfway, whose entries no longer tell what they were planned from.
        if (_field == null || _field.Snapshot.Grid.Spec != field.Snapshot.Grid.Spec) _entries.Clear();
        var before = _field;
        _field = null;
        _sameGround = null;
        _refresh++;
        _planned.Clear();
        _order.Clear();
        foreach (var site in sites) _order.Add(Update(site, before, field, routes));
        if (_entries.Count > _order.Count)
            foreach (var (tile, entry) in _entries)
                if (entry.Seen != _refresh) _entries.Remove(tile);

        // The buildings first, on every tile: a crop keeps off those of the tiles beside it too.
        foreach (var entry in _order)
            if (entry.Moved) Build(entry, field);
        foreach (var entry in _order)
            if (entry.Tile.Site.Farmland && (entry.Tile.Site.Crop != null || entry.Tile.Road == null)) Plant(entry, field);
        // Fields along a road come last: they keep off the patchwork, which reaches in from the farms round it.
        foreach (var entry in _order)
            if (entry.Tile.Site is { Farmland: true, Crop: null } && entry.Tile.Road != null) PlantAlongRoads(entry, field);
        // Rasters are only worth their memory while more than one stage may ask for them.
        foreach (var entry in _order) entry.Ground = null;
        _field = field;
    }

    /// <summary>The entry of a site, with the site, its terrain and the routes about it brought up to date.</summary>
    private Entry Update(WorkedSite site, TerrainField? before, TerrainField field, IReadOnlyDictionary<TileId, RouteTilePlan> routes)
    {
        if (!_entries.TryGetValue(site.Tile, out var entry))
            _entries[site.Tile] = entry = new Entry(new WorkedTile(field.Snapshot.Grid, site.Tile, field.Period));
        else if (entry.Seen == _refresh) throw new ArgumentException($"Tile {site.Tile} is worked twice", nameof(site));
        var tile = entry.Tile;
        bool wet = IsWet(tile, field.Snapshot);
        entry.Moved = entry.Seen == 0 || tile.Site != site || tile.Wet != wet || (wet && !SameGround(before, field, site.Tile));
        (tile.Site, tile.Wet) = (site, wet);
        for (int i = 0; i < WorkedTile.Places; i++)
        {
            var plan = tile.Around[i] is { } near ? routes.GetValueOrDefault(near.Tile) : null;
            if (WorkedTile.SameRoutes(tile.Routes[i], plan)) continue;
            tile.Routes[i] = plan;
            entry.Moved = true;
        }
        entry.Seen = _refresh;
        entry.Laid = false;
        return entry;
    }

    /// <summary>Whether the sea or a river may reach a tile: there is water, a river or unknown ground on it or beside it.</summary>
    private static bool IsWet(WorkedTile tile, TerrainSnapshot land)
    {
        foreach (var near in tile.Around)
            if (near is { Tile.Value: var t } && (land.Relief[t] is not (ReliefClass.Flat or ReliefClass.Hills or ReliefClass.Peak) || land.Rivers[t] != 0))
                return true;
        return false;
    }

    /// <summary>Whether the sea and rivers about a tile are where they were in the last refresh. Most refreshes change
    /// nothing in the terrain, so that is asked of the whole map first, once.</summary>
    private bool SameGround(TerrainField? before, TerrainField field, TileId tile) =>
        before != null && ((_sameGround ??= field.SameGround(before)) || field.SameGroundAt(before, tile));

    /// <summary>Places the buildings of a tile.</summary>
    private void Build(Entry entry, TerrainField field)
    {
        var tile = entry.Tile;
        IReadOnlyList<GroundBox?>? yard = null;
        if (tile.Road != null)
        {
            entry.Ground = tile.Ground(field);
            yard = tile.MovedYard(entry.Ground, field, models);
        }
        entry.Layout = entry.Layout with { Yard = yard };
        var buildings = tile.BuildingsOf(yard, models);
        // The same object while they stand where they stood, so the tiles round it see at a glance that nothing changed.
        if (!buildings.Equals(tile.Buildings[0])) tile.Buildings[0] = buildings;
    }

    /// <summary>Lays out a tile's crop, or the patchwork of an open tile.</summary>
    private void Plant(Entry entry, TerrainField field)
    {
        var tile = entry.Tile;
        bool changed = SeeBuildings(entry), crop = tile.Site.Crop != null;
        for (int i = 1; i < WorkedTile.Places && !crop; i++)
        {
            bool farmed = Beside(tile, i) is { Tile.Site: { Farmland: true, Crop: null } };
            changed |= farmed != tile.Farmed[i];
            tile.Farmed[i] = farmed;
        }
        if (changed)
            Lay(entry, crop ? tile.Cells(tile.Road == null ? null : GroundOf(entry, field), models.RowsOf(tile.Site.Crop!), field, _bent) : [],
                crop ? [] : tile.Patchwork(field));
        entry.Laid = true;
    }

    /// <summary>Lays out the fields of a farm that roads run through.</summary>
    private void PlantAlongRoads(Entry entry, TerrainField field)
    {
        var tile = entry.Tile;
        bool changed = SeeBuildings(entry);
        for (int i = 1; i < WorkedTile.Places; i++)
        {
            IReadOnlyList<FieldPlot> fields = Beside(tile, i) is { Laid: true } other ? other.Layout.Fields : [];
            if (ReferenceEquals(fields, tile.FieldsBeside[i]) || fields.Count == 0 && tile.FieldsBeside[i].Count == 0) continue;
            tile.FieldsBeside[i] = fields;
            changed = true;
        }
        if (changed) Lay(entry, [], tile.RoadsideFields(GroundOf(entry, field)));
        entry.Laid = true;
    }

    /// <summary>Notes the buildings now round a tile, and returns whether its layout has to be planned again so far.</summary>
    private bool SeeBuildings(Entry entry)
    {
        bool changed = entry.Moved;
        for (int i = 1; i < WorkedTile.Places; i++)
        {
            var there = Beside(entry.Tile, i)?.Tile.Buildings[0];
            changed |= !ReferenceEquals(there, entry.Tile.Buildings[i]);
            entry.Tile.Buildings[i] = there;
        }
        return changed;
    }

    /// <summary>The worked tile at a place round another, or null.</summary>
    private Entry? Beside(WorkedTile tile, int place) => tile.Around[place] is { } near ? _entries.GetValueOrDefault(near.Tile) : null;

    private static TileGround GroundOf(Entry entry, TerrainField field) => entry.Ground ??= entry.Tile.Ground(field);

    /// <summary>Hands a tile what was planned for it: the same fields as before when they came to the same, so the roadside
    /// fields beside them can stay.</summary>
    private void Lay(Entry entry, IReadOnlyList<CropCell> cells, IReadOnlyList<FieldPlot> fields)
    {
        entry.Layout = entry.Layout with { Cells = cells, Fields = fields.SequenceEqual(entry.Layout.Fields) ? entry.Layout.Fields : fields };
        _planned.Add(entry.Tile.Site.Tile);
    }
}
