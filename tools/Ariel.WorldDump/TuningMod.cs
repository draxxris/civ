using System.Text.Json;
using System.Text.Json.Nodes;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Modding;

namespace Ariel.WorldDump;

/// <summary>A mod that exists only inside this tool's process: it overrides <c>foundation:hex_overrides</c> with the loaded
/// record plus a partial set of fields, through the same <see cref="ModRegistry{T}.Override"/> any mod uses to change
/// another mod's content. It loads after the foundation (a declared dependency), so the record it merges over is the one
/// the game would use; no content file and nothing in the game changes.</summary>
internal sealed class TuningMod(JsonObject overrides) : IMod
{
    public const string Id = "worlddump_tuning";
    private const string Target = "foundation:hex_overrides";

    /// <summary>The source to add to the game's mod list.</summary>
    public static ModSource Source(JsonObject overrides) => new()
    {
        Manifest = new ModManifest { Id = Id, Name = "World dump tuning", Dependencies = ["foundation"] },
        Instance = new TuningMod(overrides),
        Root = "",
    };

    /// <summary>Read a partial tuning object from a file. Keys are checked when the content loads.</summary>
    public static JsonObject Read(string path) =>
        JsonNode.Parse(File.ReadAllText(path), documentOptions: new JsonDocumentOptions { CommentHandling = JsonCommentHandling.Skip })
            as JsonObject ?? throw new ArgumentException($"{path}: tuning must be a JSON object such as {{ \"waterPercent\": 60 }}");

    public void Register(IModContext ctx)
    {
        var registry = ctx.Content<HexOverridesDef>();
        registry.Override(Merge(registry.Get(Target), overrides));
    }

    /// <summary>The record with the named fields replaced. A key that names no field, or a value of the wrong type, is an
    /// error (the content serializer rejects unmapped members), and so is changing the record's identity.</summary>
    internal static HexOverridesDef Merge(HexOverridesDef original, JsonObject changes)
    {
        var merged = JsonSerializer.SerializeToNode(original, ModLoader.Json)!.AsObject();
        foreach (var (key, value) in changes)
        {
            if (key.Equals(nameof(ContentDef.Id), StringComparison.OrdinalIgnoreCase)
                || key.Equals(nameof(ContentDef.Name), StringComparison.OrdinalIgnoreCase))
                throw new ArgumentException($"tuning: '{key}' is the record's identity and cannot be overridden");
            string? field = merged.Select(p => p.Key).FirstOrDefault(k => k.Equals(key, StringComparison.OrdinalIgnoreCase))
                ?? throw new ArgumentException($"tuning: '{key}' is not a field of {nameof(HexOverridesDef)}");
            merged[field] = value?.DeepClone();
        }
        try { return merged.Deserialize<HexOverridesDef>(ModLoader.Json)!; }
        catch (JsonException e) { throw new ArgumentException($"tuning: {e.Message}", e); }
    }
}
