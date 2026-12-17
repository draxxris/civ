using System.Buffers;
using System.Globalization;
using System.Numerics;
using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Text.Json.Serialization;
using System.Text.Json.Serialization.Metadata;

namespace Ariel.Game;

/// <summary>Serializer contracts that write canonical key order themselves, the order <see cref="CanonicalReorder"/>
/// would sort keys into: every object contract lists its properties in ordinal order of their JSON names; dictionaries
/// keyed by strings or integers write their entries in ordinal order of the key text; and a converter that implements
/// <see cref="ICanonicalOrderConverter{T}"/> writes through it. Only order changes; which members and entries are
/// written, and how, stays exactly as the source options write them.</summary>
/// <remarks>Order is only a speed-up: <see cref="CanonicalCheck"/> still verifies every output, so an object that a
/// converter writes out of order costs a reorder, never a different result. What these contracts must never do is
/// write a different token, because the check cannot see that.</remarks>
internal static class CanonicalContract
{
    /// <summary>A write-only copy of <paramref name="source"/> whose contracts write canonical order.</summary>
    public static JsonSerializerOptions WriteOptions(JsonSerializerOptions source)
    {
        // The converter factory asks the source how it writes each type, which needs its resolver in place; the
        // source would be locked the same way the first time it serialized anything.
        source.MakeReadOnly(populateMissingResolver: true);
        var options = new JsonSerializerOptions(source)
        {
            TypeInfoResolver = new DefaultJsonTypeInfoResolver { Modifiers = { OrderProperties } },
        };
        // Ahead of the source's converters, but it takes a type only to write it the way the source does, in
        // canonical order, so no converter the source chose is displaced.
        options.Converters.Insert(0, new CanonicalOrderConverterFactory(source));
        return options;
    }

    /// <summary>Sort an object contract's properties by ordinal name. A stable sort, though one contract never
    /// declares two properties of the same name.</summary>
    private static void OrderProperties(JsonTypeInfo info)
    {
        if (info.Kind != JsonTypeInfoKind.Object || info.Properties.Count < 2) return;
        var ordered = info.Properties.OrderBy(p => p.Name, StringComparer.Ordinal).ToArray();
        info.Properties.Clear();
        for (int i = 0; i < ordered.Length; i++)
        {
            ordered[i].Order = i;
            info.Properties.Add(ordered[i]);
        }
    }

    /// <summary>Takes two kinds of type from the source options: those it writes with the built-in dictionary converter
    /// and whose keys are strings or integers, whose key text is then the string itself or its invariant decimal
    /// form; and those whose converter implements <see cref="ICanonicalOrderConverter{T}"/>.</summary>
    private sealed class CanonicalOrderConverterFactory(JsonSerializerOptions source) : JsonConverterFactory
    {
        private static readonly HashSet<Type> KeyTypes =
        [
            typeof(string), typeof(int), typeof(long), typeof(short), typeof(sbyte),
            typeof(uint), typeof(ulong), typeof(ushort), typeof(byte),
        ];

        public override bool CanConvert(Type type) => OrderedWriter(type) is not null || OrdinalDictionary(type) is not null;

        public override JsonConverter CreateConverter(Type type, JsonSerializerOptions options)
        {
            if (OrderedWriter(type) is { } converter)
                return (JsonConverter)Activator.CreateInstance(typeof(CanonicalOrderConverter<>).MakeGenericType(type), converter)!;
            var arguments = OrdinalDictionary(type)!.GetGenericArguments();
            var converterType = arguments[0] == typeof(string)
                ? typeof(StringKeyDictionaryConverter<,>).MakeGenericType(type, arguments[1])
                : typeof(IntegerKeyDictionaryConverter<,,>).MakeGenericType(type, arguments[0], arguments[1]);
            return (JsonConverter)Activator.CreateInstance(converterType)!;
        }

        /// <summary>The source's converter for the type, if it can write canonical order.</summary>
        private JsonConverter? OrderedWriter(Type type)
        {
            var converter = source.GetTypeInfo(type).Converter;
            return typeof(ICanonicalOrderConverter<>).MakeGenericType(type).IsInstanceOfType(converter) ? converter : null;
        }

        /// <summary>The <c>KeyValuePair&lt;K, V&gt;</c> of a dictionary the source writes with its built-in converter,
        /// keyed by a string or an integer.</summary>
        private Type? OrdinalDictionary(Type type)
        {
            if (source.GetTypeInfo(type) is not { Kind: JsonTypeInfoKind.Dictionary } info
                || info.Converter.GetType().Assembly != typeof(JsonSerializer).Assembly) return null;
            foreach (var candidate in type.IsInterface ? type.GetInterfaces().Append(type) : type.GetInterfaces())
                if (candidate.IsGenericType && candidate.GetGenericTypeDefinition() == typeof(IEnumerable<>)
                    && candidate.GetGenericArguments()[0] is { IsGenericType: true } item
                    && item.GetGenericTypeDefinition() == typeof(KeyValuePair<,>)
                    && KeyTypes.Contains(item.GetGenericArguments()[0]))
                    return item;
            return null;
        }
    }

    /// <summary>Writes through the source converter's canonical order.</summary>
    private sealed class CanonicalOrderConverter<T>(JsonConverter<T> inner) : JsonConverter<T>
    {
        private readonly ICanonicalOrderConverter<T> _ordered = (ICanonicalOrderConverter<T>)inner;

        public override bool HandleNull => inner.HandleNull;

        public override T Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options) =>
            throw new NotSupportedException("Canonical write options do not read");

        public override void Write(Utf8JsonWriter writer, T value, JsonSerializerOptions options) =>
            _ordered.WriteCanonicalOrder(writer, value, options);
    }

    /// <summary>Writes a dictionary as the built-in converter does, an object of key text to value, with the entries in
    /// ordinal order of their key text. The entries are sorted in a pooled buffer, because every city and player
    /// carries such dictionaries and the state hash writes them all.</summary>
    private abstract class OrdinalDictionaryConverter<TDictionary, TKey, TValue> : JsonConverter<TDictionary>
        where TDictionary : IEnumerable<KeyValuePair<TKey, TValue>>
        where TKey : notnull
    {
        private readonly Comparison<KeyValuePair<TKey, TValue>> _byKeyText;

        protected OrdinalDictionaryConverter() => _byKeyText = (a, b) => CompareKeyText(a.Key, b.Key);

        /// <summary>Ordinal order of the two keys' text.</summary>
        protected abstract int CompareKeyText(TKey left, TKey right);
        /// <summary>Write the key's text as a property name, as the built-in converter writes it.</summary>
        protected abstract void WriteKey(Utf8JsonWriter writer, TKey key);

        public override TDictionary Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options) =>
            throw new NotSupportedException("Canonical write options do not read");

        public override void Write(Utf8JsonWriter writer, TDictionary value, JsonSerializerOptions options)
        {
            bool counted = value.TryGetNonEnumeratedCount(out int known);
            if (counted && known == 0)
            {
                // Most plots carry empty dictionaries, and a sorted one allocates its walk stack even when empty.
                writer.WriteStartObject();
                writer.WriteEndObject();
                return;
            }
            var entries = ArrayPool<KeyValuePair<TKey, TValue>>.Shared.Rent(counted ? known : 16);
            int count = 0;
            try
            {
                // The common dictionaries enumerate through their struct enumerators rather than a boxed one.
                switch (value)
                {
                    case SortedDictionary<TKey, TValue> sorted: foreach (var entry in sorted) Add(ref entries, ref count, entry); break;
                    case Dictionary<TKey, TValue> hashed: foreach (var entry in hashed) Add(ref entries, ref count, entry); break;
                    default: foreach (var entry in value) Add(ref entries, ref count, entry); break;
                }
                var span = entries.AsSpan(0, count);
                span.Sort(_byKeyText);
                writer.WriteStartObject();
                foreach (var (key, item) in span)
                {
                    WriteKey(writer, key);
                    JsonSerializer.Serialize(writer, item, options);
                }
                writer.WriteEndObject();
            }
            finally
            {
                ArrayPool<KeyValuePair<TKey, TValue>>.Shared.Return(entries, clearArray: RuntimeHelpers.IsReferenceOrContainsReferences<KeyValuePair<TKey, TValue>>());
            }
        }

        private static void Add(ref KeyValuePair<TKey, TValue>[] entries, ref int count, KeyValuePair<TKey, TValue> entry)
        {
            if (count == entries.Length)
            {
                var larger = ArrayPool<KeyValuePair<TKey, TValue>>.Shared.Rent(count * 2);
                entries.AsSpan(0, count).CopyTo(larger);
                ArrayPool<KeyValuePair<TKey, TValue>>.Shared.Return(entries, clearArray: true);
                entries = larger;
            }
            entries[count++] = entry;
        }
    }

    /// <summary>String keys: the key is its text.</summary>
    private sealed class StringKeyDictionaryConverter<TDictionary, TValue> : OrdinalDictionaryConverter<TDictionary, string, TValue>
        where TDictionary : IEnumerable<KeyValuePair<string, TValue>>
    {
        protected override int CompareKeyText(string left, string right) => string.CompareOrdinal(left, right);
        protected override void WriteKey(Utf8JsonWriter writer, string key) => writer.WritePropertyName(key);
    }

    /// <summary>Integer keys: the text is the invariant decimal form, compared without formatting it.</summary>
    private sealed class IntegerKeyDictionaryConverter<TDictionary, TKey, TValue> : OrdinalDictionaryConverter<TDictionary, TKey, TValue>
        where TDictionary : IEnumerable<KeyValuePair<TKey, TValue>>
        where TKey : notnull, IBinaryInteger<TKey>
    {
        protected override int CompareKeyText(TKey left, TKey right) =>
            DecimalText.Compare(Int128.CreateTruncating(left), Int128.CreateTruncating(right));

        protected override void WriteKey(Utf8JsonWriter writer, TKey key)
        {
            Span<byte> text = stackalloc byte[24];
            if (!key.TryFormat(text, out int length, default, CultureInfo.InvariantCulture))
                throw new InvalidOperationException($"Key {key} does not fit its buffer");
            writer.WritePropertyName(text[..length]);
        }
    }
}

/// <summary>Ordinal order of integers' invariant decimal text, without formatting them: a minus sign sorts before every
/// digit, and two magnitudes compare digit by digit, a shorter one first when it is a prefix of the other.</summary>
internal static class DecimalText
{
    /// <summary>Ten to the powers 0 through 19: enough to pad any 64-bit magnitude, which has at most 20 digits, to 20
    /// digits.</summary>
    private static readonly UInt128[] Powers = Enumerable.Range(0, 20).Select(n => UInt128.Parse("1" + new string('0', n), CultureInfo.InvariantCulture)).ToArray();

    /// <summary>Compare the decimal text of two integers that fit in 64 bits, signed or not.</summary>
    public static int Compare(Int128 left, Int128 right)
    {
        bool leftNegative = left < 0, rightNegative = right < 0;
        if (leftNegative != rightNegative) return leftNegative ? -1 : 1;
        return CompareDigits((UInt128)(leftNegative ? -left : left), (UInt128)(rightNegative ? -right : right));
    }

    private static int CompareDigits(UInt128 left, UInt128 right)
    {
        int leftDigits = Digits(left), rightDigits = Digits(right);
        // Pad both with zeros on the right to 20 digits: zero is the smallest digit, so padding keeps the order of
        // the digits they have and leaves only a prefix to break the tie, which sorts first as the shorter text.
        int compared = (left * Powers[20 - leftDigits]).CompareTo(right * Powers[20 - rightDigits]);
        return compared != 0 ? compared : leftDigits.CompareTo(rightDigits);
    }

    private static int Digits(UInt128 value)
    {
        int digits = 1;
        while (digits < 20 && value >= Powers[digits]) digits++;
        return digits;
    }
}
