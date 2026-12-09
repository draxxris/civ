using System.Text.Json;
using System.Text.Json.Nodes;
using Ariel.Client;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;

namespace Ariel.WorldDump;

/// <summary>Set up worlds exactly as a new game does, for the chosen map generators, world size and seeds, and write
/// each as one JSON file: the map's size and wrap, one array per plot field, and the players' start tiles. No turn is
/// played and no AI plans, so a world takes about as long as its generator. tools/shots/world_map.py draws the files;
/// <c>mise run world:map</c> runs both.</summary>
public static class Program
{
    private const string Usage = """
        usage: Ariel.WorldDump --list
               Ariel.WorldDump --out DIR [--generator ID|all] [--world SIZE] [--seeds 1-9|1,4,7] [--players N]
                              [--tuning FILE.json]

          --list           print the map generators and world sizes the content registers, then exit
          --generator ID   map generator id, or `all` for every registered one (default all)
          --world SIZE     duel, tiny, small, standard, large, huge, giant or gigantic, or a full content id
                           (default standard)
          --seeds LIST     game seeds: ranges and commas, e.g. 1-9 or 1,5,10-12 (default 1)
          --players N      players in the game, human included (default 4)
          --tuning FILE    a partial foundation:hex_overrides record, e.g. { "waterPercent": 60, "noiseScale": 24 }, merged
                           over the loaded one for this run only; an unknown field is an error. Recorded in each file.
          --out DIR        directory for the files, written as SIZE/GENERATOR/seed-N.json
        """;

    private sealed record Options(string Generator, string World, ulong[] Seeds, int Players, string Out, JsonObject? Tuning);

    public static int Main(string[] args)
    {
        if (args.Contains("--help") || args.Contains("-h"))
        {
            Console.WriteLine(Usage);
            return 0;
        }
        try
        {
            if (args.Contains("--list"))
            {
                List(new GameCatalog(Ariel.Composition.GameContent.Staged(AppContext.BaseDirectory)));
                return 0;
            }
            var options = Parse(args);
            var sources = Ariel.Composition.GameContent.Staged(AppContext.BaseDirectory).ToList();
            if (options.Tuning is not null) sources.Add(TuningMod.Source(options.Tuning));
            Write(new GameCatalog(sources), options);
            return 0;
        }
        catch (Exception e) when (e is ArgumentException or IOException or JsonException)
        {
            Console.Error.WriteLine(e.Message);
            Console.Error.WriteLine(Usage);
            return 2;
        }
    }

    private static void List(GameCatalog catalog)
    {
        Console.WriteLine("map generators:");
        foreach (var g in catalog.MapGenerators) Console.WriteLine($"  {g.Id}  {g.Name}");
        Console.WriteLine("world sizes:");
        foreach (var s in catalog.WorldSizes) Console.WriteLine($"  {s.Id}  {s.Name}");
    }

    private static Options Parse(string[] args)
    {
        string Value(string name, string fallback)
        {
            int i = Array.IndexOf(args, name);
            if (i < 0) return fallback;
            return i + 1 < args.Length ? args[i + 1] : throw new ArgumentException($"{name} needs a value");
        }
        string output = Value("--out", "");
        if (output.Length == 0) throw new ArgumentException("--out DIR is required");
        if (!int.TryParse(Value("--players", "4"), out int players) || players < 1)
            throw new ArgumentException("--players must be a positive number");
        return new Options(Value("--generator", "all"), Value("--world", "standard"), Seeds(Value("--seeds", "1")), players, output,
            Value("--tuning", "") is { Length: > 0 } tuning ? TuningMod.Read(tuning) : null);
    }

    /// <summary>Seeds from "1-9", "1,4,7" or a mix such as "1-3,10".</summary>
    private static ulong[] Seeds(string text)
    {
        var seeds = new List<ulong>();
        foreach (string part in text.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            string[] range = part.Split('-');
            if (range.Length == 1 && ulong.TryParse(range[0], out ulong one)) seeds.Add(one);
            else if (range.Length == 2 && ulong.TryParse(range[0], out ulong lo) && ulong.TryParse(range[1], out ulong hi) && lo <= hi)
                for (ulong s = lo; s <= hi; s++) seeds.Add(s);
            else throw new ArgumentException($"--seeds: '{part}' is not a number or a range");
        }
        return seeds.Count > 0 ? [.. seeds] : throw new ArgumentException("--seeds names no seed");
    }

    private static void Write(GameCatalog catalog, Options options)
    {
        string sizeId = catalog.WorldSizes.FirstOrDefault(s => s.Id == options.World || s.Id == "foundation:worldsize_" + options.World)?.Id
            ?? throw new ArgumentException($"unknown world size '{options.World}'; run with --list");
        var generators = options.Generator == "all"
            ? catalog.MapGenerators.Select(g => g.Id).ToArray()
            : [catalog.MapGenerators.FirstOrDefault(g => g.Id == options.Generator)?.Id
                ?? throw new ArgumentException($"unknown map generator '{options.Generator}'; run with --list")];
        string size = sizeId[(sizeId.LastIndexOf('_') + 1)..];
        foreach (string generator in generators)
        {
            string folder = Path.Combine(options.Out, size, generator[(generator.LastIndexOf(':') + 1)..]);
            Directory.CreateDirectory(folder);
            foreach (ulong seed in options.Seeds)
            {
                // The path WorldLayoutTests takes: the real setup, opponents but no AI planning.
                var settings = (catalog.DefaultOptions() with
                {
                    MapGenerator = generator, Seed = seed, Opponents = options.Players - 1, WorldSize = sizeId,
                }).ToSettings(catalog) with { PlayerAis = [] };
                var sim = new Simulation(catalog.Content, settings);
                string file = Path.Combine(folder, $"seed-{seed}.json");
                using (var stream = File.Create(file)) Dump(sim, generator, size, seed, options.Tuning, stream);
                Console.WriteLine(file);
            }
        }
    }

    private static void Dump(Simulation sim, string generator, string size, ulong seed, JsonObject? tuning, Stream stream)
    {
        var state = sim.State;
        var plots = state.Plots;
        // Names are written once and the per-plot arrays hold indexes into them (-1 for none).
        var terrains = plots.Select(p => p.Terrain).Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToList();
        var features = plots.Select(p => p.Feature).OfType<string>().Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToList();
        var bonuses = plots.Select(p => p.Bonus).OfType<string>().Distinct(StringComparer.Ordinal).Order(StringComparer.Ordinal).ToList();
        int Index(List<string> names, string? name) => name is null ? -1 : names.IndexOf(name);

        using var json = new Utf8JsonWriter(stream);
        json.WriteStartObject();
        json.WriteString("generator", generator);
        json.WriteString("world", size);
        json.WriteNumber("seed", seed);
        json.WriteNumber("players", state.Players.Count);
        if (tuning is not null)
        {
            json.WritePropertyName("tuning");
            tuning.WriteTo(json);
        }
        json.WriteNumber("width", state.Map.Width);
        json.WriteNumber("height", state.Map.Height);
        json.WriteBoolean("wrap", state.Map.Wrap);
        json.WriteStartArray("terrains");
        foreach (string id in terrains)
        {
            json.WriteStartObject();
            json.WriteString("id", id);
            json.WriteBoolean("water", sim.Content.Get<TerrainDef>(id).IsWater);
            json.WriteEndObject();
        }
        json.WriteEndArray();
        WriteNames(json, "features", features);
        WriteNames(json, "bonuses", bonuses);
        // Plot fields, row-major. kind: 0 flat, 1 hills, 2 peak. river and cliff: the six edge bits in Hex.Directions
        // order (east first). level: Levels tiers, -2 deep water to 2 peak. lake: 1 for a lake plot.
        WriteColumn(json, "terrain", plots.Select(p => Index(terrains, p.Terrain)));
        WriteColumn(json, "kind", plots.Select(p => (int)p.Kind));
        WriteColumn(json, "feature", plots.Select(p => Index(features, p.Feature)));
        WriteColumn(json, "bonus", plots.Select(p => Index(bonuses, p.Bonus)));
        WriteColumn(json, "river", plots.Select(p => (int)p.RiverEdges));
        WriteColumn(json, "cliff", plots.Select(p => (int)p.CliffEdges));
        WriteColumn(json, "level", plots.Select(p => (int)p.Height));
        WriteColumn(json, "area", plots.Select(p => p.AreaId));
        WriteColumn(json, "lake", plots.Select(p => p.IsLake ? 1 : 0));
        json.WriteStartArray("starts");
        foreach (var player in state.Players)
            if (player.StartingPlot is { } start) json.WriteNumberValue(start.Value);
        json.WriteEndArray();
        json.WriteEndObject();
    }

    private static void WriteNames(Utf8JsonWriter json, string name, List<string> values)
    {
        json.WriteStartArray(name);
        foreach (string value in values) json.WriteStringValue(value);
        json.WriteEndArray();
    }

    private static void WriteColumn(Utf8JsonWriter json, string name, IEnumerable<int> values)
    {
        json.WriteStartArray(name);
        foreach (int value in values) json.WriteNumberValue(value);
        json.WriteEndArray();
    }
}
