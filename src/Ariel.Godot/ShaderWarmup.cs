using Ariel.Modding;
using Godot;

namespace Ariel.Client;

/// <summary>Compiles the game view's shaders ahead of the view, one per frame, while the main thread has nothing to do
/// but wait on a world generating. The rendering server compiles a shader on the main
/// thread when the first material takes it, about a tenth of a second for each large one (terrain, water, river, road);
/// done here, the game view's materials find the shader loaded and compiled. Loading the shaders on worker threads
/// saved nothing (see docs/OPTIMIZE.md, Pass S2).</summary>
internal sealed class ShaderWarmup
{
    private const string Folder = "res://shaders";
    private readonly Queue<string> _pending;
    /// <summary>The resource cache holds only weak references, so the shaders are kept here, each with the material
    /// that made the rendering server compile it.</summary>
    private readonly List<ShaderMaterial> _compiled = new();

    public ShaderWarmup()
    {
        // Largest first: the longest compiles are the ones worth doing early when the wait is short.
        var files = DirAccess.GetFilesAt(Folder) ?? [];
        _pending = new(files.Where(f => f.EndsWith(".gdshader", StringComparison.Ordinal)).Select(f => $"{Folder}/{f}")
            .OrderByDescending(SizeOf).ThenBy(path => path, StringComparer.Ordinal));
    }

    private static ulong SizeOf(string path)
    {
        using var file = Godot.FileAccess.Open(path, Godot.FileAccess.ModeFlags.Read);
        return file?.GetLength() ?? 0;
    }

    /// <summary>Load and compile the next shader, if any is left.</summary>
    public void Step()
    {
        if (!_pending.TryDequeue(out var path)) return;
        using var trace = StartupTrace.Phase("shader warmup " + path);
        if (GD.Load<Shader>(path) is { } shader) _compiled.Add(new ShaderMaterial { Shader = shader });
    }
}
