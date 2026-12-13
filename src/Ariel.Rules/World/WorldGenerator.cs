using Ariel.Content;
using Ariel.Game;

namespace Ariel.Rules.World;

/// <summary>The world pipeline every map shares, around a pluggable <see cref="IWorldShape"/> that decides the land, the
/// map it is drawn on, its poles, its relief and its famous mountains and rivers. Climate comes from latitude and
/// separate moisture and relief fields; coasts, rivers, cliffs, features and resources follow. Every generator offers
/// the shape's own options and <see cref="Moisture.Option"/>, so the class never looks at its id.</summary>
internal sealed class WorldGenerator(string id, string name, IWorldShape shape) : IMapGenerator
{
    public string Id => id;
    public string Name => name;
    public IReadOnlyList<MapOptionDef> Options { get; } = [.. shape.Options, Moisture.Option];
    public MapSpec Frame(MapSpec sized) => shape.Frame(sized);
    public bool Fits(MapSpec framed) => shape.Fits(framed);
    public IReadOnlyCollection<string> Homelands(MapSpec framed, ContentDb content, MapOptionValues options,
        IReadOnlyCollection<string> chosen) => shape.Homelands(framed, Geography.Tuning(content), options, chosen);
    public TileId? Homeland(HexGrid grid, string civilization, MapOptionValues options) =>
        shape.Homeland(grid, civilization, options);
    public void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content) => Generate(spec, plots, rng, content, 2);
    public void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content, int players) =>
        Generate(spec, plots, rng, content, players, new MapOptionValues(MapOptions.Defaults(Options)));
    public void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content, int players, MapOptionValues options)
    {
        using var trace = Ariel.Modding.StartupTrace.Phase("world generation");
        var grid = new HexGrid(spec);
        if (plots.Length != grid.Count) throw new ArgumentException("Plot count does not match the grid");
        var tuning = Geography.Tuning(content);
        int wetness = Moisture.Level(options);
        var biomes = shape.Biomes(grid);
        using (Ariel.Modding.StartupTrace.Phase("world terrain and rivers"))
        {
            var (elevation, land) = shape.BuildLand(grid, rng, tuning, options);
            var moisture = FractalNoise.Generate(grid, rng, tuning.NoiseScale / 2, tuning.NoiseOctaves);
            var relief = FractalNoise.Generate(grid, rng, tuning.NoiseScale / 4, tuning.NoiseOctaves);
            shape.LeanRelief(grid, relief);
            var profile = shape.Relief(tuning);
            int hills = Percentile(relief, 100 - profile.HillsPercent);
            int peaks = profile.PeaksPercent <= 0 ? int.MaxValue : Percentile(relief, 100 - profile.PeaksPercent);
            var climate = ClimateShifts(grid, rng, tuning);
            biomes?.Lean(moisture, climate, tuning);
            foreach (var tile in grid.Tiles)
                SetTerrain(grid, plots[tile.Value], tile, land[tile.Value], moisture[tile.Value], relief[tile.Value],
                    climate[tile.Value], hills, peaks, wetness * tuning.MoistureStep, biomes?.DesertAnywhere(tile.Value) ?? false,
                    tuning);
            AddCoasts(grid, plots, content, moisture, tuning.CoastWidePercent);
            shape.Poles.Cover(grid, plots, content);
            Geography.AssignAreas(grid, plots, content);
            Geography.AssignHeights(content, plots);
            var courses = shape.LeanRivers(grid, elevation, land);
            RiverGenerator.Generate(grid, plots, elevation, courses, rng, content);
            CliffGenerator.Generate(grid, plots, rng, content);
        }
        using (Ariel.Modding.StartupTrace.Phase("world features"))
            Placement.AddFeatures(grid, plots, rng, content, wetness, biomes);
        using (Ariel.Modding.StartupTrace.Phase("world bonuses"))
            Placement.AddBonuses(grid, plots, rng, content, players);
        using (Ariel.Modding.StartupTrace.Phase("world goodies"))
            Placement.AddGoodies(grid, plots, rng, content);
    }
    public bool[] PreviewLand(MapSpec spec, ulong seed, ContentDb content) =>
        PreviewLand(spec, seed, content, new MapOptionValues(MapOptions.Defaults(Options)));
    public bool[] PreviewLand(MapSpec spec, ulong seed, ContentDb content, MapOptionValues options) =>
        shape.BuildLand(new HexGrid(spec), new DeterministicRng(seed), Geography.Tuning(content), options).Land;
    private static int Percentile(int[] values, int percent) => values.Order().ElementAt(Math.Min(values.Length - 1, values.Length * percent / 100));
    /// <summary>Degrees of latitude to add to each tile's climate, from smooth noise: up to
    /// <see cref="Ariel.Content.Schema.HexOverridesDef.ClimateShift"/> either way, so the snow, tundra and desert lines
    /// wander around their latitudes instead of running straight across the map. The noise's own 5th and 95th
    /// percentiles span the full swing, centred on their midpoint, so every map uses the whole range and the lines keep
    /// their average latitude.</summary>
    private static int[] ClimateShifts(HexGrid grid, DeterministicRng rng, Ariel.Content.Schema.HexOverridesDef tuning)
    {
        var noise = FractalNoise.Generate(grid, rng, tuning.ClimateNoiseScale, tuning.NoiseOctaves);
        var sorted = (int[])noise.Clone();
        Array.Sort(sorted);
        int low = sorted[sorted.Length * 5 / 100], high = sorted[Math.Min(sorted.Length - 1, sorted.Length * 95 / 100)];
        int middle = (low + high) / 2, half = Math.Max(1, (high - low) / 2), swing = tuning.ClimateShift;
        for (int i = 0; i < noise.Length; i++)
            noise[i] = Math.Clamp((noise[i] - middle) * swing / half, -swing, swing);
        return noise;
    }
    private static void SetTerrain(HexGrid grid, Plot plot, TileId tile, bool land, int moisture, int relief,
        int climateShift, int hills, int peaks, int wetter, bool desertAnywhere, Ariel.Content.Schema.HexOverridesDef tuning)
    {
        plot.Kind = PlotKind.Flat;
        if (!land)
        {
            plot.Terrain = "world:ocean";
            return;
        }
        if (relief >= peaks)
        {
            // Keep peak relief for capability/yield rules, but mountains have no underlying biome.
            plot.Kind = PlotKind.Peak;
            plot.Terrain = "world:peak";
            return;
        }
        if (relief >= hills)
        {
            plot.Kind = PlotKind.Hills;
            climateShift += tuning.HillsClimateShift;
        }
        int latitude = Math.Clamp(grid.Latitude(tile) + climateShift, 0, 90);
        plot.Terrain = Climate(latitude, moisture, wetter, desertAnywhere, tuning);
    }
    /// <summary>A land tile's terrain from its latitude and moisture. <paramref name="wetter"/> lowers the desert and
    /// plains lines (the moisture setting), never the marsh line, so a wetter world trades dry ground for grassland.
    /// <paramref name="desertAnywhere"/> (a named desert, see <see cref="BiomeLeans"/>) lifts the desert's latitude
    /// band.</summary>
    private static string Climate(int latitude, int moisture, int wetter, bool desertAnywhere,
        Ariel.Content.Schema.HexOverridesDef tuning)
    {
        if (latitude >= tuning.SnowLatitude) return "world:snow";
        if (latitude >= tuning.TundraLatitude) return "world:tundra";
        if ((desertAnywhere || (latitude >= tuning.DesertMinLatitude && latitude <= tuning.DesertMaxLatitude))
            && moisture < tuning.DesertMoisture - wetter) return "world:desert";
        if (moisture < tuning.PlainsMoisture - wetter) return "world:plains";
        return moisture >= tuning.MarshMoisture ? "world:marsh" : "world:grass";
    }
    /// <summary>Turn the sea near land into coast: every water tile next to land, and, where the noise is high, the water
    /// one tile further out, so the band runs one or two tiles wide along the shore. <paramref name="noise"/> is the
    /// moisture field, which nothing reads at sea: the coast takes no random draws of its own, so a seed's rivers,
    /// features and resources come out as they did before the band widened.</summary>
    private static void AddCoasts(HexGrid grid, Plot[] plots, ContentDb content, int[] noise, int widePercent)
    {
        var shore = new List<TileId>();
        foreach (var tile in grid.Tiles)
            if (Geography.Water(content, plots[tile.Value]) && grid.Neighbors(tile).Any(n => !Geography.Water(content, plots[n.Value])))
                shore.Add(tile);
        int threshold = Percentile(noise, 100 - widePercent);
        foreach (var tile in shore)
            foreach (var next in grid.Neighbors(tile))
                if (plots[next.Value].Terrain == "world:ocean" && noise[next.Value] >= threshold)
                    plots[next.Value].Terrain = "world:coast";
        foreach (var tile in shore) plots[tile.Value].Terrain = "world:coast";
    }
}
