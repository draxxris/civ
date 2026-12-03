using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>Modern towers, slabs and blocks: kits of storey-high Blender pieces (tools/art/city_towers.py,
/// models/city_modern.glb) stacked to each building's height by <see cref="TowerStack"/>, so windows keep their size on a
/// building of any height. The lot's seed picks a style (weighted, so the triangular tower stays rare), its facade and
/// glass colours, and one of its roof variants; each piece stretches a little to the lot's footprint but never in
/// height.</summary>
internal sealed partial class CityRenderer
{
    /// <summary>One kit style: its name in the GLB, how often it is picked against the others of its lot kind, the
    /// footprint it is modelled at, and the facade and glass tints it is drawn with.</summary>
    private sealed record ModernStyle(string Name, float Weight, Vector2 Size, Color[] Facades, Color[] Glass);

    /// <summary>The nominal footprints the kits are modelled at (TOWER, BLOCK and SLAB in tools/art/city_towers.py).</summary>
    private static readonly Vector2 TowerSize = new(0.15f, 0.15f), BlockSize = new(0.17f, 0.145f), SlabSize = new(0.22f, 0.12f);

    private static readonly Color[] Concretes =
    [
        new(0.88f, 0.87f, 0.83f), new(0.76f, 0.74f, 0.7f), new(0.86f, 0.79f, 0.65f), new(0.46f, 0.46f, 0.48f),
        new(0.76f, 0.52f, 0.4f), new(0.68f, 0.72f, 0.77f), new(0.62f, 0.66f, 0.58f),
    ];
    private static readonly Color[] Renders =
    [
        new(0.88f, 0.8f, 0.66f), new(0.92f, 0.74f, 0.6f), new(0.88f, 0.72f, 0.44f), new(0.72f, 0.78f, 0.66f),
        new(0.88f, 0.62f, 0.54f), new(0.93f, 0.88f, 0.64f), new(0.9f, 0.9f, 0.88f), new(0.66f, 0.74f, 0.82f),
    ];
    private static readonly Color[] Claddings =
    [
        new(0.82f, 0.77f, 0.66f), new(0.78f, 0.68f, 0.52f), new(0.76f, 0.6f, 0.56f), new(0.62f, 0.62f, 0.62f),
        new(0.88f, 0.86f, 0.8f), new(0.56f, 0.44f, 0.36f),
    ];
    private static readonly Color[] ModernBricks =
    [
        new(0.62f, 0.27f, 0.19f), new(0.7f, 0.34f, 0.22f), new(0.44f, 0.26f, 0.2f), new(0.56f, 0.53f, 0.5f),
        new(0.8f, 0.68f, 0.46f), new(0.74f, 0.42f, 0.32f),
    ];
    private static readonly Color[] Glasses =
    [
        new(0.24f, 0.55f, 0.58f), new(0.3f, 0.46f, 0.66f), new(0.58f, 0.46f, 0.3f), new(0.6f, 0.65f, 0.68f),
        new(0.3f, 0.52f, 0.38f), new(0.2f, 0.23f, 0.28f), new(0.7f, 0.58f, 0.32f), new(0.42f, 0.5f, 0.7f),
    ];

    /// <summary>Percent of buildings that take a roof variant rather than the style's own crown.</summary>
    private const uint VariantPercent = 30;

    private static readonly ModernStyle[] TowerStyles =
    [
        new("glass", 3f, TowerSize, Concretes, Glasses),
        new("deco", 2f, TowerSize, Claddings, Glasses),
        new("ribbon", 2f, TowerSize, Concretes, Glasses),
        new("round", 1.2f, TowerSize, Concretes, Glasses),
        new("triangle", 0.5f, TowerSize, Concretes, Glasses),
    ];

    private static readonly ModernStyle[] SlabStyles =
    [
        new("grid", 1f, SlabSize, Concretes, Glasses),
        new("balcony", 1f, SlabSize, Renders, Glasses),
    ];

    private static readonly ModernStyle[] BlockStyles =
    [
        new("apartment", 1f, BlockSize, Renders, Glasses),
        new("brick", 1f, BlockSize, ModernBricks, Glasses),
        new("office", 1f, BlockSize, Concretes, Glasses),
    ];

    private ShaderMaterial ModernMaterial()
    {
        if (_modernMaterial != null) return _modernMaterial;
        _modernMaterial = new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/city_tower.gdshader") };
        _modernMaterial.SetShaderParameter("storey", (float)CityLayout.StoreyHeight(CityStyle.Modern));
        return _modernMaterial;
    }

    private static ModernStyle StyleOf(CityLot lot)
    {
        var styles = lot.Kind switch
        {
            CityLotKind.Tower => TowerStyles,
            CityLotKind.Slab => SlabStyles,
            _ => BlockStyles,
        };
        float roll = Hash((uint)lot.Variant, 4) % 10000 / 10000f * styles.Sum(s => s.Weight);
        foreach (var style in styles)
            if ((roll -= style.Weight) < 0) return style;
        return styles[^1];
    }

    private void AddModern(Dictionary<string, Batch> batches, int siteIndex, CitySite site, CityLot lot)
    {
        var models = _modernModels ??= LotModels.Load(LotModels.ModernPath);
        uint seed = (uint)lot.Variant;
        var style = StyleOf(lot);
        var size = new Vector2((float)lot.Width, (float)lot.Depth);
        var (low, _) = GroundSpan(site, lot);
        AddFootShadow(site, lot, low, (float)lot.Height);
        var facade = Pick(style.Facades, seed, 1);
        var glass = Pick(style.Glass, seed, 2);
        double storey = CityLayout.StoreyHeight(CityStyle.Modern);
        foreach (var piece in TowerStack.Plan(lot.Floors, storey, models.Sections(style.Name)))
        {
            string part = piece.Kind switch
            {
                StackPartKind.Base => "base",
                StackPartKind.Floor => $"floor{piece.Section}",
                StackPartKind.Step => $"step{piece.Section}",
                _ => $"crown{piece.Section}",
            };
            string name = $"{style.Name}_{part}";
            // Most roofs are the style's own; some take one of its variants (helipad, slanted top, roof garden).
            if (piece.Kind == StackPartKind.Crown && models.Variants(name) is > 1 and var count && Hash(seed, 5) % 100 < VariantPercent)
                name += $"_v{1 + Hash(seed, 6) % (uint)(count - 1)}";
            Place(batches, siteIndex, site, lot, models, ModernMaterial(), name, style.Size, new Vector2(0, (float)piece.Y), size, facade, glass);
        }
    }
}
