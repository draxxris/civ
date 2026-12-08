namespace Ariel.Client.Audio;

/// <summary>Finds the files behind sounds and music themes. Missing files are not an error: the sound is silent.
/// Answers, misses included, are kept, so each is looked up on disk once.
/// <list type="bullet">
/// <item>A module's cue <c>module:path</c> is the file <c>&lt;module root&gt;/art/sounds/&lt;path&gt;.ogg</c> (or .wav,
/// .mp3), or, for variations, every audio file in the folder <c>&lt;module root&gt;/art/sounds/&lt;path&gt;/</c>; one is
/// picked at random each time.</item>
/// <item>A module's theme <c>module:name</c> (an era's id) is every audio file in
/// <c>&lt;module root&gt;/art/music/&lt;name&gt;/</c>.</item>
/// <item>The client's own sounds and themes (<see cref="ClientSounds"/>) follow the same rules under its sound folder:
/// <c>&lt;client&gt;/&lt;path&gt;</c> and <c>&lt;client&gt;/music/&lt;name&gt;/</c>.</item>
/// </list></summary>
public sealed class AudioLibrary(string? clientRoot, IReadOnlyDictionary<string, string> moduleRoots)
{
    /// <summary>Audio file extensions the client loads, in order of preference when one name has several.</summary>
    public static readonly IReadOnlyList<string> Extensions = [".ogg", ".wav", ".mp3"];

    private readonly Dictionary<string, IReadOnlyList<string>> _sounds = new(StringComparer.Ordinal);
    private readonly Dictionary<string, IReadOnlyList<string>> _music = new(StringComparer.Ordinal);
    private readonly Dictionary<string, IReadOnlyList<string>> _interface = new(StringComparer.Ordinal);
    private readonly Dictionary<string, IReadOnlyList<string>> _clientMusic = new(StringComparer.Ordinal);
    private readonly Dictionary<(string Type, string? Combat, UnitSound Sound), IReadOnlyList<string>> _units = new();

    /// <summary>The files a module's cue may play, sorted; empty when it has none.</summary>
    public IReadOnlyList<string> Sounds(string cue) => Kept(_sounds, cue, () =>
        ModulePath(cue) is { } at ? Variants(Path.Combine(at.Root, "art", "sounds", at.Path)) : []);

    /// <summary>The tracks of a module's music theme, sorted; empty when it has none.</summary>
    public IReadOnlyList<string> Music(string theme) => Kept(_music, theme, () =>
        ModulePath(theme) is { } at ? Folder(Path.Combine(at.Root, "art", "music", at.Path)) : []);

    /// <summary>The files of one of the client's own sounds.</summary>
    public IReadOnlyList<string> Interface(string path) => Kept(_interface, path, () =>
        clientRoot is not null && Relative(path) is { } relative ? Variants(Path.Combine(clientRoot, relative)) : []);

    /// <summary>The tracks of one of the client's own music themes.</summary>
    public IReadOnlyList<string> ClientMusic(string theme) => Kept(_clientMusic, theme, () =>
        clientRoot is not null && Relative(theme) is { } relative ? Folder(Path.Combine(clientRoot, "music", relative)) : []);

    /// <summary>The files for a unit's sound: the unit type's own (<c>art/sounds/&lt;unit&gt;/&lt;sound&gt;</c> in the unit's
    /// module), else its combat type's, else the client's generic one (<see cref="ClientSounds.Units"/>).</summary>
    public IReadOnlyList<string> Unit(string type, string? combatType, UnitSound sound)
    {
        var key = (type, combatType, sound);
        if (_units.TryGetValue(key, out var cached)) return cached;
        string name = ClientSounds.FileName(sound);
        var files = Sounds(type + "/" + name);
        if (files.Count == 0 && combatType is not null) files = Sounds(combatType + "/" + name);
        if (files.Count == 0) files = Interface(ClientSounds.Units + "/" + name);
        return _units[key] = files;
    }

    private static IReadOnlyList<string> Kept(Dictionary<string, IReadOnlyList<string>> kept, string key, Func<IReadOnlyList<string>> find)
    {
        if (kept.TryGetValue(key, out var cached)) return cached;
        return kept[key] = find();
    }

    /// <summary>The module root and relative path an id names, or null for an id without a known module.</summary>
    private (string Root, string Path)? ModulePath(string id)
    {
        int colon = id.IndexOf(':');
        if (colon <= 0 || !moduleRoots.TryGetValue(id[..colon], out var root)) return null;
        return Relative(id[(colon + 1)..]) is { } path ? (root, path) : null;
    }

    /// <summary>A slash-separated path as a relative file path, or null for one that is empty or would leave its folder.</summary>
    private static string? Relative(string path) =>
        path.Length == 0 || path.Split('/').Any(part => part is "" or "." or "..") ? null : path.Replace('/', System.IO.Path.DirectorySeparatorChar);

    /// <summary>A sound's one file, or the files of its variations folder.</summary>
    private static IReadOnlyList<string> Variants(string path)
    {
        foreach (var extension in Extensions)
            if (File.Exists(path + extension)) return [path + extension];
        return Folder(path);
    }

    private static IReadOnlyList<string> Folder(string path)
    {
        if (!Directory.Exists(path)) return [];
        return Directory.EnumerateFiles(path)
            .Where(f => Extensions.Contains(System.IO.Path.GetExtension(f).ToLowerInvariant()))
            .Order(StringComparer.Ordinal).ToArray();
    }
}
