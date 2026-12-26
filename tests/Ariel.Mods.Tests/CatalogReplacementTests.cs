using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using Ariel.Client;
using Ariel.Composition;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Rules;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>A mod that replaces base catalogs with its own. The stand-in conversion here is the base game's own rows
/// moved into another namespace, so no id the base game shipped in those catalogs is left: rules, set-up or computer
/// player code that names one of them fails.</summary>
public sealed class CatalogReplacementTests(CatalogReplacementTests.Conversion conversion)
    : IClassFixture<CatalogReplacementTests.Conversion>
{
    private const string Id = "conv", SimulatedStartOption = "foundation:gameoption_simulated_start";

    private static string RulesRoot => Path.Combine(AppContext.BaseDirectory, GameContent.RulesFolder);

    /// <summary>One base catalog: the module and sidecar it loads from, and how to register its rows.</summary>
    public sealed record Catalog(string Module, string Folder, string File, Type Row, Action<IModContext, string> Load)
    {
        public string Name => Module + ":" + Row.Name;
    }

    private static Catalog Of<T>(string module, string file) where T : ContentDef =>
        new(module, char.ToUpperInvariant(module[0]) + module[1..], file, typeof(T),
            (context, path) => ContentRegistration.Load(context, new ModJsonFile<T[]>(path)));

    private static readonly Catalog[] Catalogs =
    [
        Of<EraDef>("foundation", "era"), Of<HandicapDef>("foundation", "handicap"),
        Of<TechDef>("research", "tech"), Of<UnitDef>("military", "unit"), Of<PromotionDef>("military", "promotion"),
        Of<BuildingDef>("cities", "building"), Of<BuildingCategoryDef>("cities", "building-category"),
        Of<ProcessDef>("economy", "process"), Of<CivicDef>("government", "civic"),
        Of<CivicOptionDef>("government", "civic-option"), Of<CivilizationDef>("peoples", "civilization"),
        Of<LeaderDef>("peoples", "leader"), Of<TraitDef>("peoples", "trait"), Of<BonusDef>("world", "bonus"),
        Of<BuildDef>("world", "build"), Of<ImprovementDef>("world", "improvement"), Of<GoodyDef>("world", "goody"),
        Of<RouteDef>("world", "route"),
    ];

    private sealed class Mod(IReadOnlyList<Catalog> catalogs) : IMod
    {
        public void Register(IModContext context)
        {
            foreach (var catalog in catalogs) catalog.Load(context, catalog.File + ".json");
        }
    }

    public sealed class Conversion : IDisposable
    {
        private readonly string _root = Directory.CreateDirectory(Path.Combine("/var/tmp/ariel", "conversion-" + Guid.NewGuid().ToString("N"))).FullName;

        public Conversion()
        {
            var texts = Catalogs.ToDictionary(c => c.File,
                c => File.ReadAllText(Path.Combine(RulesRoot, c.Folder, "data", c.File + ".json")));
            // Every id a replaced catalog defines, moved to this mod wherever a replaced row writes it. An id some other
            // catalog also defines keeps its other mentions, which mean that other row.
            var replaced = Catalogs.Select(c => Path.Combine(RulesRoot, c.Folder, "data", c.File + ".json")).ToHashSet();
            var kept = Directory.EnumerateFiles(RulesRoot, "*.json", SearchOption.AllDirectories)
                .Where(path => !replaced.Contains(path)).SelectMany(path => Rows(File.ReadAllText(path)).Select(Defined))
                .ToHashSet(StringComparer.Ordinal);
            var moved = texts.Values.SelectMany(text => Rows(text).Select(Defined)).Distinct(StringComparer.Ordinal)
                .ToDictionary(id => id, id => Id + ":" + id.Replace(':', '_'), StringComparer.Ordinal);
            string Mention(string text) => Regex.Replace(text, $"(?:{string.Join('|', BaseGame.Ids)}):[a-z0-9_]+",
                m => !kept.Contains(m.Value) && moved.TryGetValue(m.Value, out var to) ? to : m.Value);
            foreach (var (file, text) in texts)
                File.WriteAllText(Path.Combine(_root, file + ".json"), new JsonArray(Rows(text).Select(row =>
                {
                    var copy = (JsonObject)Move(row, Mention)!;
                    copy["id"] = moved[Defined(row)];
                    return (JsonNode)copy;
                }).ToArray()).ToJsonString());
            Content = ModLoader.Build([.. BaseGame.Sources(RulesRoot), Source(Catalogs, Manifest(Catalogs))]);
        }

        public ContentDb Content { get; }

        private static IEnumerable<JsonObject> Rows(string json) =>
            JsonNode.Parse(json, documentOptions: new() { CommentHandling = JsonCommentHandling.Skip }) is JsonArray rows
                ? rows.OfType<JsonObject>().Where(row => row.ContainsKey("id")) : [];

        private static string Defined(JsonObject row) => row["id"]!.GetValue<string>();

        /// <summary>A copy with every string, property names included, passed through <paramref name="mention"/>.</summary>
        private static JsonNode? Move(JsonNode? node, Func<string, string> mention) => node switch
        {
            JsonObject o => new JsonObject(o.Select(p => KeyValuePair.Create(mention(p.Key), Move(p.Value, mention)))),
            JsonArray a => new JsonArray(a.Select(item => Move(item, mention)).ToArray()),
            JsonValue v when v.TryGetValue<string>(out var text) => JsonValue.Create(mention(text)),
            _ => node?.DeepClone(),
        };

        public ModSource Source(IReadOnlyList<Catalog> catalogs, ModManifest manifest) =>
            new() { Manifest = manifest, Instance = new Mod(catalogs), Root = _root };

        public void Dispose() => Directory.Delete(_root, recursive: true);
    }

    private static ModManifest Manifest(IEnumerable<Catalog> replaced, string id = Id, string[]? excludes = null) => new()
    {
        Id = id, Name = id, Version = "1", Dependencies = [.. BaseGame.Ids],
        Replaces = [.. replaced.Select(c => c.Name)], Excludes = excludes ?? [],
    };

    [Fact]
    public void No_row_of_a_replaced_catalog_is_left()
    {
        Assert.All(conversion.Content.Get<TechDef>().All, t => Assert.StartsWith(Id + ":", t.Id));
        Assert.All(conversion.Content.Get<UnitDef>().All, u => Assert.StartsWith(Id + ":", u.Id));
        Assert.All(conversion.Content.Get<BuildingDef>().All, b => Assert.StartsWith(Id + ":", b.Id));
        Assert.All(conversion.Content.Get<EraDef>().All, e => Assert.StartsWith(Id + ":", e.Id));
        Assert.NotEmpty(conversion.Content.Get<TechDef>().All);
    }

    [Theory]
    [InlineData("conv:foundation_era_ancient", false)]
    [InlineData("conv:foundation_era_industrial", true)]
    public void A_converted_game_starts_and_is_played_by_the_computer(string era, bool simulated)
    {
        string[] leaders = [.. conversion.Content.Get<LeaderDef>().All.Select(l => l.Id)
            .Where(id => id.Contains("kastrioti") || id.Contains("julius") || id.Contains("bismarck") || id.Contains("gandhi"))];
        var settings = GameFactory.Settings(5, leaders) with
        {
            PlayerAis = Enumerable.Repeat<string?>("ai:standard", leaders.Length).ToArray(), TurnMode = TurnMode.Simultaneous,
            StartingEra = era, Handicap = "", GameSpeed = "",
            GameOptions = new(StringComparer.Ordinal) { [SimulatedStartOption] = simulated },
        };
        var sim = new Simulation(conversion.Content, settings);
        if (simulated) Assert.True(sim.State.Cities.Count > leaders.Length, "a simulated start places several cities each");
        while (sim.State.Turn <= 30) sim.AdvanceTurn();
        var loaded = SaveGame.Load(conversion.Content, SaveGame.Save(sim));
        // The reloaded game plans its players in speculative waves, which must not change what happens.
        loaded.AiWaveLimit = int.MaxValue;
        while (sim.State.Turn <= 60)
        {
            sim.AdvanceTurn();
            loaded.AdvanceTurn();
            Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        }
        Assert.True(sim.State.Cities.Count > 0);
        Assert.Contains(sim.State.Teams, t => t.Techs.Count > 0);
    }

    [Fact]
    public void The_client_builds_its_catalog_and_starts_a_converted_game()
    {
        var catalog = new GameCatalog([.. BaseGame.Sources(RulesRoot), conversion.Source(Catalogs, Manifest(Catalogs))]);
        var options = catalog.DefaultOptions();
        Assert.StartsWith(Id + ":", options.Handicap);
        var session = GameSession.Start(catalog, options);
        Assert.NotEmpty(session.Pedia.Search(null, ""));
    }

    [Fact]
    public void A_game_that_names_no_era_starts_in_the_earliest_one_loaded()
    {
        var settings = new SimulationSettings().Resolve(conversion.Content);
        Assert.Equal("conv:foundation_era_ancient", settings.StartingEra);
    }

    [Fact]
    public void A_row_left_naming_a_replaced_row_fails_the_load()
    {
        var techsOnly = Catalogs.Where(c => c.Row == typeof(TechDef)).ToArray();
        var error = Assert.Throws<InvalidDataException>(() => ModLoader.Build(
            [.. BaseGame.Sources(RulesRoot), conversion.Source(techsOnly, Manifest(techsOnly))]));
        Assert.Contains("does not resolve", error.Message);
    }

    public sealed class ProbeRow : ContentDef;
    public sealed class ProbeNote : ContentAttachment<ProbeRow>;

    private sealed class Probe(Action<IModContext> register) : IMod
    {
        public void Register(IModContext context) => register(context);
    }

    private static ModSource ProbeSource(string id, Action<IModContext> register, string[]? dependencies = null,
        string[]? replaces = null) => new()
        {
            Manifest = new() { Id = id, Name = id, Version = "1", Dependencies = dependencies ?? [], Replaces = replaces ?? [] },
            Root = RulesRoot, Instance = new Probe(register),
        };

    [Fact]
    public void Another_mods_catalog_can_be_replaced_and_what_attaches_to_it_goes_too()
    {
        var provider = ProbeSource("prov", context =>
        {
            context.Content<ProbeRow>().Register(new() { Id = "prov:row" });
            context.Content<ProbeNote>().Register(new() { Id = "prov:note", Target = "prov:row" });
        });
        var alone = ModLoader.Build([.. BaseGame.Sources(RulesRoot), provider]);
        Assert.Single(alone.Get<ProbeNote>().All);

        var replaced = ModLoader.Build([.. BaseGame.Sources(RulesRoot), provider, ProbeSource("repl",
            context => context.Content<ProbeRow>().Register(new() { Id = "repl:row" }), ["prov"], ["prov:ProbeRow"])]);
        Assert.Equal("repl:row", Assert.Single(replaced.Get<ProbeRow>().All).Id);
        Assert.Empty(replaced.Get<ProbeNote>().All);
    }

    /// <summary>A row of a base data file as its module wrote it, with some fields changed.</summary>
    private static T Changed<T>(string folder, string file, string id, params (string Field, JsonNode? Value)[] changes)
    {
        var rows = JsonNode.Parse(File.ReadAllText(Path.Combine(RulesRoot, folder, "data", file + ".json")),
            documentOptions: new() { CommentHandling = JsonCommentHandling.Skip })!.AsArray();
        var row = rows.OfType<JsonObject>().Single(r => r["id"]!.GetValue<string>() == id).DeepClone().AsObject();
        foreach (var (field, value) in changes) row[field] = value;
        return row.Deserialize<T>(ModLoader.Json)!;
    }

    [Fact]
    public void Hidden_eras_supply_a_later_start_that_is_dated_from_the_beginning()
    {
        const string Forge = "groundwork:forge";
        var mod = ProbeSource("groundwork", context =>
        {
            context.Content<BuildingDef>().Register(Changed<BuildingDef>("Cities", "building", "cities:forge",
                ("id", Forge), ("defaultBuilding", Forge)));
            var eras = context.Content<EraDef>();
            foreach (string era in new[] { "ancient", "classical" })
                eras.Override(Changed<EraDef>("Foundation", "era", "foundation:era_" + era, ("hidden", true)));
            // An overridden base row may name what the overriding mod brought.
            eras.Override(Changed<EraDef>("Foundation", "era", "foundation:era_medieval",
                ("hidden", true), ("productionBuilding", Forge)));
            eras.Override(Changed<EraDef>("Foundation", "era", "foundation:era_renaissance", ("calendarPercent", 0)));
        }, ["foundation", "cities", "research", "peoples", "world"]);
        var content = ModLoader.Build([.. BaseGame.Sources(RulesRoot), mod]);
        var sim = new Simulation(content, GameFactory.Settings(5) with
        {
            StartingEra = "", GameOptions = new(StringComparer.Ordinal) { [SimulatedStartOption] = true },
        });

        Assert.Equal("foundation:era_renaissance", sim.Settings.StartingEra);
        Assert.Equal(-6000, sim.Service<IGameCalendar>()!.GetDate(sim)!.Year);
        var medieval = content.Get<TechDef>().All.First(t => t.Era == "foundation:era_medieval" && !t.Disable && !t.Repeat);
        Assert.All(sim.State.Teams, team => Assert.Contains(medieval.Id, team.Techs));
        Assert.NotEmpty(sim.State.Cities);
        Assert.All(sim.State.Cities, city => Assert.Contains(Forge, city.Buildings));
    }

    [Fact]
    public void Two_mods_cannot_replace_one_catalog_and_an_excluded_mod_cannot_be_loaded()
    {
        var eras = Catalogs.Where(c => c.Row == typeof(EraDef)).ToArray();
        var error = Assert.Throws<InvalidOperationException>(() => ModLoader.Build(
            [.. BaseGame.Sources(RulesRoot), conversion.Source([], Manifest(eras)), conversion.Source([], Manifest(eras, "other"))]));
        Assert.Contains("both replace", error.Message);
        error = Assert.Throws<InvalidOperationException>(() => ModLoader.Build(
            [.. BaseGame.Sources(RulesRoot), conversion.Source([], Manifest([], excludes: ["other"])),
                conversion.Source([], Manifest([], "other"))]));
        Assert.Contains("excludes", error.Message);
    }
}
