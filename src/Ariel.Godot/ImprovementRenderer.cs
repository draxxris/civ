using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>A tile improvement to draw: its content id, tile centre on the flat map, layout turn and fog shade, and
/// whether the local team last saw it in disrepair.</summary>
internal readonly record struct ImprovementSite(string Id, Vector3 Centre, float Yaw, float Fog)
{
    public bool Decayed { get; init; }
    /// <summary>How much larger than authored the model is drawn, its layout and parts alike (resources, BonusSpot).</summary>
    public float Scale { get; init; } = 1;
    /// <summary>The fields laid out on the site's tile (<see cref="FieldPlan"/>), for a model that asks for them.</summary>
    public IReadOnlyList<FieldPlot> Fields { get; init; } = [];
    /// <summary>The resource whose plants the improvement grows (<see cref="ImprovementRenderer.CropOf"/>), or null, and the
    /// places of its rows (<see cref="CropPlan"/>).</summary>
    public string? Crop { get; init; }
    public IReadOnlyList<CropCell> Cells { get; init; } = [];
    /// <summary>Where the site's buildings stand once roads have moved them (ImprovementRenderer.Yards.cs): the ground each part of the
    /// model covers, by part, null for a part left out. Null when every part stands as authored.</summary>
    public IReadOnlyList<GroundBox?>? Yard { get; init; }
}

/// <summary>A city wall to draw: the wall kit's content id, the city tile centre, the planned parts and the fog shade.</summary>
internal readonly record struct WallSite(string Kit, Vector3 Centre, CityWallPlan Plan, float Fog);

/// <summary>
/// 3D terrain improvements (cottages, mines, ...) and map resources (wheat, whales, gold, ...) from each content id's
/// <c>art/models/&lt;id suffix&gt;.glb</c>. Every top-level
/// node of the model is one part, placed at its offset from the tile centre and seated on the ground there, so each
/// building stands upright on a slope. A part whose name starts with <c>ground</c> is tilted to the surface instead
/// (garden plots, rails). Scene extras <c>{"clear": "centre"}</c> keep scatter props on the tile. Scene extras
/// <c>{"faceRiver": true}</c> ask the map to stand the model on the river's near waterline, +X straight across the water
/// (the watermill wheel stands in the river). Scene extras <c>{"shader": "&lt;name&gt;"}</c> draw the model with
/// <c>res://shaders/&lt;name&gt;.gdshader</c> and the surface textures it declares:
/// <c>"improvement"</c> for the improvements modelled in Blender (tools/art/improvements_blender, the kind table and
/// colour convention in its surface.py). Scene extras <c>{"materials": "own"}</c> keep the model's own glTF materials
/// instead (textures, alpha-cut foliage, metal and gloss), with fog multiplied in through the vertex colour: the
/// resource models grown by tools/art/resources. Every model casts the sun's shadow (<see cref="SunShadows"/>). Parts are batched
/// per model and part into MultiMeshes, with fog as instance colour.
/// A model with the scene extra <c>cityRing</c> is a wall kit instead (modelled in Blender by tools/art/walls_blender.py): its parts
/// (<c>curtain</c>, <c>tower</c>, <c>gate</c>) are measured into a
/// <see cref="WallKit"/> and drawn one by one where a <see cref="CityWallPlan"/> puts them.
/// Soft earth patches under the parts that meet the ground are in ImprovementRenderer.Decals.cs, and textured covers
/// (parts named <c>cover_&lt;texture&gt;</c>, such as a farm's fields) in ImprovementRenderer.Covers.cs, parts bent over the
/// ground vertex by vertex (named <c>contour*</c>, such as a resource's wheat field) in ImprovementRenderer.Contours.cs, and the contact
/// shadows under the plain vertex-coloured resource models' parts in ImprovementRenderer.Shadows.cs.
/// Scene extras <c>{"fields": "&lt;texture&gt;"}</c> ask for fields laid out over the model's tile (ImprovementRenderer.Fields.cs).
/// The plants an improvement grows in rows are in ImprovementRenderer.Crops.cs, and buildings moved off a road in
/// ImprovementRenderer.Yards.cs.
/// Scene extras <c>{"splash": 1}</c> ask the shader to muddy the model's upright faces near the ground, and
/// <c>{"ruin": "flag,hall_b"}</c> name the parts an improvement in disrepair has lost, and <c>{"wreck": "hall_b_burnt"}</c>
/// the parts that stand only then (a breached wall, a burnt-out hall, in the place of a lost part or beside it); each
/// instance's custom data carries (disrepair, splash) to the shader, which weathers a model in disrepair. A lost part
/// keeps its earth patch, a scar where it stood. Scene extras <c>{"ashore": "rock_a,rock_b"}</c> name the parts drawn on land
/// only (contoured parts always are). Steam, bubbles and slicks a model asks for (scene extras <c>effects</c>)
/// are in ImprovementRenderer.Effects.cs.
/// </summary>
/// <param name="ground">The terrain's height field, which models stand on.</param>
/// <param name="drawnGround">The terrain exactly as drawn, which contoured parts lie on.</param>
/// <param name="cloudNoise">The tiling cloud noise the steam billows through (<see cref="ViewAssets.CloudNoise"/>).</param>
internal sealed partial class ImprovementRenderer(GameCatalog catalog, float[] copies, Func<float, float, float> ground,
    Func<float, float, float> drawnGround, Texture3D cloudNoise) : Node3D, IWorkedModels
{
    private const float NormalStep = 0.04f;
    private static readonly GltfDocumentExtensionConvertImporterMesh MeshConverter = RegisterMeshConverter();
    /// <summary>One part of a model: its mesh, its place in the model, whether it tilts with the ground, its ground
    /// patch footprint in part space (null when it has none), the ground it covers in part space whether or not it has a
    /// patch (null when it does not touch the ground), its cover when the part is one (drawn draped, not
    /// as a mesh), its surfaces when it is contoured (bent over the ground, not drawn as a rigid mesh), and where it
    /// meets the ground for a contact shadow (null when it does not).</summary>
    private sealed record Piece(ArrayMesh Mesh, Vector3 Offset, Basis Basis, bool Drape, Footprint? Footprint, Footprint? Base, Cover? Cover,
        ContourSurface[]? Contour, Contact? Contact);
    /// <summary>A loaded model (its pieces drawn in their own glTF materials when the scene extras say
    /// <c>"materials": "own"</c>). ClearsTile is false when the model asks (scene extras <c>"clear": "centre"</c>) to keep
    /// scatter props around it, as camps and lumbermills standing among trees do. A wall kit has CityRing above zero,
    /// its measurements in Kit and the piece index of each kit part in KitPieces. Shader names the model's shader
    /// (scene extras <c>shader</c>), or is null for plain vertex colours. Stands says, per piece, in which state of the
    /// improvement the piece stands. Reach is how far the model reaches across the ground from its origin,
    /// Clearing the radius it asks to keep free of props (scene extras <c>clearing</c>), or 0, and CentreRoom the radius
    /// round the tile centre it leaves free for the tile's resource (scene extras <c>centreRoom</c>), or 0. Ashore says, per piece, whether it is drawn on land only (scene
    /// extras <c>ashore</c>). Crop holds a resource's row parts, which are not among its pieces; UsualCrop, Cart (a piece's index, -1 for
    /// none) and Idle (per piece) are an improvement's, all explained in ImprovementRenderer.Crops.cs. House is the piece that has a yard (-1 for none,
    /// ImprovementRenderer.Yards.cs).</summary>
    private sealed record Model(Piece[] Pieces, bool ClearsTile, bool FacesRiver, int CityRing, WallKit? Kit,
        IReadOnlyDictionary<WallPartKind, int> KitPieces, string? Shader, float Splash, Stands[] Stands, string? Fields,
        float Reach, float Clearing, float CentreRoom, Effect[] Effects, bool[] Ashore,
        Crop? Crop, string? UsualCrop, int Cart, bool[] Idle, int House);
    /// <summary>When a piece of a model stands: always, only while the improvement is sound (scene extras
    /// <c>ruin</c>), or only while it is in disrepair (scene extras <c>wreck</c>).</summary>
    private enum Stands { Always, Sound, Decayed }
    /// <summary>One part to draw: the model and piece, where it stands (seated on the ground at At), its turn and scale,
    /// the fog shade and the seed of its ground patch's wobble, whether its improvement is in disrepair, whether the
    /// part is lost to it (drawn as its earth patch only), and the crop its improvement grows.</summary>
    private readonly record struct Placement(string Id, int Piece, Vector3 At, Basis Basis, float Fog, uint Seed,
        bool Decayed = false, bool Lost = false, string? Crop = null);
    private static readonly Dictionary<string, WallPartKind> KitPartNames = new(StringComparer.OrdinalIgnoreCase)
    {
        ["curtain"] = WallPartKind.Curtain, ["tower"] = WallPartKind.Tower, ["gate"] = WallPartKind.Gate,
    };
    private readonly Dictionary<string, Model?> _models = new(StringComparer.Ordinal);
    private readonly StandardMaterial3D _material = new()
    {
        VertexColorUseAsAlbedo = true, Roughness = 0.9f, MetallicSpecular = 0.3f,
    };
    /// <summary>Wall kit parts draw stone, slate and timber from the surface kind in their vertex colour alpha.</summary>
    private ShaderMaterial? _wallMaterial;
    /// <summary>The surface shaders models name in their scene extras (<c>shader</c>), by name.</summary>
    private readonly Dictionary<string, ShaderMaterial> _shaderMaterials = new(StringComparer.Ordinal);

    /// <summary>Instances drawn by the last rebuild (one world copy).</summary>
    public int Instances { get; private set; }

    /// <summary>Triangles drawn by the last rebuild (one world copy).</summary>
    public int Triangles { get; private set; }

    /// <summary>True when the improvement ships a model, so its map icon can be skipped.</summary>
    public bool Has(string id) => ModelOf(id) != null;

    /// <summary>How far the model of a content id reaches across the ground from its origin, as authored, or null when it
    /// ships none: where a resource model may stand and how large it is drawn (BonusSpot).</summary>
    public float? ReachOf(string id) => ModelOf(id)?.Reach;

    /// <summary>The radius round the model of a content id its scene extra <c>clearing</c> asks to keep free of trees and
    /// rocks, as authored; 0 when it asks for none. For a resource that the props round it would hide.</summary>
    public float ClearingOf(string id) => ModelOf(id)?.Clearing ?? 0;

    /// <summary>The radius round the tile centre the model of an improvement leaves free, by its scene extra
    /// <c>centreRoom</c>, so the tile's resource can stay there with the improvement round it; 0 when it leaves none.</summary>
    public float CentreRoomOf(string id) => ModelOf(id)?.CentreRoom ?? 0;

    /// <summary>True when the improvement's model fills its tile, so no scatter props may grow through it.</summary>
    public bool ClearsTile(string id) => ModelOf(id)?.ClearsTile == true;

    /// <summary>True when the model asks (scene extras <c>"faceRiver": true</c>) to stand on the river bank, +X across the water.</summary>
    public bool FacesRiver(string id) => ModelOf(id)?.FacesRiver == true;

    /// <summary>The highest-tier ring among a city's completed buildings. Scene extras <c>cityRing</c> define the tier.</summary>
    public string? CityRing(City? city) => city?.Buildings
        .Where(id => ModelOf(id)?.CityRing > 0)
        .OrderByDescending(id => ModelOf(id)!.CityRing)
        .ThenBy(id => id, StringComparer.Ordinal).FirstOrDefault();

    /// <summary>The measurements of a city ring's wall kit (<see cref="CityRing"/>), for planning its walls.</summary>
    public WallKit? WallKitOf(string ring) => ModelOf(ring)?.Kit;

    public void Rebuild(IReadOnlyList<ImprovementSite> sites, IEnumerable<WallSite> walls)
    {
        foreach (var child in GetChildren()) child.QueueFree();
        var placements = Placements(sites, walls);
        var batches = new Dictionary<(string Id, int Piece), List<(Transform3D At, Color Fog, Color Custom)>>();
        foreach (var placement in placements)
        {
            var model = _models[placement.Id]!;
            var drawn = model.Pieces[placement.Piece];
            if (drawn.Cover != null || drawn.Contour != null || placement.Lost) continue;
            var key = (placement.Id, placement.Piece);
            if (!batches.TryGetValue(key, out var list)) batches[key] = list = new();
            list.Add((Seat(model.Pieces[placement.Piece], placement), new Color(placement.Fog, placement.Fog, placement.Fog),
                new Color(placement.Decayed ? 1 : 0, model.Splash, 0, 0)));
        }
        Instances = Triangles = 0;
        foreach (var ((id, index), list) in batches)
        {
            var model = _models[id]!;
            var material = model.Kit != null ? _wallMaterial ??= WallMaterial()
                : model.Shader is { } shader ? ShaderMaterialOf(shader) : null;
            Instances += list.Count;
            Triangles += AddBatch(model.Pieces[index].Mesh, list, material);
        }
        AddCrops(sites, placements);
        AddDecals(placements);
        AddContactShadows(placements);
        AddCovers(placements);
        AddContours(placements);
        AddFields(sites);
        AddEffects(sites);
    }

    /// <summary>Draw one mesh at many places, once per world copy, and return its triangles in one copy. Material
    /// replaces the mesh's own; null keeps those.</summary>
    private int AddBatch(ArrayMesh mesh, List<(Transform3D At, Color Fog, Color Custom)> list, Material? material)
    {
        var multi = new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true, UseCustomData = true,
            Mesh = mesh, InstanceCount = list.Count,
        };
        for (int i = 0; i < list.Count; i++)
        {
            multi.SetInstanceTransform(i, list[i].At);
            multi.SetInstanceColor(i, list[i].Fog);
            multi.SetInstanceCustomData(i, list[i].Custom);
        }
        foreach (float offset in copies)
        {
            var node = new MultiMeshInstance3D
            {
                Multimesh = multi, Position = new Vector3(offset, 0, 0), MaterialOverride = material,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            };
            SunShadows.MakeCaster(node);
            AddChild(node);
        }
        int triangles = 0;
        for (int s = 0; s < mesh.GetSurfaceCount(); s++)
        {
            int indices = mesh.SurfaceGetArrayIndexLen(s);
            triangles += list.Count * (indices > 0 ? indices : mesh.SurfaceGetArrayLen(s)) / 3;
        }
        return triangles;
    }

    /// <summary>Every part to draw: each improvement model whole, at its pieces' places in the model, and each wall
    /// kit's parts where the wall plan puts them.</summary>
    private List<Placement> Placements(IEnumerable<ImprovementSite> sites, IEnumerable<WallSite> walls)
    {
        var placements = new List<Placement>();
        foreach (var site in sites)
        {
            if (ModelOf(site.Id) is not { Kit: null } model) continue;
            var turn = new Basis(Vector3.Up, site.Yaw);
            bool atSea = IsAtSea(site);
            for (int i = 0, footprint = 0; i < model.Pieces.Length; i++)
            {
                if ((atSea && model.Ashore[i]) || !StandsWithCrop(model, i, site.Crop)) continue;
                var piece = model.Pieces[i];
                if (PlaceOf(site, i, piece, turn) is not { } place) continue;
                // A wreck is absent from a sound improvement altogether; a ruined part stays as its earth patch.
                if (site.Decayed || model.Stands[i] != Stands.Decayed)
                    placements.Add(new Placement(site.Id, i, place.At, place.Turn * piece.Basis.Scaled(Vector3.One * site.Scale), site.Fog,
                        Seed(site.Centre, footprint), site.Decayed, site.Decayed && model.Stands[i] == Stands.Sound, site.Crop));
                if (piece.Footprint != null) footprint++;
            }
        }
        foreach (var wall in walls)
        {
            if (ModelOf(wall.Kit) is not { KitPieces: var kit }) continue;
            int index = 0;
            foreach (var part in wall.Plan.Parts)
            {
                if (!kit.TryGetValue(part.Kind, out int piece)) continue;
                var at = wall.Centre + new Vector3((float)part.X, 0, (float)part.Z);
                var basis = new Basis(Vector3.Up, (float)part.Yaw) * Basis.FromScale(new Vector3((float)part.Stretch, 1, 1));
                placements.Add(new Placement(wall.Kit, piece, at, basis, wall.Fog, Seed(wall.Centre, index++)));
            }
        }
        return placements;
    }

    private bool IsAtSea(ImprovementSite site) => ground(site.Centre.X, site.Centre.Z) <= SeaLevel;

    /// <summary>The wall kits' material: the wall_masonry shader with its surface textures (src/Ariel.Godot/Walls).</summary>
    private static ShaderMaterial WallMaterial() => SurfaceMaterials.Create("wall_masonry");

    /// <summary>The material of models whose scene extras name a shader (<c>res://shaders/&lt;name&gt;.gdshader</c>), shared
    /// by every model naming it.</summary>
    private ShaderMaterial ShaderMaterialOf(string shader)
    {
        if (!_shaderMaterials.TryGetValue(shader, out var material))
            _shaderMaterials[shader] = material = SurfaceMaterials.Create(shader);
        return material;
    }

    private Transform3D Seat(Piece piece, Placement placement)
    {
        var at = placement.At;
        at.Y = ground(at.X, at.Z);
        var basis = placement.Basis;
        if (piece.Drape) basis = new Basis(new Quaternion(Vector3.Up, NormalAt(at.X, at.Z))) * basis;
        return new Transform3D(basis, at);
    }

    private Vector3 NormalAt(float x, float z)
    {
        float dx = ground(x + NormalStep, z) - ground(x - NormalStep, z);
        float dz = ground(x, z + NormalStep) - ground(x, z - NormalStep);
        return new Vector3(-dx, 2 * NormalStep, -dz).Normalized();
    }

    private Model? ModelOf(string id)
    {
        if (_models.TryGetValue(id, out var cached)) return cached;
        return _models[id] = catalog.ModelPath(id) is { } path ? Load(path) : null;
    }

    private static GltfDocumentExtensionConvertImporterMesh RegisterMeshConverter()
    {
        var converter = new GltfDocumentExtensionConvertImporterMesh();
        GltfDocument.RegisterGltfDocumentExtension(converter);
        return converter;
    }

    private Model? Load(string path)
    {
        Node? root = null;
        try
        {
            _ = MeshConverter;
            using var document = new GltfDocument();
            using var state = new GltfState();
            var error = document.AppendFromFile(path, state);
            if (error != Error.Ok) throw new InvalidOperationException($"glTF import failed: {error}");
            root = document.GenerateScene(state);
            bool ownMaterials = ExtraOf(state, "materials")?.AsString() == "own";
            var pieces = new List<Piece>();
            string? cartName = ExtraOf(state, "cart")?.AsString();
            var kitPieces = new Dictionary<WallPartKind, int>();
            var outlines = new Dictionary<WallPartKind, (double X, double Z)[]>();
            var pieceNames = new List<string>();
            var cropParts = new Dictionary<string, ArrayMesh>(StringComparer.Ordinal);
            foreach (var child in root.GetChildren())
            {
                if (child is not Node3D part) continue;
                var mesh = new ArrayMesh();
                Extract(part, Transform3D.Identity, mesh, ownMaterials);
                if (mesh.GetSurfaceCount() == 0) continue;
                string name = part.Name.ToString();
                if (name.StartsWith(CropPrefix, StringComparison.Ordinal))
                {
                    cropParts[name[CropPrefix.Length..]] = mesh;
                    continue;
                }
                if (KitPartNames.TryGetValue(name, out var kind))
                {
                    kitPieces[kind] = pieces.Count;
                    outlines[kind] = OutlineOf(mesh, part.Basis);
                }
                // The cart leans with the ground as a surface does, but stands on it: its wheels need earth of their own.
                var footprint = name == cartName ? BaseOf(mesh) : FootprintOf(name, mesh);
                pieces.Add(new Piece(mesh, part.Position, part.Basis, name.StartsWith("ground", StringComparison.OrdinalIgnoreCase),
                    footprint, footprint ?? (name.StartsWith("ground", StringComparison.OrdinalIgnoreCase) ? BaseOf(mesh) : null), CoverOf(name, mesh), ContourOf(name, mesh), ContactOf(name, mesh, footprint)));
                pieceNames.Add(name);
            }
            if (pieces.Count == 0) throw new InvalidOperationException("Model has no renderable parts");
            string[] lost = PartsNamed(state, "ruin", pieceNames), wrecks = PartsNamed(state, "wreck", pieceNames);
            if (lost.Intersect(wrecks).FirstOrDefault() is { } both)
                throw new InvalidOperationException($"Part {both} is both a ruin and a wreck");
            string[] cart = PartsNamed(state, "cart", pieceNames), idle = PartsNamed(state, "idle", pieceNames), house = PartsNamed(state, "yard", pieceNames);
            // On a resource the extra describes its rows; on an improvement it names the crop.
            var cropExtra = ExtraOf(state, "crop");
            var rows = cropExtra is { VariantType: Variant.Type.Dictionary } ? cropExtra.Value.AsGodotDictionary() : null;
            int cityRing = ExtraOf(state, "cityRing")?.AsInt32() ?? 0;
            var kit = cityRing > 0 ? KitFrom(outlines) : null;
            return new Model(pieces.ToArray(), ExtraOf(state, "clear")?.AsString() != "centre",
                ExtraOf(state, "faceRiver")?.AsBool() == true, cityRing, kit, kitPieces, ExtraOf(state, "shader")?.AsString(),
                (float)(ExtraOf(state, "splash")?.AsDouble() ?? 0), pieceNames.Select(n => lost.Contains(n) ? Stands.Sound : wrecks.Contains(n) ? Stands.Decayed : Stands.Always).ToArray(),
                ExtraOf(state, "fields")?.AsString(), ReachOf(pieces), (float)(ExtraOf(state, "clearing")?.AsDouble() ?? 0),
                (float)(ExtraOf(state, "centreRoom")?.AsDouble() ?? 0), EffectsOf(state), pieceNames.Select(PartsNamed(state, "ashore", pieceNames).Contains).ToArray(),
                CropFrom(rows, cropParts), cropExtra is { VariantType: Variant.Type.String } ? cropExtra.Value.AsString() : null,
                cart.Length == 0 ? -1 : pieceNames.IndexOf(cart[0]), pieceNames.Select(idle.Contains).ToArray(),
                house.Length == 0 ? -1 : pieceNames.IndexOf(house[0]));
        }
        catch (Exception e)
        {
            GD.PushWarning($"Could not load improvement model {path}: {e.Message}");
            return null;
        }
        finally { root?.Free(); }
    }

    /// <summary>How far a model's parts reach across the ground from its origin: every vertex, in its part's place.</summary>
    private static float ReachOf(List<Piece> pieces)
    {
        float reach = 0;
        foreach (var piece in pieces)
            for (int s = 0; s < piece.Mesh.GetSurfaceCount(); s++)
                foreach (var v in piece.Mesh.SurfaceGetArrays(s)[(int)Mesh.ArrayType.Vertex].AsVector3Array())
                {
                    var p = piece.Offset + piece.Basis * v;
                    reach = Mathf.Max(reach, new Vector2(p.X, p.Z).Length());
                }
        return reach;
    }

    /// <summary>The part names a scene extra lists, comma separated; each must be a part of the model.</summary>
    private static string[] PartsNamed(GltfState state, string extra, List<string> pieceNames)
    {
        string[] names = (ExtraOf(state, extra)?.AsString() ?? "").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        foreach (string name in names)
            if (!pieceNames.Contains(name)) throw new InvalidOperationException($"Scene extra {extra} names no part {name}");
        return names;
    }

    /// <summary>The convex hull, seen from above, of every vertex of a part, in part space (turned by its basis, not
    /// moved by its offset).</summary>
    private static (double X, double Z)[] OutlineOf(ArrayMesh mesh, Basis basis)
    {
        var points = new List<Vector2>();
        for (int s = 0; s < mesh.GetSurfaceCount(); s++)
            foreach (var v in mesh.SurfaceGetArrays(s)[(int)Mesh.ArrayType.Vertex].AsVector3Array())
            {
                var p = basis * v;
                points.Add(new Vector2(p.X, p.Z));
            }
        return Hull(points).Select(p => ((double)p.X, (double)p.Y)).ToArray();
    }

    /// <summary>A wall kit measured from its parts' outlines: the curtain module's length along X, the tower's half width and
    /// the gate's half width. A kit must have a curtain, a tower and a gate.</summary>
    private static WallKit KitFrom(Dictionary<WallPartKind, (double X, double Z)[]> outlines)
    {
        foreach (var kind in new[] { WallPartKind.Curtain, WallPartKind.Tower, WallPartKind.Gate })
            if (!outlines.ContainsKey(kind)) throw new InvalidOperationException($"Wall kit has no {kind.ToString().ToLowerInvariant()} part");
        static double Length((double X, double Z)[] hull) => hull.Max(p => p.X) - hull.Min(p => p.X);
        static double Half((double X, double Z)[] hull) => hull.Max(p => Math.Max(Math.Abs(p.X), Math.Abs(p.Z)));
        return new WallKit(Length(outlines[WallPartKind.Curtain]), Half(outlines[WallPartKind.Tower]),
            outlines[WallPartKind.Gate].Max(p => Math.Abs(p.X)), outlines);
    }

    private static Variant? ExtraOf(GltfState state, string key)
    {
        var json = state.Json;
        if (!json.TryGetValue("scenes", out var scenes) || scenes.AsGodotArray() is not { Count: > 0 } list) return null;
        var scene = list[0].AsGodotDictionary();
        if (!scene.TryGetValue("extras", out var extras)) return null;
        return extras.AsGodotDictionary().TryGetValue(key, out var value) ? (Variant?)value : null;
    }

    /// <summary>Bake a part's mesh and its descendants, relative to the part's own origin, into one surface per source
    /// surface: in the shared vertex-colour material, or in each surface's own material when the model keeps its own.</summary>
    private void Extract(Node node, Transform3D transform, ArrayMesh target, bool ownMaterials)
    {
        if (node is MeshInstance3D { Mesh: not null } instance)
            for (int surface = 0; surface < instance.Mesh.GetSurfaceCount(); surface++)
            {
                using var tool = new SurfaceTool();
                tool.AppendFrom(instance.Mesh, surface, transform);
                tool.SetMaterial(ownMaterials ? OwnMaterial(instance.GetActiveMaterial(surface)) : _material);
                tool.Commit(target);
            }
        foreach (var child in node.GetChildren())
            if (child is Node3D spatial) Extract(spatial, transform * spatial.Transform, target, ownMaterials);
    }

    /// <summary>A model's own material, multiplied by the vertex colour, which carries the baked shade and the fog. glTF
    /// vertex colours are linear, so the shade is not converted from sRGB.</summary>
    private static Material OwnMaterial(Material? source)
    {
        var material = source?.Duplicate() as BaseMaterial3D ?? new StandardMaterial3D();
        material.VertexColorUseAsAlbedo = true;
        material.VertexColorIsSrgb = false;
        return material;
    }
}
