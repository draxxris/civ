using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>
/// The shade the tree crowns cast on each chunk's ground, the sky they leave open over it and the litter under them
/// (<see cref="ChunkSunlight.CanopyShade"/>), as two texture arrays with one layer per chunk, by chunk id. The shade
/// array (RGBA8) has mipmaps, so a distant wood averages its shadows rather than shimmering; the litter array (RGBA8,
/// the trees whose litter patches meet at each texel) has none, as its codes do not average. The terrain, sea and river
/// shaders pick a point's layer from its world position (<c>canopy_light</c> in terrain_common.gdshaderinc, and
/// <c>canopy_sky</c>, <c>canopy_litter</c> and <c>canopy_owners</c> for the leaf litter under the crowns). The arrays
/// are made whole at the first build and a layer replaced at each later one.
/// </summary>
internal sealed class CanopyShadeTexture
{
    private readonly TerrainChunks _chunks;
    private readonly Texture2DArray _shade = new();
    private readonly Texture2DArray _litter = new();
    private bool _made;

    public CanopyShadeTexture(TerrainChunks chunks) => _chunks = chunks;

    /// <summary>A chunk's canopy images, the shade with its mipmaps; safe on a worker thread.</summary>
    public static (Image Shade, Image Litter) Images(CanopyImages canopy)
    {
        var shade = Image.CreateFromData(ChunkSunlight.ShadeColumns, ChunkSunlight.ShadeRows, false, Image.Format.Rgba8, canopy.Shade);
        shade.GenerateMipmaps();
        var litter = Image.CreateFromData(ChunkSunlight.ShadeColumns, ChunkSunlight.ShadeRows, false, Image.Format.Rgba8, canopy.Litter);
        return (shade, litter);
    }

    /// <summary>Bind the arrays and the chunk layout to a material that includes terrain_common.gdshaderinc.</summary>
    public void Bind(ShaderMaterial material)
    {
        material.SetShaderParameter("canopy_shade", _shade);
        material.SetShaderParameter("canopy_owners", _litter);
        material.SetShaderParameter("canopy_chunks", new Vector2I(_chunks.Columns, _chunks.Rows));
        material.SetShaderParameter("canopy_chunk_size", new Vector2((float)ChunkSunlight.ShadeWidth, (float)ChunkSunlight.ShadeDepth));
        material.SetShaderParameter("canopy_z0", (float)_chunks.Chunks[0].Z0);
    }

    /// <summary>Upload the canopy images of the given chunks; on the first call, every chunk not given is in full light
    /// with no litter.</summary>
    public void Update(IReadOnlyList<int> ids, IReadOnlyList<(Image Shade, Image Litter)> images)
    {
        if (_made)
        {
            for (int i = 0; i < ids.Count; i++)
            {
                _shade.UpdateLayer(images[i].Shade, ids[i]);
                _litter.UpdateLayer(images[i].Litter, ids[i]);
            }
            return;
        }
        var layers = new (Image Shade, Image Litter)?[_chunks.Chunks.Count];
        for (int i = 0; i < ids.Count; i++) layers[ids[i]] = images[i];
        (Image Shade, Image Litter)? open = null;
        var shades = new Godot.Collections.Array<Image>();
        var litters = new Godot.Collections.Array<Image>();
        foreach (var layer in layers)
        {
            var (shade, litter) = layer ?? (open ??= Open());
            shades.Add(shade);
            litters.Add(litter);
        }
        _shade.CreateFromImages(shades);
        _litter.CreateFromImages(litters);
        _made = true;
    }

    /// <summary>A chunk with no trees: full light, open sky and no litter.</summary>
    private static (Image Shade, Image Litter) Open()
    {
        var shade = new byte[ChunkSunlight.ShadeColumns * ChunkSunlight.ShadeRows * ChunkSunlight.ShadeChannels];
        Array.Fill(shade, (byte)255);
        return Images(new(shade, new byte[ChunkSunlight.ShadeColumns * ChunkSunlight.ShadeRows * ChunkSunlight.LitterChannels]));
    }
}
