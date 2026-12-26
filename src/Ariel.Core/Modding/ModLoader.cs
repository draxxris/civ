using System.Reflection;
using System.Runtime.Loader;
using System.Text.Json;
using Ariel.Content;

namespace Ariel.Modding;

/// <summary>A mod instance, manifest and sidecar root ready for registration.</summary>
public sealed class ModSource
{
    /// <summary>Mod identity, version and dependencies.</summary>
    public required ModManifest Manifest { get; init; }
    /// <summary>Registration entry point.</summary>
    public required IMod Instance { get; init; }
    /// <summary>Sidecar root directory.</summary>
    public required string Root { get; init; }
}

/// <summary>Deterministic dependency ordering, isolated assembly loading and registry freezing.</summary>
public static class ModLoader
{
    /// <summary>Shared sidecar/command JSON conventions; requirement converters are attached to their types.</summary>
    public static readonly JsonSerializerOptions Json = new()
    {
        PropertyNameCaseInsensitive = true, ReadCommentHandling = JsonCommentHandling.Skip,
        UnmappedMemberHandling = System.Text.Json.Serialization.JsonUnmappedMemberHandling.Disallow
    };

    private static readonly List<Assembly> Shared = [typeof(ModLoader).Assembly];

    // A host whose default context lacks the shared mod API (Godot loads the host into its own context) still lets
    // default-context lookups reach the host's copies and the published mod APIs.
    static ModLoader() => AssemblyLoadContext.Default.Resolving += (_, name) => ResolveShared(name);

    /// <summary>Make a host assembly part of the mod API: a mod that references it binds to the host's copy instead of
    /// loading its own, so both sides share one set of types. <c>Ariel.Core</c> is always shared.</summary>
    public static void Share(Assembly assembly)
    {
        lock (Shared) if (!Shared.Contains(assembly)) Shared.Add(assembly);
    }

    /// <summary>The host's copy of a shared assembly or the process's copy of a published mod API
    /// (<see cref="ModApis"/>), or null when <paramref name="name"/> is not part of the mod API.</summary>
    public static Assembly? ResolveShared(AssemblyName name)
    {
        lock (Shared) if (Shared.Find(a => a.GetName().Name == name.Name) is { } shared) return shared;
        return ModApis.Find(name);
    }

    /// <summary>The host's copy of a library that a mod or mod API references and does not carry, such as
    /// System.Text.Json. An exported Godot build loads the host and its libraries into a context of its own, while the
    /// default context loads second copies of the framework's: a type from one is not the type from the other, so a mod
    /// bound to the default copy cannot use a host member that names it. Null leaves the name to the default context,
    /// which is where the host itself is everywhere else.</summary>
    internal static Assembly? HostCopy(AssemblyName name)
    {
        var host = AssemblyLoadContext.GetLoadContext(typeof(ModLoader).Assembly);
        if (host is null || host == AssemblyLoadContext.Default) return null;
        try { return host.LoadFromAssemblyName(name); }
        catch (FileNotFoundException) { return null; }
    }

    /// <summary>Load a mod folder: <c>mod.json</c> + the DLL it names + optional sidecar data.</summary>
    public static ModSource FromDirectory(string dir) => FromDirectory(dir, ReadManifest(dir));

    /// <summary>Load several mod folders. Every API they publish is shared before any of their code loads, so a
    /// provider's copy of its API wins over the copies its consumers carry.</summary>
    public static IReadOnlyList<ModSource> FromDirectories(IEnumerable<string> dirs) =>
        FromDirectories(dirs.Select(dir => (dir, ReadManifest(dir))).ToArray());

    /// <inheritdoc cref="FromDirectories(IEnumerable{string})"/>
    public static IReadOnlyList<ModSource> FromDirectories(IReadOnlyList<(string Dir, ModManifest Manifest)> mods)
    {
        foreach (var (dir, manifest) in mods)
            if (manifest.Api.Length > 0) ModApis.Publish(dir, manifest);
        return mods.Select(m => FromDirectory(m.Dir, m.Manifest)).ToArray();
    }

    /// <summary>Load using a manifest already read and validated by the host, without reading it again.</summary>
    public static ModSource FromDirectory(string dir, ModManifest manifest)
    {
        using var trace = StartupTrace.Phase($"mod load {Path.GetFileName(dir)}");
        if (manifest.Api.Length > 0) ModApis.Publish(dir, manifest);
        var alc = new ModLoadContext(Path.Combine(dir, manifest.Assembly));
        var asm = alc.LoadFromAssemblyPath(Path.GetFullPath(Path.Combine(dir, manifest.Assembly)));
        return FromAssembly(manifest, asm, dir);
    }

    /// <summary>Read and parse <c>mod.json</c> in a mod or base module folder.</summary>
    public static ModManifest ReadManifest(string root) =>
        JsonSerializer.Deserialize<ModManifest>(File.ReadAllText(Path.Combine(root, "mod.json")), Json)
        ?? throw new InvalidDataException($"{root}/mod.json is empty");

    /// <summary>Use a host-loaded mod assembly with its actual sidecar manifest, including its version.</summary>
    public static ModSource FromAssembly(Assembly assembly, string root) => FromAssembly(ReadManifest(root), assembly, root);

    /// <summary>Use an already-loaded assembly (tests, or a mod compiled into the host).</summary>
    public static ModSource FromAssembly(ModManifest manifest, Assembly assembly, string root)
    {
        var types = assembly.GetExportedTypes().Where(t => !t.IsAbstract && typeof(IMod).IsAssignableFrom(t)).ToList();
        if (types.Count != 1)
            throw new InvalidOperationException($"Mod '{manifest.Id}' must expose exactly one public IMod, found {types.Count}");
        return new ModSource { Manifest = manifest, Instance = (IMod)Activator.CreateInstance(types[0])!, Root = root };
    }

    /// <summary>Order by dependencies, run every mod's Register, freeze. The base game goes through exactly this path too.</summary>
    public static ContentDb Build(IEnumerable<ModSource> mods)
    {
        using var trace = StartupTrace.Phase("content build");
        var ordered = Sort(mods.ToList());
        var replacements = new CatalogReplacements(ordered.Select(m => m.Manifest).ToArray());
        var data = PreparedModData.Prepare(ordered, replacements);
        var loaded = ordered.Select(m => m.Manifest.Id).ToHashSet(StringComparer.Ordinal);
        var db = new ContentDb { Replacements = replacements };
        db.CommandTypes.Register(new CommandTypeDef("core:end_turn", typeof(Game.EndTurnCommand)), "core");
        db.CommandTypes.Register(new CommandTypeDef("core:set_player_control", typeof(Game.SetPlayerControlCommand)), "core");
        for (int i = 0; i < ordered.Count; i++)
        {
            var mod = ordered[i];
            using var registration = StartupTrace.Phase($"mod register {mod.Manifest.Id}");
            data[i].ThrowInventoryError();
            var ctx = new ModContext(mod.Manifest.Id, data[i], db, loaded);
            mod.Instance.Register(ctx);
        }
        replacements.CheckAllFound();
        db.DropOrphanedAttachments();
        db.LoadedMods = ordered.Select(m => m.Manifest.Id).ToList();
        db.Mods = ordered.Select(m => new LoadedMod(m.Manifest.Id, m.Manifest.Version)).ToList();
        db.ValidateReferences(ordered.Select(m => m.Manifest));
        db.Freeze();
        return db;
    }

    private static List<ModSource> Sort(List<ModSource> mods)
    {
        var pending = new SortedDictionary<string, ModSource>(StringComparer.Ordinal);
        foreach (var mod in mods)
            if (!pending.TryAdd(mod.Manifest.Id, mod)) throw new InvalidOperationException($"Duplicate mod id '{mod.Manifest.Id}'");
        foreach (var mod in pending.Values)
foreach (var dependency in mod.Manifest.Dependencies.Concat(mod.Manifest.References))
                if (!pending.ContainsKey(dependency))
                    throw new InvalidOperationException($"Mod '{mod.Manifest.Id}' requires missing mod '{dependency}' (dependency or content reference)");

        var result = new List<ModSource>();
        var loaded = new HashSet<string>(StringComparer.Ordinal);
        while (pending.Count > 0)
        {
            // Choose the smallest eligible id, independent of input and dependency declaration order.
            var next = pending.Values.FirstOrDefault(m => m.Manifest.Dependencies.All(loaded.Contains));
            if (next == null) throw new InvalidOperationException($"Mod dependency cycle among: {string.Join(", ", pending.Keys)}");
            pending.Remove(next.Manifest.Id);
            loaded.Add(next.Manifest.Id);
            result.Add(next);
        }
        return result;
    }

    /// <summary>Each mod gets its own load context, but the shared mod API always resolves to the host's copy, and
    /// every mod API assembly to its one copy in the process (<see cref="ModApis"/>). Anything else the mod carries is
    /// private to it.</summary>
    private sealed class ModLoadContext : AssemblyLoadContext
    {
        private readonly AssemblyDependencyResolver _resolver;
        public ModLoadContext(string path) : base(Path.GetFileNameWithoutExtension(path), isCollectible: false)
            => _resolver = new AssemblyDependencyResolver(Path.GetFullPath(path));

        protected override Assembly? Load(AssemblyName name)
        {
            if (ResolveShared(name) is { } shared) return shared;
            var p = _resolver.ResolveAssemblyToPath(name);
            if (p == null) return HostCopy(name);
            return ModApis.Resolve(name, p) ?? LoadFromAssemblyPath(p);
        }
    }
}

internal sealed class DirectoryModData(string root) : IModData
{
    private string Full(string path) => Path.Combine(root, path);
    public bool Exists(string path) => File.Exists(Full(path));
    public string ReadText(string path) => File.ReadAllText(Full(path));
    public T ReadJson<T>(string path) =>
        JsonSerializer.Deserialize<T>(ReadText(path), ModLoader.Json) ?? throw new InvalidDataException($"{path} is empty");
}

internal sealed class ModContext : IModContext
{
    private readonly ContentDb _db;
    private readonly IReadOnlySet<string> _loaded;
    public ModRegistry<T> Content<T>() where T : ContentDef =>
        new(_db.Get<T>(), ModId, _db.Replacements.Take(ModId, typeof(T)));
    public void RegisterService<T>(string name, T service) where T : class => _db.Services.Register($"{ModId}:{name}", service, ModId);
    public void RegisterStateComponent<T>(string name) where T : class => _db.StateComponents.Register<T>($"{ModId}:{name}", ModId);
    public void RegisterStateDomain(string name, params string[] paths) => _db.StateDomains.Register(new($"{ModId}:{name}", paths), ModId);
    public void RegisterPrivateStateDomain(string name, params string[] paths) => _db.StateDomains.Register(new($"{ModId}:{name}", paths, Private: true), ModId);
    public void Subscribe<TEvent>(string name, Action<Game.Simulation, TEvent> handler) where TEvent : Game.DomainEvent =>
        RegisterService<Game.IDomainEventSubscriber>(name, new EventHandler<TEvent>(handler));
    private sealed class EventHandler<TEvent>(Action<Game.Simulation, TEvent> handler) : Game.IDomainEventSubscriber where TEvent : Game.DomainEvent
    {
        public void Handle(Game.Simulation sim, Game.DomainEvent message) { if (message is TEvent typed) handler(sim, typed); }
        public bool Handles(Type eventType) => typeof(TEvent).IsAssignableFrom(eventType);
    }
    public string ModId { get; }
    public bool IsLoaded(string modId) => _loaded.Contains(modId);
    public IModData Data { get; }
    public ModRegistry<IPlayerAI> PlayerAIs { get; }
    public ModRegistry<IMapGenerator> MapGenerators { get; }
    public ModRegistry<ITurnSystem> TurnSystems { get; }
    public ModRegistry<CommandTypeDef> CommandTypes { get; }

    public ModContext(string modId, IModData data, ContentDb db, IReadOnlySet<string> loaded)
    {
        _db = db; ModId = modId; Data = data; _loaded = loaded;
        PlayerAIs = new(db.PlayerAIs, modId);
        MapGenerators = new(db.MapGenerators, modId);
        TurnSystems = new(db.TurnSystems, modId);
        CommandTypes = new(db.CommandTypes, modId);
    }

    public void RegisterCommand<TCommand>(string name) where TCommand : Game.GameCommand =>
        CommandTypes.Register(new CommandTypeDef($"{ModId}:{name}", typeof(TCommand)));
}
