namespace Ariel.Content;

/// <summary>Deterministically ordered (ordinal id) registry. Mods register into it during load; it is frozen afterwards.</summary>
public sealed class Registry<T> where T : class, IHasId
{
    private readonly SortedDictionary<string, T> _items = new(StringComparer.Ordinal);
    private readonly Dictionary<string, string> _owners = new(StringComparer.Ordinal);
    private bool _frozen;
    private Dictionary<string, T>? _lookup;
    private IReadOnlyList<T>? _ordered;

    /// <summary>Human-readable registry kind for error messages.</summary>
    public string Kind { get; }
    /// <summary>Create an empty registry.</summary>
    public Registry(string kind) { Kind = kind; }

    /// <summary>Number of registered entries.</summary>
    public int Count => _items.Count;
    /// <summary>Entries in ordinal id order.</summary>
    public IEnumerable<T> All => _ordered is not null ? _ordered : _items.Values;
    /// <summary>Whether an id exists.</summary>
    public bool Contains(string id) => _lookup is not null ? _lookup.ContainsKey(id) : _items.ContainsKey(id);
    /// <summary>Resolve an id or throw with a registry-specific error.</summary>
    public T Get(string id) => TryGet(id, out var v) ? v : throw new KeyNotFoundException($"{Kind} '{id}' is not registered");
    /// <summary>Resolve an id without throwing.</summary>
    public bool TryGet(string id, out T item) => _lookup is not null ? _lookup.TryGetValue(id, out item!) : _items.TryGetValue(id, out item!);
    /// <summary>Mod that last registered or overrode an entry.</summary>
    public string OwnerOf(string id) => _owners[id];

    internal void Register(T item, string modId)
    {
        EnsureOpen();
        ValidateId(item.Id, modId);
        if (_items.ContainsKey(item.Id))
            throw new InvalidOperationException($"{Kind} '{item.Id}' is already registered by '{_owners[item.Id]}'. Use Override to replace it.");
        _items[item.Id] = item;
        _owners[item.Id] = modId;
    }

    internal void Override(T item, string modId)
    {
        EnsureOpen();
        if (!_items.ContainsKey(item.Id))
            throw new InvalidOperationException($"Cannot override unknown {Kind} '{item.Id}'");
        _items[item.Id] = item;
        _owners[item.Id] = modId;
    }

    /// <summary>Drop an entry, as an attachment to a replaced row is.</summary>
    internal void Remove(string id)
    {
        EnsureOpen();
        _items.Remove(id);
        _owners.Remove(id);
    }

    /// <summary>Swap in an amended copy of an entry (<see cref="AmendsTargetAttribute"/>); the entry keeps its owner.</summary>
    internal void Replace(T item)
    {
        EnsureOpen();
        if (!_items.ContainsKey(item.Id)) throw new InvalidOperationException($"Cannot replace unknown {Kind} '{item.Id}'");
        _items[item.Id] = item;
    }

    internal void Freeze()
    {
        _lookup = new(_items, StringComparer.Ordinal);
        _ordered = Array.AsReadOnly(_items.Values.ToArray());
        _frozen = true;
    }

    private void EnsureOpen()
    {
        if (_frozen) throw new InvalidOperationException($"{Kind} registry is frozen");
    }

    private void ValidateId(string id, string modId)
    {
        if (!id.StartsWith(modId + ":", StringComparison.Ordinal) || id.Length == modId.Length + 1)
            throw new ArgumentException($"{Kind} id '{id}' must be namespaced as '{modId}:<name>'");
    }
}

/// <summary>The view of a registry that one mod gets: it can add its own content and override anyone's.</summary>
public sealed class ModRegistry<T> where T : class, IHasId
{
    private readonly Registry<T> _inner;
    private readonly string _modId;
    internal ModRegistry(Registry<T> inner, string modId, bool replaced = false)
    {
        _inner = inner; _modId = modId; Replaced = replaced;
    }

    /// <summary>Whether another mod replaces this mod's rows of this type (<c>replaces</c> in its manifest), so that
    /// <see cref="Register"/> drops them and they need not be read.</summary>
    public bool Replaced { get; }

    /// <summary>Add an entry in this mod's namespace. Duplicates are rejected.</summary>
    public void Register(T item)
    {
        if (!Replaced) _inner.Register(item, _modId);
    }
    /// <summary>Replace a previously registered entry, including another mod's content.</summary>
    public void Override(T item) => _inner.Override(item, _modId);
    /// <summary>Resolve a previously registered entry.</summary>
    public T Get(string id) => _inner.Get(id);
    /// <summary>Entries in ordinal id order.</summary>
    public IEnumerable<T> All => _inner.All;
}
