using System.Text.Json;
using System.Text.Json.Serialization;

namespace Ariel.Game;

// String-sorted collections must retain their comparer across JSON loading, including mod components.
// They write in ordinal order whatever comparer they hold, so their output is already in canonical order; a
// collection that holds the ordinal comparer is written as it enumerates, without a sorted copy.
internal sealed class OrdinalCollectionConverter : JsonConverterFactory
{
    public override bool CanConvert(Type type)
    {
        if (!type.IsGenericType || type.GetGenericArguments()[0] != typeof(string)) return false;
        var definition = type.GetGenericTypeDefinition();
        return definition == typeof(SortedSet<>) || definition == typeof(SortedDictionary<,>);
    }
    public override JsonConverter CreateConverter(Type type, JsonSerializerOptions options)
    {
        if (type == typeof(SortedSet<string>)) return new StringSetConverter();
        var converter = typeof(StringDictionaryConverter<>).MakeGenericType(type.GetGenericArguments()[1]);
        return (JsonConverter)Activator.CreateInstance(converter)!;
    }
    private sealed class StringSetConverter : JsonConverter<SortedSet<string>>
    {
        public override SortedSet<string> Read(ref Utf8JsonReader reader, Type type, JsonSerializerOptions options) =>
            new(JsonSerializer.Deserialize<string[]>(ref reader, options) ?? throw new JsonException("Empty string set"), StringComparer.Ordinal);
        public override void Write(Utf8JsonWriter writer, SortedSet<string> value, JsonSerializerOptions options)
        {
            if (value.Count > 0 && !ReferenceEquals(value.Comparer, StringComparer.Ordinal))
            {
                JsonSerializer.Serialize(writer, value.Order(StringComparer.Ordinal).ToArray(), options);
                return;
            }
            // Each element as the string array converter writes it. An empty sorted collection still allocates its
            // walk stack to enumerate, and most plots and units carry some.
            writer.WriteStartArray();
            if (value.Count > 0)
                foreach (var item in value)
                    if (item is null) writer.WriteNullValue();
                    else writer.WriteStringValue(item);
            writer.WriteEndArray();
        }
    }
    private sealed class StringDictionaryConverter<T> : JsonConverter<SortedDictionary<string, T>>
    {
        public override SortedDictionary<string, T> Read(ref Utf8JsonReader reader, Type type, JsonSerializerOptions options) =>
            new(JsonSerializer.Deserialize<Dictionary<string, T>>(ref reader, options) ?? throw new JsonException("Empty string dictionary"), StringComparer.Ordinal);
        public override void Write(Utf8JsonWriter writer, SortedDictionary<string, T> value, JsonSerializerOptions options)
        {
            writer.WriteStartObject();
            // An empty sorted dictionary still allocates its walk stack to enumerate, and most plots carry some.
            if (value.Count > 0)
            {
                if (ReferenceEquals(value.Comparer, StringComparer.Ordinal))
                    foreach (var (key, item) in value) WriteEntry(writer, key, item, options);
                else
                    foreach (var (key, item) in value.OrderBy(kv => kv.Key, StringComparer.Ordinal)) WriteEntry(writer, key, item, options);
            }
            writer.WriteEndObject();
        }
        private static void WriteEntry(Utf8JsonWriter writer, string key, T item, JsonSerializerOptions options)
        {
            writer.WritePropertyName(key);
            JsonSerializer.Serialize(writer, item, options);
        }
    }
}
