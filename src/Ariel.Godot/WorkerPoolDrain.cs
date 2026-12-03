using Godot;

namespace Ariel.Client;

/// <summary>Holds the client's exit until the engine's worker pool has no low-priority task left waiting, which
/// keeps the engine from hanging at shutdown.</summary>
/// <remarks>
/// <para>At shutdown the engine waits for every worker thread of its <c>WorkerThreadPool</c> to report idle
/// (<c>exit_languages_threads</c>, called from <c>Main::cleanup</c>). A worker that wakes for that request while
/// low-priority tasks still wait in their queue goes back to sleep without reporting. Draining the queue then
/// wakes only the workers that run its tasks, so the others never report, and the process hangs in
/// <c>Main::cleanup</c> with every thread asleep. The engine (4.7.2 and its master branch) has this race.</para>
/// <para>The renderer queues a low-priority task for every specialized pipeline it compiles in the background. A
/// capture that quits a few frames after a large scene first draws leaves dozens queued, most of all on a software
/// rasterizer (Xvfb's llvmpipe), so the revealed-terrain capture hung every time.</para>
/// <para>The fix posts a low-priority task of its own and waits for it. Low-priority tasks start in the order they
/// were posted: one waits in the queue only while the maximum number of them already runs, and each that finishes
/// starts the next. So once this task has run, the queue is empty. Called after the scene tree has left, no frame
/// is drawn afterwards to queue more, and the pool's exit request finds every worker able to report.</para>
/// </remarks>
internal static class WorkerPoolDrain
{
    /// <summary>Block until every low-priority task posted so far has started. Call it only when the scene is
    /// leaving for good: it waits for the background compilations, which on a software rasterizer can take a few
    /// seconds.</summary>
    public static void Wait()
    {
        var marker = WorkerThreadPool.AddTask(Callable.From(() => { }), highPriority: false,
            description: "Ariel exit: drain low-priority tasks");
        WorkerThreadPool.WaitForTaskCompletion(marker);
    }
}
