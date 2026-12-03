using Xunit;

namespace Ariel.Tests;

/// <summary>Checks that code allocates nothing on the calling thread.</summary>
/// <remarks>
/// <see cref="GC.GetAllocatedBytesForCurrentThread"/> can move by a few hundred bytes up to an allocation quantum
/// (about 8 KB) in a window where the thread allocates nothing: no collection runs and nothing compiles there. Under
/// server GC, with other threads allocating, about one window in 1,500 of the neighbor walk read that way, and once in
/// about 37 million an empty window did, so one reading made a zero-allocation test fail now and then in a loaded suite.
/// Code that really allocates does so on every pass, so the check measures several passes and needs only one to read
/// zero.
/// </remarks>
internal static class Allocations
{
    /// <summary>Run <paramref name="body"/> once to compile and initialize what it reaches, then pass as soon as one of
    /// up to <paramref name="passes"/> measured runs allocates nothing; fail with every reading if none does.</summary>
    public static void AssertNone(Action body, int passes = 5)
    {
        body();
        var readings = new long[passes];
        for (int pass = 0; pass < passes; pass++)
        {
            long before = GC.GetAllocatedBytesForCurrentThread();
            body();
            readings[pass] = GC.GetAllocatedBytesForCurrentThread() - before;
            if (readings[pass] == 0) return;
        }
        Assert.Fail($"allocated on every pass: {string.Join(", ", readings)} bytes");
    }
}
