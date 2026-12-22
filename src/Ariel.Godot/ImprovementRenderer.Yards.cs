using Ariel.Client.Terrain;
using Godot;
using Flat = System.Numerics.Vector2;

namespace Ariel.Client;

/// <summary>
/// The ground an improvement's buildings stand on. A model's parts stand at their authored places, turned together with the
/// site, unless the site says otherwise (<see cref="ImprovementSite.Yard"/>): on a tile with a road the map's layout moves
/// them (<see cref="WorkedGround"/>) by the ground each part covers, all of it seen from above, eaves and shafts included.
/// The scene extra <c>yard</c> names the part that is a house with a yard, beside and behind which nothing is planted
/// (<see cref="HouseYard"/>); an improvement without one, such as an orchard with its shed, has crops all round.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    /// <summary>The ground each part of a model covers, in the part's own axes, by model.</summary>
    private readonly Dictionary<string, (Flat Middle, Flat Half)[]> _partGround = new(StringComparer.Ordinal);

    /// <inheritdoc/>
    public IReadOnlyList<GroundBox?> UsualYard(WorkedSite site)
    {
        if (ModelOf(site.Improvement) is not { } model) return [];
        var turn = new Basis(Vector3.Up, site.Yaw);
        var centre = new Vector3(site.Centre.X, 0, site.Centre.Y);
        var ground = PartGround(site.Improvement, model);
        return model.Pieces.Select((piece, i) =>
        {
            if (!StandsWithCrop(model, i, site.Crop)) return (GroundBox?)null;
            var basis = turn * piece.Basis;
            var at = centre + turn * piece.Offset + basis * new Vector3(ground[i].Middle.X, 0, ground[i].Middle.Y);
            return new GroundBox(new Flat(at.X, at.Z), AlongOf(basis), ground[i].Half);
        }).ToArray();
    }

    /// <summary>The main building of a site's model: the part its scene extra <c>yard</c> names, or -1.</summary>
    public int HousePart(WorkedSite site) => ModelOf(site.Improvement)?.House ?? -1;

    /// <summary>The ground under the standing parts of a model at their usual places, in world space: for each a disc about as
    /// wide as its foot.</summary>
    public IEnumerable<(GroundBox Ground, float Reach)> UsualFootprints(WorkedSite site)
    {
        if (ModelOf(site.Improvement) is not { } model) yield break;
        var turn = new Basis(Vector3.Up, site.Yaw);
        var centre = new Vector3(site.Centre.X, 0, site.Centre.Y);
        for (int i = 0; i < model.Pieces.Length; i++)
        {
            var piece = model.Pieces[i];
            if (piece.Base is not { } footprint || !StandsWithCrop(model, i, site.Crop)) continue;
            var at = centre + turn * (piece.Offset + piece.Basis * new Vector3(footprint.Centre.X, 0, footprint.Centre.Y));
            yield return (new GroundBox(new Flat(at.X, at.Z), Flat.UnitX, Flat.Zero), footprint.Radius);
        }
    }

    /// <summary>Where a part of a site stands and how its site turns it and scales it, <paramref name="turn"/> unless it was moved; null for
    /// a part left out.</summary>
    private (Vector3 At, Basis Turn)? PlaceOf(ImprovementSite site, int index, Piece piece, Basis turn)
    {
        if (site.Yard is not { } yard)
        {
            var at = site.Centre + turn * ((site.Mirrored ? LeftForRight * piece.Offset : piece.Offset) * site.Scale);
            if (site.Stance.Ring > 0) return PushedOut(site, index, at) is { } pushed ? (pushed, turn) : null;
            return (at, turn);
        }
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
