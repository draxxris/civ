using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>A tile whose improvement works its ground, as far as its layout goes: the improvement and the resource whose
/// plants it grows in rows (null for one that lays out fields), where its model stands and how it is turned (radians),
/// and a seed for the looks of what is planted, which never changes for a tile. What only changes how a site is drawn
/// (fog, disrepair, size) is not here, so it never makes a new layout.</summary>
public readonly record struct WorkedSite(TileId Tile, string Improvement, string? Crop, Vector2 Centre, float Yaw, uint Seed)
{
    /// <summary>Whether the improvement plants crop rows or fields. One that does not only has its parts taken off roads.</summary>
    public bool Farmland { get; init; } = true;

    /// <summary>Whether the model is laid out the other way round (a model that faces downhill, beside a resource).</summary>
    public bool Mirrored { get; init; }

    /// <summary>The line the site's rows run along on an open tile, turned with its buildings: Basis(Up, yaw) turns +X to
    /// (cos yaw, 0, -sin yaw).</summary>
    public Vector2 Along => new(MathF.Cos(Yaw), -MathF.Sin(Yaw));
}

/// <summary>Where the buildings of a worked tile, its crop and its fields go. Yard is the ground each part of the model
/// covers once roads have moved them, by part, null for a part left out; or null when every part stands as authored.</summary>
public sealed record WorkedLayout(IReadOnlyList<GroundBox?>? Yard, IReadOnlyList<CropCell> Cells, IReadOnlyList<FieldPlot> Fields);

/// <summary>What the models of improvements and crops say about the ground they take. The answers depend on the site alone
/// and stay the same for as long as the models are loaded.</summary>
public interface IWorkedModels
{
    /// <summary>The ground the standing parts of a site's model cover at their usual places, by part; null for a part that
    /// does not stand there.</summary>
    IReadOnlyList<GroundBox?> UsualYard(WorkedSite site);

    /// <summary>The ground kept clear under the parts of a site's model at their usual places, and how far round it they reach.</summary>
    IEnumerable<(GroundBox Ground, float Reach)> UsualFootprints(WorkedSite site);

    /// <summary>The part of a site's model that is its house (<see cref="HouseYard"/>), or -1.</summary>
    int HousePart(WorkedSite site);

    /// <summary>For each part of <see cref="UsualYard"/>, a number it shares with the parts it may not be moved apart from;
    /// empty when the model links none.</summary>
    IReadOnlyList<int> LinksOf(WorkedSite site) => [];

    /// <summary>For each part of <see cref="UsualYard"/>, points over the ground it really covers, which a road is kept off
    /// (<see cref="RoadClearing"/>); empty for a part that does not stand there.</summary>
    IReadOnlyList<IReadOnlyList<Vector2>> ShapesOf(WorkedSite site) =>
        [.. UsualYard(site).Select(box => box is { } standing ? (IReadOnlyList<Vector2>)[.. RoadClearing.PointsOf(standing)] : [])];

    /// <summary>How the rows of a crop are set.</summary>
    CropRows RowsOf(string crop);
}
