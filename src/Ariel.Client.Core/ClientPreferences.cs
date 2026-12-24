using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;
using Ariel.Game;

namespace Ariel.Client;

/// <summary>Choices about how this computer runs the game, kept in the user's data folder. They are not game options:
/// they never enter a save, the state hash or a lobby, so peers of one networked game may differ. Most change only how
/// the game runs, looks and sounds. <see cref="MapSetup"/> is the exception in kind but not in reach: it remembers the
/// new-game screen's world choices to fill that screen in next time, and changes nothing until the player starts a
/// game with them, which then carries them in its own settings like any other choice.</summary>
public sealed record ClientPreferences
{
    /// <summary>The setup screen's label for <see cref="ParallelAiPlanning"/>.</summary>
    public const string ParallelAiPlanningLabel = "Parallel AI planning (experimental)";
    /// <summary>The setup screen's help for <see cref="ParallelAiPlanning"/>.</summary>
    public const string ParallelAiPlanningHelp =
        "Can be faster on a machine with many cores, but is usually slower. It never changes the outcome of a game. "
        + "Applies to games you start or load afterwards, on this computer only.";

    /// <summary>Whether AI players plan in speculative parallel waves. Off by default.</summary>
    public bool ParallelAiPlanning { get; init; }

    /// <summary>Whether units cross the map quickly on this computer's screen (see <see cref="MoveTimeScale"/>). Off by
    /// default; it only paces what is drawn.</summary>
    public bool FastTravel { get; init; }

    /// <summary>How long a unit's movement takes on screen, as a multiple of the drawn base step times: twice as long,
    /// or 0.9 times with <see cref="FastTravel"/>.</summary>
    [JsonIgnore]
    public float MoveTimeScale => FastTravel ? 0.9f : 2f;

    /// <summary>Volumes, as percentages: of everything, then of music, game sounds and interface clicks.</summary>
    public int MasterVolume { get; init; } = 80;
    public int MusicVolume { get; init; } = 60;
    public int EffectsVolume { get; init; } = 80;
    public int InterfaceVolume { get; init; } = 60;

    /// <summary>How the map is drawn on this computer.</summary>
    public GraphicsPreferences Graphics { get; init; } = new();

    /// <summary>The world generation choices the setup screens start from: the last map generator and each
    /// generator's last option values.</summary>
    public MapSetupPreferences MapSetup { get; init; } = new();

    /// <summary>What the minimap shows.</summary>
    public MinimapOptions Minimap { get; init; } = new();

    private static readonly JsonSerializerOptions Json = new() { WriteIndented = true, Converters = { new JsonStringEnumConverter() } };

    /// <summary>The wave width this preference asks of a simulation: one (strictly in turn) when off.</summary>
    [JsonIgnore]
    public int AiWaveLimit => Simulation.AiWaveLimitFor(ParallelAiPlanning, Environment.ProcessorCount);

    /// <summary>The saved preferences. A missing or unreadable file gives the defaults, and a value that cannot be read
    /// (one an older or newer client wrote, or a typo) gives that one value's default and keeps the rest: unlike the mod
    /// profile, nothing here can grant anything, and a preference must never keep the game from starting.</summary>
    public static ClientPreferences Load(string path)
    {
        try { return Parse(File.ReadAllText(path)); }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException) { return new(); }
    }

    /// <summary>Preferences from JSON text, one value at a time (see <see cref="Load"/>); unknown names are ignored.</summary>
    public static ClientPreferences Parse(string text)
    {
        JsonObject? saved;
        try { saved = JsonNode.Parse(text) as JsonObject; }
        catch (JsonException) { return new(); }
        if (saved is null) return new();
        var merged = (JsonObject)JsonSerializer.SerializeToNode(new ClientPreferences(), Json)!;
        foreach (var (name, value) in saved)
        {
            // A section (Graphics, MapSetup, Minimap) is taken value by value too, so one bad setting there keeps its neighbours.
            if (value is JsonObject section && merged[name] is JsonObject defaults)
                foreach (var (inner, innerValue) in section) TryTake(merged, defaults, inner, innerValue);
            else TryTake(merged, merged, name, value);
        }
        return merged.Deserialize<ClientPreferences>(Json) ?? new();
    }

    /// <summary>Put one saved value into <paramref name="into"/>, a part of <paramref name="whole"/>, and take it back out
    /// when the whole no longer reads.</summary>
    private static void TryTake(JsonObject whole, JsonObject into, string name, JsonNode? value)
    {
        if (!into.ContainsKey(name)) return;
        var previous = into[name]?.DeepClone();
        into[name] = value?.DeepClone();
        try { if (whole.Deserialize<ClientPreferences>(Json) is not null) return; }
        catch (JsonException) { }
        catch (InvalidOperationException) { }
        into[name] = previous;
    }

    public void Save(string path)
    {
        var fullPath = Path.GetFullPath(path);
        Directory.CreateDirectory(Path.GetDirectoryName(fullPath)!);
        var temporary = fullPath + ".tmp";
        try
        {
            File.WriteAllText(temporary, JsonSerializer.Serialize(this, Json));
            File.Move(temporary, fullPath, overwrite: true);
        }
        finally { if (File.Exists(temporary)) File.Delete(temporary); }
    }
}

/// <summary>How the map is drawn on this computer (<see cref="ClientPreferences.Graphics"/>). The defaults are the look
/// the game is tuned and captured with.</summary>
public sealed record GraphicsPreferences
{
    /// <summary>The sun's shadows: none, one coarser shadow map, or the full two-split map.</summary>
    public ShadowQuality Shadows { get; init; } = ShadowQuality.High;
    /// <summary>How many trees and other props stand on the map.</summary>
    public SceneryDensity Scenery { get; init; } = SceneryDensity.Medium;
    /// <summary>Fog and storm clouds drawn over features, and crater smoke.</summary>
    public bool Haze { get; init; } = true;
    /// <summary>The soft glow of bright highlights.</summary>
    public bool Glow { get; init; } = true;
    /// <summary>The 3D view's resolution, as a percentage of the window's; below 100 it is upscaled.</summary>
    public int RenderScale { get; init; } = 100;
    public AntiAliasing AntiAliasing { get; init; } = AntiAliasing.Off;
    public WindowMode Window { get; init; } = WindowMode.Windowed;
    public bool VSync { get; init; } = true;

    /// <summary>The render scales offered, in percent.</summary>
    public static IReadOnlyList<int> RenderScales { get; } = [50, 67, 75, 85, 100];
}

public enum ShadowQuality { Off, Low, High }
public enum SceneryDensity { Low, Medium, High }
public enum AntiAliasing { Off, Fxaa, Msaa2, Msaa4 }
public enum WindowMode { Windowed, Fullscreen }
