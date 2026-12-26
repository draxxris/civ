using System.Text.Json;
using Godot;

namespace Ariel.Client;

/// <summary>Command-line switches for automated captures and tuning (after <c>--</c> on the Godot command line).
/// The reference with examples is in src/Ariel.Godot/README.md; keep the two in step.
/// <code>
/// --screenshot [path|name]   save one capture (a bare name goes to --out-dir)
/// --screenshots              the built-in stage tour into docs/screenshots (interface stages under gui/, or --out-dir)
/// --anim file.json           play the file's scripted moves and battles, then quit (with --scenario and --write-movie, a clip)
/// --inspect                  start straight into the game and stay open for the camera, with every other switch applied
///                            (a --stage other than setup or lobby without a capture implies it)
/// --shots tools/shots/poses/poses.json   several captures from one launch: [{name, focus, focusTile, pitch, yaw, distance, terrainDebug, wireframe}]
/// --out-dir dir              where captures and stats go (default docs/screenshots, which holds the committed images;
///                            interface stages go to its gui subfolder)
/// --stage name               setup|map|city|civics|research|path|world|terrain|rivers|peak|wrap, or a base dialog
///                            (conquest|pedia|techtree|load|menu|settings), or a mod's screen (religion, diplomacy)
/// --open-screen id           open a screen a mod registers, by id (espionage:screen) or by the id of a mod with one
///                            screen (espionage); rivals are met first so a screen about them has content
/// --press id[,id...]         then press these controls of the open screen by element id, in order (rival:1); with
///                            --stage civics, propose these civics by id
/// --overlays a[,b...]      turn on exactly these map overlays: yields, grid, borders (as the checkboxes under the map)
/// --minimap a[,b...]        show exactly these: terrain|political|diplomacy, cities, military, civilian, borders,
///                            routes, resource=id
/// --minimap-large            open the large minimap; --minimap-resources opens its resource list
/// --focus kind               hills|forest|jungle|road|peak|river|city: centre on the best patch of that kind
/// --focus-tile col,row       centre on a tile
/// --pitch deg --yaw deg --distance n   camera pose (yaw 0 looks north; pitch 62 and distance 18 are the defaults)
/// --clean                    no HUD, tooltips, hover, path preview, units, cities or labels
/// --scenario file.json       overwrite the generated map with a hand-made scene (see DebugScenario)
/// --dump-scenario file.json  write the map as a scene file once it is ready (see DebugScenario.Write), e.g. to draw a
///                            generated world with mise run shot:map
/// --tuning Name=v,Name=v     override TerrainTuning values; --tuning-file file.json does the same from {"Name": v}
/// --scatter-density-scale f  multiply forest/jungle scatter density
/// --scatter-keep tree=f,other=f   fraction of tree and other props drawn after thinning
/// --terrain-debug mode       0/normal, 1/weights, 2/hidden, 4/relief, 5/bands (height contours), 6/slope, 7/lattice (= --wireframe)
/// --wireframe                draw the terrain mesh lattice (the compatibility renderer has no wireframe mode)
/// --stats                    print and save props, triangles and height statistics next to each capture
/// --world size --map-generator id|short-id|name --seed n --opponents n --reveal --zoom d --frames n --fps-probe
/// --setup-tab map            a setup capture opens the Map tab (with --map-generator, on that generator's settings)
/// --pose-frames n            frames each --shots pose after the first waits before its capture (default 1): the world is
///                            built and its shaders compiled by the first, and the camera jumps straight to each pose
/// </code></summary>
internal sealed record DebugOptions
{
    public string? ScreenshotPath { get; private init; }
    public string Stage { get; private init; } = "setup";
    public int Frames { get; private init; } = 60;
    public int PoseFrames { get; private init; } = 1;
    public int Turns { get; private init; }
    public string World { get; private init; } = "";
    public string MapGenerator { get; private init; } = "";
    /// <summary>The setup screen's tab a setup capture opens: "map", or empty for the first (leader) tab.</summary>
    public string SetupTab { get; private init; } = "";
    public int Opponents { get; private init; } = 3;
    public ulong Seed { get; private init; } = 1;
    public bool Reveal { get; private init; }
    public float Zoom { get; private init; }
    public int TerrainDebug { get; private init; }
    public bool FpsProbe { get; private init; }
    /// <summary>"host" or "join": play one side of a two-process multiplayer smoke check (see DebugMultiplayer).</summary>
    public string? Multiplayer { get; private init; }
    public int MultiplayerPort { get; private init; } = MultiplayerScreen.DefaultPort;
    /// <summary>Start the game and stay open: no capture, so the run is a live window to inspect with the camera.</summary>
    public bool Inspect { get; private init; }
    public string? OutDir { get; private init; }
    public string? ShotsFile { get; private init; }
    public string? Focus { get; private init; }
    public (int Col, int Row)? FocusTile { get; private init; }
    public float? Pitch { get; private init; }
    public float? Yaw { get; private init; }
    public float? Distance { get; private init; }
    public bool Clean { get; private init; }
    public string? ScenarioFile { get; private init; }
    public string? DumpScenarioFile { get; private init; }
    /// <summary>Play this file's scripted moves and battles over the scene, then quit (see <see cref="DebugAnimation"/>).</summary>
    public string? AnimationFile { get; private init; }
    /// <summary>Save the game here once it has launched, before any <see cref="LoadSaveFile"/>.</summary>
    public string? SaveToFile { get; private init; }
    /// <summary>Load this save once the game has launched, as the Load screen would.</summary>
    public string? LoadSaveFile { get; private init; }
    public bool Wireframe { get; private init; }
    public bool Stats { get; private init; }
    /// <summary>A registered mod screen to open once the game has launched (see <see cref="ScreenHost"/>).</summary>
    public string? OpenScreen { get; private init; }
    /// <summary>Element ids of the open screen's controls to press, in order, once it is open.</summary>
    public IReadOnlyList<string> Press { get; private init; } = [];
    /// <summary>The map overlays to show (yields, grid, borders), or null to keep the player's own.</summary>
    public MapOverlays? Overlays { get; private init; }
    /// <summary>What the minimap shows (see <see cref="MinimapOptions.Parse"/>), or null for the defaults.</summary>
    public MinimapOptions? Minimap { get; private init; }
    /// <summary>Open the large minimap, or its resource list.</summary>
    public bool MinimapLarge { get; private init; }
    public bool MinimapResources { get; private init; }
    public IReadOnlyDictionary<string, double> Tuning { get; private init; } = new Dictionary<string, double>();
    public double ScatterDensityScale { get; private init; } = 1;
    public double? TreeKeep { get; private init; }
    public double? OtherKeep { get; private init; }

    /// <summary>A scene option that implies a custom capture: reveal the whole map and open on the map, not the setup screen.</summary>
    public bool CustomScene => Focus != null || FocusTile != null || ShotsFile != null || ScenarioFile != null;

    /// <summary>Whether the run drives itself: a capture, an FPS probe, a live inspection window, a hand-made scene or a
    /// multiplayer smoke check, none of which can answer a mod prompt or a setup screen. Anything else opens both, as a
    /// player sees it.</summary>
    public bool Unattended => ScreenshotPath != null || FpsProbe || Inspect || ScenarioFile != null || Multiplayer != null;

    /// <summary>What these switches ask the launch for (see <see cref="LaunchPlan"/>).</summary>
    public LaunchRequest Launch(bool headless, bool skipModManager) =>
        new(headless, skipModManager, Unattended, Capture: ScreenshotPath != null, Stage, Multiplayer: Multiplayer != null);

    public static readonly string[] TerrainDebugNames = ["normal", "weights", "hidden", "", "relief", "bands", "slope", "lattice", "cavity"];

    public static DebugOptions Parse(string[] args)
    {
        string? Raw(string name) { int i = Array.IndexOf(args, name); return i >= 0 && i + 1 < args.Length ? args[i + 1] : null; }
        string Value(string name, string fallback) => Raw(name) ?? fallback;
        float? Float(string name) => Raw(name) is { } v ? float.Parse(v, System.Globalization.CultureInfo.InvariantCulture) : null;
        var tuning = new Dictionary<string, double>(StringComparer.OrdinalIgnoreCase);
        if (Raw("--tuning-file") is { } file)
            foreach (var (k, v) in JsonSerializer.Deserialize<Dictionary<string, double>>(System.IO.File.ReadAllText(file)) ?? new()) tuning[k] = v;
        foreach (var (k, v) in Pairs(Raw("--tuning"))) tuning[k] = v;
        var keep = Pairs(Raw("--scatter-keep")).ToDictionary(p => p.Key, p => p.Value, StringComparer.OrdinalIgnoreCase);
        var options = new DebugOptions
        {
            ScreenshotPath = Value("--screenshot", ""), Stage = Raw("--stage") ?? "setup", Frames = int.Parse(Value("--frames", "60")),
            PoseFrames = int.Parse(Value("--pose-frames", "1")),
            Turns = int.Parse(Value("--turns", "0")), World = Value("--world", ""), MapGenerator = Value("--map-generator", ""),
            SetupTab = Value("--setup-tab", ""),
            Opponents = int.Parse(Value("--opponents", "3")),
            Seed = ulong.Parse(Value("--seed", "1")), Reveal = args.Contains("--reveal"), Zoom = float.Parse(Value("--zoom", "0")),
            TerrainDebug = ParseTerrainDebug(Value("--terrain-debug", "0")), FpsProbe = args.Contains("--fps-probe"),
            Inspect = args.Contains("--inspect"),
            Multiplayer = Raw("--mp"), MultiplayerPort = int.Parse(Value("--mp-port", MultiplayerScreen.DefaultPort.ToString())),
            OutDir = Raw("--out-dir"), ShotsFile = Raw("--shots"), Focus = Raw("--focus"),
            FocusTile = Raw("--focus-tile") is { } t && t.Split(',') is [var c, var r] ? (int.Parse(c), int.Parse(r)) : null,
            Pitch = Float("--pitch"), Yaw = Float("--yaw"), Distance = Float("--distance"), Clean = args.Contains("--clean"),
            ScenarioFile = Raw("--scenario"), AnimationFile = Raw("--anim"), DumpScenarioFile = Raw("--dump-scenario"),
            SaveToFile = Raw("--save-to"), LoadSaveFile = Raw("--load-save"), Wireframe = args.Contains("--wireframe"), Stats = args.Contains("--stats"), Tuning = tuning,
            OpenScreen = Raw("--open-screen"),
            Press = Raw("--press")?.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries) ?? [],
            Overlays = Raw("--overlays") is { } overlays ? ParseOverlays(overlays) : null,
            Minimap = Raw("--minimap") is { } minimap ? MinimapOptions.Parse(minimap) : null,
            MinimapLarge = args.Contains("--minimap-large"), MinimapResources = args.Contains("--minimap-resources"),
            ScatterDensityScale = Float("--scatter-density-scale") ?? 1,
            TreeKeep = keep.TryGetValue("tree", out var tk) ? tk : null, OtherKeep = keep.TryGetValue("other", out var ok) ? ok : null,
        };
        return options.Normalized(Raw("--stage") == null);
    }

    public static int ParseTerrainDebug(string value)
    {
        if (int.TryParse(value, out int n)) return n;
        int i = Array.FindIndex(TerrainDebugNames, name => name.Equals(value, StringComparison.OrdinalIgnoreCase));
        return i >= 0 ? i : throw new ArgumentException($"Unknown terrain debug '{value}'.");
    }

    private static MapOverlays ParseOverlays(string list)
    {
        var names = list.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Select(n => n.ToLowerInvariant()).ToHashSet();
        if (names.Except(["yields", "grid", "borders"]).FirstOrDefault() is { } unknown)
            throw new ArgumentException($"Unknown map overlay '{unknown}'; expected yields, grid or borders.");
        return new(Yields: names.Contains("yields"), Grid: names.Contains("grid"), CulturalBorders: names.Contains("borders"));
    }

    private static IEnumerable<KeyValuePair<string, double>> Pairs(string? list)
    {
        if (string.IsNullOrWhiteSpace(list)) yield break;
        foreach (var part in list.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            var kv = part.Split('=', 2);
            if (kv.Length != 2) throw new ArgumentException($"Expected Name=value, got '{part}'.");
            yield return new(kv[0], double.Parse(kv[1], System.Globalization.CultureInfo.InvariantCulture));
        }
    }

    /// <summary>Stages whose capture shows an interface screen. The committed images live in the <c>gui</c> subfolder.</summary>
    private static readonly HashSet<string> GuiStages = ["setup", "lobby", "map", "city", "civics", "research", "conquest", "corporations", "diplomacy", "espionage", "events"];

    /// <summary>The PNG path for a capture name: in <see cref="OutDir"/> when given, else the committed screenshots folder.</summary>
    public string PathFor(string name) => OutDir != null ? System.IO.Path.Combine(OutDir, name + ".png")
        : ProjectSettings.GlobalizePath($"res://../../docs/screenshots/{(GuiStages.Contains(name) ? "gui/" : "")}{name}.png");

    public DebugOptions ForScreenshot(string stage) => this with
    {
        ScreenshotPath = PathFor(stage),
        Stage = stage, Frames = 90, Turns = stage == "city" ? 3 : 0,
        Reveal = stage is "world" or "path" or "terrain" or "rivers",
        Zoom = stage == "map" ? -10 : stage == "world" ? 18 : stage == "terrain" ? -7 : stage == "rivers" ? -8 : 0,
    };

    private DebugOptions Normalized(bool defaultStage)
    {
        var o = this;
        // A bare name goes to --out-dir; a relative or absolute path is used as given.
        if (o.ScreenshotPath is { Length: > 0 } p && o.OutDir != null && !p.Contains('/') && !p.Contains('\\'))
            o = o with { ScreenshotPath = PathFor(System.IO.Path.GetFileNameWithoutExtension(p)) };
        if (o.ScreenshotPath is { Length: 0 }) o = o with { ScreenshotPath = null };
        // --shots alone is a capture run; the per-shot names decide the files.
        if (o.ShotsFile != null && o.ScreenshotPath == null) o = o with { ScreenshotPath = PathFor("shot") };
        // A custom scene opens on the revealed map rather than the setup screen.
        if (o.CustomScene && defaultStage && o.Unattended) o = o with { Stage = "map", Reveal = true };
        if (o.CustomScene && o.Frames == 60) o = o with { Frames = 30 };
        // A stage in the game (`--stage map`) names what to start as plainly as --inspect does, so it opens there and
        // stays open; the setup and lobby stages are screens a player reaches anyway.
        if (!defaultStage && !o.Unattended && o.Stage is not ("setup" or "lobby")) o = o with { Inspect = true };
        return o;
    }
}
