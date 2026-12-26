using Godot;

namespace Ariel.Client;

/// <summary>
/// The moving foam where the sea meets a model that stands or floats in it: a model with the scene extra <c>water</c> gets,
/// for each part that cuts the surface, a <see cref="LappingSheet"/> round that part's waterline, drawn by
/// shaders/tile_lap.gdshader wherever the part itself is drawn at sea, so it keeps to the part's place, turn and size.
/// <c>"dry": "net,towline"</c> names parts that lie on the water without parting it, and <c>"lap": [{"part", "at": [x, z],
/// "radius"}]</c> adds a circle of foam the waterline would not give: under a leaping fish, or round a float of a dry part.
/// The sheets are baked once a model, on load; a rebuild draws each part's as one MultiMesh.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    /// <summary>How far out from a waterline the foam reaches, and the texel its distances are baked at, both in the
    /// model's units: a thin collar, far narrower than a ship's (<see cref="ShipLapping"/>).</summary>
    private const float LapReach = 0.07f, LapTexel = 0.006f;
    /// <summary>The height of the waterline cut, and of the sheet, above the part's origin, which stands on the sea.</summary>
    private const float LapCut = 0.006f, LapLift = 0.009f;
    private const int LapCircleSides = 24;
    /// <summary>How much of the reach an added circle's band is narrowed by: water lies on both its sides.</summary>
    private const float LapCircleThinning = 0.17f;
    private Shader? _lapShader;

    /// <summary>A part's sheet of foam and the material that draws it.</summary>
    private sealed record Lap(LappingSheet Sheet, ShaderMaterial Material);

    /// <summary>Give each part of a model that stands in the sea (scene extras <c>water</c>) its sheet.</summary>
    private void AddLaps(GltfState state, List<string> pieceNames, List<Piece> pieces)
    {
        if (ExtraOf(state, "water")?.AsBool() != true) return;
        string[] dry = PartsNamed(state, "dry", pieceNames);
        var circles = new List<(int Piece, Vector2 At, float Radius)>();
        if (ExtraOf(state, "lap") is { } listed)
            foreach (var entry in listed.AsGodotArray())
            {
                var circle = entry.AsGodotDictionary();
                string part = circle["part"].AsString();
                int piece = pieceNames.IndexOf(part);
                if (piece < 0) throw new InvalidOperationException($"Scene extra lap names no part {part}");
                var at = circle["at"].AsGodotArray();
                circles.Add((piece, new Vector2(at[0].AsSingle(), at[1].AsSingle()), circle["radius"].AsSingle()));
            }
        for (int i = 0; i < pieces.Count; i++)
        {
            var piece = pieces[i];
            var outline = dry.Contains(pieceNames[i]) ? [] : ShipWaterline.Slice(Triangles3(piece.Mesh), LapCut);
            var added = new List<(Vector3, Vector3)>();
            foreach (var (_, at, radius) in circles.Where(c => c.Piece == i))
            {
                Vector3 Point(int k) => piece.Basis.Inverse() *
                    (new Vector3(at.X + radius * Mathf.Cos(k * Mathf.Tau / LapCircleSides), 0, at.Y + radius * Mathf.Sin(k * Mathf.Tau / LapCircleSides))
                        - piece.Offset with { Y = 0 });
                for (int k = 0; k < LapCircleSides; k++) added.Add((Point(k), Point(k + 1)));
            }
            if (outline.Count == 0 && added.Count == 0) continue;
            var sheet = LappingSheet.Bake(outline, LapReach, LapTexel, added, LapCircleThinning);
            pieces[i] = piece with
            {
                Lap = new Lap(sheet, sheet.Material(_lapShader ??= GD.Load<Shader>("res://shaders/tile_lap.gdshader"))),
            };
        }
    }

    /// <summary>A mesh's triangles, three points each.</summary>
    private static List<Vector3> Triangles3(ArrayMesh mesh)
    {
        var triangles = new List<Vector3>();
        for (int surface = 0; surface < mesh.GetSurfaceCount(); surface++)
        {
            var arrays = mesh.SurfaceGetArrays(surface);
            var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            var indices = arrays[(int)Mesh.ArrayType.Index].AsInt32Array();
            int count = indices.Length > 0 ? indices.Length : vertices.Length;
            for (int i = 0; i < count; i++) triangles.Add(vertices[indices.Length > 0 ? indices[i] : i]);
        }
        return triangles;
    }

    private void AddLapping(List<Placement> placements)
    {
        var batches = new Dictionary<(string Id, int Piece), List<(Transform3D At, float Fog)>>();
        foreach (var placement in placements)
        {
            var piece = _models[placement.Id]!.Pieces[placement.Piece];
            if (piece.Lap is not { } lap || placement.Lost) continue;
            var seat = Seat(piece, placement);
            if (ground(seat.Origin.X, seat.Origin.Z) > SeaLevel) continue;
            var key = (placement.Id, placement.Piece);
            if (!batches.TryGetValue(key, out var list)) batches[key] = list = new();
            list.Add((seat * new Transform3D(Basis.Identity, lap.Sheet.Centre + Vector3.Up * LapLift), placement.Fog));
        }
        foreach (var ((id, index), list) in batches)
        {
            var lap = _models[id]!.Pieces[index].Lap!;
            var multi = new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true,
                Mesh = lap.Sheet.Mesh, InstanceCount = list.Count,
            };
            for (int i = 0; i < list.Count; i++)
            {
                multi.SetInstanceTransform(i, list[i].At);
                multi.SetInstanceCustomData(i, new Color(list[i].Fog, 0, 0));
            }
            foreach (float offset in copies)
                AddChild(new MultiMeshInstance3D
                {
                    Multimesh = multi, Position = new Vector3(offset, 0, 0), MaterialOverride = lap.Material,
                    CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                });
        }
    }
}
