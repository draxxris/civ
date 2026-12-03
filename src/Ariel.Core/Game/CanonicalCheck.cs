using System.Text.Json;

namespace Ariel.Game;

/// <summary>Decides, in one read and without copying, whether serializer output is already canonical: compact, every
/// object's property names in non-descending ordinal order, and integers only. Such output is byte for byte what
/// <see cref="CanonicalReorder"/> would write, so it can be hashed or decoded where it lies.</summary>
/// <remarks>
/// <see cref="CanonicalReorder"/> copies every scalar verbatim and writes each object as <c>{"name":value,...}</c> and
/// each array as <c>[value,...]</c>, with no whitespace, keeping duplicate names in their order. So its output equals
/// its input exactly when the input has no whitespace between tokens and no object has a name that sorts before the
/// one ahead of it. Names that are escaped or not plain ASCII are sorted by their decoded text, whose order can differ
/// from their bytes; this check does not decode them and reports them as a violation, leaving them to the reorder.
/// </remarks>
internal static class CanonicalCheck
{
    /// <summary>The reader's default nesting limit, which <see cref="CanonicalReorder"/> also reads under.</summary>
    private const int MaxDepth = 64;

    /// <summary>True when <paramref name="json"/> is already canonical. Throws for a non-integer number, exactly as
    /// canonicalizing it would.</summary>
    public static bool IsCanonical(ReadOnlySpan<byte> json) => FindViolation(json) < 0;

    /// <summary>The offset of the first token that keeps <paramref name="json"/> from being canonical, or -1.</summary>
    public static int FindViolation(ReadOnlySpan<byte> json)
    {
        var reader = new Utf8JsonReader(json);
        // The previous property name of the open object at each depth, as an offset and length into the input; a
        // negative length means the object has no property yet.
        Span<int> nameStart = stackalloc int[MaxDepth + 2];
        Span<int> nameLength = stackalloc int[MaxDepth + 2];
        int end = 0;
        while (reader.Read())
        {
            int start = (int)reader.TokenStartIndex;
            // Between two tokens of compact output there are only separators.
            for (int i = end; i < start; i++)
                if (json[i] != (byte)',' && json[i] != (byte)':') return i;
            end = (int)reader.BytesConsumed;
            switch (reader.TokenType)
            {
                case JsonTokenType.StartObject:
                    nameLength[reader.CurrentDepth + 1] = -1;
                    break;
                case JsonTokenType.PropertyName:
                {
                    int depth = reader.CurrentDepth;
                    if (reader.ValueIsEscaped) return start;
                    var name = reader.ValueSpan;
                    if (name.IndexOfAnyInRange((byte)0x80, (byte)0xFF) >= 0) return start;
                    int offset = start + 1;
                    if (nameLength[depth] >= 0 && json.Slice(nameStart[depth], nameLength[depth]).SequenceCompareTo(name) > 0)
                        return start;
                    nameStart[depth] = offset;
                    nameLength[depth] = name.Length;
                    break;
                }
                case JsonTokenType.Number:
                    if (!reader.TryGetInt64(out _) && !reader.TryGetUInt64(out _))
                        throw new InvalidDataException("Deterministic data must contain only integer numbers");
                    break;
            }
        }
        return end == json.Length ? -1 : end;
    }
}
