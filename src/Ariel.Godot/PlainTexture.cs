using Godot;

namespace Ariel.Client;

/// <summary>Textures read straight from a PNG in the project (res://Water, res://Walls), so the project needs no import
/// step for them. Each is converted to RGBA8 and mipmapped.</summary>
internal static class PlainTexture
{
    /// <summary>The texture at <paramref name="path"/>, or null (with a warning) when it cannot load.</summary>
    public static Texture2D? Load(string path, string what)
    {
        using var image = Image.LoadFromFile(path);
        if (image is null || image.IsEmpty())
        {
            GD.PushWarning($"{what} could not load: {path}");
            return null;
        }
        image.Convert(Image.Format.Rgba8);
        var error = image.GenerateMipmaps();
        if (error != Error.Ok) GD.PushWarning($"{what} mipmaps failed: {error}");
        return ImageTexture.CreateFromImage(image);
    }
}
