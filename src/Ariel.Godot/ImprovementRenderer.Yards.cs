using Ariel.Client.Terrain;
using Godot;
using Flat = System.Numerics.Vector2;

namespace Ariel.Client;

/// <summary>
/// The ground an improvement's buildings stand on. A model's parts stand at their authored places, turned together with the
/// site, unless the site says otherwise (<see cref="ImprovementSite.Yard"/>): on a tile with a road the map renderer moves
/// them (<see cref="YardPlan"/>) by the ground each part covers, all of it seen from above, eaves and shafts included.
/// The scene extra <c>yard</c> names the part that is a house with a yard, beside and behind which nothing is planted
/// (<see cref="HouseYard"/>); an improvement without one, such as an orchard with its shed, has crops all round.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    /// <summary>The ground each part of a model covers, in the part's own axes, by model.</summary>
    private readonly Dictionary<string, (Flat Middle, Flat Half)[]> _partGround = new(StringComparer.Ordinal);

    /// <summary>The ground the standing parts of a site's model cover at their usual places, by part; null for a part that does
    /// not stand there.</summary>
    public IReadOnlyList<GroundBox?> UsualYard(ImprovementSite site)
    {
        if (ModelOf(site.Id) is not { } model) return [];
        var turn = new Basis(Vector3.Up, site.Yaw);
        var ground = PartGround(site.Id, model);
        return model.Pieces.Select((piece, i) =>
        {
            if (!StandsWithCrop(model, i, site.Crop)) return (GroundBox?)null;
            var basis = turn * piece.Basis;
            var at = site.Centre + turn * piece.Offset + basis * new Vector3(ground[i].Middle.X, 0, ground[i].Middle.Y);
            return new GroundBox(new Flat(at.X, at.Z), AlongOf(basis), ground[i].Half);
        }).ToArray();
    }

    /// <summary>The main building of a site's model: the part its scene extra <c>yard</c> names, or -1.</summary>
    public int HousePart(ImprovementSite site) => ModelOf(site.Id)?.House ?? -1;

    /// <summary>The yard of a site's house where it stands, or null when it has none.</summary>
    public HouseYard? YardOf(ImprovementSite site) =>
        HousePart(site) is >= 0 and var house && (site.Yard ?? UsualYard(site))[house] is { } box ? new HouseYard(box) : null;

    /// <summary>The ground under the standing parts of a placed model, in world space, and how far round it they reach:
    /// moved parts cover their whole box, the others a disc about as wide as their foot.</summary>
    public IEnumerable<(GroundBox Ground, float Reach)> Footprints(ImprovementSite site)
    {
        if (ModelOf(site.Id) is not { } model) yield break;
        if (site.Yard is { } yard)
        {
            foreach (var box in yard)
                if (box is { } covered) yield return (covered, 0);
            yield break;
        }
        var turn = new Basis(Vector3.Up, site.Yaw);
        for (int i = 0; i < model.Pieces.Length; i++)
        {
            var piece = model.Pieces[i];
            if (piece.Base is not { } footprint || !StandsWithCrop(model, i, site.Crop)) continue;
            var at = site.Centre + turn * (piece.Offset + piece.Basis * new Vector3(footprint.Centre.X, 0, footprint.Centre.Y));
            yield return (new GroundBox(new Flat(at.X, at.Z), Flat.UnitX, Flat.Zero), footprint.Radius);
        }
    }

    /// <summary>Where a part of a site stands and how its site turns it and scales it, <paramref name="turn"/> unless it was moved; null for
    /// a part left out.</summary>
    private (Vector3 At, Basis Turn)? PlaceOf(ImprovementSite site, int index, Piece piece, Basis turn)
    {
        if (site.Yard is not { } yard) return (site.Centre + turn * (piece.Offset * site.Scale), turn);
        if (yard[index] is not { } box) return null;
        // Turned from the line the part's own +X takes in the model to the box's.
        var own = AlongOf(piece.Basis);
        var moved = new Basis(Vector3.Up, MathF.Atan2(own.Y, own.X) - MathF.Atan2(box.Along.Y, box.Along.X));
        var (middle, half) = PartGround(site.Id, ModelOf(site.Id)!)[index];
        // Built smaller where there was no room for it whole.
        moved = moved.Scaled(Vector3.One * (box.Half.X / half.X));
        return (new Vector3(box.Centre.X, site.Centre.Y, box.Centre.Y) - moved * piece.Basis * new Vector3(middle.X, 0, middle.Y), moved);
    }

    /// <summary>The unit vector on the ground a basis turns +X to.</summary>
    private static Flat AlongOf(Basis basis) => Flat.Normalize(new Flat(basis.X.X, basis.X.Z));

    private (Flat Middle, Flat Half)[] PartGround(string id, Model model)
    {
        if (_partGround.TryGetValue(id, out var known)) return known;
        return _partGround[id] = model.Pieces.Select(piece =>
        {
            Vector2 least = Vector2.Inf, most = -Vector2.Inf;
            for (int s = 0; s < piece.Mesh.GetSurfaceCount(); s++)
                foreach (var v in piece.Mesh.SurfaceGetArrays(s)[(int)Mesh.ArrayType.Vertex].AsVector3Array())
                    (least, most) = (least.Min(new Vector2(v.X, v.Z)), most.Max(new Vector2(v.X, v.Z)));
            var (middle, half) = ((least + most) / 2, (most - least) / 2);
            return (new Flat(middle.X, middle.Y), new Flat(half.X, half.Y));
        }).ToArray();
    }
}
