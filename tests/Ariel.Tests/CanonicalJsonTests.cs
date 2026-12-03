using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;
using Ariel.Game;
using Xunit;

namespace Ariel.Tests;

public sealed class CanonicalJsonTests
{
    [Theory]
    [InlineData("{\"z\":null,\"a\":[{\"b\":true,\"A\":false},3,1]}",
        "{\"a\":[{\"A\":false,\"b\":true},3,1],\"z\":null}")]
    [InlineData("{\"é\":\"<é>\\n\",\"Z\":-0,\"a\":18446744073709551615,\"A\":-9223372036854775808}",
        "{\"A\":-9223372036854775808,\"Z\":0,\"a\":18446744073709551615,\"\\u00E9\":\"\\u003C\\u00E9\\u003E\\n\"}")]
    [InlineData("{\"b\":0,\"a\":2,\"a\":1}", "{\"a\":2,\"a\":1,\"b\":0}")]
    public void DigestHashesExactCanonicalUtf8(string input, string canonical)
    {
        using var document = JsonDocument.Parse(input);
        Assert.Equal(canonical, CanonicalJson.Serialize(document.RootElement));
        Assert.Equal(Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))),
            CanonicalJson.Digest(document.RootElement));
    }

    /// <summary>The serializer path canonicalizes its own UTF-8 output, so keys that the encoder escapes must sort by
    /// their decoded text, exactly as a parsed document does.</summary>
    [Fact]
    public void SerializerOutputOrdersEscapedAndNonAsciiKeysByTheirDecodedText()
    {
        var values = new SortedDictionary<string, int>(StringComparer.Ordinal)
        {
            ["z"] = 1, ["é"] = 2, ["a"] = 3, ["Z"] = 4, ["\\"] = 5, ["𝄞"] = 6,
        };
        const string canonical = "{\"Z\":4,\"\\\\\":5,\"a\":3,\"z\":1,\"\\u00E9\":2,\"\\uD834\\uDD1E\":6}";
        Assert.Equal(canonical, CanonicalJson.Serialize(values));
        Assert.Equal(Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))), CanonicalJson.Digest(values));
    }

    [Theory]
    [InlineData("1.0")]
    [InlineData("1e0")]
    [InlineData("0.5")]
    [InlineData("18446744073709551616")]
    [InlineData("-9223372036854775809")]
    public void DigestRejectsNonIntegerOrOutOfRangeNumbers(string number)
    {
        using var document = JsonDocument.Parse("{\"nested\":[" + number + "]}");
        Assert.Throws<InvalidDataException>(() => CanonicalJson.Digest(document.RootElement));
    }

    // ---- canonical bytes straight from the serializer --------------------------------------------------------
    //
    // Serialize, Digest and Fnv1a64 take the serializer's output as it stands when CanonicalCheck finds it
    // canonical. Every case below must give exactly the bytes the general reorder gives over the declared order.

    public sealed class Unsorted
    {
        public int Zeta { get; set; } = 1;
        public string Alpha { get; set; } = "a";
        public int[] Empty { get; set; } = [];
        public List<Unsorted> Children { get; set; } = [];
        public SortedDictionary<int, long> ByNumber { get; set; } = new() { [10] = 1, [9] = 2, [-1] = 3, [100] = 4, [2] = 5 };
        public Dictionary<string, int> ByName { get; set; } = new() { ["b"] = 1, ["a"] = 2, ["B"] = 3, ["_"] = 4 };
        public Dictionary<long, string?> Sparse { get; set; } = new() { [long.MaxValue] = null, [long.MinValue] = "min", [0] = "" };
        public SortedSet<string> Tags { get; set; } = new(StringComparer.Ordinal) { "z", "a", "M" };
        public Dictionary<int, int> NoEntries { get; set; } = [];
        public Dictionary<ulong, byte> Unsigned { get; set; } = new() { [ulong.MaxValue] = 1, [9] = 2, [10_000_000_000_000_000_000] = 3, [0] = 4 };
        public SortedDictionary<short, bool> Shorts { get; set; } = new() { [short.MinValue] = true, [-5] = false, [-40] = true, [7] = true };
        public IReadOnlyDictionary<byte, string> Bytes { get; set; } = new Dictionary<byte, string> { [200] = "x", [3] = "y", [25] = "z" };
        public ulong Largest { get; set; } = ulong.MaxValue;
        public long Smallest { get; set; } = long.MinValue;
        public string Text { get; set; } = "héllo <wörld> \"quoted\" \u0001 𝄞 \\ end";
        public object? Anything { get; set; }
        [JsonIgnore] public int Ignored { get; set; } = 7;
    }

    public sealed class Named
    {
        [JsonPropertyName("é")] public int Accented { get; set; } = 1;
        [JsonPropertyName("Z")] public int Upper { get; set; } = 2;
        [JsonPropertyName("a<b")] public int Escaped { get; set; } = 3;
        [JsonPropertyName("a")] public int Plain { get; set; } = 4;
    }

    /// <summary>Writes its keys backwards, or with whitespace, or a name twice, as a mod's converter might.</summary>
    [JsonConverter(typeof(BackwardsConverter))]
    public sealed class Backwards
    {
        public bool Spaced { get; init; }
        public bool Duplicate { get; init; }
    }

    public sealed class BackwardsConverter : JsonConverter<Backwards>
    {
        public override Backwards Read(ref Utf8JsonReader reader, Type type, JsonSerializerOptions options) => throw new NotSupportedException();
        public override void Write(Utf8JsonWriter writer, Backwards value, JsonSerializerOptions options)
        {
            if (value.Spaced) { writer.WriteRawValue("{ \"a\" : [1, 2] }"); return; }
            writer.WriteStartObject();
            writer.WriteNumber("z", 1);
            if (value.Duplicate) { writer.WriteNumber("m", 2); writer.WriteNumber("m", 1); }
            writer.WriteNumber("a", 3);
            writer.WriteEndObject();
        }
    }

    public static TheoryData<string, object> CanonicalCases() => new()
    {
        { "declared out of order, nested", new Unsorted { Children = [new Unsorted(), new Unsorted { Anything = new Unsorted() }] } },
        { "anonymous", new { Zed = 1, Ann = new[] { 3UL, 1UL, 2UL }, Mid = new { Y = true, X = (string?)null } } },
        { "escaped and non-ASCII names", new Named() },
        { "converter writing keys backwards", new { Value = new Backwards(), After = 1 } },
        { "converter writing duplicate names", new { Value = new Backwards { Duplicate = true } } },
        { "converter writing whitespace", new { Value = new Backwards { Spaced = true } } },
        { "parsed element member", new { Doc = JsonDocument.Parse("{\"b\":[{\"y\":1,\"x\":2}],\"a\":-0}").RootElement } },
        { "node member", new { Node = JsonNode.Parse("{\"b\":1,\"a\":{\"d\":2,\"c\":3}}") } },
        { "integral double", new { Ratio = 3.0, Whole = 1e15 } },
        { "polymorphic object", new { Items = new object[] { new Unsorted(), new { B = 2, A = 1 }, 5, "s", new Dictionary<int, object> { [11] = new Unsorted(), [3] = 1 } } } },
        { "empty object", new { } },
        { "top-level dictionary", new SortedDictionary<int, string> { [3] = "c", [21] = "u", [1] = "a" } },
        { "top-level array", new[] { new Named(), new Named() } },
        { "string", "plain \u00e9 text" },
        { "number", 42L },
    };

    [Theory]
    [MemberData(nameof(CanonicalCases))]
    public void CanonicalBytesMatchTheGeneralReorder(string label, object value)
    {
        var expected = CanonicalJson.ReorderedBytes(value);
        var (bytes, _) = CanonicalJson.CanonicalBytes(value);
        Assert.True(expected.AsSpan().SequenceEqual(bytes), $"{label}: {Encoding.UTF8.GetString(bytes)} != {Encoding.UTF8.GetString(expected)}");
        Assert.Equal(Encoding.UTF8.GetString(expected), CanonicalJson.Serialize(value));
        Assert.Equal(Convert.ToHexString(SHA256.HashData(expected)), CanonicalJson.Digest(value));
        Assert.Equal(Fnv1a64(expected), CanonicalJson.Fnv1a64(value));
    }

    /// <summary>Objects and dictionaries the serializer writes itself come out canonical without the reorder; output a
    /// converter or a name escape puts out of order still goes through it.</summary>
    [Theory]
    [InlineData("declared out of order, nested", true)]
    [InlineData("anonymous", true)]
    [InlineData("polymorphic object", true)]
    [InlineData("top-level dictionary", true)]
    [InlineData("escaped and non-ASCII names", false)]
    [InlineData("converter writing keys backwards", false)]
    [InlineData("converter writing whitespace", false)]
    [InlineData("parsed element member", false)]
    public void SerializerWrittenObjectsNeedNoReorder(string label, bool direct)
    {
        var value = CanonicalCases().Single(row => (string)row[0] == label)[1];
        Assert.Equal(direct, CanonicalJson.CanonicalBytes(value).Direct);
    }

    [Theory]
    [InlineData("{\"a\":1,\"a\":0,\"b\":[1,{\"c\":true,\"d\":null}]}", -1)]
    [InlineData("{\"b\":1,\"a\":2}", 7)]
    [InlineData("{\"a\":1, \"b\":2}", 7)]
    [InlineData("[1,2] ", 5)]
    [InlineData("{\"\\u0061\":1}", 1)]
    [InlineData("{\"ab\":{\"z\":1},\"b\":{\"a\":1}}", -1)]
    [InlineData("[{\"b\":1},{\"a\":1}]", -1)]
    public void CheckFindsTheFirstTokenTheReorderWouldChange(string json, int violation)
    {
        Assert.Equal(violation, CanonicalCheck.FindViolation(Encoding.UTF8.GetBytes(json)));
    }

    /// <summary>Integer dictionary keys sort by their decimal text without being formatted.</summary>
    [Fact]
    public void DecimalTextOrderIsTheOrdinalOrderOfTheFormattedNumbers()
    {
        var edges = new Int128[] { 0, 1, 9, 10, 11, 19, 99, 100, 101, -1, -9, -10, -100, int.MaxValue, int.MinValue,
            long.MaxValue, long.MinValue, ulong.MaxValue, 10_000_000_000_000_000_000, 9_999_999_999_999_999_999, 1_000_000_000 };
        var random = new Random(7);
        var values = edges.Concat(Enumerable.Range(0, 400).Select(i => (Int128)(random.NextInt64(long.MinValue, long.MaxValue) >> random.Next(64)))).ToArray();
        foreach (var left in values)
            foreach (var right in values)
                Assert.True(Math.Sign(string.CompareOrdinal(left.ToString(), right.ToString())) == Math.Sign(DecimalText.Compare(left, right)),
                    $"{left} against {right}");
    }

    [Fact]
    public void FastPathRejectsNonIntegerNumbers()
    {
        Assert.Throws<InvalidDataException>(() => CanonicalJson.Fnv1a64(new { A = 1, B = 0.5 }));
        Assert.Throws<InvalidDataException>(() => CanonicalJson.Serialize(new { A = double.MaxValue }));
    }

    private static ulong Fnv1a64(ReadOnlySpan<byte> bytes)
    {
        ulong hash = 14695981039346656037UL;
        foreach (byte b in bytes) { hash ^= b; hash = unchecked(hash * 1099511628211UL); }
        return hash;
    }
}
