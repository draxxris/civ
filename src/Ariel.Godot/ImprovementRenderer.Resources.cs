using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>
/// How an improvement's model and the resource on its tile are drawn together. The improvement's scene extra
/// <c>centreRoom</c> is the radius it leaves free round the tile centre for any resource, <c>faceDownhill</c> (a model
/// that lies to one side of its tile) leaves it only the back corners, and <c>resources</c> names the
/// resources it treats in a way of its own, by content id, each with any of:
/// <c>"hidden": true</c> (not drawn), <c>"room": r</c> (it stays on the centre, as large as r),
/// <c>"ring": r</c> (its standing parts are pushed out of a circle of radius r) and <c>"without": "tar,bubbles"</c> (effects left out).
/// What each means is <see cref="ResourceStance"/>.
/// The scene extra <c>beside</c> lists by content id the parts that stand only on a tile with that resource, and under
/// <c>""</c> those for every other (<c>{"": "rock_grey", "&lt;id&gt;": "rock_white"}</c>, <see cref="ResourceParts"/>).
/// </summary>
internal sealed partial class ImprovementRenderer
{
    /// <summary>What an improvement (null for none) makes of a resource on its tile.</summary>
    public ResourceStance StanceOf(string? improvement, string bonus) =>
        improvement == null ? ResourceStance.Usual : (ModelOf(improvement)?.Resources ?? ResourceStances.None).To(bonus);

    private static ResourceStances StancesOf(GltfState state)
    {
        var usual = ResourceStance.Usual with
        {
            Room = ExtraOf(state, "centreRoom")?.AsDouble() ?? 0, Behind = ExtraOf(state, "faceDownhill")?.AsBool() == true,
        };
        var named = new Dictionary<string, ResourceStance>(StringComparer.Ordinal);
        if (ExtraOf(state, "resources") is { } listed)
            foreach (var (bonus, entry) in listed.AsGodotDictionary())
                named[bonus.AsString()] = StanceFrom(entry.AsGodotDictionary());
        return new ResourceStances(usual, named);
    }

    private static ResourceParts BesideOf(GltfState state, List<string> pieceNames)
    {
        if (ExtraOf(state, "beside") is not { } listed) return ResourceParts.None;
        return new ResourceParts(listed.AsGodotDictionary().ToDictionary(entry => entry.Key.AsString(),
            entry => PartsListed(entry.Value.AsString(), "beside", pieceNames).Select(name => pieceNames.IndexOf(name))));
    }

    private static ResourceStance StanceFrom(Godot.Collections.Dictionary entry)
    {
        double Number(string key) => entry.TryGetValue(key, out var value) ? value.AsDouble() : 0;
        var without = (entry.TryGetValue("without", out var kinds) ? kinds.AsString() : "")
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        foreach (string kind in without)
            if (!Enum.TryParse<EffectKind>(kind, ignoreCase: true, out _)) throw new InvalidOperationException($"Unknown effect {kind}");
        return new ResourceStance
        {
            Hidden = entry.TryGetValue("hidden", out var hidden) && hidden.AsBool(), Room = Number("room"), Ring = Number("ring"), Fixed = true,
            Without = without.ToHashSet(StringComparer.OrdinalIgnoreCase),
        };
    }

    /// <summary>A part's place once the improvement has pushed it out (<see cref="ResourceStance.Ring"/>); null when that is on the
    /// beach, where a part of the sea has no place.</summary>
    private Vector3? PushedOut(ImprovementSite site, int index, Vector3 at)
    {
        var half = PartGround(site.Id, ModelOf(site.Id)!)[index].Half;
        var (x, z) = site.Stance.PushOut(at.X - site.Centre.X, at.Z - site.Centre.Z, Math.Max(half.X, half.Y) * site.Scale);
        var pushed = new Vector3(site.Centre.X + (float)x, at.Y, site.Centre.Z + (float)z);
        return IsAtSea(site) && ground(pushed.X, pushed.Z) > SeaLevel ? null : pushed;
    }
}
