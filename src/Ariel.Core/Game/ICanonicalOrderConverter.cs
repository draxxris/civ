using System.Text.Json;

namespace Ariel.Game;

/// <summary>A JSON converter that can write its value in canonical order: the same tokens its <c>Write</c> writes, with
/// every object's property names in ordinal order. Canonical data (<see cref="CanonicalJson"/>, the lockstep state
/// hash, saves and digests) uses it, so a converter that writes keys in some other order does not cost the general
/// reorder on every hash. Saves, copies and loading keep the converter's own <c>Write</c>.</summary>
/// <remarks>Only order may differ: <see cref="CanonicalCheck"/> verifies order on every output, but a different token
/// would change the canonical bytes and every hash built on them.</remarks>
public interface ICanonicalOrderConverter<in T>
{
    /// <summary>Write <paramref name="value"/> as <c>Write</c> would, with object properties in ordinal order.</summary>
    void WriteCanonicalOrder(Utf8JsonWriter writer, T value, JsonSerializerOptions options);
}
