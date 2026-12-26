using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>A tile improvement to draw: its content id, tile centre on the flat map, layout turn and fog shade, and
/// whether the local team last saw it in disrepair.</summary>
internal readonly record struct ImprovementSite(string Id, Vector3 Centre, float Yaw, float Fog)
{
    public bool Decayed { get; init; }
    /// <summary>For an improvement, the colour of the tile's owner as far as the player knows, or null: what a model with the
    /// scene extra <c>ownerColour</c> paints its owner's parts in.</summary>
    public Color? Owner { get; init; }
    /// <summary>The model is laid out the other way round, left for right: its parts stand mirrored, each still itself, and
    /// its banks (ImprovementRenderer.Contours.cs) are mirrored whole.</summary>
    public bool Mirrored { get; init; }
    /// <summary>How much larger than authored the model is drawn, its layout and parts alike (resources, BonusSpot).</summary>
    public float Scale { get; init; } = 1;
    /// <summary>For a resource, what the improvement on its tile makes of it (ImprovementRenderer.Resources.cs).</summary>
    public ResourceStance Stance { get; init; } = ResourceStance.Usual;
    /// <summary>The fields laid out on the site's tile (<see cref="FieldPlan"/>), for a model that asks for them.</summary>
    public IReadOnlyList<FieldPlot> Fields { get; init; } = [];
    /// <summary>The resource whose plants the improvement grows (<see cref="ImprovementRenderer.CropOf"/>), or null, and the
    /// places of its rows (<see cref="CropPlan"/>).</summary>
    public string? Crop { get; init; }
    public IReadOnlyList<CropCell> Cells { get; init; } = [];
    /// <summary>For an improvement, the resource on its tile as far as the player knows, or null: it chooses among the parts of a model
    /// that has some for certain resources (<see cref="ResourceParts"/>).</summary>
    public string? Resource { get; init; }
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
/// (the watermill wheel stands in the river). Scene extras <c>{"faceDownhill": true}</c> turn a model so
/// its front, on +Z, looks down the slope (<see cref="DownhillTurn"/>), and leave the tile's resource only its back corners, the model
/// laid out the other way round for one on the right.
/// Scene extras <c>{"clearDisc": [x, z, radius]}</c> ask for the disc that holds a model lying to
/// one side of the tile centre (as authored, for a resource on the left) to be kept free of scatter props, in place of the usual disc on the centre
/// (<see cref="ScatterPlanner.AsideClearing"/>). Scene extras <c>dugIn</c> say how the rock of a model dug into the ground (a mine)
/// sinks into a hill (ImprovementRenderer.Contours.cs). Scene extras <c>{"shader": "&lt;name&gt;"}</c> draw the model with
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
/// ground vertex by vertex (named <c>contour*</c>, such as a resource's wheat field) in ImprovementRenderer.Contours.cs, animals
/// standing on their feet (named <c>beast*</c>) in ImprovementRenderer.Footing.cs, and the contact
/// shadows under the plain vertex-coloured resource models' parts in ImprovementRenderer.Shadows.cs.
/// Scene extras <c>{"fields": "&lt;texture&gt;"}</c> ask for fields laid out over the model's tile (ImprovementRenderer.Fields.cs).
/// The plants an improvement grows in rows are in ImprovementRenderer.Crops.cs, and buildings moved off a road in
/// ImprovementRenderer.Yards.cs.
/// Scene extras <c>{"gridAligned": true}</c> keep a model laid out along the hex grid as authored, without the random turn
/// (a hexagonal ring whose sides lie along the tile's edges).
/// Scene extras <c>{"ownerColour": true}</c> draw the surface kind for owner's paint in the site's owner colour.
/// Scene extras <c>{"splash": 1}</c> ask the shader to muddy the model's upright faces near the ground, and
/// <c>{"ruin": "flag,hall_b"}</c> name the parts an improvement in disrepair has lost, and <c>{"wreck": "hall_b_burnt"}</c>
/// the parts that stand only then (a breached wall, a burnt-out hall, in the place of a lost part or beside it); each
/// instance's custom data carries (disrepair, splash) to the shader, which weathers a model in disrepair. A lost part
/// keeps its earth patch, a scar where it stood. Scene extras <c>{"ashore": "rock_a,rock_b"}</c> name the parts drawn on land
/// only (contoured parts always are). Steam, bubbles and slicks a model asks for (scene extras <c>effects</c>)
/// are in ImprovementRenderer.Effects.cs, and what an improvement makes of its tile's resource (scene extras <c>centreRoom</c>,
/// <c>resources</c> and <c>beside</c>) in ImprovementRenderer.Resources.cs.
/// Scene extras <c>{"water": true}</c> draw moving foam where the model's parts meet the sea (ImprovementRenderer.Lapping.cs).
/// Parts that move and faces that shine (scene extras <c>anim</c>) are in ImprovementRenderer.Motion.cs.
/// </summary>
/// <param name="ground">The terrain's height field, which models stand on.</param>
/// <param name="drawnGround">The terrain exactly as drawn, which contoured parts lie on.</param>
/// <param name="cloudNoise">The tiling cloud noise the steam billows through (<see cref="ViewAssets.CloudNoise"/>).</param>
internal sealed partial class ImprovementRenderer(GameCatalog catalog, float[] copies, Func<float, float, float> ground,
    Func<float, float, float> drawnGround, Texture3D cloudNoise) : Node3D, IWorkedModels
{
    private const float NormalStep = 0.04f;
    /// <summary>One part of a model: its mesh, its place in the model, whether it tilts with the ground, its ground
    /// patch footprint in part space (null when it has none), the ground it covers in part space whether or not it has a
    /// patch (null when it does not touch the ground), its cover when the part is one (drawn draped, not
    /// as a mesh), its surfaces when it is contoured (bent over the ground, not drawn as a rigid mesh), where it
    /// meets the ground for a contact shadow (null when it does not), and the feet it stands on when it is an animal.</summary>
    private sealed record Piece(ArrayMesh Mesh, Vector3 Offset, Basis Basis, bool Drape, Footprint? Footprint, Footprint? Base, Cover? Cover,
        ContourSurface[]? Contour, Contact? Contact, Footing? Footing)
    {
        /// <summary>The foam round the part where it stands in the sea (ImprovementRenderer.Lapping.cs), or null.</summary>
        public Lap? Lap { get; init; }
    }
    /// <summary>A loaded model (its pieces drawn in their own glTF materials when the scene extras say
    /// <c>"materials": "own"</c>). ClearsTile is false when the model asks (scene extras <c>"clear": "centre"</c>) to keep
    /// scatter props around it, as camps and lumbermills standing among trees do. A wall kit has CityRing above zero,
    /// its measurements in Kit and the piece index of each kit part in KitPieces. Shader names the model's shader
    /// (scene extras <c>shader</c>), or is null for plain vertex colours. Stands says, per piece, in which state of the
    /// improvement the piece stands. Reach is how far the model reaches across the ground from its origin,
    /// or the reach it asks to be fitted to its place by (scene extras <c>reach</c>, for a model that should keep ground to spare),
    /// Clearing the radius it asks to keep free of props (scene extras <c>clearing</c>), or 0, and Resources what an
    /// improvement makes of the tile's resource (ImprovementRenderer.Resources.cs). Ashore says, per piece, whether it is drawn on land only (scene
    /// extras <c>ashore</c>). Crop holds a resource's row parts, which are not among its pieces; UsualCrop, Cart (a piece's index, -1 for
    /// none) and Idle (per piece) are an improvement's, all explained in ImprovementRenderer.Crops.cs. House is the piece that has a yard (-1 for none,
    /// ImprovementRenderer.Yards.cs). Disc is the ground it asks to keep free of props (<see cref="ClearDiscOf"/>), or null. Dug says, per piece,
    /// how it sinks into a hill, null for one that does not (ImprovementRenderer.Contours.cs). Beside says which pieces stand only with certain
    /// resources (ImprovementRenderer.Resources.cs).</summary>
    private sealed record Model(Piece[] Pieces, bool ClearsTile, bool FacesRiver, bool FacesDownhill, int CityRing, WallKit? Kit,
        IReadOnlyDictionary<WallPartKind, int> KitPieces, string? Shader, float Splash, Stands[] Stands, string? Fields,
        float Reach, float Clearing, bool OwnerColoured, bool GridAligned, ResourceStances Resources, Effect[] Effects, bool[] Ashore,
        Crop? Crop, string? UsualCrop, int Cart, bool[] Idle, int House, (float X, float Z, float Radius)? Disc, DugIn?[] Dug, ResourceParts Beside,
        int[] Links, bool Rooted);
    /// <summary>When a piece of a model stands: always, only while the improvement is sound (scene extras
    /// <c>ruin</c>), or only while it is in disrepair (scene extras <c>wreck</c>).</summary>
    private enum Stands { Always, Sound, Decayed }
    /// <summary>One part to draw: the model and piece, where it stands (seated on the ground at At), its turn and scale,
    /// the fog shade and the seed of its ground patch's wobble, whether its improvement is in disrepair, whether the
    /// part is lost to it (drawn as its earth patch only), and the crop its improvement grows.</summary>
    private readonly record struct Placement(string Id, int Piece, Vector3 At, Basis Basis, float Fog, uint Seed,
        bool Decayed = false, bool Lost = false, string? Crop = null, IReadOnlySet<string>? Without = null)
    {
        /// <summary>The owner colour of a model that shows it (<see cref="Model.OwnerColoured"/>), else null.</summary>
        public Color? Owner { get; init; }
    }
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
    /// <summary>The surface shaders models name in their scene extras (<c>shader</c>), by name, as rigid and as contoured meshes
    /// (ImprovementRenderer.Contours.cs) draw them.</summary>
    private readonly Dictionary<(string Shader, bool Contoured, Color? Owner), ShaderMaterial> _shaderMaterials = new();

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

    /// <summary>The disc the model asks (scene extras <c>"clearDisc": [x, z, radius]</c>, from the tile centre as authored,
    /// for a model laid out for a resource on the left) to keep scatter props off instead of the usual disc on the tile centre,
    /// or null when it asks for none. A model that faces downhill is laid out the other way round for a resource on the
    /// right (<paramref name="resourceOnRight"/>), and so is its disc.</summary>
    public (double X, double Z, double Radius)? ClearDiscOf(string id, bool resourceOnRight)
    {
        if (ModelOf(id) is not { Disc: { } disc } model) return null;
        return (resourceOnRight && model.FacesDownhill ? -disc.X : disc.X, disc.Z, disc.Radius);
    }

    private static (float X, float Z, float Radius)? DiscOf(GltfState state)
    {
        if (ExtraOf(state, "clearDisc") is not { VariantType: Variant.Type.Array } listed) return null;
        var disc = listed.AsGodotArray();
        if (disc.Count != 3) throw new InvalidOperationException("clearDisc is [x, z, radius]");
        return ((float)disc[0].AsDouble(), (float)disc[1].AsDouble(), (float)disc[2].AsDouble());
    }

    /// <summary>True when the improvement's model fills its tile, so no scatter props may grow through it.</summary>
    public bool ClearsTile(string id) => ModelOf(id)?.ClearsTile == true;

    /// <summary>True when the model asks (scene extras <c>"faceRiver": true</c>) to stand on the river bank, +X across the water.</summary>
    public bool FacesRiver(string id) => ModelOf(id)?.FacesRiver == true;

    /// <summary>True when the model asks (scene extras <c>"gridAligned": true</c>) to stand unturned, along the hex grid.</summary>
    public bool IsGridAligned(string id) => ModelOf(id)?.GridAligned == true;

    /// <summary>True when the model asks (scene extras <c>"faceDownhill": true</c>) for its front, +Z, to look down the slope.</summary>
    public bool FacesDownhill(string id) => ModelOf(id)?.FacesDownhill == true;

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
        var batches = new Dictionary<(string Id, int Piece, Color? Owner), List<(Transform3D At, Color Fog, Color Custom)>>();
        foreach (var placement in placements)
        {
            var model = _models[placement.Id]!;
            var drawn = model.Pieces[placement.Piece];
            if (drawn.Cover != null || drawn.Contour != null || placement.Lost) continue;
            var key = (placement.Id, placement.Piece, placement.Owner);
            if (!batches.TryGetValue(key, out var list)) batches[key] = list = new();
            var seat = Seat(model.Pieces[placement.Piece], placement);
            var up = NormalAt(seat.Origin.X, seat.Origin.Z);
            list.Add((seat, new Color(placement.Fog, placement.Fog, placement.Fog),
                new Color(Wear(placement), model.Splash, -up.X / up.Y, -up.Z / up.Y)));
        }
        Instances = Triangles = 0;
        foreach (var ((id, index, owner), list) in batches)
        {
            var model = _models[id]!;
            var material = model.Kit != null ? _wallMaterial ??= WallMaterial()
                : model.Shader is { } shader ? ShaderMaterialOf(shader, owner: owner) : null;
            Instances += list.Count;
            Triangles += AddBatch(model.Pieces[index].Mesh, list, material);
        }
        AddCrops(sites, placements);
        AddDecals(placements);
        AddContactShadows(placements);
        AddCovers(placements);
        AddContours(placements);
        AddFields(sites);
        AddEffects(sites, placements);
        AddLapping(placements);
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
            int first = placements.Count;
            for (int i = 0, footprint = 0; i < model.Pieces.Length; i++)
            {
                if ((atSea && model.Ashore[i]) || !StandsWithCrop(model, i, site.Crop) || !model.Beside.Stands(i, site.Resource)) continue;
                var piece = model.Pieces[i];
                if (PlaceOf(site, i, piece, turn) is not { } place) continue;
                // A wreck is absent from a sound improvement altogether; a ruined part stays as its earth patch.
                if (site.Decayed || model.Stands[i] != Stands.Decayed)
                    placements.Add(new Placement(site.Id, i, place.At, place.Turn * LaidOut(site.Mirrored, piece).Scaled(Vector3.One * site.Scale), site.Fog,
                        Seed(site.Centre, footprint), site.Decayed, site.Decayed && model.Stands[i] == Stands.Sound, site.Crop, site.Stance.Without));
                if (piece.Footprint != null) footprint++;
            }
            if (model.OwnerColoured && site.Owner is { } owner)
                for (int k = first; k < placements.Count; k++) placements[k] = placements[k] with { Owner = owner };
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

    private static readonly Basis LeftForRight = Basis.FromScale(new Vector3(-1, 1, 1));

    /// <summary>A piece's own turn in its site's layout: mirrored, a rigid part turns the other way, and a bank is mirrored itself.</summary>
    private static Basis LaidOut(bool mirrored, Piece piece) =>
        !mirrored ? piece.Basis : piece.Contour != null ? LeftForRight * piece.Basis : LeftForRight * piece.Basis * LeftForRight;

    /// <summary>What an improvement shader is told of an instance's state: the fog it is seen through, and 2 more when it is
    /// in disrepair.</summary>
    private static float Wear(Placement placement) => placement.Fog + (placement.Decayed ? 2 : 0);

    private bool IsAtSea(ImprovementSite site) => ground(site.Centre.X, site.Centre.Z) <= SeaLevel;

    /// <summary>The wall kits' material: the wall_masonry shader with its surface textures (src/Ariel.Godot/Walls).</summary>
    private static ShaderMaterial WallMaterial() => SurfaceMaterials.Create("wall_masonry");

    /// <summary>The material of models whose scene extras name a shader (<c>res://shaders/&lt;name&gt;.gdshader</c>), shared
    /// by every model naming it. Contoured meshes give in their UVs what an instance's custom data would tell it.</summary>
    private ShaderMaterial ShaderMaterialOf(string shader, bool contoured = false, Color? owner = null)
    {
        if (_shaderMaterials.TryGetValue((shader, contoured, owner), out var material)) return material;
        material = SurfaceMaterials.Create(shader);
        if (contoured) material.SetShaderParameter("contoured", true);
        if (owner is { } colour) material.SetShaderParameter("owner_colour", colour);
        return _shaderMaterials[(shader, contoured, owner)] = material;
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

    private Model? Load(string path)
    {
        Node? root = null;
        try
        {
            GltfMeshConverter.EnsureRegistered();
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
            var surfaceNodes = new List<List<string>>();
            var cropParts = new Dictionary<string, ArrayMesh>(StringComparer.Ordinal);
            _baked.Clear();
            foreach (var child in root.GetChildren())
            {
                if (child is not Node3D part) continue;
                var mesh = new ArrayMesh();
                var nodes = new List<string>(); // per surface, its node's path below the part's own
                Extract(part, Transform3D.Identity, mesh, ownMaterials, nodes);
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
                    footprint, footprint ?? (name.StartsWith("ground", StringComparison.OrdinalIgnoreCase) ? BaseOf(mesh) : null), CoverOf(name, mesh), ContourOf(name, mesh), ContactOf(name, mesh, footprint),
                    FootingOf(name, ExtraOf(state, "footing"))));
                pieceNames.Add(name);
                surfaceNodes.Add(nodes);
            }
            if (pieces.Count == 0) throw new InvalidOperationException("Model has no renderable parts");
            var rules = RulesOf(state);
            if (rules.FirstOrDefault(rule => !pieceNames.Any(name => Names(PartOf(rule.Part), name))) is { } stray)
                throw new InvalidOperationException($"Animation rule names no part {stray.Part}");
            var effects = EffectsOf(state, pieceNames, pieces);
            for (int i = 0; i < pieces.Count; i++) pieces[i] = Animated(pieceNames[i], pieces[i], surfaceNodes[i], rules, effects, i, ownMaterials);
            AddLaps(state, pieceNames, pieces);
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
                ExtraOf(state, "faceRiver")?.AsBool() == true, ExtraOf(state, "faceDownhill")?.AsBool() == true, cityRing, kit, kitPieces, ExtraOf(state, "shader")?.AsString(),
                (float)(ExtraOf(state, "splash")?.AsDouble() ?? 0), pieceNames.Select(n => lost.Contains(n) ? Stands.Sound : wrecks.Contains(n) ? Stands.Decayed : Stands.Always).ToArray(),
                ExtraOf(state, "fields")?.AsString(), ExtraOf(state, "reach")?.AsSingle() ?? ReachOf(pieces), (float)(ExtraOf(state, "clearing")?.AsDouble() ?? 0),
                ExtraOf(state, "ownerColour")?.AsBool() == true, ExtraOf(state, "gridAligned")?.AsBool() == true,
                StancesOf(state), effects.ToArray(), pieceNames.Select(PartsNamed(state, "ashore", pieceNames).Contains).ToArray(),
                CropFrom(rows, cropParts), cropExtra is { VariantType: Variant.Type.String } ? cropExtra.Value.AsString() : null,
                cart.Length == 0 ? -1 : pieceNames.IndexOf(cart[0]), pieceNames.Select(idle.Contains).ToArray(),
                house.Length == 0 ? -1 : pieceNames.IndexOf(house[0]), DiscOf(state), DugOf(state, pieceNames, pieces), BesideOf(state, pieceNames),
                LinksFrom(state, pieceNames),
                // A wheel in its river, a walled compound (a road runs in at its gate), and parts that run into rails, pipes or a
                // dig laid on the ground, stay where they are.
                ExtraOf(state, "faceRiver")?.AsBool() == true
                    || pieceNames.Any(name => IsContour(name) || name.StartsWith("wall_", StringComparison.Ordinal)));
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

    /// <summary>For each piece, the group the scene extra <c>linked</c> puts it in (groups parted by semicolons, names in
    /// one by commas), a piece named in none being its own; empty when the model has no such extra.</summary>
    private static int[] LinksFrom(GltfState state, List<string> pieceNames)
    {
        if (ExtraOf(state, "linked")?.AsString() is not { Length: > 0 } listed) return [];
        var links = Enumerable.Range(0, pieceNames.Count).ToArray();
        foreach (string group in listed.Split(';', StringSplitOptions.RemoveEmptyEntries))
        {
            var members = PartsListed(group, "linked", pieceNames);
            foreach (string name in members) links[pieceNames.IndexOf(name)] = pieceNames.IndexOf(members[0]);
        }
        return links;
    }

    /// <summary>The part names a scene extra lists, comma separated; each must be a part of the model.</summary>
    private static string[] PartsNamed(GltfState state, string extra, List<string> pieceNames)
    {
        return PartsListed(ExtraOf(state, extra)?.AsString() ?? "", extra, pieceNames);
    }

    private static string[] PartsListed(string list, string extra, List<string> pieceNames)
    {
        string[] names = list.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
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

    /// <summary>The materials made by <see cref="BakedMaterial"/> for the model being loaded, by the glTF's own.</summary>
    private readonly Dictionary<Material, ShaderMaterial> _baked = new();

    /// <summary>For a glTF material with a texture in a model drawn by a shader: improvement_baked.gdshader with the material's maps, the same
    /// one for every part that shares it, so that they are drawn as one. Null for a plain one.</summary>
    private Material? BakedMaterial(Material? source)
    {
        if (source is not BaseMaterial3D { AlbedoTexture: { } colour } textured) return null;
        if (_baked.TryGetValue(source, out var made)) return made;
        made = SurfaceMaterials.Create("improvement_baked");
        made.SetShaderParameter("skin_colour", Mipmapped(colour));
        made.SetShaderParameter("skin_normal", Mipmapped(textured.NormalTexture, normals: true));
        made.SetShaderParameter("skin_roughness", textured.Roughness);
        return _baked[source] = made;
    }

    /// <summary>A model's texture with smaller copies for the distance, which a texture read from a GLB lacks.</summary>
    private static ImageTexture Mipmapped(Texture2D texture, bool normals = false)
    {
        using var image = texture.GetImage();
        image.GenerateMipmaps(renormalize: normals);
        return ImageTexture.CreateFromImage(image);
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
    /// surface: in the shared vertex-colour material, in the texture baked for it, or in each surface's own material when the
    /// model keeps its own.</summary>
    private void Extract(Node node, Transform3D transform, ArrayMesh target, bool ownMaterials, List<string> nodes, string path = "")
    {
        if (node is MeshInstance3D { Mesh: not null } instance)
            for (int surface = 0; surface < instance.Mesh.GetSurfaceCount(); surface++)
            {
                using var tool = new SurfaceTool();
                tool.AppendFrom(instance.Mesh, surface, transform);
                var source = instance.GetActiveMaterial(surface);
                tool.SetMaterial(ownMaterials ? OwnMaterial(source) : BakedMaterial(source) ?? _material);
                tool.Commit(target);
                nodes.Add(path);
            }
        foreach (var child in node.GetChildren())
            if (child is Node3D spatial)
                Extract(spatial, transform * spatial.Transform, target, ownMaterials, nodes, path.Length == 0 ? spatial.Name : $"{path}/{spatial.Name}");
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
