using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>
/// The crop an improvement grows: a farm's corn, a vineyard's trellises, an orchard's trees. A resource model carries, beside
/// the wild plant, a small copy of it for the rows (parts named <c>crop_*</c>, tools/art/resources/rows.py) and the scene
/// extra <c>crop</c>: the improvement that grows it and how its rows are set. The map renderer lays the rows out
/// (<see cref="WorkedGround"/>), and every cell is fitted to the ground under it: sheared along and across its row to the slope,
/// so plants stay upright, and the wires and strips of neighbouring cells meet over a hill. The rows stand on the
/// terrain itself, each plant in a little earth of its own (ImprovementRenderer.CropFeet.cs).
/// An improvement's scene extra <c>crop</c> names what is planted where the tile shows no such resource. Its scene extra
/// <c>cart</c> names the part that carts a crop with a <c>crop_load</c> part, heaped in it, and <c>idle</c> the parts
/// that stand only without one.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    private const string CropPrefix = "crop_";
    /// <summary>The steepest slope (rise over run) a cell is sheared to: a joined one across its row, and a plant that stands by itself
    /// either way, since more would stretch its crown.</summary>
    private const float SteepestRow = 1.2f, SteepestPlant = 0.35f;
    /// <summary>How far across its row a cell's slope is measured, either side.</summary>
    private const float RowSide = 0.07f;
    /// <summary>The most a plant standing by itself strays from its place (a share of the step), turns (radians) and
    /// differs in size.</summary>
    private const float CropStray = 0.05f, CropTurn = 0.6f, CropVary = 0.08f;

    /// <summary>The row parts of a resource model: the improvement that grows it, how its rows are set, the plants or
    /// lengths of row a cell may hold, and the post between cells and the cart's load, if any.</summary>
    private sealed record Crop(string Improvement, CropRows Rows, CropPart[] Cells, ArrayMesh? Post, ArrayMesh? Load);

    /// <summary>Triangles in the crops drawn by the last rebuild (one world copy).</summary>
    public int CropTriangles { get; private set; }

    /// <summary>The resource whose plants an improvement grows in rows: the tile's own (<paramref name="bonus"/>, null for
    /// none or an unrevealed one) when it is grown there, otherwise the improvement's usual crop, or null.</summary>
    public string? CropOf(string improvement, string? bonus)
    {
        if (bonus != null && ModelOf(bonus)?.Crop?.Improvement == improvement) return bonus;
        return ModelOf(improvement)?.UsualCrop is { } usual && ModelOf(usual)?.Crop != null ? usual : null;
    }

    /// <summary>How the rows of a crop (<see cref="CropOf"/>) are set.</summary>
    public CropRows RowsOf(string crop) => ModelOf(crop)!.Crop!.Rows;

    /// <summary>The row parts among a resource model's parts, or null when it has none.</summary>
    private static Crop? CropFrom(Godot.Collections.Dictionary? extra, Dictionary<string, ArrayMesh> parts)
    {
        if (extra == null) return null;
        var cells = parts.Where(p => int.TryParse(p.Key, out _)).OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => p.Value).ToArray();
        if (cells.Length == 0) throw new InvalidOperationException("Crop has no crop_0 part");
        var rows = new CropRows((float)extra["gap"].AsDouble(), (float)extra["step"].AsDouble(), extra["joined"].AsBool(), (float)extra["hides"].AsDouble(),
            extra.TryGetValue("bends", out var bends) && bends.AsBool(), extra.TryGetValue("most", out var most) ? most.AsInt32() : 0);
        bool wet = extra.TryGetValue("wet", out var water) && water.AsBool();
        return new Crop(extra["improvement"].AsString(), rows, cells.Select(mesh => PartOf(mesh, rows, wet)).ToArray(),
            parts.GetValueOrDefault("post"), parts.GetValueOrDefault("load"));
    }

    /// <summary>Whether a part of an improvement stands with the crop it grows: the cart only with a load for it, the
    /// idle parts only without.</summary>
    private bool StandsWithCrop(Model model, int piece, string? crop)
    {
        bool carted = model.Cart >= 0 && crop != null && ModelOf(crop)?.Crop?.Load != null;
        return piece == model.Cart ? carted : !carted || !model.Idle[piece];
    }

    /// <summary>Set out every site's crop and fill its cart, batched by mesh, noting where each plant stands
    /// (<see cref="_cropFeet"/>) for the earth and shadows drawn after.</summary>
    private void AddCrops(IReadOnlyList<ImprovementSite> sites, List<Placement> placements)
    {
        var batches = new Dictionary<ArrayMesh, List<(Transform3D At, Color Fog, Color Custom)>>();
        void Add(ArrayMesh mesh, Transform3D at, float fog)
        {
            if (!batches.TryGetValue(mesh, out var list)) batches[mesh] = list = new();
            list.Add((at, new Color(fog, fog, fog), default));
        }
        _cropFeet.Clear();
        foreach (var site in sites)
        {
            if (site.Crop is not { } id || ModelOf(id)?.Crop is not { } crop) continue;
            foreach (var cell in site.Cells)
            {
                var fitted = Fit(cell, crop.Rows);
                var plant = crop.Cells[(int)(Hash32.Unit(cell.Seed, 1) * crop.Cells.Length)];
                var stood = crop.Rows.Joined ? fitted : Vary(fitted, crop.Rows, cell.Seed);
                Add(plant.Mesh, stood, site.Fog);
                _cropFeet.Add(new CropFoot(plant, stood, site.Fog, cell.Seed));
                float half = crop.Rows.Step / 2;
                if (crop.Post is { } post)
                {
                    // Every cell stands the post it begins at, and the last of a run the one it ends at too.
                    var upright = new Basis(new Vector3(cell.Along.X, 0, cell.Along.Y), Vector3.Up, new Vector3(cell.Across.X, 0, cell.Across.Y));
                    Add(post, new Transform3D(upright, fitted * new Vector3(-half, 0, 0)), site.Fog);
                    if (cell.Closes) Add(post, new Transform3D(upright, fitted * new Vector3(half, 0, 0)), site.Fog);
                }
            }
        }
        foreach (var placement in placements)
        {
            var model = _models[placement.Id]!;
            if (placement.Piece == model.Cart && !placement.Lost && placement.Crop is { } id && ModelOf(id)?.Crop?.Load is { } load)
                Add(load, Seat(model.Pieces[placement.Piece], placement), placement.Fog);
        }
        CropTriangles = 0;
        foreach (var (mesh, list) in batches) CropTriangles += AddBatch(mesh, list, null);
    }

    /// <summary>A cell's frame on the ground: +X along its row and +Z across it, both sheared to the slope there, +Y
    /// upright. A joined cell runs from the ground at one end to the ground at the other, where its neighbour begins.</summary>
    private Transform3D Fit(CropCell cell, CropRows rows)
    {
        float half = rows.Step / 2;
        float Ground(System.Numerics.Vector2 p) => drawnGround(p.X, p.Y);
        float first = Ground(cell.Centre - cell.Along * half), last = Ground(cell.Centre + cell.Along * half);
        float along = (last - first) / rows.Step;
        float across = (Ground(cell.Centre + cell.Across * RowSide) - Ground(cell.Centre - cell.Across * RowSide)) / (2 * RowSide);
        // A joined cell keeps its true slope however steep, or it would part from its neighbour.
        if (!rows.Joined) along = Math.Clamp(along, -SteepestPlant, SteepestPlant);
        float steepest = rows.Joined ? SteepestRow : SteepestPlant;
        across = Math.Clamp(across, -steepest, steepest);
        return new Transform3D(
            new Basis(new Vector3(cell.Along.X, along, cell.Along.Y), Vector3.Up, new Vector3(cell.Across.X, across, cell.Across.Y)),
            new Vector3(cell.Centre.X, rows.Joined ? (first + last) / 2 : Ground(cell.Centre), cell.Centre.Y));
    }

    /// <summary>A plant's own small differences: out of line, turned and larger or smaller by a little.</summary>
    private static Transform3D Vary(Transform3D fitted, CropRows rows, uint seed)
    {
        float Either(uint salt) => 2 * Hash32.Unit(seed, salt) - 1;
        var basis = new Basis(Vector3.Up, Either(2) * CropTurn).Scaled(Vector3.One * (1 + CropVary * Either(3)));
        return fitted * new Transform3D(basis, new Vector3(Either(4), 0, Either(5)) * rows.Step * CropStray);
    }
}
