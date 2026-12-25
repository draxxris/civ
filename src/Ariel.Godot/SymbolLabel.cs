using Ariel.Presentation;
using Godot;

namespace Ariel.Client;

/// <summary>The symbol icons (<c>res://Symbols/&lt;key&gt;.png</c>), loaded on first use. A key with no art is
/// remembered as missing, so its word is drawn and the disk is not asked again.</summary>
internal static class SymbolIcons
{
    private static readonly Dictionary<string, Texture2D?> Textures = new(StringComparer.Ordinal);

    public static Texture2D? Of(string key)
    {
        if (Textures.TryGetValue(key, out var texture)) return texture;
        string path = ClientFiles.Path($"Symbols/{key}.png");
        return Textures[key] = Godot.FileAccess.FileExists(path) ? PlainTexture.Load(path, $"Symbol {key}") : null;
    }
}

/// <summary>
/// One line of UI text whose <see cref="Symbols"/> markers are drawn as icons, at about the text's height. A key with
/// no art falls back to its word. The line is built from text and image items, not parsed BBCode, so a bracket in the
/// text is never read as a tag. It is clipped to its width like a plain clipped label, so a long line never widens
/// the row it sits in.
/// </summary>
internal sealed partial class SymbolLabel : RichTextLabel
{
    private readonly int _size;
    private Color _colour;
    private string? _shown;

    public SymbolLabel(int size, Color colour)
    {
        _size = size;
        _colour = colour;
        Theme = Ui.Theme;
        BbcodeEnabled = false;
        ScrollActive = false;
        AutowrapMode = TextServer.AutowrapMode.Off;
        ClipContents = true;
        MouseFilter = MouseFilterEnum.Ignore;
        SizeFlagsHorizontal = SizeFlags.ExpandFill;
        CustomMinimumSize = new Vector2(0, IconSize + 2);
        AddThemeFontSizeOverride("normal_font_size", size);
        AddThemeColorOverride("default_color", colour);
    }

    /// <summary>The icons' edge in pixels: a little taller than the letters, as an inline glyph reads.</summary>
    public int IconSize => _size + 4;

    /// <summary>Changes the text colour, redrawing the line only when it moved.</summary>
    public void Tint(Color colour)
    {
        if (colour == _colour) return;
        _colour = colour;
        AddThemeColorOverride("default_color", colour);
        string? text = _shown;
        _shown = null;
        if (text != null) Write(text);
    }

    /// <summary>Writes <paramref name="text"/>. The same text again changes nothing, so a refresh rebuilds no items.</summary>
    public void Write(string text)
    {
        if (text == _shown) return;
        _shown = text;
        Clear();
        PushColor(_colour);
        foreach (var (part, isIcon) in Symbols.Parts(text))
        {
            if (isIcon && SymbolIcons.Of(part) is { } icon) AddImage(icon, IconSize, IconSize, inlineAlign: InlineAlignment.Center);
            else AddText(isIcon ? Symbols.Word(part) : part);
        }
        Pop();
    }
}
