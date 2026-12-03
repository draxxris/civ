using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>Modern towers and blocks: kits of storey-high Blender pieces (tools/art/city_towers.py, models/city_modern.glb)
/// stacked to each building's height by <see cref="TowerStack"/>, so windows keep their size on a tower of any height. A
/// tower is a glass, art-deco or ribbon-window style, a block an apartment, brick or office style, picked by the lot's seed;
/// each piece stretches a little to the lot's footprint but never in height.</summary>
internal sealed partial class CityRenderer
{
    /// <summary>One kit style: its name in the GLB, the facade tints and the glass tints it is drawn with.</summary>
    private sealed record ModernStyle(string Name, Color[] Facades, Color[] Glass);

    /// <summary>The nominal footprints the kits are modelled at (TOWER and BLOCK in tools/art/city_towers.py).</summary>
    private static readonly Vector2 TowerSize = new(0.15f, 0.15f), BlockSize = new(0.17f, 0.145f);

    private static readonly Color[] Concretes = [new(0.86f, 0.85f, 0.81f), new(0.78f, 0.78f, 0.76f), new(0.84f, 0.8f, 0.72f), new(0.7f, 0.7f, 0.7f)];
    private static readonly Color[] Renders = [new(0.84f, 0.74f, 0.58f), new(0.88f, 0.82f, 0.7f), new(0.78f, 0.6f, 0.46f), new(0.74f, 0.72f, 0.66f)];
    private static readonly Color[] CurtainGlass = [new(0.24f, 0.55f, 0.58f), new(0.3f, 0.46f, 0.64f), new(0.44f, 0.54f, 0.56f), new(0.28f, 0.46f, 0.42f)];

    private static readonly ModernStyle[] TowerStyles =
    [
        new("glass", Concretes, CurtainGlass),
        new("deco", Concretes, CurtainGlass),
        new("ribbon", Concretes, CurtainGlass),
    ];

    private static readonly ModernStyle[] BlockStyles =
    [
        new("apartment", Renders, CurtainGlass),
        new("brick", BrickTints, CurtainGlass),
        new("office", Concretes, CurtainGlass),
    ];

    private ShaderMaterial ModernMaterial()
    {
        if (_modernMaterial != null) return _modernMaterial;
        _modernMaterial = new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/city_tower.gdshader") };
        _modernMaterial.SetShaderParameter("storey", (float)CityLayout.StoreyHeight(CityStyle.Modern));
        return _modernMaterial;
    }

    private void AddModern(Dictionary<string, Batch> batches, int siteIndex, CitySite site, CityLot lot)
    {
        var models = _modernModels ??= LotModels.Load(LotModels.ModernPath);
        uint seed = (uint)lot.Variant;
        bool tower = lot.Kind == CityLotKind.Tower;
        var styles = tower ? TowerStyles : BlockStyles;
        var style = styles[(int)(Hash(seed, 4) % (uint)styles.Length)];
        var nominal = tower ? TowerSize : BlockSize;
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
            Place(batches, siteIndex, site, lot, models, ModernMaterial(), $"{style.Name}_{part}", nominal,
                new Vector2(0, (float)piece.Y), size, facade, glass);
        }
    }
}
