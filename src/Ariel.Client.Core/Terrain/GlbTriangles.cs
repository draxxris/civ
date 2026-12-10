using System.Text.Json;

namespace Ariel.Client.Terrain;

/// <summary>The triangles of a binary glTF model, as drawn at its origin (its node transforms are not applied: the scatter
/// models have none), each marked whether its material is alpha-masked, as leaf cards are, with the litter its node's
/// extras name.</summary>
public sealed class GlbTriangles
{
    private GlbTriangles(float[] corners, bool[] masked, string? litter) =>
        (Corners, Masked, Litter) = (corners, masked, litter);

    /// <summary>Nine floats per triangle: its three corners' x, y and z.</summary>
    public float[] Corners { get; }

    /// <summary>Per triangle, whether its material cuts it out by its texture's alpha.</summary>
    public bool[] Masked { get; }

    /// <summary>What a tree model sheds on the ground under its crown, as the tree tool names it in a node's extras
    /// (tools/art/tree_models.py): "leaves", "needles" or "fronds"; null when no node names one.</summary>
    public string? Litter { get; }

    /// <summary>The triangles of every mesh primitive in the file; null when it cannot be read as a binary glTF model.</summary>
    public static GlbTriangles? Read(string path)
    {
        try
        {
            var data = File.ReadAllBytes(path);
            if (data.Length < 20 || data[0] != 'g' || data[1] != 'l' || data[2] != 'T' || data[3] != 'F') return null;
            int length = BitConverter.ToInt32(data, 12);
            using var document = JsonDocument.Parse(data.AsMemory(20, length));
            int binary = 20 + length + 8;
            var root = document.RootElement;
            var accessors = root.GetProperty("accessors");
            var views = root.GetProperty("bufferViews");
            var materials = root.TryGetProperty("materials", out var m) ? m : default;
            var corners = new List<float>();
            var masked = new List<bool>();
            foreach (var mesh in root.GetProperty("meshes").EnumerateArray())
                foreach (var primitive in mesh.GetProperty("primitives").EnumerateArray())
                {
                    if (primitive.TryGetProperty("mode", out var mode) && mode.GetInt32() != 4) continue;
                    var positions = Floats(data, binary, accessors[primitive.GetProperty("attributes").GetProperty("POSITION").GetInt32()], views, 3);
                    var indices = primitive.TryGetProperty("indices", out var ix)
                        ? Indices(data, binary, accessors[ix.GetInt32()], views)
                        : Enumerable.Range(0, positions.Length / 3).ToArray();
                    bool mask = primitive.TryGetProperty("material", out var mi) && materials.ValueKind == JsonValueKind.Array
                        && materials[mi.GetInt32()].TryGetProperty("alphaMode", out var alpha) && alpha.GetString() == "MASK";
                    for (int t = 0; t + 2 < indices.Length; t += 3)
                    {
                        for (int k = 0; k < 3; k++)
                            for (int axis = 0; axis < 3; axis++) corners.Add(positions[indices[t + k] * 3 + axis]);
                        masked.Add(mask);
                    }
                }
            string? litter = null;
            if (root.TryGetProperty("nodes", out var nodes))
                foreach (var node in nodes.EnumerateArray())
                    if (node.TryGetProperty("extras", out var extras) && extras.ValueKind == JsonValueKind.Object
                        && extras.TryGetProperty("litter", out var named) && named.ValueKind == JsonValueKind.String)
                        litter = named.GetString();
            return masked.Count == 0 ? null : new GlbTriangles(corners.ToArray(), masked.ToArray(), litter);
        }
        catch (Exception e) when (e is IOException or JsonException or KeyNotFoundException or InvalidOperationException
                                      or IndexOutOfRangeException or ArgumentException)
        {
            return null;
        }
    }

    private static (int Start, int Stride, int Count) Layout(int binary, JsonElement accessor, JsonElement views, int size)
    {
        var view = views[accessor.GetProperty("bufferView").GetInt32()];
        int start = binary + (view.TryGetProperty("byteOffset", out var vo) ? vo.GetInt32() : 0)
                    + (accessor.TryGetProperty("byteOffset", out var ao) ? ao.GetInt32() : 0);
        int stride = view.TryGetProperty("byteStride", out var s) ? s.GetInt32() : size;
        return (start, stride, accessor.GetProperty("count").GetInt32());
    }

    private static float[] Floats(byte[] data, int binary, JsonElement accessor, JsonElement views, int width)
    {
        if (accessor.GetProperty("componentType").GetInt32() != 5126) throw new InvalidOperationException("positions are not floats");
        var (start, stride, count) = Layout(binary, accessor, views, 4 * width);
        var values = new float[count * width];
        for (int i = 0; i < count; i++)
            for (int k = 0; k < width; k++) values[i * width + k] = BitConverter.ToSingle(data, start + i * stride + k * 4);
        return values;
    }

    private static int[] Indices(byte[] data, int binary, JsonElement accessor, JsonElement views)
    {
        int type = accessor.GetProperty("componentType").GetInt32();
        int size = type switch { 5121 => 1, 5123 => 2, 5125 => 4, _ => throw new InvalidOperationException("index type") };
        var (start, stride, count) = Layout(binary, accessor, views, size);
        var values = new int[count];
        for (int i = 0; i < count; i++)
        {
            int at = start + i * stride;
            values[i] = size switch { 1 => data[at], 2 => BitConverter.ToUInt16(data, at), _ => (int)BitConverter.ToUInt32(data, at) };
        }
        return values;
    }
}
