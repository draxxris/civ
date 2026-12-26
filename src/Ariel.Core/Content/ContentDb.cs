using System.Collections;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Text.Json.Serialization;
using Ariel.Game;

namespace Ariel.Content;

/// <summary>Frozen mod content and services. Generic content registries are shared across feature mods.</summary>
public sealed class ContentDb
{
    private sealed record Entry(object Registry, Action Freeze, Func<IEnumerable<ContentDef>> Items,
        Func<string, ContentDef?> Find, Action<ContentDef> Replace, Action<string> Remove, Func<string, string> OwnerOf);

    // Serialize each runtime type with its own root writer, without retaining a per-item JSON tree.
    [JsonConverter(typeof(HashDefinitionConverter))]
    private readonly record struct HashDefinition(ContentDef Value);
    private sealed class HashDefinitionConverter : JsonConverter<HashDefinition>
    {
        public override HashDefinition Read(ref Utf8JsonReader reader, Type type, JsonSerializerOptions options) =>
            throw new NotSupportedException();
        public override void Write(Utf8JsonWriter writer, HashDefinition value, JsonSerializerOptions options) =>
            // Serializer output is validated when Digest parses the aggregate JSON tree.
            writer.WriteRawValue(JsonSerializer.SerializeToUtf8Bytes(value.Value, value.Value.GetType(), options), skipInputValidation: true);
    }
    private static readonly ConditionalWeakTable<Type, PropertyInfo[]> RequirementProperties = new();
    private static PropertyInfo[] DescribeRequirementProperties(Type type) => type
        .GetProperties(BindingFlags.Instance | BindingFlags.Public)
        .Where(p => p.CanRead && p.GetIndexParameters().Length == 0 && !IsScalarType(p.PropertyType)).ToArray();
    private readonly Dictionary<Type, Entry> _registries = new();
    private Dictionary<Type, Dictionary<string, ContentAttachment>> _attachments = new();
    private Dictionary<string, ContentAttachment[]> _attachmentsByTarget = new(StringComparer.Ordinal);
    private bool _frozen;
    private Lazy<string>? _hash;
    private Lazy<string>? _legacyHash;
    /// <summary>Which catalogs the loaded mods replace; set from their manifests before any of them registers.</summary>
    internal CatalogReplacements Replacements { get; set; } = CatalogReplacements.None;

    /// <summary>Drop each attachment row whose target was in a replaced catalog: what a mod adds to another module's
    /// row means nothing once that row is gone.</summary>
    internal void DropOrphanedAttachments()
    {
        if (Replacements.IsEmpty) return;
        foreach (var entry in _registries.Where(e => typeof(ContentAttachment).IsAssignableFrom(e.Key)).Select(e => e.Value))
            foreach (var row in entry.Items().Cast<ContentAttachment>().ToArray())
                if (Replacements.Covers(row.Target.Split(':')[0], row.TargetType()) && !_registries
                    .Any(e => row.TargetType().IsAssignableFrom(e.Key) && e.Value.Find(row.Target) is not null))
                    entry.Remove(row.Id);
    }

    /// <summary>Get a registry by content subtype; an unknown type after freezing is an error.</summary>
    public Registry<T> Get<T>() where T : ContentDef
    {
        if (_registries.TryGetValue(typeof(T), out var entry)) return (Registry<T>)entry.Registry;
        return Register<T>();
    }
    private Registry<T> Register<T>() where T : ContentDef
    {
        if (_frozen) throw new KeyNotFoundException($"Content type '{typeof(T).FullName}' is not registered");
        var registry = new Registry<T>(typeof(T).Name);
        _registries.Add(typeof(T), new(registry, registry.Freeze, () => registry.All,
            id => registry.TryGet(id, out var item) ? item : null, item => registry.Replace((T)item), registry.Remove,
            registry.OwnerOf));
        return registry;
    }
    /// <summary>Get a definition directly by its subtype and id.</summary>
    public T Get<T>(string id) where T : ContentDef => Get<T>().Get(id);
    /// <summary>Try a subtype/id lookup without creating a new registry.</summary>
    public bool TryGet<T>(string id, out T item) where T : ContentDef
    {
        item = null!;
        return _registries.TryGetValue(typeof(T), out var entry) && ((Registry<T>)entry.Registry).TryGet(id, out item);
    }
    /// <summary>The <typeparamref name="T"/> row attached to a definition, or null when no loaded mod attached one.
    /// Only after loading; the index is built once when content freezes.</summary>
    public T? Attachment<T>(string target) where T : ContentAttachment
    {
        if (!_frozen) throw new InvalidOperationException("Attachments are indexed when content freezes");
        return _attachments.TryGetValue(typeof(T), out var rows) && rows.TryGetValue(target, out var row) ? (T)row : null;
    }
    /// <summary>The definition with this id in whichever registry holds it, for presenting an untyped reference such as a
    /// modifier's target. Attachments are skipped, as they are about a definition rather than one. Only after loading.</summary>
    public ContentDef? Find(string id)
    {
        if (!_frozen) throw new InvalidOperationException("Untyped lookup is indexed when content freezes");
        _byId ??= _registries.OrderBy(e => e.Key.FullName, StringComparer.Ordinal)
            .Where(e => !typeof(ContentAttachment).IsAssignableFrom(e.Key)).SelectMany(e => e.Value.Items())
            .GroupBy(d => d.Id, StringComparer.Ordinal).ToDictionary(g => g.Key, g => g.First(), StringComparer.Ordinal);
        return _byId.GetValueOrDefault(id);
    }
    private Dictionary<string, ContentDef>? _byId;
    /// <summary>Every attachment of a definition, ordered by attachment type name, for presentation.</summary>
    public IReadOnlyList<ContentAttachment> AttachmentsOf(string target)
    {
        if (!_frozen) throw new InvalidOperationException("Attachments are indexed when content freezes");
        return _attachmentsByTarget.TryGetValue(target, out var rows) ? rows : [];
    }
    /// <summary>Player AI implementations.</summary>
    public Registry<IPlayerAI> PlayerAIs { get; } = new("player AI");
    /// <summary>Map generator implementations.</summary>
    public Registry<IMapGenerator> MapGenerators { get; } = new("map generator");
    /// <summary>Turn systems (execution order is Order, then ordinal Id).</summary>
    public Registry<ITurnSystem> TurnSystems { get; } = new("turn system");
    /// <summary>Command serialization contracts.</summary>
    public Registry<CommandTypeDef> CommandTypes { get; } = new("command type");
    /// <summary>Ordered non-content extension implementations.</summary>
    public ServiceRegistry Services { get; } = new();
    /// <summary>Typed extension state identities.</summary>
    public StateComponentRegistry StateComponents { get; } = new();
    /// <summary>Named parts of the state that write and read declarations refer to (<see cref="StateDomain"/>).</summary>
    public StateDomainRegistry StateDomains { get; } = new();
    /// <summary>The loaded game's answers to the kernel. Resolved when content freezes; exactly one must be registered.</summary>
    public IRuleset Ruleset => _ruleset ?? throw new InvalidOperationException("Content is not frozen, or no mod registered an IRuleset");
    private IRuleset? _ruleset;
    /// <summary>Requirement dispatch after content loading.</summary>
    public RequirementService Requirements { get; private set; } = new([]);
    /// <summary>Loaded mod ids in dependency order.</summary>
    public IReadOnlyList<string> LoadedMods { get; internal set; } = [];
    /// <summary>Loaded mod versions in dependency order.</summary>
    public IReadOnlyList<LoadedMod> Mods { get; internal set; } = [];
    /// <summary>SHA-256 of frozen definitions, mod versions and serialized contract identities. Computed on first
    /// read, and prefetched by the client on the thread pool after loading, so a later reader normally does not pay
    /// for it. Empty before <see cref="Freeze"/>.</summary>
    public string ContentHash => _hash is null ? "" : _hash.Value;

    /// <summary>Start the content digest on the thread pool once the database is frozen. Fire and forget: the lazy
    /// itself rethrows a failure on the next read.</summary>
    public void PrefetchContentHash()
    {
        if (_hash is { } hash) _ = Task.Run(() => _ = hash.Value);
    }

    /// <summary>Validate typed identities after all providers register, before freezing or hashing.</summary>
    public void ValidateReferences(IEnumerable<Modding.ModManifest> manifests)
    {
        using var trace = Modding.StartupTrace.Phase("content reference validation");
        IndexCommerce();
        var declared = manifests.ToDictionary(m => m.Id, m => m.Dependencies.Concat(m.References).Concat(m.OptionalReferences).ToHashSet(StringComparer.Ordinal), StringComparer.Ordinal);
        var targets = _registries.ToDictionary(e => e.Key, e => e.Value.Items().Select(d => d.Id).ToHashSet(StringComparer.Ordinal));
        targets[typeof(ContentDef)] = _registries.Values.SelectMany(e => e.Items()).Select(d => d.Id).ToHashSet(StringComparer.Ordinal);
        var kinds = Services.Get<IRequirementEvaluator>().OfType<IContentRequirementEvaluator>()
            .ToDictionary(e => e.Kind, e => e.DefinitionType, StringComparer.Ordinal);
        var errors = new SortedSet<string>(StringComparer.Ordinal);
        // The mod that last overrode a row, for the rows where that is not the mod the id names.
        var overriders = new Dictionary<ContentDef, string>(ReferenceEqualityComparer.Instance);
        foreach (var entry in _registries.Values)
            foreach (var item in entry.Items())
            {
                string by = entry.OwnerOf(item.Id);
                if (!item.Id.StartsWith(by + ":", StringComparison.Ordinal)) overriders[item] = by;
            }
        var definitions = _registries.Values.SelectMany(e => e.Items()).OrderBy(d => d.Id, StringComparer.Ordinal).ToArray();
        CheckEach(definitions, errors, (definition, found) =>
        {
            var owner = definition.Id.Split(':')[0];
            // An amended definition is checked as its own mod wrote it: what amending rows add is checked under theirs.
            foreach (var reference in ContentReferences.Enumerate(_unamended.GetValueOrDefault(definition) ?? definition, kinds))
            {
                // A link in prose to a row that a replaced catalog may have held is left as text: the rows that stay
                // link to many that a mod replaces.
                if ((!targets.TryGetValue(reference.DefinitionType, out var ids) || !ids.Contains(reference.Id))
                    && !(reference.Prose && Replacements.Touches(reference.Id.Split(':')[0])))
                    found.Add($"{reference.Path}: '{reference.Id}' does not resolve to {reference.DefinitionType.FullName}");
                var provider = reference.Id.Split(':')[0];
                // An overridden row may name what its own module or the overriding mod declares.
                if (!Declares(owner, provider) && !(overriders.TryGetValue(definition, out var by) && Declares(by, provider)))
                    found.Add($"{reference.Path}: mod '{owner}' must declare content provider '{provider}' in references or dependencies");
            }
        });
        bool Declares(string mod, string provider) =>
            mod == provider || declared.TryGetValue(mod, out var providers) && providers.Contains(provider);
        ValidateModifierEffects(definitions, declared, errors);
        ValidateCommerceVectors(declared, errors);
        if (errors.Count > 0) throw new InvalidDataException("Content reference validation failed:\n" + string.Join("\n", errors));
    }

    /// <summary>The loaded commerce types (<see cref="ICommerceType"/> rows of every registry), in order. Indexed when
    /// references are validated, or when content freezes; reading it earlier is an error.</summary>
    public CommerceTypes Commerce => _commerce ?? throw new InvalidOperationException("Commerce types are indexed when content is validated");
    private CommerceTypes? _commerce;

    private void IndexCommerce()
    {
        var rows = _registries.OrderBy(e => e.Key.FullName, StringComparer.Ordinal)
            .Where(e => typeof(ICommerceType).IsAssignableFrom(e.Key)).SelectMany(e => e.Value.Items()).Cast<ICommerceType>().ToArray();
        var errors = new SortedSet<string>(StringComparer.Ordinal);
        foreach (var row in rows)
            if (!CommerceTypes.IsValidKey(row.Key))
                errors.Add($"{row.Id}: commerce key '{row.Key}' must be lower case letters, digits and underscores, starting with a letter");
        foreach (var group in rows.GroupBy(r => r.Key, StringComparer.Ordinal).Where(g => g.Count() > 1))
            errors.Add($"Commerce key '{group.Key}' is used by {string.Join(" and ", group.Select(r => r.Id).Order(StringComparer.Ordinal))}");
        if (rows.Length > CommerceLayout.Capacity)
            errors.Add($"{rows.Length} commerce types are loaded; at most {CommerceLayout.Capacity} are supported");
        if (errors.Count > 0) throw new InvalidDataException("Commerce type validation failed:\n" + string.Join("\n", errors));
        _commerce = rows.Length == 0 ? CommerceTypes.Empty : new CommerceTypes(rows);
    }

    /// <summary>Every commerce vector in content names only loaded commerce types, from providers its definition's mod
    /// declares: a key nobody loads fails here instead of reading as zero.</summary>
    private void ValidateCommerceVectors(Dictionary<string, HashSet<string>> declared, SortedSet<string> errors)
    {
        using var trace = Modding.StartupTrace.Phase("content commerce validation");
        var providers = Commerce.Select(t => t.Id.Split(':')[0]).ToArray();
        foreach (var definition in _registries.Values.SelectMany(e => e.Items()))
        {
            var owner = definition.Id.Split(':')[0];
            // The cheap walk clears almost every definition; only a failing one pays for the walk that names paths.
            if (!ContentReferences.AnyInvalid<CommerceVector>(definition, vector => Declared(vector, owner))) continue;
            foreach (var (vector, path) in ContentReferences.Find<CommerceVector>(definition, definition.Id))
                foreach (var (key, _) in vector)
                {
                    if (!Commerce.TryGet(key, out var type)) errors.Add($"{path}: '{key}' is not a loaded commerce type");
                    else RequireProvider(declared, owner, type.Id, $"{path}: mod '{owner}' must declare commerce type provider", errors);
                }
        }

        bool Declared(CommerceVector vector, string owner)
        {
            foreach (var (key, _) in vector)
            {
                if (!Commerce.TryGet(key, out var type)) return false;
                var provider = providers[type.Index];
                if (provider != owner && (!declared.TryGetValue(owner, out var named) || !named.Contains(provider))) return false;
            }
            return true;
        }
    }

    private static void RequireProvider(Dictionary<string, HashSet<string>> declared, string owner, string id, string message,
        ICollection<string> errors)
    {
        var provider = id.Split(':')[0];
        if (provider != owner && (!declared.TryGetValue(owner, out var providers) || !providers.Contains(provider)))
            errors.Add($"{message} '{provider}' in references or dependencies");
    }

    /// <summary>Every data-driven modifier names a typed key or a declared <see cref="ModifierKeyDef"/> from a provider
    /// its definition's mod declares, and names a target exactly when the key is targeted.</summary>
    private void ValidateModifierEffects(ContentDef[] definitions, Dictionary<string, HashSet<string>> declared, SortedSet<string> errors)
    {
        var keys = _registries.TryGetValue(typeof(ModifierKeyDef), out var entry) ? (Registry<ModifierKeyDef>)entry.Registry : null;
        CheckEach(definitions, errors, (definition, found) =>
        {
            var owner = definition.Id.Split(':')[0];
            foreach (var (effect, path) in ContentReferences.Find<ModifierEffect>(definition, definition.Id))
            {
                if (Commerce.IsTypedKey(effect.Key))
                {
                    if (effect.Target is not null) found.Add($"{path}: typed modifier key '{effect.Key}' takes no target");
                    if (ModifierSink.CommerceKeyOf(effect.Key, out _) is { IsEmpty: false } type && Commerce.TryGet(type, out var commerce))
                        RequireProvider(declared, owner, commerce.Id, $"{path}: mod '{owner}' must declare commerce type provider", found);
                    continue;
                }
                if (keys is null || !keys.TryGet(effect.Key, out var key))
                {
                    found.Add($"{path}: modifier key '{effect.Key}' is not declared by any loaded mod (ModifierKeyDef)");
                    continue;
                }
                if (key.Targeted != effect.Target is not null)
                    found.Add($"{path}: modifier key '{effect.Key}' {(key.Targeted ? "needs" : "takes no")} target");
                var provider = effect.Key.Split(':')[0];
                if (provider != owner && (!declared.TryGetValue(owner, out var providers) || !providers.Contains(provider)))
                    found.Add($"{path}: mod '{owner}' must declare modifier key provider '{provider}' in references or dependencies");
            }
        });
    }

    /// <summary>Run a check over every definition on the thread pool and collect what it finds. Each check only reads
    /// content, which nothing writes while references are validated, and the errors land in a sorted set, so the result
    /// is the serial walk's. A check that throws rethrows the exception of the first such definition in the given order,
    /// as the serial walk would have; the reflective walks over every definition are most of the validation's time.</summary>
    private static void CheckEach(ContentDef[] definitions, SortedSet<string> errors, Action<ContentDef, List<string>> check)
    {
        var found = new List<string>?[definitions.Length];
        var failures = new Exception?[definitions.Length];
        Parallel.For(0, definitions.Length, i =>
        {
            var local = new List<string>();
            try { check(definitions[i], local); }
            catch (Exception error) { failures[i] = error; }
            if (local.Count > 0) found[i] = local;
        });
        for (int i = 0; i < definitions.Length; i++)
        {
            if (failures[i] is { } failure) System.Runtime.ExceptionServices.ExceptionDispatchInfo.Throw(failure);
            if (found[i] is { } list) errors.UnionWith(list);
        }
    }

    internal void Freeze()
    {
        using var trace = Modding.StartupTrace.Phase("content freeze");
        if (_commerce is null) IndexCommerce();
        ApplyAmendments();
        Requirements = new(Services.Get<IRequirementEvaluator>());
        _ruleset = Services.Get<IRuleset>().Count switch
        {
            0 => null,
            1 => Services.Get<IRuleset>()[0],
            int count => throw new InvalidOperationException($"{count} rulesets are registered; a game runs exactly one"),
        };
        using (Modding.StartupTrace.Phase("content requirement validation"))
            foreach (var entry in _registries.Values)
                foreach (var item in entry.Items()) ValidateRequirements(item, new HashSet<object>(ReferenceEqualityComparer.Instance));
        IndexAttachments();
        _hash = HashLazy();
        _legacyHash = LegacyHashLazy();
        using var freezeTrace = Modding.StartupTrace.Phase("registry freeze");
        foreach (var entry in _registries.Values) entry.Freeze();
        MapGenerators.Freeze(); PlayerAIs.Freeze(); TurnSystems.Freeze(); CommandTypes.Freeze(); Services.Freeze(); StateComponents.Freeze(); StateDomains.Freeze();
        _frozen = true;
        _ruleset?.Bind(this);
    }
    /// <summary>Replace each definition an attachment amends (<see cref="AmendsTargetAttribute"/>) by a copy carrying the
    /// amending fields, rows applied in ordinal id order, before attachments are indexed and content is hashed.</summary>
    /// <summary>Each amended definition's copy, with the definition its own mod registered.</summary>
    private readonly Dictionary<ContentDef, ContentDef> _unamended = new(ReferenceEqualityComparer.Instance);
    private void ApplyAmendments()
    {
        var rows = _registries.Where(e => ContentAmendments.Fields(e.Key).Length > 0)
            .SelectMany(e => e.Value.Items().Cast<ContentAttachment>())
            .OrderBy(r => r.Id, StringComparer.Ordinal).ThenBy(r => r.GetType().FullName, StringComparer.Ordinal).ToArray();
        if (rows.Length == 0) return;
        using var trace = Modding.StartupTrace.Phase("content amendments");
        var errors = new SortedSet<string>(StringComparer.Ordinal);
        // The registries that may hold a target of each type, found once per type rather than once per row.
        var holders = new Dictionary<Type, Entry[]>();
        foreach (var row in rows)
        {
            var targetType = row.TargetType();
            if (!holders.TryGetValue(targetType, out var candidates))
                holders[targetType] = candidates = _registries.Where(e => targetType.IsAssignableFrom(e.Key))
                    .OrderBy(e => e.Key.FullName, StringComparer.Ordinal).Select(e => e.Value).ToArray();
            var holder = candidates.Select(entry => (Entry: entry, Target: entry.Find(row.Target))).FirstOrDefault(found => found.Target is not null);
            if (holder.Target is not { } target) { errors.Add($"{row.Id}.Target: '{row.Target}' does not resolve to {targetType.FullName}"); continue; }
            if (ContentAmendments.Fields(target.GetType()).Length > 0) { errors.Add($"{row.Id}.Target: '{row.Target}' amends another definition and cannot be amended"); continue; }
            var amended = ContentAmendments.Amend(target, row, Commerce.Zero, errors);
            _unamended[amended] = _unamended.Remove(target, out var original) ? original : target;
            holder.Entry.Replace(amended);
        }
        if (errors.Count > 0) throw new InvalidDataException("Content amendment failed:\n" + string.Join("\n", errors));
    }
    /// <summary>One row per (attachment type, target): two rows of one type about one definition are a load error, as
    /// neither mod could know which the type's owner would read.</summary>
    private void IndexAttachments()
    {
        var byType = new Dictionary<Type, Dictionary<string, ContentAttachment>>();
        var errors = new SortedSet<string>(StringComparer.Ordinal);
        foreach (var (type, entry) in _registries.OrderBy(e => e.Key.FullName, StringComparer.Ordinal))
        {
            if (!typeof(ContentAttachment).IsAssignableFrom(type)) continue;
            var rows = new Dictionary<string, ContentAttachment>(StringComparer.Ordinal);
            foreach (var row in entry.Items().Cast<ContentAttachment>())
                if (!rows.TryAdd(row.Target, row))
                    errors.Add($"{type.Name} rows '{rows[row.Target].Id}' and '{row.Id}' both attach to '{row.Target}'");
            byType[type] = rows;
        }
        if (errors.Count > 0) throw new InvalidDataException("Content attachment validation failed:\n" + string.Join("\n", errors));
        _attachments = byType;
        _attachmentsByTarget = byType.OrderBy(e => e.Key.FullName, StringComparer.Ordinal).SelectMany(e => e.Value.Values)
            .GroupBy(row => row.Target, StringComparer.Ordinal).ToDictionary(g => g.Key, g => g.ToArray(), StringComparer.Ordinal);
    }
    /// <summary>Capture the digest input now and return the digest to run on first read. Registry enumeration order
    /// is stable before and after the freeze, so taking the digest later yields the identical value.</summary>
    private Lazy<string> HashLazy()
    {
        using var trace = Modding.StartupTrace.Phase("content hash input");
        var definitions = Definitions(Identity);
        return new Lazy<string>(() =>
        {
            using var hashTrace = Modding.StartupTrace.Phase("content hash");
            return CanonicalJson.Digest(Input(definitions, Identity));
        }, LazyThreadSafetyMode.ExecutionAndPublication);
    }
    /// <summary>Digest of the same content under the pre-rename type names, or empty before <see cref="Freeze"/>.
    /// A save written before the project rename namespaces were renamed validates against this digest, and only
    /// this digest: content, mod versions and every other digest input must still match exactly. Computed on first
    /// read because a save from that era is rare.</summary>
    public string LegacyContentHash => _legacyHash?.Value ?? "";

    private Lazy<string> LegacyHashLazy()
    {
        using var trace = Modding.StartupTrace.Phase("legacy content hash input");
        // Capture the definitions now, exactly like the canonical digest, so the two paths never disagree about
        // which registries were present when the database froze.
        var definitions = Definitions(PreRenameName);
        return new Lazy<string>(() =>
        {
            using var digestTrace = Modding.StartupTrace.Phase("legacy content hash");
            return CanonicalJson.Digest(Input(definitions, PreRenameName));
        }, LazyThreadSafetyMode.ExecutionAndPublication);
    }

    /// <summary>Undo the namespace part of the project rename for digest input, so a digest of current content
    /// reproduces the digest the pre-rename build computed.</summary>
    private static string? PreRenameName(string? name) => name switch
    {
        null => null,
        "Ariel" => "Civ",
        _ when name.StartsWith("Ariel.", StringComparison.Ordinal) => "Civ." + name["Ariel.".Length..],
        _ => name,
    };

    private static string? Identity(string? name) => name;

    private object[] Definitions(Func<string?, string?> name) =>
        _registries.OrderBy(kv => name(kv.Key.FullName), StringComparer.Ordinal)
            .SelectMany(kv => kv.Value.Items().Select(item => new
            {
                Type = name(kv.Key.FullName), Definition = new HashDefinition(item),
            })).ToArray();

    /// <summary>Every identity that reaches the digest, with type names passed through <paramref name="name"/>.</summary>
    private object Input(object[] definitions, Func<string?, string?> name) => new
    {
        Mods, Definitions = definitions,
        Commands = CommandTypes.All.Select(c => new { c.Id, Type = name(c.Type.FullName) }).ToArray(),
        Components = StateComponents.Ids.Select(id => new { Id = id, Type = name(StateComponents.TypeOf(id).FullName) }).ToArray(),
        Services = Services.Identities.Select(name).ToArray(),
        MapGenerators = MapGenerators.All.Select(g => new { g.Id, Type = name(g.GetType().FullName) }).ToArray(),
        PlayerAIs = PlayerAIs.All.Select(ai => new { ai.Id, Type = name(ai.GetType().FullName) }).ToArray(),
        TurnSystems = TurnSystems.All.Select(s => new { s.Id, s.Order, Type = name(s.GetType().FullName) }).ToArray(),
    };
    private void ValidateRequirements(object? value, HashSet<object> seen)
    {
        if (value == null) return;
        if (IsScalar(value) || !seen.Add(value)) return;
        if (value is Requirement requirement) { Requirements.Validate(requirement); return; }
        if (value is IEnumerable sequence) { foreach (var item in sequence) ValidateRequirements(item, seen); return; }
        foreach (var property in RequirementProperties.GetValue(value.GetType(), DescribeRequirementProperties))
            ValidateRequirements(property.GetValue(value), seen);
    }
    private static bool IsScalar(object value) => IsScalarType(value.GetType());
    private static bool IsScalarType(Type type)
    {
        type = Nullable.GetUnderlyingType(type) ?? type;
        return type == typeof(string) || type == typeof(decimal) || type.IsPrimitive || type.IsEnum;
    }
}

/// <summary>Mod-owned deterministic map generation.</summary>
public interface IMapGenerator : IHasId
{
    /// <summary>Display name for map setup choices.</summary>
    string Name => Id;
    /// <summary>Fill every plot, in tile order, for the given map specification. Array length must equal Width * Height.</summary>
    void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content);
    /// <summary>Setup-aware placement. Legacy generators ignore player-dependent resource density.</summary>
    void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content, int players) => Generate(spec, plots, rng, content);
    /// <summary>Settings the player picks for this generator at setup, such as how many continents to build. Empty by
    /// default: a generator that declares none is offered no settings and receives <see cref="MapOptionValues.None"/>.</summary>
    IReadOnlyList<MapOptionDef> Options => [];
    /// <summary>Generation with the resolved values of <see cref="Options"/> (see <see cref="MapOptions.Resolve"/>):
    /// every declared option has a valid value. A generator without options keeps its older overloads.</summary>
    void Generate(MapSpec spec, Plot[] plots, DeterministicRng rng, ContentDb content, int players, MapOptionValues options) =>
        Generate(spec, plots, rng, content, players);
    /// <summary>Land/water silhouette of the world <paramref name="seed"/> produces, in tile order, true where the plot is
    /// land. It must equal the mask <see cref="Generate(MapSpec, Plot[], DeterministicRng, ContentDb)"/> leaves for the same seed. Generation therefore has to draw
    /// its land first, before any other draw from the stream; a generator that rerolls anything ahead of the land breaks
    /// the match silently. Read the land step from a fresh <see cref="DeterministicRng"/> so previewing consumes no game
    /// RNG. Setup screens call it off the UI thread on every seed or size change, so it must not mutate state.</summary>
    bool[] PreviewLand(MapSpec spec, ulong seed, ContentDb content);
    /// <summary><see cref="PreviewLand(MapSpec, ulong, ContentDb)"/> for the given option values: it must equal the
    /// mask <see cref="Generate(MapSpec, Plot[], DeterministicRng, ContentDb, int, MapOptionValues)"/> leaves for the
    /// same seed and values.</summary>
    bool[] PreviewLand(MapSpec spec, ulong seed, ContentDb content, MapOptionValues options) => PreviewLand(spec, seed, content);
    /// <summary>The map this generator draws on, given the size the world size picks: it may set the latitudes the map
    /// spans and whether it wraps east to west, and reshape it to its region's proportions with about the same number
    /// of tiles. A whole globe keeps the size as it is.</summary>
    MapSpec Frame(MapSpec sized) => sized;
    /// <summary>Whether this generator can draw a recognizable world on a framed map this big. A map drawn from real
    /// geography needs enough tiles for its smaller lands to survive; setup offers only the sizes that fit, and a new
    /// game on one that does not is refused.</summary>
    bool Fits(MapSpec framed) => true;
    /// <summary>The civilizations this generator starts in their homelands on a framed map under these option values (a
    /// map of real geography with historical starts chosen), leaving out those already <paramref name="chosen"/> and any
    /// whose homeland lies too close to one of theirs for both to start there; empty by default. Setup draws the
    /// opponents from them, one at a time.</summary>
    IReadOnlyCollection<string> Homelands(MapSpec framed, ContentDb content, MapOptionValues options,
        IReadOnlyCollection<string> chosen) => [];
    /// <summary>The tile a civilization comes from on a map this generator drew, where a historical start settles it, or
    /// null when the generator does not place it (see <see cref="Homelands"/>).</summary>
    TileId? Homeland(HexGrid grid, string civilization, MapOptionValues options) => null;
}
/// <summary>Deterministic player AI; called on every peer, returning ordinary validated commands.</summary>
public interface IPlayerAI : IHasId
{
    /// <summary>Decide using only simulation state and RNG.</summary>
    IEnumerable<GameCommand> Decide(Simulation sim, int playerId);
}
/// <summary>A rule step in (Order, Id) order. Player-interval steps implement IPlayerTurnSystem and run once per player.</summary>
public interface ITurnSystem : IHasId
{
    /// <summary>Ascending execution priority.</summary>
    int Order { get; }
    /// <summary>Run the rule step.</summary>
    void Run(Simulation sim);
    /// <summary>The state domains (<see cref="StateDomain"/>) one run of this step writes, everything it calls,
    /// applies or publishes included. Null, the default, declares nothing: the step may write anything. Same
    /// contract as <see cref="GameCommand.WriteDomains"/>.</summary>
    IReadOnlyList<string>? WriteDomains => null;
}
