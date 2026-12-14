using Ariel.Content.Schema;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The Earth and Europe maps are real geography drawn on the hex grid: from the smallest world they offer up,
/// their famous lands stay land and keep apart where the sea parts them, their seas stay joined through the straits, the
/// famous rivers run along their real courses and the named ranges stand high. Places are given by longitude and
/// latitude; on Earth the Americas lie ten degrees north of where they are (the atlas shifts them toward Africa), South
/// America eight degrees west (under North America), and
/// the oceans are drawn narrower and the land wider (the atlas's column warp).</summary>
public sealed class WorldAtlasTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private const string Earth = "world:earth", Europe = "world:europe";
    /// <summary>How far north the Earth atlas moves the Americas (tools/atlas/regions.json).</summary>
    private const double Shift = 10;
    /// <summary>How far west the Earth atlas slides South America, cut at the Panama border, under North America
    /// (tools/atlas/regions.json).</summary>
    private const double South = -8;

    /// <summary>A region's window in degrees, its raster's width in cells and, for a warped region, where each whole
    /// degree of longitude lies across it, in tenths of a cell (read from the baked atlas itself).</summary>
    private sealed record Region(int West, int East, int North, int South, int Width, int[]? Columns)
    {
        /// <summary>How far across the map a longitude lies, 0..1, through the region's warp.</summary>
        public double Across(double lon)
        {
            if (Columns is null) return (lon - West) / (East - West);
            int degree = Math.Clamp((int)Math.Floor(lon - West), 0, Columns.Length - 2);
            double x10 = Columns[degree] + (lon - West - degree) * (Columns[degree + 1] - Columns[degree]);
            return x10 / (Width * 10.0);
        }
    }
    private static readonly Dictionary<string, Region> Regions = new()
    {
        [Earth] = Read("earth"),
        [Europe] = Read("europe"),
    };

    private static Region Read(string atlas) => System.Text.Json.JsonSerializer.Deserialize<Region>(
        File.ReadAllText(Path.Combine(AppContext.BaseDirectory, Ariel.Composition.GameContent.RulesFolder, "World", "data",
            "atlas", atlas + ".json")), new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true })!;

    private static readonly (string Name, double Lon, double Lat)[] EuropeLands =
    [
        ("Italy", 12.8, 42.8), ("Sicily", 14.2, 37.5), ("Sardinia", 9.0, 40.1), ("Madrid", -3.7, 40.4),
        ("Paris", 2.3, 48.8), ("England", -1.5, 52.6), ("Ireland", -7.9, 53.2), ("Greece", 22.0, 39.5),
        ("Jutland", 9.2, 56.0), ("Norway", 9.5, 61.5), ("Tunisia", 9.5, 34.5), ("Egypt", 31.0, 29.5),
    ];
    private static readonly (string Name, double Lon, double Lat)[] EarthLands =
    [
        ("Italy", 12.8, 42.8), ("Paris", 2.3, 48.8), ("England", -1.5, 52.6), ("Iceland", -18.5, 64.9),
        ("Honshu", 138.5, 36.2), ("Korea", 127.8, 36.5), ("Beijing", 116.4, 39.9), ("Madagascar", 46.8, -19),
        ("Nairobi", 36.8, -1.3), ("NorthIsland", 175.8, -38.5), ("SouthIsland", 170.5, -43.8), ("Borneo", 114, 0.5),
        ("Florida", -81.6, 28.5 + Shift), ("Chicago", -87.6, 41.9 + Shift), ("Mexico", -102, 24 + Shift),
        ("Colombia", -74 + South, 4.6 + Shift), ("Alaska", -150, 64 + Shift), ("Chukotka", 172, 66),
    ];

    public static TheoryData<string, string, ulong> Smallest => new()
    {
        { Europe, "tiny", 1UL }, { Europe, "tiny", 2UL }, { Europe, "huge", 3UL },
        { Earth, "standard", 1UL }, { Earth, "standard", 2UL }, { Earth, "huge", 3UL },
    };

    [Theory]
    [MemberData(nameof(Smallest))]
    [Trait("Category", "WorldGen")]
    public void Famous_lands_and_seas_survive_from_the_smallest_world_offered(string generator, string size, ulong seed)
    {
        var map = new Places(Create(generator, size, seed, players: 4), Regions[generator]);
        if (generator == Europe)
        {
            foreach (var (name, lon, lat) in EuropeLands) map.Land(name, lon, lat);
            map.Same("Italy", "Paris"); map.Same("Madrid", "Paris"); map.Same("Greece", "Paris");
            map.Same("Jutland", "Paris"); map.Same("Norway", "Paris"); map.Same("Tunisia", "Egypt");
            map.Apart("England", "Paris"); map.Apart("Ireland", "England"); map.Apart("Sicily", "Italy");
            map.Apart("Sardinia", "Italy");
            map.Sea("Med", 5, 39); map.Sea("Atlantic", -15, 45); map.Sea("Black", 34, 43.5); map.Sea("Baltic", 19, 57);
            map.Joined("Med", "Atlantic"); map.Joined("Black", "Med"); map.Joined("Baltic", "Atlantic");
        }
        else
        {
            foreach (var (name, lon, lat) in EarthLands) map.Land(name, lon, lat, reach: name == "Honshu" ? 2 : 1);
            map.Same("Italy", "Paris"); map.Same("Korea", "Beijing"); map.Same("Florida", "Chicago");
            map.Same("Mexico", "Colombia"); map.Same("Alaska", "Chicago"); map.Same("Chukotka", "Beijing");
            map.Apart("England", "Paris"); map.Apart("Honshu", "Beijing"); map.Apart("Madagascar", "Nairobi");
            map.Apart("NorthIsland", "SouthIsland"); map.Apart("Chukotka", "Alaska");
            map.Sea("Med", 18, 35); map.Sea("Atlantic", -30, 30); map.Sea("Black", 34, 43.5); map.Sea("SeaOfJapan", 134, 40);
            map.Joined("Med", "Atlantic"); map.Joined("Black", "Med"); map.Joined("SeaOfJapan", "Atlantic");
            // The Red Sea is a few degrees wide: it opens from huge worlds up.
            if (size == "huge") { map.Sea("RedSea", 38, 20); map.Joined("RedSea", "Atlantic"); }
        }
        Assert.True(map.Failures.Count == 0, $"{generator} {size} seed {seed}: {string.Join("; ", map.Failures)}");
    }

    [Theory]
    [InlineData(Earth, "small", "standard")]
    [InlineData(Europe, "duel", "tiny")]
    [Trait("Category", "WorldGen")]
    public void A_world_too_small_for_its_geography_is_refused(string generator, string tooSmall, string smallest)
    {
        var catalog = mods.Catalog;
        Assert.False(catalog.Fits("foundation:worldsize_" + tooSmall, generator));
        Assert.True(catalog.Fits("foundation:worldsize_" + smallest, generator));
        Assert.Equal("foundation:worldsize_" + smallest, catalog.FitWorldSize("foundation:worldsize_" + tooSmall, generator));
        var error = Assert.Throws<ArgumentException>(() => Create(generator, tooSmall, 1, players: 2));
        Assert.Contains("needs a larger world", error.Message);
    }

    /// <summary>Points along famous rivers, each of which should have a river on its tile or next to it: the seed draws
    /// the river, but its real course leads it.</summary>
    private static readonly (string River, double Lon, double Lat)[] EuropeRivers =
    [
        ("Danube", 16.4, 48.2), ("Danube", 19.0, 47.5), ("Danube", 20.5, 44.8), ("Danube", 25.5, 43.7),
        ("Rhine", 8.3, 49.9), ("Rhine", 7.0, 50.9), ("Volga", 49.1, 55.8), ("Volga", 45.0, 49.0),
        ("Dnieper", 30.5, 50.4), ("Dnieper", 34.5, 47.5), ("Nile", 32.9, 24.1), ("Nile", 31.3, 27.2),
        ("Loire", 1.0, 47.4), ("Vistula", 19.9, 52.5), ("Elbe", 11.8, 52.4), ("Po", 10.5, 45.0),
    ];
    private static readonly (string River, double Lon, double Lat)[] EarthRivers =
    [
        ("Nile", 32.9, 24.1), ("Nile", 32.5, 17.5), ("Nile", 32.3, 10.5), ("Danube", 19.0, 47.5), ("Danube", 22.5, 44.2),
        ("Volga", 49.1, 55.8), ("Volga", 45.0, 49.0), ("Yangtze", 114.3, 30.6), ("Yangtze", 106.5, 29.6),
        ("Ganges", 82.0, 25.3), ("Ganges", 87.0, 25.0), ("Mississippi", -90.2, 38.6 + Shift),
        ("Mississippi", -91.0, 33.0 + Shift), ("Amazon", -60.0 + South, -3.1 + Shift), ("Amazon", -55.0 + South, -2.0 + Shift),
        ("Congo", 18.0, 2.0), ("Niger", -3.0, 16.5), ("Ob", 66.0, 61.0), ("Lena", 127.0, 64.0), ("Euphrates", 41.0, 34.5),
    ];

    [Theory]
    [InlineData(Europe, "standard")]
    [InlineData(Earth, "huge")]
    [Trait("Category", "WorldGen")]
    public void Famous_rivers_run_along_their_real_courses(string generator, string size)
    {
        var points = generator == Europe ? EuropeRivers : EarthRivers;
        int near = 0, count = 0;
        var missed = new List<string>();
        foreach (ulong seed in new[] { 1UL, 2UL })
        {
            var sim = Create(generator, size, seed, players: 2);
            var map = new Places(sim, Regions[generator]);
            foreach (var (river, lon, lat) in points)
            {
                var tile = map.TileOf(lon, lat);
                count++;
                if (sim.State.Grid.Range(tile, 1).Any(t => sim.State.Plots[t.Value].RiverEdges != 0)) near++;
                else missed.Add($"{river} ({lon}, {lat}) seed {seed}");
            }
        }
        Assert.True(near * 100 >= count * 85, $"{generator} {size}: {near} of {count} river points near a river; missed {string.Join(", ", missed)}");
    }

    [Theory]
    [InlineData(Europe, "standard", 6.0, 16.0, 47.5, 45.5)] // the Alps
    [InlineData(Earth, "huge", 84.0, 92.0, 29.5, 28.0)] // the Himalaya: a thin band south of the Tibetan Plateau
    [Trait("Category", "WorldGen")]
    public void Named_ranges_stand_high(string generator, string size, double west, double east, double north, double south)
    {
        var sim = Create(generator, size, 1, players: 2);
        var map = new Places(sim, Regions[generator]);
        var range = new HashSet<int>();
        for (double lat = south; lat <= north; lat += 0.25)
            for (double lon = west; lon <= east; lon += 0.25)
                range.Add(map.TileOf(lon, lat).Value);
        bool Land(Plot p) => !sim.Content.Get<TerrainDef>(p.Terrain).IsWater;
        bool High(Plot p) => p.Kind is PlotKind.Peak or PlotKind.Hills;
        var inside = range.Select(t => sim.State.Plots[t]).Where(Land).ToList();
        var outside = sim.State.Plots.Where((p, t) => Land(p) && !range.Contains(t)).ToList();
        double insideShare = inside.Count(High) / (double)inside.Count, outsideShare = outside.Count(High) / (double)outside.Count;
        Assert.True(insideShare >= 0.4, $"{generator}: only {insideShare:P0} of the range is hills or peaks");
        // Elsewhere holds every other range too (the Andes, the Rockies), so the bar is half as high again.
        Assert.True(insideShare >= 1.5 * outsideShare, $"{generator}: the range ({insideShare:P0}) is no higher than elsewhere ({outsideShare:P0})");
        Assert.Contains(inside, p => p.Kind == PlotKind.Peak);
    }

    [Theory]
    [InlineData(Europe, "tiny", 6)]
    [InlineData(Earth, "standard", 8)]
    [Trait("Category", "WorldGen")]
    public void The_smallest_world_offered_seats_a_full_game(string generator, string size, int players)
    {
        var sim = Create(generator, size, 7, players);
        var starts = sim.State.Players.Select(p => p.StartingPlot!.Value).ToArray();
        Assert.Equal(players, starts.Distinct().Count());
        foreach (var start in starts)
        {
            var plot = sim.State.Plots[start.Value];
            Assert.False(sim.Content.Get<TerrainDef>(plot.Terrain).IsWater);
            Assert.NotEqual(PlotKind.Peak, plot.Kind);
        }
    }

    /// <summary>Peoples and the homelands tools/atlas/homelands.json gives them, in real degrees.</summary>
    private static readonly (string People, double Lon, double Lat)[] Peoples =
    [
        ("peoples:germany", 10.5, 51.0), ("peoples:france", 2.3, 48.9), ("peoples:spain", -3.7, 40.4),
        ("peoples:rome", 12.5, 41.9), ("peoples:egypt", 31.2, 30.0), ("peoples:greece", 23.7, 38.0),
        ("peoples:russia", 37.6, 55.8), ("peoples:carthage", 10.3, 36.8),
    ];

    [Theory]
    [InlineData(Europe, "standard", 3)]
    [InlineData(Earth, "huge", 3)]
    [Trait("Category", "WorldGen")]
    public void Historical_starts_settle_each_people_in_its_homeland(string generator, string size, int reach)
    {
        var catalog = mods.Catalog;
        var leaders = Peoples.Select(p => catalog.Leaders.First(l => l.CivilizationId == p.People)).ToArray();
        var settings = (catalog.DefaultOptions() with
        {
            MapGenerator = generator, Seed = 5, Opponents = leaders.Length - 1, WorldSize = "foundation:worldsize_" + size,
            Leader = leaders[0].Id, Civilization = leaders[0].CivilizationId,
            MapOptions = new Dictionary<string, string> { ["starts"] = "historical" },
        }).ToSettings(catalog) with
        {
            PlayerAis = [], Leaders = leaders.Select(l => l.Id).ToArray(),
            Civilizations = leaders.Select(l => l.CivilizationId).ToArray(),
        };
        var sim = new Simulation(catalog.Content, settings);
        var map = new Places(sim, Regions[generator]);
        foreach (var player in sim.State.Players)
        {
            var (people, lon, lat) = Peoples.Single(p => p.People == player.Civilization);
            int away = sim.State.Grid.Distance(map.TileOf(lon, lat), player.StartingPlot!.Value);
            Assert.True(away <= reach, $"{people} starts {away} tiles from its homeland on {generator} {size}");
        }
    }

    [Theory]
    [InlineData(Europe, "tiny", 4, 1UL)]
    [InlineData(Europe, "standard", 8, 2UL)]
    [InlineData(Earth, "standard", 8, 3UL)]
    [InlineData(Earth, "huge", 12, 4UL)]
    [Trait("Category", "WorldGen")]
    public void A_historical_game_seats_peoples_of_the_map_in_their_homelands(string generator, string size, int players, ulong seed)
    {
        var catalog = mods.Catalog;
        var historical = new Dictionary<string, string> { ["starts"] = "historical" };
        Assert.Null(catalog.Homelands("foundation:worldsize_" + size, generator, null));
        Assert.Null(catalog.Homelands("foundation:worldsize_" + size, "world:continents", null));
        // The setup's own pick: the opponents come from the peoples of the map, their homelands apart.
        var settings = (catalog.DefaultOptions() with
        {
            MapGenerator = generator, Seed = seed, Opponents = players - 1, WorldSize = "foundation:worldsize_" + size,
            MapOptions = historical,
        }).ToSettings(catalog) with { PlayerAis = [] };
        var sim = new Simulation(catalog.Content, settings);
        var map = catalog.Content.MapGenerators.Get(generator);
        var options = new Ariel.Content.MapOptionValues(sim.Settings.MapOptions);
        foreach (var player in sim.State.Players)
        {
            var home = map.Homeland(sim.State.Grid, player.Civilization, options);
            if (player.Id == 0 && home is null) continue; // the human may play a people from elsewhere
            Assert.True(home is not null, $"{player.Civilization} has no homeland on {generator}");
            int away = sim.State.Grid.Distance(home!.Value, player.StartingPlot!.Value);
            Assert.True(away <= 3, $"{player.Civilization} starts {away} tiles from its homeland on {generator} {size} seed {seed}");
        }
    }

    /// <summary>Named biomes, as boxes of real degrees inside each, the terrain or feature most of their land should take
    /// and the least share, in percent, of their land tiles that take it.</summary>
    public static TheoryData<string, string, string, double, double, double, double, string, int> NamedBiomes => new()
    {
        { Earth, "Gobi Desert", "huge", 100, 110, 45, 41, "world:desert", 45 },
        { Earth, "Sahara", "huge", 0, 20, 28, 20, "world:desert", 70 },
        { Earth, "Great Plains", "huge", -102, -97, 46 + Shift, 38 + Shift, "world:plains", 70 },
        { Earth, "Kazakh Steppe", "huge", 62, 75, 51, 48, "world:plains", 55 },
        { Earth, "Amazon rainforest", "huge", -68 + South, -55 + South, 0 + Shift, -6 + Shift, "world:jungle", 70 },
        { Earth, "Congo rainforest", "huge", 16, 26, 3, -3, "world:jungle", 70 },
        { Earth, "Great Plains", "standard", -102, -97, 46 + Shift, 38 + Shift, "world:plains", 70 },
        { Earth, "Amazon rainforest", "standard", -68 + South, -55 + South, 0 + Shift, -6 + Shift, "world:jungle", 70 },
        { Europe, "Pontic Steppe", "standard", 33, 40, 49, 46.5, "world:plains", 60 },
        { Europe, "North European Plain", "standard", 8, 20, 54, 52, "world:grass", 45 },
        { Europe, "Sahara", "standard", 0, 20, 30, 25, "world:desert", 80 },
    };

    [Theory]
    [MemberData(nameof(NamedBiomes))]
    [Trait("Category", "WorldGen")]
    public void Named_biomes_lean_their_land(string generator, string biome, string size, double west, double east,
        double north, double south, string expected, int percent)
    {
        foreach (ulong seed in new[] { 1UL, 2UL })
        {
            var sim = Create(generator, size, seed, players: 2);
            var map = new Places(sim, Regions[generator]);
            var tiles = new HashSet<int>();
            for (double lat = south; lat <= north; lat += 0.25)
                for (double lon = west; lon <= east; lon += 0.25)
                    tiles.Add(map.TileOf(lon, lat).Value);
            var land = tiles.Select(t => sim.State.Plots[t]).Where(p => !sim.Content.Get<TerrainDef>(p.Terrain).IsWater).ToList();
            int matching = land.Count(p => p.Terrain == expected || p.Feature == expected);
            Assert.True(land.Count > 0 && matching * 100 >= land.Count * percent,
                $"{biome} on {generator} {size} seed {seed}: {matching} of {land.Count} land tiles are {expected}");
            // Grassland leans away from desert too: the plain no longer dries out at the climate noise's whim.
            if (biome == "North European Plain") Assert.DoesNotContain(land, p => p.Terrain == "world:desert");
        }
    }

    private Simulation Create(string generator, string size, ulong seed, int players)
    {
        var catalog = mods.Catalog;
        var settings = (catalog.DefaultOptions() with
        {
            MapGenerator = generator, Seed = seed, Opponents = players - 1, WorldSize = "foundation:worldsize_" + size,
        }).ToSettings(catalog) with { PlayerAis = [] };
        return new Simulation(catalog.Content, settings);
    }

    /// <summary>Named places on a generated map, and the checks that failed on them.</summary>
    private sealed class Places(Simulation sim, Region region)
    {
        private readonly Dictionary<string, TileId> _tiles = new();
        public List<string> Failures { get; } = [];
        private HexGrid Grid => sim.State.Grid;

        /// <summary>The tile a point falls in, as the atlas lays the region over the map: rows evenly from north to
        /// south, columns by half tiles through the region's warp, odd rows set half a tile east.</summary>
        public TileId TileOf(double lon, double lat)
        {
            var spec = sim.State.Map;
            int row = Math.Clamp((int)Math.Round((region.North - lat) * (spec.Height - 1) / (region.North - region.South)), 0, spec.Height - 1);
            int col = (int)Math.Floor((region.Across(lon) * spec.Width * 2 - (row & 1)) / 2);
            col = spec.Wrap ? ((col % spec.Width) + spec.Width) % spec.Width : Math.Clamp(col, 0, spec.Width - 1);
            return Grid.TileAt(col, row);
        }

        private bool Water(TileId tile) => sim.Content.Get<TerrainDef>(sim.State.Plots[tile.Value].Terrain).IsWater;

        /// <summary>A place on land: its tile, or a tile within <paramref name="reach"/> when its own falls just offshore at
        /// this scale. A long island drawn one tile wide (Honshu, some 1300 km, on a standard Earth) may keep that tile
        /// anywhere along its length, so it reaches two.</summary>
        public void Land(string name, double lon, double lat, int reach = 1) => Place(name, lon, lat, wet: false, reach);
        /// <summary>A place at sea, likewise.</summary>
        public void Sea(string name, double lon, double lat) => Place(name, lon, lat, wet: true, reach: 1);

        private void Place(string name, double lon, double lat, bool wet, int reach)
        {
            var tile = TileOf(lon, lat);
            var found = Grid.Range(tile, reach).OrderBy(t => Grid.Distance(tile, t)).ThenBy(t => t.Value)
                .Where(t => Water(t) == wet).Cast<TileId?>().FirstOrDefault();
            if (found is null) Failures.Add($"{name} is {(wet ? "land" : "sea")}");
            _tiles[name] = found ?? tile;
        }

        private int Area(string name) => sim.State.Plots[_tiles[name].Value].AreaId;
        private bool Kept(string name, bool wet) => Water(_tiles[name]) == wet;

        public void Same(string a, string b)
        {
            if (Kept(a, false) && Kept(b, false) && Area(a) != Area(b)) Failures.Add($"{a} is cut off from {b}");
        }

        public void Apart(string a, string b)
        {
            if (Kept(a, false) && Kept(b, false) && Area(a) == Area(b)) Failures.Add($"{a} is joined to {b}");
        }

        public void Joined(string a, string b)
        {
            if (Kept(a, true) && Kept(b, true) && Area(a) != Area(b)) Failures.Add($"{a} is cut off from {b}");
        }
    }
}
