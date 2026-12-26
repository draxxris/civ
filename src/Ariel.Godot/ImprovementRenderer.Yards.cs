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
        if (ModelOf(site.Improvement) is not { Kit: null } model || model.Rooted) return [];
        var turn = new Basis(Vector3.Up, site.Yaw);
        var centre = new Vector3(site.Centre.X, 0, site.Centre.Y);
        var ground = PartGround(site.Improvement, model);
        return model.Pieces.Select((piece, i) =>
        {
            // A ground cover follows the terrain where it is.
            if (!StandsWithCrop(model, i, site.Crop) || piece.Cover != null) return (GroundBox?)null;
            var basis = turn * LaidOut(site.Mirrored, piece);
            var at = centre + turn * (site.Mirrored ? LeftForRight * piece.Offset : piece.Offset) + basis * new Vector3(ground[i].Middle.X, 0, ground[i].Middle.Y);
            return new GroundBox(new Flat(at.X, at.Z), AlongOf(basis), ground[i].Half);
        }).ToArray();
    }

    /// <summary>The main building of a site's model: the part its scene extra <c>yard</c> names, or -1.</summary>
    public int HousePart(WorkedSite site) => ModelOf(site.Improvement)?.House ?? -1;

    /// <summary>The height up to which a part stands in a road's way: eaves, sails and crowns may hang over it.</summary>
    private const float Underfoot = 0.12f;

    /// <summary>The ground each part of a model really covers, as points in the part's own axes, by model.</summary>
    private readonly Dictionary<string, Flat[][]> _partShapes = new(StringComparer.Ordinal);

    /// <inheritdoc/>
    public IReadOnlyList<IReadOnlyList<Flat>> ShapesOf(WorkedSite site)
    {
        var yard = UsualYard(site);
        if (yard.Count == 0) return [];
        var model = ModelOf(site.Improvement)!;
        if (!_partShapes.TryGetValue(site.Improvement, out var shapes))
            _partShapes[site.Improvement] = shapes = model.Pieces.Select(ShapeOf).ToArray();
        var turn = new Basis(Vector3.Up, site.Yaw);
        var centre = new Vector3(site.Centre.X, 0, site.Centre.Y);
        return model.Pieces.Select((piece, i) =>
        {
            if (yard[i] == null) return (IReadOnlyList<Flat>)[];
            var basis = turn * LaidOut(site.Mirrored, piece);
            var at = centre + turn * (site.Mirrored ? LeftForRight * piece.Offset : piece.Offset);
            return shapes[i].Select(p => at + basis * new Vector3(p.X, 0, p.Y)).Select(p => new Flat(p.X, p.Z)).ToArray();
        }).ToArray();
    }

    /// <summary>The cells of the ground within the outline of what a part has low down (of all of it when it has nothing
    /// there): the outline, so that nothing is stood among a pergola's posts or inside a fence.</summary>
    private static Flat[] ShapeOf(Piece piece)
    {
        var low = new List<Vector2>();
        var all = new List<Vector2>();
        for (int s = 0; s < piece.Mesh.GetSurfaceCount(); s++)
            foreach (var v in piece.Mesh.SurfaceGetArrays(s)[(int)Mesh.ArrayType.Vertex].AsVector3Array())
            {
                all.Add(new Vector2(v.X, v.Z));
                if ((piece.Offset + piece.Basis * v).Y < Underfoot) low.Add(new Vector2(v.X, v.Z));
            }
        var outline = Geometry2D.ConvexHull((low.Count > 2 ? low : all).ToArray());
        Vector2 least = Vector2.Inf, most = -Vector2.Inf;
        foreach (var corner in outline) (least, most) = (least.Min(corner), most.Max(corner));
        var cells = outline.Select(c => new Flat(c.X, c.Y)).ToList();
        for (float x = least.X; x <= most.X; x += RoadClearing.Cell)
            for (float y = least.Y; y <= most.Y; y += RoadClearing.Cell)
                if (Geometry2D.IsPointInPolygon(new Vector2(x, y), outline)) cells.Add(new Flat(x, y));
        return cells.ToArray();
    }

    /// <inheritdoc/>
    public IReadOnlyList<int> LinksOf(WorkedSite site) => ModelOf(site.Improvement)?.Links ?? [];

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
        if (site.Yard is not { } yard || piece.Cover != null)
        {
            var at = site.Centre + turn * ((site.Mirrored ? LeftForRight * piece.Offset : piece.Offset) * site.Scale);
            if (site.Stance.Ring > 0) return PushedOut(site, index, at) is { } pushed ? (pushed, turn) : null;
            return (at, turn);
        }
        if (yard[index] is not { } box) return null;
        // Turned from the line the part's own +X takes in the model to the box's.
        var laid = LaidOut(site.Mirrored, piece);
        var own = AlongOf(laid);
        var moved = new Basis(Vector3.Up, MathF.Atan2(own.Y, own.X) - MathF.Atan2(box.Along.Y, box.Along.X));
        var (middle, half) = PartGround(site.Id, ModelOf(site.Id)!)[index];
        // Built smaller where there was no room for it whole.
        moved = moved.Scaled(Vector3.One * (box.Half.X / half.X));
        return (new Vector3(box.Centre.X, site.Centre.Y, box.Centre.Y) - moved * laid * new Vector3(middle.X, 0, middle.Y), moved);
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
