using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>Albedo RGB and texture height alpha in a mipmapped, uniformly sized RGBA8 array.</summary>
internal static class TerrainTextures
{
    private const int Size = 1024;

    /// <summary>Decode, size and mipmap every layer of the palette, in parallel. It touches only images, never the
    /// rendering server, so it runs on worker threads (see <see cref="ViewAssets"/>).</summary>
    public static Image[] LoadLayers(TerrainPalette palette)
    {
        var layers = palette.Layers;
        var images = new Image[layers.Count];
        Parallel.For(0, layers.Count, i => images[i] = LayerImage(layers[i]));
        return images;
    }

    /// <summary>Upload prepared layers as one texture array, then release the images.</summary>
    public static Texture2DArray Create(Image[] layers)
    {
        var images = new Godot.Collections.Array<Image>(layers);
        var array = new Texture2DArray();
        var error = array.CreateFromImages(images);
        foreach (var image in layers) image.Dispose();
        if (error != Error.Ok) throw new InvalidOperationException($"Terrain texture array creation failed: {error}");
        return array;
    }

    private static Image LayerImage(TerrainPaletteLayer layer)
    {
        Image? image = layer.TexturePath is { } path ? Image.LoadFromFile(path) : null;
        if (image is null || image.IsEmpty())
        {
            image?.Dispose();
            if (layer.TexturePath is not null) GD.PushWarning($"Terrain texture could not load: {layer.TexturePath}");
            image = Image.CreateEmpty(4, 4, false, Image.Format.Rgba8);
            image.Fill(new Color(layer.Fallback.R, layer.Fallback.G, layer.Fallback.B, 0.5f));
        }
        image.ClearMipmaps();
        image.Convert(Image.Format.Rgba8);
        image.Resize(Size, Size, Image.Interpolation.Lanczos);
        var error = image.GenerateMipmaps();
        if (error != Error.Ok) throw new InvalidOperationException($"Terrain mipmap generation failed for {layer.Id}: {error}");
        return image;
    }
}
