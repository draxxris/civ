using System.Buffers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace Ariel.Game;

/// <summary>Canonical JSON: ordinal object keys, unchanged array order, integer numeric values only.
/// Mod state must be JSON data (no floats, unordered sets, cycles, runtime handles, or computed properties).</summary>
public static class CanonicalJson
{
    /// <summary>Shared save/state serializer options. Runtime indexes and derived properties are ignored.</summary>
    public static JsonSerializerOptions Options { get; } = new()
    {
        PropertyNameCaseInsensitive = true,
        Converters = { new ExtensionStateConverter(), new OrdinalCollectionConverter() },
    };

    /// <summary>The shared options writing every object's keys in ordinal order where the contract decides it
    /// (<see cref="CanonicalContract"/>), so the serializer writes canonical order itself. Used only for writing canonical data; loading and copies keep
    /// <see cref="Options"/>.</summary>
    internal static readonly JsonSerializerOptions WriteOptions = CanonicalContract.WriteOptions(Options);

    [ThreadStatic] private static ArrayBufferWriter<byte>? _serialized, _canonical;
    [ThreadStatic] private static bool _serializing, _busy;
    /// <summary>The serializer and canonical buffers are dropped after use above this size, which is well past a
    /// late-game gigantic world (about 7 MB at turn 1), so every shipped game keeps reusing them.</summary>
    private const int MaxKeptBuffer = 64 * 1024 * 1024;

    /// <summary>Serialize data and recursively sort object properties; reject non-integer numbers.
    /// A parsed <see cref="JsonElement"/> keeps the element path, because its escapes were not produced by this
    /// serializer and must be rewritten through the shared encoder.</summary>
    public static string Serialize<T>(T value, JsonSerializerOptions? options = null)
    {
        if (value is JsonElement element) return Normalize(element);
        if (value is JsonDocument document) return Normalize(document.RootElement);
        return Canonicalize(value, options ?? Options, Encoding.UTF8.GetString);
    }

    /// <summary>Normalize a JSON data tree.</summary>
    public static string Normalize(JsonElement element)
    {
        using var stream = new MemoryStream();
        using (var writer = new Utf8JsonWriter(stream)) Write(writer, element);
        return Encoding.UTF8.GetString(stream.ToArray());
    }

    /// <summary>Reject every non-integer number in a serialized save without building another document or
    /// string. Replaces the reserialize that used to cost a second canonical write of the whole save.</summary>
    public static void ValidateIntegers(string json)
    {
        var reader = new Utf8JsonReader(Encoding.UTF8.GetBytes(json));
        while (reader.Read())
        {
            if (reader.TokenType != JsonTokenType.Number) continue;
            if (reader.TryGetInt64(out _) || reader.TryGetUInt64(out _)) continue;
            throw new InvalidDataException("Deterministic data must contain only integer numbers");
        }
    }

    /// <summary>SHA-256 of canonical UTF-8 data.</summary>
    public static string Digest<T>(T value)
    {
        if (value is JsonElement element) return DigestElement(element);
        if (value is JsonDocument document) return DigestElement(document.RootElement);
        return Canonicalize(value, Options, Sha256Hex);
    }

    /// <summary>64-bit FNV-1a of canonical UTF-8 data, taken over the canonical bytes where they are written
    /// rather than over a decoded string and a second encoded copy.</summary>
    public static ulong Fnv1a64<T>(T value) => Canonicalize(value, Options, Fnv1a64);

    private static string Sha256Hex(ReadOnlySpan<byte> utf8) => Convert.ToHexString(SHA256.HashData(utf8));

    private static ulong Fnv1a64(ReadOnlySpan<byte> utf8)
    {
        ulong hash = 14695981039346656037UL;
        foreach (byte value in utf8) { hash ^= value; hash = unchecked(hash * 1099511628211UL); }
        return hash;
    }

    private static string DigestElement(JsonElement element)
    {
        using var stream = new MemoryStream();
        using (var writer = new Utf8JsonWriter(stream)) Write(writer, element);
        return Convert.ToHexString(SHA256.HashData(stream.GetBuffer().AsSpan(0, (int)stream.Length)));
    }

    private static void Write(Utf8JsonWriter writer, JsonElement element)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                writer.WriteStartObject();
                foreach (var p in element.EnumerateObject().OrderBy(p => p.Name, StringComparer.Ordinal)) { writer.WritePropertyName(p.Name); Write(writer, p.Value); }
                writer.WriteEndObject(); break;
            case JsonValueKind.Array:
                writer.WriteStartArray(); foreach (var e in element.EnumerateArray()) Write(writer, e); writer.WriteEndArray(); break;
            case JsonValueKind.Number:
                if (element.TryGetInt64(out var signed)) writer.WriteNumberValue(signed);
                else if (element.TryGetUInt64(out var unsigned)) writer.WriteNumberValue(unsigned);
                else throw new InvalidDataException("Deterministic data must contain only integer numbers");
                break;
            default: element.WriteTo(writer); break;
        }
    }

    // ---- canonical bytes from the serializer ----------------------------------------------------------------
    //
    // The serializer writes object properties in canonical order (WriteOptions), so its output is usually canonical
    // as it stands. CanonicalCheck proves that in one read and the finishing function runs over the serializer's own
    // buffer. Output the check rejects - a converter or a dictionary that writes keys out of order - goes through
    // CanonicalReorder, which produces the same bytes the check would have accepted.

    /// <summary>Serialize into a reused buffer, so a large state allocates no fresh copy of its JSON each time,
    /// then canonicalize it. The shared <see cref="Options"/> serialize through <see cref="WriteOptions"/>, which
    /// differ only in the order they write keys.</summary>
    private static TResult Canonicalize<T, TResult>(T value, JsonSerializerOptions options, Func<ReadOnlySpan<byte>, TResult> finish)
    {
        if (ReferenceEquals(options, Options)) options = WriteOptions;
        // A converter that canonicalizes while the outer value is being serialized must not reuse its buffer.
        if (_serializing) return Canonicalize(JsonSerializer.SerializeToUtf8Bytes(value, options), finish);
        _serializing = true;
        var input = _serialized ??= new ArrayBufferWriter<byte>(4096);
        try
        {
            input.Clear();
            using (var writer = new Utf8JsonWriter(input)) JsonSerializer.Serialize(writer, value, options);
            return Canonicalize(input.WrittenSpan, finish);
        }
        finally
        {
            _serializing = false;
            if (input.Capacity > MaxKeptBuffer) _serialized = null;
        }
    }

    /// <summary>Canonicalize serializer output and hand the canonical bytes to <paramref name="finish"/>, which
    /// turns them into a string or a hash without staging a second copy.</summary>
    private static TResult Canonicalize<TResult>(ReadOnlySpan<byte> utf8, Func<ReadOnlySpan<byte>, TResult> finish)
    {
        if (CanonicalCheck.IsCanonical(utf8)) return finish(utf8);
        // A nested call (a converter that itself canonicalizes) must not reuse the buffer an outer call is filling.
        if (_busy)
        {
            var scratch = new ArrayBufferWriter<byte>(utf8.Length + 64);
            CanonicalReorder.Write(utf8, scratch);
            return finish(scratch.WrittenSpan);
        }
        var output = _canonical ??= new ArrayBufferWriter<byte>(4096);
        _busy = true;
        try
        {
            output.Clear();
            CanonicalReorder.Write(utf8, output);
            return finish(output.WrittenSpan);
        }
        finally
        {
            _busy = false;
            if (output.Capacity > MaxKeptBuffer) _canonical = null;
        }
    }

    /// <summary>The canonical bytes of <paramref name="value"/> by the general path alone: serialized with the
    /// declared property order and always rewritten by <see cref="CanonicalReorder"/>. Tests hold the fast path
    /// to it.</summary>
    internal static byte[] ReorderedBytes<T>(T value, JsonSerializerOptions? options = null)
    {
        var output = new ArrayBufferWriter<byte>(4096);
        CanonicalReorder.Write(JsonSerializer.SerializeToUtf8Bytes(value, options ?? Options), output);
        return output.WrittenSpan.ToArray();
    }

    /// <summary>The bytes <see cref="Serialize{T}"/> hashes or decodes for <paramref name="value"/>, and whether
    /// they came straight from the serializer without the reorder.</summary>
    internal static (byte[] Bytes, bool Direct) CanonicalBytes<T>(T value, JsonSerializerOptions? options = null)
    {
        var serialized = JsonSerializer.SerializeToUtf8Bytes(value, ReferenceEquals(options ?? Options, Options) ? WriteOptions : options!);
        bool direct = CanonicalCheck.IsCanonical(serialized);
        return (Canonicalize<byte[]>(serialized, bytes => bytes.ToArray()), direct);
    }
}

/// <summary>Typed mod state keyed by registered component id. Mutable instances stay attached by reference.</summary>
[JsonConverter(typeof(ExtensionStateConverter))]
public sealed class ExtensionState
{
    internal SortedDictionary<string, object> Values { get; } = new(StringComparer.Ordinal);
    /// <summary>Attach or replace a registered state instance.</summary>
    public void Set<T>(Content.ContentDb content, T instance) where T : class
    {
        ArgumentNullException.ThrowIfNull(instance);
        if (instance.GetType() != typeof(T)) throw new ArgumentException("State components must use their exact registered type", nameof(instance));
        Values[content.StateComponents.IdOf(typeof(T))] = instance;
    }
    /// <summary>Get a component by its registered type, or null when absent.</summary>
    public T? Get<T>(Content.ContentDb content) where T : class => Values.GetValueOrDefault(content.StateComponents.IdOf(typeof(T))) as T;
    /// <summary>Get a component by its registered type, or null when the type is unregistered or the component is absent. Never throws for unregistered types.</summary>
    public T? TryGet<T>(Content.ContentDb content) where T : class =>
        content.StateComponents.TryIdOf(typeof(T)) is { } id ? Values.GetValueOrDefault(id) as T : null;
    /// <summary>Remove a registered component.</summary>
    public bool Remove<T>(Content.ContentDb content) where T : class => Values.Remove(content.StateComponents.IdOf(typeof(T)));
    /// <summary>Deep copy every attached component through its own JSON contract, as a save round trip would,
    /// without normalizing the whole save.</summary>
    public ExtensionState Clone()
    {
        var copy = new ExtensionState();
        foreach (var (id, component) in Values)
        {
            var type = component.GetType();
            var bytes = JsonSerializer.SerializeToUtf8Bytes(component, type, CanonicalJson.Options);
            copy.Values.Add(id, JsonSerializer.Deserialize(bytes, type, CanonicalJson.Options)
                ?? throw new InvalidDataException($"Empty state component '{id}'"));
        }
        return copy;
    }
}

/// <summary>Serializes extension state as {component-id: data}. Reads require a content-aware converter.</summary>
public sealed class ExtensionStateConverter : JsonConverter<ExtensionState>
{
    private readonly Content.StateComponentRegistry? _registry;
    /// <summary>Write-only converter for hashes.</summary>
    public ExtensionStateConverter() { }
    /// <summary>Content-aware converter for loading registered state types.</summary>
    public ExtensionStateConverter(Content.StateComponentRegistry registry) => _registry = registry;
    /// <inheritdoc/>
    public override ExtensionState Read(ref Utf8JsonReader reader, Type type, JsonSerializerOptions options)
    {
        using var doc = JsonDocument.ParseValue(ref reader);
        var state = new ExtensionState();
        foreach (var p in doc.RootElement.EnumerateObject())
        {
            var componentType = _registry?.TypeOf(p.Name) ?? throw new InvalidDataException($"State component '{p.Name}' has no registered type");
            state.Values.Add(p.Name, p.Value.Deserialize(componentType, options) ?? throw new InvalidDataException($"Empty state component '{p.Name}'"));
        }
        return state;
    }
    /// <inheritdoc/>
    public override void Write(Utf8JsonWriter writer, ExtensionState value, JsonSerializerOptions options)
    {
        writer.WriteStartObject();
        foreach (var (id, component) in value.Values) { writer.WritePropertyName(id); JsonSerializer.Serialize(writer, component, component.GetType(), options); }
        writer.WriteEndObject();
    }
}
