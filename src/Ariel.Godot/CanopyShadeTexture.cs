using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>
/// The shade the tree crowns cast on each chunk's ground and the sky they leave open over it
/// (<see cref="ChunkSunlight.CanopyShade"/>), one layer of an RG8 texture array per chunk, by chunk id, with mipmaps so a distant wood averages its shadows rather than shimmering. The
/// terrain, sea and river shaders pick a point's layer from its world position (<c>canopy_light</c> in
/// terrain_common.gdshaderinc, and <c>canopy_sky</c> and <c>canopy_needles</c> for the leaf litter under the crowns). The array is made whole at the first build and a layer replaced at each later one.
/// </summary>
internal sealed class CanopyShadeTexture
{
    private readonly TerrainChunks _chunks;
    private readonly Texture2DArray _texture = new();
    private bool _made;

    public CanopyShadeTexture(TerrainChunks chunks) => _chunks = chunks;

    /// <summary>A chunk's shade as an image, with its mipmaps; safe on a worker thread.</summary>
    public static Image Image(byte[] shade)
    {
        var image = Godot.Image.CreateFromData(ChunkSunlight.ShadeColumns, ChunkSunlight.ShadeRows, false, Godot.Image.Format.Rgb8, shade);
        image.GenerateMipmaps();
        return image;
    }

    /// <summary>Bind the array and the chunk layout to a material that includes terrain_common.gdshaderinc.</summary>
    public void Bind(ShaderMaterial material)
    {
        material.SetShaderParameter("canopy_shade", _texture);
        material.SetShaderParameter("canopy_chunks", new Vector2I(_chunks.Columns, _chunks.Rows));
        material.SetShaderParameter("canopy_chunk_size", new Vector2((float)ChunkSunlight.ShadeWidth, (float)ChunkSunlight.ShadeDepth));
        material.SetShaderParameter("canopy_z0", (float)_chunks.Chunks[0].Z0);
    }

    /// <summary>Upload the shade of the given chunks; on the first call, every chunk not given is in full light.</summary>
    public void Update(IReadOnlyList<int> ids, IReadOnlyList<Image> images)
    {
        if (_made)
        {
            for (int i = 0; i < ids.Count; i++) _texture.UpdateLayer(images[i], ids[i]);
            return;
        }
        var layers = new Image?[_chunks.Chunks.Count];
        for (int i = 0; i < ids.Count; i++) layers[ids[i]] = images[i];
        Image? light = null;
        var all = new Godot.Collections.Array<Image>();
        foreach (var layer in layers)
            all.Add(layer ?? (light ??= Lit()));
        _texture.CreateFromImages(all);
        _made = true;
    }

    private static Image Lit()
    {
        var shade = new byte[ChunkSunlight.ShadeColumns * ChunkSunlight.ShadeRows * ChunkSunlight.ShadeChannels];
        Array.Fill(shade, (byte)255);
        return Image(shade);
    }
}
