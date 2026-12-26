using Ariel.Game;
using Ariel.Client;
using Ariel.Content;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The remembered world choices: they round-trip through the preferences file, and a stale or invalid entry
/// costs only itself, so what is remembered can never keep a game from starting.</summary>
public sealed class MapSetupPreferencesTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private static IReadOnlyDictionary<string, IReadOnlyDictionary<string, string>> Values(
        params (string Generator, string Option, string Value)[] entries) =>
        entries.GroupBy(e => e.Generator).ToDictionary(g => g.Key,
            g => (IReadOnlyDictionary<string, string>)g.ToDictionary(e => e.Option, e => e.Value), StringComparer.Ordinal);

    [Fact]
    public void Remembered_choices_round_trip_through_the_preferences_file()
    {
        var path = Path.Combine("/var/tmp/ariel", $"ariel-prefs-{Guid.NewGuid():N}.json");
        try
        {
            var chosen = new ClientPreferences { ParallelAiPlanning = true }
                with { MapSetup = new MapSetupPreferences().With("world:inland_sea").With("world:continents", new Dictionary<string, string> { ["continents"] = "5" }) };
            chosen = chosen with { MapSetup = chosen.MapSetup.With("world:inland_sea") };
            chosen.Save(path);
            var loaded = ClientPreferences.Load(path);
            Assert.Equal(chosen, loaded);
            Assert.Equal("world:inland_sea", loaded.MapSetup.Generator);
            Assert.Equal("5", loaded.MapSetup.Options["world:continents"]["continents"]);
            Assert.Equal(chosen, ClientPreferences.Parse(File.ReadAllText(path)));
        }
        finally { File.Delete(path); }
    }

    [Fact]
    public void A_file_without_world_choices_or_with_a_broken_section_part_keeps_the_rest()
    {
        Assert.Equal(new MapSetupPreferences(), ClientPreferences.Parse("""{ "MasterVolume": 40 }""").MapSetup);
        var loaded = ClientPreferences.Parse("""
            { "MasterVolume": 40, "MapSetup": { "Generator": "world:continents", "Options": { "world:continents": { "continents": 5 } } } }
            """);
        Assert.Equal(40, loaded.MasterVolume);
        Assert.Equal("world:continents", loaded.MapSetup.Generator);
        Assert.Empty(loaded.MapSetup.Options);
    }

    [Fact]
    public void Stale_or_invalid_values_fall_back_one_option_at_a_time()
    {
        var options = new MapOptionDef[]
        {
            new IntegerMapOption("continents", "Continents", 2, 7, 3),
            new IntegerMapOption("islands", "Islands", 0, 10, 4, step: 2),
            new ChoiceMapOption("sea", "Sea", [new("small", "Small"), new("large", "Large")], "small"),
        };
        var remembered = new MapSetupPreferences
        {
            Options = Values(("g", "continents", "9"), ("g", "islands", "6"), ("g", "sea", "huge"), ("g", "retired", "1")),
        };

        var values = remembered.ValuesFor(options, "g");
        Assert.Equal(new Dictionary<string, string> { ["continents"] = "3", ["islands"] = "6", ["sea"] = "small" }, values);
        Assert.Equal(values, MapOptions.Resolve(options, values));
        Assert.Equal(MapOptions.Defaults(options), remembered.ValuesFor(options, "other"));
        var offStep = new MapSetupPreferences { Options = Values(("g", "islands", "5"), ("g", "sea", "large")) };
        Assert.Equal(new Dictionary<string, string> { ["continents"] = "3", ["islands"] = "4", ["sea"] = "large" },
            offStep.ValuesFor(options, "g"));
    }

    [Fact]
    public void Unknown_generators_are_ignored_and_known_ones_start_the_setup()
    {
        var catalog = mods.Catalog;
        var remembered = new MapSetupPreferences
        {
            Generator = "gone:archipelago",
            Options = Values(("gone:archipelago", "isles", "9"), ("world:continents", "continents", "6")),
        };
        string fallback = catalog.DefaultOptions().MapGenerator;
        Assert.Equal(fallback, remembered.GeneratorIn(catalog, fallback));
        var values = remembered.ValuesIn(catalog);
        Assert.Equal(["world:continents"], values.Keys);
        Assert.Equal("6", values["world:continents"]["continents"]);
        // Kept for when the generator is loaded again.
        Assert.True(remembered.With("world:continents", values["world:continents"]).Options.ContainsKey("gone:archipelago"));

        var lobby = LobbySetup.Default(catalog, remembered with { Generator = "world:continents" });
        Assert.Equal("world:continents", lobby.MapGenerator);
        Assert.Equal("6", lobby.MapOptions!["continents"]);
        var stale = LobbySetup.Default(catalog, remembered with
        {
            Generator = "world:continents", Options = Values(("world:continents", "continents", "40")),
        });
        Assert.Equal("3", stale.MapOptions!["continents"]);
        Assert.Equal("3", (new LobbyState(0, stale, [], [])).ToSettings(catalog).MapOptions["continents"]);
    }

    [Fact]
    public void Game_options_are_remembered_only_when_set_away_from_their_default()
    {
        var option = new SetupGameOption("probe:option", "Probe", Default: false);
        var chosen = new ClientPreferences { MapSetup = new MapSetupPreferences().WithGameOption(option, true) };
        var path = Path.Combine("/var/tmp/ariel", $"ariel-prefs-{Guid.NewGuid():N}.json");
        MapSetupPreferences loaded;
        try
        {
            chosen.Save(path);
            loaded = ClientPreferences.Load(path).MapSetup;
        }
        finally { File.Delete(path); }
        Assert.True(loaded.GameOption(option));
        Assert.Equal(chosen.MapSetup, loaded);
        // Back at the default nothing is kept, so a mod that changes the default is followed.
        var back = loaded.WithGameOption(option, false);
        Assert.Empty(back.GameOptions);
        Assert.True(back.GameOption(option with { Default = true }));
    }
}
