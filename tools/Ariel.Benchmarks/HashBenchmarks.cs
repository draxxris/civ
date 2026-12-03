using System.Buffers;
using System.Diagnostics;
using System.Text.Json;
using Ariel.Content;
using Ariel.Game;
using Ariel.Mods.Tests;

/// <summary>The lockstep state hash: time, allocation and gen-2 collections per <see cref="Simulation.ComputeHash"/>,
/// on a fresh gigantic world and on a standard eight-player game played to turn 100, or on saved games given with
/// <c>--load SAVE</c> (repeatable). Each workload also times plain serialization of the same value, as the floor a
/// hash built on the serializer cannot go below.</summary>
internal static class HashBenchmarks
{
    private const int Samples = 100;

    public static void Run(ContentDb content, IReadOnlyList<string> saves)
    {
        if (saves.Count > 0)
        {
            foreach (var path in saves)
                Measure($"Save {Path.GetFileName(path)}", SaveGame.Load(content, File.ReadAllText(path), force: true));
            return;
        }
        Measure("Gigantic world at turn 1", GameFactory.CreateAi(content, seed: 9, players: 8, world: "foundation:worldsize_gigantic"));
        var sim = GameFactory.CreateAi(content, seed: 9, players: 8, world: "foundation:worldsize_standard");
        for (int i = 0; i < 99; i++) sim.AdvanceTurn();
        Measure("Standard world at turn 100", sim);
    }

    private static void Measure(string label, Simulation sim)
    {
        ulong hash = sim.ComputeHash();
        Warm(() => sim.ComputeHash());
        Console.WriteLine($"{label}: turn={sim.State.Turn}, plots={sim.State.Plots.Length}, cities={sim.State.Cities.Count}, "
            + $"units={sim.State.Units.Count}, canonical size={CanonicalJson.Serialize(new { sim.State }).Length / 1024} KB, hash={hash:X16}");
        int gen2 = GC.CollectionCount(2);
        long allocated = GC.GetTotalAllocatedBytes(true);
        var clock = Stopwatch.StartNew();
        for (int i = 0; i < Samples; i++)
            if (sim.ComputeHash() != hash) throw new InvalidOperationException("The state hash changed between samples");
        clock.Stop();
        long bytes = GC.GetTotalAllocatedBytes(true) - allocated;
        Console.WriteLine($"  ComputeHash x{Samples}: {clock.Elapsed.TotalMilliseconds / Samples:F2} ms each, "
            + $"{bytes / Samples / 1024.0:F0} KB allocated each, gen-2 collections={GC.CollectionCount(2) - gen2}");

        var buffer = new ArrayBufferWriter<byte>(1 << 20);
        var value = new { sim.State };
        Warm(() => Serialize(buffer, value));
        clock.Restart();
        for (int i = 0; i < Samples; i++) Serialize(buffer, value);
        clock.Stop();
        Console.WriteLine($"  Serialize (no canonical pass, no hash) x{Samples}: {clock.Elapsed.TotalMilliseconds / Samples:F2} ms each, "
            + $"{buffer.WrittenCount / 1024} KB");
    }

    /// <summary>Run the work for two seconds first, so the timed samples run tier-1 code rather than the JIT's first
    /// tier, which a 100-sample loop over a large state otherwise spends a third of its time in.</summary>
    private static void Warm(Action work)
    {
        var clock = Stopwatch.StartNew();
        while (clock.ElapsedMilliseconds < 2000) work();
    }

    private static void Serialize<T>(ArrayBufferWriter<byte> buffer, T value)
    {
        buffer.Clear();
        using var writer = new Utf8JsonWriter(buffer);
        JsonSerializer.Serialize(writer, value, CanonicalJson.Options);
    }
}
