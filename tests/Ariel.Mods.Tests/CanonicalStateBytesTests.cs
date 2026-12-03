using System.Text;
using System.Text.Json;
using Ariel.Composition;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The lockstep state hash takes its canonical bytes straight from the serializer. On real game states, with
/// every optional feature mod's state components attached, those bytes must equal what the general reorder writes,
/// and must come straight from the serializer: a state that silently needed the reorder would keep every hash right
/// and quietly pay for the reorder again.</summary>
public sealed class CanonicalStateBytesTests
{
    /// <summary>The optional feature mods of <c>build/Mods.props</c>, which multiplayer games and ai:play load.</summary>
    private static readonly string[] OptionalFeatureMods =
        ["Votes", "ProjectsVictory", "Corporations", "Espionage", "Events", "ScriptedWonders", "Revolution"];

    private static readonly Lazy<ContentDb> Content = new(() =>
        ModLoader.Build(GameContent.Staged(AppContext.BaseDirectory, OptionalFeatureMods)));

    [Fact]
    public void FreshStandardWorldIsCanonicalAsSerialized()
    {
        var sim = GameFactory.CreateAi(Content.Value, seed: 9, players: 8, world: "foundation:worldsize_standard");
        AssertDirectAndEqual(sim);
    }

    [Fact]
    public void PlayedIndustrialGameIsCanonicalAsSerializedBeforeAndAfterASave()
    {
        var sim = GameFactory.CreateAi(Content.Value, seed: 5, players: 4, era: "foundation:era_industrial");
        for (int i = 0; i < 12; i++) sim.AdvanceTurn();
        Assert.Contains(sim.State.Cities, c => c.Extensions.Values.Count > 0);
        AssertDirectAndEqual(sim);

        var loaded = SaveGame.Load(Content.Value, SaveGame.Save(sim));
        AssertDirectAndEqual(loaded);
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }

    /// <summary>The value <see cref="StateHasher"/> hashes, by both its paths, and the save, which canonicalizes the
    /// state inside its snapshot.</summary>
    private static void AssertDirectAndEqual(Simulation sim)
    {
        var (a, b, c, d) = sim.Rng.State;
        AssertDirectAndEqual(new { State = sim.State, Rng = new[] { a, b, c, d } });
        Assert.Equal(Fnv1a64(CanonicalJson.ReorderedBytes(new { State = sim.State, Rng = new[] { a, b, c, d } })), sim.ComputeHash());
        Assert.Equal(Encoding.UTF8.GetString(CanonicalJson.ReorderedBytes(new { State = sim.State })),
            CanonicalJson.Serialize(new { State = sim.State }));
    }

    private static void AssertDirectAndEqual<T>(T value)
    {
        var (bytes, direct) = CanonicalJson.CanonicalBytes(value);
        Assert.True(CanonicalJson.ReorderedBytes(value).AsSpan().SequenceEqual(bytes), "The canonical bytes differ from the general reorder");
        if (direct) return;
        var serialized = JsonSerializer.SerializeToUtf8Bytes(value, CanonicalJson.WriteOptions);
        int at = CanonicalCheck.FindViolation(serialized);
        int from = Math.Max(0, at - 300);
        Assert.Fail($"The state needed the reorder at byte {at}: ...{Encoding.UTF8.GetString(serialized, from, Math.Min(400, serialized.Length - from))}");
    }

    private static ulong Fnv1a64(ReadOnlySpan<byte> bytes)
    {
        ulong hash = 14695981039346656037UL;
        foreach (byte b in bytes) { hash ^= b; hash = unchecked(hash * 1099511628211UL); }
        return hash;
    }
}
