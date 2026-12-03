using Godot;

namespace Ariel.Client;

/// <summary>Releases, while the engine is still whole, every C# wrapper of an engine object that the game has let
/// go of, so no wrapper is released by the .NET finalizer after the engine has torn down.</summary>
/// <remarks>
/// <para>Each C# wrapper of a reference-counted engine object (a material, a mesh, an image) holds one reference to
/// it until the wrapper is disposed. A wrapper the game drops without disposing is released by its finalizer, on the
/// .NET finalizer thread, at some time after a garbage collection finds it unreachable.</para>
/// <para>At shutdown the engine disposes the wrappers it still tracks, but it tracks them through weak references,
/// which a collection clears. A wrapper that a collection found unreachable but whose finalizer has not run yet is
/// skipped: the engine reports it as a <c>Leaked unsafe reference</c> and its object as leaked, and the finalizer
/// runs later, on its own thread, while or after the engine frees its object database and servers. Under load the
/// finalizer thread lags, and the late release crashes the process at exit (signal 11).</para>
/// <para><see cref="Run"/> frees the owner's children, the whole game, then collects and waits for the finalizers,
/// twice, because a finalizer can drop the last reference to another wrapper. Every wrapper the game let go of is
/// then released on the finalizer thread while the engine is whole. What stays reachable the engine disposes
/// itself.</para>
/// </remarks>
internal static class WrapperRelease
{
    /// <summary>Free <paramref name="owner"/>'s children and release every wrapper left unreachable. Call it from the
    /// owner's <c>NOTIFICATION_PREDELETE</c>, when the scene tree is being deleted at exit.</summary>
    public static void Run(Node owner)
    {
        foreach (var child in owner.GetChildren()) child.Free();
        for (int pass = 0; pass < 2; pass++)
        {
            GC.Collect();
            GC.WaitForPendingFinalizers();
        }
    }
}
