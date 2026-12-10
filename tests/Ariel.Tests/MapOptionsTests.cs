using Ariel.BaseGame;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Xunit;

namespace Ariel.Tests;

/// <summary>Map generator settings: declared by a generator, resolved like game options (defaults, then choices),
/// validated, handed to generation and kept in saves.</summary>
public sealed class MapOptionsTests
{
    private const string Shaped = "extra:shaped";

    private static readonly MapOptionDef[] Declared =
    [
        new IntegerMapOption("continents", "Continents", min: 2, max: 8, @default: 4, step: 2, help: "Landmasses."),
        new ChoiceMapOption("sea", "Sea size", [new("small", "Small"), new("large", "Large")], "small"),
    ];

    /// <summary>The base generator's world, with options, recording the values each call receives.</summary>
    private sealed class ShapedGenerator : IMapGenerator
    {
        private readonly ContinentsGenerator _land = new();
        public string Id => Shaped;
        public IReadOnlyList<MapOptionDef> Options => Declared;
        public List<MapOptionValues> Received { get; } = [];
        public void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content) =>
            Generate(spec, plots, rng, content, 2, new MapOptionValues(MapOptions.Defaults(Options)));
        public void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content, int players, MapOptionValues options)
        {
            Received.Add(options);
            _land.Generate(spec, plots, rng, content);
        }
        public bool[] PreviewLand(MapSpec spec, ulong seed, ContentDb content) => _land.PreviewLand(spec, seed, content);
    }

    private sealed class TestMod(Action<IModContext> register) : IMod
    {
        public void Register(IModContext context) => register(context);
    }

    private static (ContentDb Content, ShapedGenerator Generator) Content()
    {
        var generator = new ShapedGenerator();
        var extra = new ModSource
        {
            Manifest = new ModManifest { Id = "extra", Version = "1", Dependencies = ["base"] },
            Instance = new TestMod(ctx => ctx.MapGenerators.Register(generator)), Root = AppContext.BaseDirectory,
        };
        var base_ = ModLoader.FromAssembly(new ModManifest { Id = "base", Version = "1" }, typeof(TestRulesetMod).Assembly, AppContext.BaseDirectory);
        return (ModLoader.Build([base_, extra]), generator);
    }

    private static SimulationSettings Settings(string generator, Dictionary<string, string>? options = null) => new()
    {
        Seed = 5, Map = new(13, 13), MapGenerator = generator, Civilizations = ["base:builders", "base:builders"],
        MapOptions = new(options ?? new(), StringComparer.Ordinal),
    };

    [Fact]
    public void Defaults_fill_every_declared_option_and_choices_override_them()
    {
        var (content, _) = Content();

        Assert.Equal(new SortedDictionary<string, string> { ["continents"] = "4", ["sea"] = "small" },
            Settings(Shaped).Resolve(content).MapOptions);
        var chosen = Settings(Shaped, new() { ["sea"] = "large", ["continents"] = "+6" }).Resolve(content);
        Assert.Equal(new SortedDictionary<string, string> { ["continents"] = "6", ["sea"] = "large" }, chosen.MapOptions);
        Assert.Equal(chosen.MapOptions, chosen.Resolve(content).MapOptions);
        Assert.Equal(["continents", "sea"], chosen.MapOptions.Keys);
    }

    [Theory]
    [InlineData("islands", "3", "has no option 'islands'")]
    [InlineData("continents", "10", "from 2 to 8")]
    [InlineData("continents", "0", "from 2 to 8")]
    [InlineData("continents", "5", "steps of 2")]
    [InlineData("continents", "four", "whole number")]
    [InlineData("sea", "huge", "no choice 'huge'")]
    public void Values_a_generator_does_not_accept_are_rejected(string id, string value, string message)
    {
        var (content, _) = Content();
        var error = Assert.Throws<ArgumentException>(() => Settings(Shaped, new() { [id] = value }).Resolve(content));
        Assert.Contains(message, error.Message);
        Assert.Contains(id, error.Message);
    }

    [Fact]
    public void Generators_without_options_get_none_and_reject_any()
    {
        var (content, _) = Content();
        var sim = new Simulation(content, Settings("base:continents"));
        Assert.Empty(sim.Settings.MapOptions);
        Assert.Empty(content.MapGenerators.Get("base:continents").Options);
        Assert.Throws<ArgumentException>(() => Settings("base:continents", new() { ["continents"] = "4" }).Resolve(content));
    }

    [Fact]
    public void Generation_and_preview_receive_the_resolved_values()
    {
        var (content, generator) = Content();
        var sim = new Simulation(content, Settings(Shaped, new() { ["continents"] = "8" }));

        var received = Assert.Single(generator.Received);
        Assert.Equal(8, received.Integer("continents"));
        Assert.Equal("small", received.Text("sea"));
        Assert.Equal(sim.Settings.MapOptions, received.All);
        // A generator that only implements the older overloads still serves the option-aware calls.
        var preview = ((IMapGenerator)generator).PreviewLand(sim.State.Map, 5, content, received);
        Assert.Equal(sim.State.Plots.Length, preview.Length);
    }

    [Fact]
    public void Options_survive_a_save_and_the_settings_peers_receive()
    {
        var (content, _) = Content();
        var sim = new Simulation(content, Settings(Shaped, new() { ["sea"] = "large" }));

        var loaded = SaveGame.Load(content, SaveGame.Save(sim));
        Assert.Equal(sim.Settings.MapOptions, loaded.Settings.MapOptions);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        Assert.Equal(sim.Settings.MapOptions, SaveGame.LoadSettings(SaveGame.SaveSettings(sim.Settings)).MapOptions);
    }

    [Fact]
    public void A_save_written_before_map_options_loads_with_the_defaults()
    {
        var (content, _) = Content();
        var sim = new Simulation(content, Settings(Shaped, new() { ["sea"] = "large" }));
        string save = SaveGame.Save(sim);
        string old = save.Replace("\"MapOptions\":{\"continents\":\"4\",\"sea\":\"large\"},", "", StringComparison.Ordinal);
        Assert.NotEqual(save, old);

        var loaded = SaveGame.Load(content, old);
        Assert.Equal(new SortedDictionary<string, string> { ["continents"] = "4", ["sea"] = "small" }, loaded.Settings.MapOptions);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        // Saved values are kept as they are, even one a later build would no longer accept.
        string narrowed = save.Replace("\"sea\":\"large\"", "\"sea\":\"retired\"", StringComparison.Ordinal);
        Assert.Equal("retired", SaveGame.Load(content, narrowed).Settings.MapOptions["sea"]);
    }

    [Fact]
    public void Descriptors_reject_defaults_they_do_not_accept()
    {
        Assert.Throws<ArgumentException>(() => new IntegerMapOption("n", "N", min: 1, max: 5, @default: 6));
        Assert.Throws<ArgumentException>(() => new IntegerMapOption("n", "N", min: 1, max: 5, @default: 2, step: 2));
        Assert.Throws<ArgumentException>(() => new ChoiceMapOption("c", "C", [new("a", "A")], "b"));
        Assert.Throws<ArgumentException>(() => new ChoiceMapOption("c", "C", [new("a", "A"), new("a", "B")], "a"));
    }
}
