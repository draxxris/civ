using Godot;

namespace Ariel.Client;

/// <summary>Packs the icons the map needs into one texture so a whole layer of icons is a single draw call.</summary>
internal sealed class IconAtlas
{
    private const int Size = 2048;
    private const int Cell = 64;
    private const int PerRow = Size / Cell;

    private readonly IconCache _icons;
    private readonly Image _image = Image.CreateEmpty(Size, Size, false, Image.Format.Rgba8);
    private readonly Dictionary<string, Rect2?> _cells = new();
    private bool _dirty;
    private int _next = 1;

    /// <summary>UV of a solid white pixel (cell 0), so coloured shapes can share the textured material.</summary>
    public Vector2 WhiteUv => new(2f / Size, 2f / Size);

    public ImageTexture Texture { get; }

    public IconAtlas(IconCache icons)
    {
        _icons = icons;
        _image.Fill(new Color(0, 0, 0, 0));
        _image.FillRect(new Rect2I(0, 0, 4, 4), Colors.White);
        Texture = ImageTexture.CreateFromImage(_image);
    }

    /// <summary>UV rectangle of an icon, adding it on first use; null when the id has no art or the atlas is full.</summary>
    public Rect2? UvOf(string? id) => id == null ? null : Pack(id, () => _icons.ImageOf(id));

    /// <summary>UV rectangle of a <see cref="Ariel.Presentation.Symbols"/> icon (<c>res://Symbols/&lt;key&gt;.png</c>),
    /// in colour or, with <paramref name="grey"/>, desaturated and dimmed, as a thing shown but not in use; null when the
    /// key has no art.</summary>
    public Rect2? UvOfSymbol(string key, bool grey) => Pack($"symbol:{key}:{(grey ? "grey" : "colour")}", () =>
    {
        string path = ClientFiles.Path($"Symbols/{key}.png");
        if (!Godot.FileAccess.FileExists(path)) return null;
        var image = Image.LoadFromFile(path);
        image.Convert(Image.Format.Rgba8);
        if (grey) Desaturate(image);
        return image;
    });

    private static void Desaturate(Image image)
    {
        for (int y = 0; y < image.GetHeight(); y++)
            for (int x = 0; x < image.GetWidth(); x++)
            {
                var c = image.GetPixel(x, y);
                float l = (0.3f * c.R + 0.59f * c.G + 0.11f * c.B) * 0.8f;
                image.SetPixel(x, y, new Color(l, l, l, c.A * 0.85f));
            }
    }

    private Rect2? Pack(string id, Func<Image?> load)
    {
        if (_cells.TryGetValue(id, out var cell)) return cell;
        var source = _next < PerRow * PerRow ? load() : null;
        if (source == null) return _cells[id] = null;
        int x = _next % PerRow * Cell, y = _next / PerRow * Cell;
        _next++;
        var sized = (Image)source.Duplicate();
        if (sized.GetWidth() != Cell || sized.GetHeight() != Cell) sized.Resize(Cell, Cell, Image.Interpolation.Bilinear);
        _image.BlitRect(sized, new Rect2I(0, 0, Cell, Cell), new Vector2I(x, y));
        _dirty = true;
        const float inset = 0.5f / Size;
        return _cells[id] = new Rect2(x / (float)Size + inset, y / (float)Size + inset, (float)Cell / Size - 2 * inset, (float)Cell / Size - 2 * inset);
    }

    /// <summary>Upload newly packed icons to the GPU; call once after building a layer.</summary>
    public void Flush()
    {
        if (!_dirty) return;
        Texture.Update(_image);
        _dirty = false;
    }
}
