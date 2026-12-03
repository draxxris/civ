using System.Buffers;
using System.Text;
using System.Text.Json;

namespace Ariel.Game;

/// <summary>The general canonicalizer: rewrites serializer output with every object's properties in ordinal order of
/// their decoded names (stable, so duplicate names keep their order), copying scalars verbatim and rejecting
/// non-integer numbers.
/// Serializer output already carries canonical scalar bytes: property order is the only thing left to fix, and the
/// serializer and <see cref="Utf8JsonWriter"/> share the same encoder, so a scalar's raw bytes are what re-encoding
/// it would produce. One pass copies scalars and buffers each object's values until its names are sorted.
/// <see cref="CanonicalJson"/> uses it only for output that <see cref="CanonicalCheck"/> finds out of order.</summary>
internal static class CanonicalReorder
{
    /// <summary>Scratch for one object nesting level is dropped after use above this size.</summary>
    private const int MaxKeptScratch = 8 * 1024 * 1024;

    /// <summary>Write the canonical form of <paramref name="json"/>, one compact JSON value, to
    /// <paramref name="output"/>.</summary>
    public static void Write(ReadOnlySpan<byte> json, ArrayBufferWriter<byte> output)
    {
        var reader = new Utf8JsonReader(json);
        reader.Read();
        WriteValue(json, ref reader, output, depth: 0);
    }

    private struct Property
    {
        public int NameStart, NameLength, Offset, Length;
        /// <summary>Ordinal-comparable prefix of the name, so the sort compares a ulong instead of bytes.</summary>
        public ulong Key;
        /// <summary>Decoded name, set only when the raw bytes are escaped or non-ASCII.</summary>
        public string? Name;
    }

    /// <summary>The first seven name bytes, zero padded: a short name's padding sorts it before any longer name that
    /// shares its prefix, and names that agree on seven bytes fall back to the full comparison.</summary>
    private static void MeasureName(ReadOnlySpan<byte> json, ref Property property)
    {
        ulong packed = 0;
        bool escaped = false;
        for (int i = 0; i < property.NameLength; i++)
        {
            byte b = json[property.NameStart + i];
            // Escaped and non-ASCII names are sorted by their decoded text, because the escape bytes order
            // differently from the characters behind them.
            if (b >= 0x80 || b == (byte)'\\') escaped = true;
            if (i < 7) packed |= (ulong)b << (56 - i * 8);
        }
        property.Key = packed;
        if (escaped) property.Name = DecodeName(json, property.NameStart, property.NameLength);
    }

    private static string DecodeName(ReadOnlySpan<byte> json, int start, int length)
    {
        var quoted = new byte[length + 2];
        quoted[0] = (byte)'"';
        json.Slice(start, length).CopyTo(quoted.AsSpan(1));
        quoted[^1] = (byte)'"';
        using var document = JsonDocument.Parse(quoted);
        return document.RootElement.GetString() ?? throw new InvalidDataException("Property name is not a string");
    }

    private static void WriteValue(ReadOnlySpan<byte> json, ref Utf8JsonReader reader, ArrayBufferWriter<byte> output, int depth)
    {
        switch (reader.TokenType)
        {
            case JsonTokenType.StartObject: WriteObject(json, ref reader, output, depth); break;
            case JsonTokenType.StartArray: WriteArray(json, ref reader, output, depth); break;
            case JsonTokenType.String: AppendRawString(json, ref reader, output); break;
            case JsonTokenType.Number:
                if (!reader.TryGetInt64(out _) && !reader.TryGetUInt64(out _))
                    throw new InvalidDataException("Deterministic data must contain only integer numbers");
                output.Write(json.Slice((int)reader.TokenStartIndex, (int)(reader.BytesConsumed - reader.TokenStartIndex)));
                break;
            case JsonTokenType.True: output.Write("true"u8); break;
            case JsonTokenType.False: output.Write("false"u8); break;
            case JsonTokenType.Null: output.Write("null"u8); break;
            default: throw new InvalidDataException($"Unexpected JSON token {reader.TokenType}");
        }
    }

    private static void WriteObject(ReadOnlySpan<byte> json, ref Utf8JsonReader reader, ArrayBufferWriter<byte> output, int depth)
    {
        // Property values must be buffered until the names are sorted. The buffer belongs to this nesting
        // level only: arrays emit their elements one after another, so sibling objects share the level below.
        var values = RentScratch();
        var properties = ArrayPool<Property>.Shared.Rent(16);
        try
        {
            int count = 0;
            while (reader.Read())
            {
                if (reader.TokenType == JsonTokenType.EndObject) break;
                if (count == properties.Length) Grow(ref properties, count);
                var property = new Property
                {
                    NameStart = (int)reader.TokenStartIndex + 1,
                    NameLength = reader.ValueSpan.Length,
                    Offset = values.WrittenCount,
                };
                MeasureName(json, ref property);
                reader.Read();
                WriteValue(json, ref reader, values, depth + 1);
                property.Length = values.WrittenCount - property.Offset;
                properties[count++] = property;
            }
            SortByName(json, properties, count);
            output.Write("{"u8);
            var buffered = values.WrittenSpan;
            for (int i = 0; i < count; i++)
            {
                if (i > 0) output.Write(","u8);
                output.Write("\""u8);
                output.Write(json.Slice(properties[i].NameStart, properties[i].NameLength));
                output.Write("\":"u8);
                output.Write(buffered.Slice(properties[i].Offset, properties[i].Length));
            }
            output.Write("}"u8);
            Array.Clear(properties, 0, count);
        }
        finally
        {
            ArrayPool<Property>.Shared.Return(properties);
            ReturnScratch(values);
        }
    }

    private static void WriteArray(ReadOnlySpan<byte> json, ref Utf8JsonReader reader, ArrayBufferWriter<byte> output, int depth)
    {
        output.Write("["u8);
        bool first = true;
        while (reader.Read())
        {
            if (reader.TokenType == JsonTokenType.EndArray) break;
            if (!first) output.Write(","u8);
            first = false;
            WriteValue(json, ref reader, output, depth);
        }
        output.Write("]"u8);
    }

    private static void AppendRawString(ReadOnlySpan<byte> json, ref Utf8JsonReader reader, ArrayBufferWriter<byte> output)
    {
        output.Write("\""u8);
        output.Write(json.Slice((int)reader.TokenStartIndex + 1, reader.ValueSpan.Length));
        output.Write("\""u8);
    }

    [ThreadStatic] private static Stack<ArrayBufferWriter<byte>>? _scratches;

    private static ArrayBufferWriter<byte> RentScratch()
    {
        var pool = _scratches ??= new Stack<ArrayBufferWriter<byte>>();
        if (pool.Count == 0) return new ArrayBufferWriter<byte>(256);
        var buffer = pool.Pop();
        buffer.Clear();
        return buffer;
    }

    private static void ReturnScratch(ArrayBufferWriter<byte> buffer)
    {
        if (buffer.Capacity > MaxKeptScratch) return; // One huge state must not pin its buffer forever.
        _scratches!.Push(buffer);
    }
    private static void Grow(ref Property[] properties, int count)
    {
        var larger = ArrayPool<Property>.Shared.Rent(count * 2);
        Array.Copy(properties, larger, count);
        ArrayPool<Property>.Shared.Return(properties);
        properties = larger;
    }

    /// <summary>Insertion sort: stable, so duplicate names keep their order, and object shapes are small.</summary>
    private static void SortByName(ReadOnlySpan<byte> json, Property[] properties, int count)
    {
        for (int i = 1; i < count; i++)
        {
            var property = properties[i];
            int j = i - 1;
            while (j >= 0 && CompareNames(json, properties[j], property) > 0)
            {
                properties[j + 1] = properties[j];
                j--;
            }
            properties[j + 1] = property;
        }
    }

    private static int CompareNames(ReadOnlySpan<byte> json, in Property left, in Property right)
    {
        // UTF-8 byte order is ordinal string order for plain ASCII names, which is every name the shipped content
        // uses; escaped or non-ASCII names compare their decoded text.
        if (left.Name is null && right.Name is null)
        {
            if (left.Key != right.Key) return left.Key < right.Key ? -1 : 1;
            return json.Slice(left.NameStart, left.NameLength).SequenceCompareTo(json.Slice(right.NameStart, right.NameLength));
        }
        return string.CompareOrdinal(NameOf(json, left), NameOf(json, right));
    }

    private static string NameOf(ReadOnlySpan<byte> json, in Property property) =>
        property.Name ?? Encoding.UTF8.GetString(json.Slice(property.NameStart, property.NameLength));
}
