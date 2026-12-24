using Ariel.Content.Schema;
using Godot;

namespace Ariel.Client;

/// <summary>Loads each unit's .glb once (at runtime, through Godot's glTF importer) and hands out cheap copies of it.</summary>
internal sealed class ModelCache(GameCatalog catalog)
{
    private const float TargetSize = 0.935f;
    /// <summary>A tile's width in world units: a hex of circumradius 1 (<see cref="UnitDef.ModelShift"/> is a percentage of it).</summary>
    private static readonly float TileWidth = MathF.Sqrt(3);
    private static readonly GltfDocumentExtensionConvertImporterMesh MeshConverter = RegisterMeshConverter();
    private readonly Dictionary<string, (PackedScene? Scene, Footing Footing)> _templates = new();

    private readonly OwnerTint _tint = new();

    public bool Has(string type) => Template(type).Scene != null;

    /// <summary>How the unit's model meets the ground; <see cref="Footing.None"/> without a .glb.</summary>
    public Footing FootingOf(string type) => Template(type).Footing;

    /// <summary>Whether the unit's legged model moves while it stands (<see cref="UnitDef.ModelIdle"/>).</summary>
    public bool IdlesOf(string type) => catalog.Content.TryGet<UnitDef>(type, out var unit) && unit.ModelIdle;

    /// <summary>What the unit's model fires in a battle (<see cref="UnitDef.ModelWeapon"/>).</summary>
    public UnitWeapon WeaponOf(string type) => catalog.Content.TryGet<UnitDef>(type, out var unit) ? unit.ModelWeapon : UnitWeapon.None;

    /// <summary>How the unit moves as a ship (<see cref="UnitDef.ShipAnimation"/>), or null.</summary>
    public ShipAnimation? ShipOf(string type) => catalog.Content.TryGet<UnitDef>(type, out var unit) ? unit.ShipAnimation : null;

    /// <summary>Whether the unit's gun moves on screen (<see cref="UnitDef.TurretAnimation"/>).</summary>
    public bool TurretOf(string type) => catalog.Content.TryGet<UnitDef>(type, out var unit) && unit.TurretAnimation;

    /// <summary>A fresh copy of the unit's model in its <paramref name="owner"/>'s colour (<see cref="OwnerTint"/>), scaled to
    /// its <see cref="UnitDef.ModelSize"/>, moved by its <see cref="UnitDef.ModelShift"/> and set at the height its
    /// <see cref="Footing"/> and <see cref="UnitDef.ModelDraft"/> give; null without a .glb.</summary>
    public Node3D? Instantiate(string type, Color owner)
    {
        var (scene, footing) = Template(type);
        var model = scene?.Instantiate<Node3D>();
        if (model == null) return null;
        _tint.Apply(model, owner);
        if (catalog.Content.TryGet<UnitDef>(type, out var unit) && unit.RideSway) RideRig.Attach(model, unit.RideSwayBone);
        return MotionOf(type) is { } motion ? new AirMotionRig(model, motion, footing) : model;
    }

    /// <summary>How the unit's model moves in the air: its own <see cref="UnitDef.ModelMotion"/>, else its domain's.</summary>
    private AirMotion? MotionOf(string type)
    {
        if (!catalog.Content.TryGet<UnitDef>(type, out var unit)) return null;
        var motion = unit.ModelMotion
            ?? (catalog.Content.TryGet<DomainDef>(unit.Domain!, out var domain) ? domain.ModelMotion : null);
        return motion is { Bank: 0, Pitch: 0, Bob: 0 } ? null : motion;
    }

    private (PackedScene? Scene, Footing Footing) Template(string type)
    {
        if (_templates.TryGetValue(type, out var cached)) return cached;
        return _templates[type] = Load(catalog.ModelPath(type), SizeOf(type), ShiftOf(type), DraftOf(type), FootingDataOf(type), AltitudeOf(type), LeanOf(type));
    }

    /// <summary>How high the unit's model flies: its own <see cref="UnitDef.ModelAltitude"/>, else its domain's.</summary>
    private float AltitudeOf(string type)
    {
        if (!catalog.Content.TryGet<UnitDef>(type, out var unit)) return 0;
        if (unit.ModelAltitude is { } own) return TileWidth * own / 100f;
        return catalog.Content.TryGet<DomainDef>(unit.Domain!, out var domain) ? TileWidth * domain.ModelAltitude / 100f : 0;
    }

    /// <summary>How far the unit leans with a slope: its own <see cref="UnitDef.ModelLean"/>, else its domain's.</summary>
    private float LeanOf(string type)
    {
        if (!catalog.Content.TryGet<UnitDef>(type, out var unit)) return 0;
        if (unit.ModelLean is { } own) return own / 100f;
        return catalog.Content.TryGet<DomainDef>(unit.Domain!, out var domain) ? domain.ModelLean / 100f : 0;
    }

    /// <summary>What the unit stands on: its own <see cref="UnitDef.ModelFooting"/>, else its domain's.</summary>
    private UnitFooting FootingDataOf(string type)
    {
        if (!catalog.Content.TryGet<UnitDef>(type, out var unit)) return UnitFooting.Ground;
        if (unit.ModelFooting is { } own) return own;
        return catalog.Content.TryGet<DomainDef>(unit.Domain, out var domain) ? domain.ModelFooting : UnitFooting.Ground;
    }

    /// <summary>The size the unit's model is fitted to, from <see cref="UnitDef.ModelSize"/>.</summary>
    private float SizeOf(string type) =>
        TargetSize * (catalog.Content.TryGet<UnitDef>(type, out var unit) ? unit.ModelSize : 100) / 100f;

    /// <summary>How far the unit's model is moved along its length, from <see cref="UnitDef.ModelShift"/>: in the model's own
    /// frame, so it turns with the unit, and in world units so it does not follow <see cref="UnitDef.ModelSize"/>.</summary>
    private float ShiftOf(string type) =>
        TileWidth * (catalog.Content.TryGet<UnitDef>(type, out var unit) ? unit.ModelShift : 0) / 100f;

    /// <summary>How far the unit's model sits below the surface it stands on, from <see cref="UnitDef.ModelDraft"/>, in
    /// world units.</summary>
    private float DraftOf(string type) =>
        TileWidth * (catalog.Content.TryGet<UnitDef>(type, out var unit) ? unit.ModelDraft : 0) / 100f;

    private static GltfDocumentExtensionConvertImporterMesh RegisterMeshConverter()
    {
        // Runtime glTF import otherwise leaves non-rendering ImporterMeshInstance3D nodes.
        var converter = new GltfDocumentExtensionConvertImporterMesh();
        GltfDocument.RegisterGltfDocumentExtension(converter);
        return converter;
    }

    private static (PackedScene?, Footing) Load(string? path, float size, float shift, float draft, UnitFooting stands,
        float altitude, float lean)
    {
        if (path == null) return (null, Footing.None);
        Node3D? root = null;
        try
        {
            // Keep the registered extension alive before creating the document.
            _ = MeshConverter;
            using var document = new GltfDocument();
            using var state = new GltfState();
            var error = document.AppendFromFile(path, state);
            if (error != Error.Ok) throw new InvalidOperationException($"glTF import failed: {error}");
            if (document.GenerateScene(state) is not Node3D scene) return (null, Footing.None);
            root = scene;
            (root, var footing) = Normalize(scene, size, shift, draft, stands, altitude, lean);
            HideMarkers(root);
            SailCloth.Apply(root);
            SetOwner(root, root);
            var packed = new PackedScene();
            error = packed.Pack(root);
            if (error == Error.Ok) return (packed, footing);
            packed.Dispose();
            throw new InvalidOperationException($"Scene packing failed: {error}");
        }
        catch (Exception e)
        {
            GD.PushWarning($"Could not load model {path}: {e.Message}");
            return (null, Footing.None);
        }
        finally
        {
            root?.Free();
        }
    }

    private static void HideMarkers(Node node)
    {
        if (node is MeshInstance3D { Mesh: { } mesh } instance)
            for (int i = 0; i < mesh.GetSurfaceCount(); i++)
            {
                var material = instance.GetActiveMaterial(i);
                // A surface without a material of its own is drawn in the engine's default one, which cannot be marked.
                if (material == null) mesh.SurfaceSetMaterial(i, material = new StandardMaterial3D());
                if (material is BaseMaterial3D drawn) UnitActor.HideMarkers(drawn);
            }
        foreach (var child in node.GetChildren()) HideMarkers(child);
    }

    private static void SetOwner(Node node, Node root)
    {
        foreach (var child in node.GetChildren())
        {
            child.Owner = root;
            SetOwner(child, root);
        }
    }

    private static (Node3D, Footing) Normalize(Node3D scene, float size, float shift, float draft, UnitFooting stands,
        float altitude, float lean)
    {
        var box = new Aabb();
        bool any = false;
        Measure(scene, Transform3D.Identity, ref box, ref any);
        if (!any || box.Size.LengthSquared() < 1e-8f) throw new InvalidOperationException("Model has no renderable geometry");
        var holder = new Node3D { Name = "Model" };
        holder.AddChild(scene);
        float scale = size / Mathf.Max(box.Size.Y, Mathf.Max(box.Size.X, box.Size.Z) * 0.8f);
        var centre = box.GetCenter();
        holder.Scale = Vector3.One * scale;
        var footing = Footing.None with { Altitude = altitude };
        float bottom = box.Position.Y;
        if (stands != UnitFooting.Hover) (footing, bottom) = FootingUnder(scene, centre, scale, shift, stands);
        // A hovering figure tips about its own middle.
        float middle = footing.ModelLift(draft) + (box.GetCenter().Y - bottom) * scale;
        footing = footing with { Lean = lean, Pivot = middle };
        holder.Position = -new Vector3(centre.X, bottom, centre.Z) * scale + new Vector3(0, footing.ModelLift(draft), shift);
        return (holder, footing);
    }

    /// <summary>The share of a model's height, up from its lowest point, whose vertices count as its base.</summary>
    private const float BaseBand = 0.1f;

    /// <summary>The footing of a model that stands on the ground, the outline of its base and how deep it sinks, and the
    /// height of its lowest vertex. That is measured vertex by vertex: the box of a turned skeleton reaches below the feet,
    /// which would hold the figure off the ground.</summary>
    private static (Footing, float Bottom) FootingUnder(Node scene, Vector3 centre, float scale, float shift, UnitFooting stands)
    {
        var points = new List<Vector3>();
        bool rolls = false;
        Visit(scene, Transform3D.Identity);
        float bottom = points.Min(p => p.Y), top = bottom + (points.Max(p => p.Y) - bottom) * BaseBand;
        var low = Vector2.Inf;
        var high = -Vector2.Inf;
        foreach (var p in points)
        {
            if (p.Y > top) continue;
            low = low.Min(new Vector2(p.X, p.Z));
            high = high.Max(new Vector2(p.X, p.Z));
        }
        var middle = ((low + high) / 2 - new Vector2(centre.X, centre.Z)) * scale + new Vector2(0, shift);
        return (new Footing(true, middle, (high - low) / 2 * scale, Footing.BiteOf(stands, rolls)), bottom);

        void Visit(Node node, Transform3D parent)
        {
            var local = parent;
            if (node is Node3D n3)
            {
                if (Collapsed(n3)) return;
                local = parent * n3.Transform;
            }
            if (node is MeshInstance3D { Mesh: not null } mesh)
            {
                rolls |= WheelRig.Rolls(mesh.Name);
                foreach (var (point, inModel) in Posed(mesh, local)) points.Add(inModel * point);
            }
            foreach (var child in node.GetChildren()) Visit(child, local);
        }
    }

    /// <summary>Props hidden at the start of idle are collapsed to 1e-6 scale; they must not size or seat the unit.</summary>
    private static bool Collapsed(Node3D node) => Mathf.Abs(node.Transform.Basis.Determinant()) < 1e-12f;

    private static Aabb Bounds(MeshInstance3D mesh, Transform3D local)
    {
        if (mesh.Skin == null || mesh.GetNodeOrNull<Skeleton3D>(mesh.Skeleton) == null)
            return local * mesh.GetAabb();

        var box = new Aabb();
        bool any = false;
        Transform3D toModel = Transform3D.Identity;
        foreach (var (point, inModel) in Posed(mesh, local))
        {
            toModel = inModel;
            box = any ? box.Expand(point) : new Aabb(point, Vector3.Zero);
            any = true;
        }
        return toModel * box;
    }

    /// <summary>The mesh's vertices as it stands, each with the transform that takes it into the model's space.</summary>
    private static IEnumerable<(Vector3 Point, Transform3D InModel)> Posed(MeshInstance3D mesh, Transform3D local)
    {
        // Raw mesh vertices are in bind space, not the character's standing pose.
        // Godot reparents skinned meshes beneath the skeleton during import.
        var skeleton = mesh.Skin == null ? null : mesh.GetNodeOrNull<Skeleton3D>(mesh.Skeleton);
        var binds = skeleton == null ? null : RestBinds(mesh.Skin!, skeleton);
        var inModel = skeleton == null ? local : ModelTransform(skeleton);
        for (int surface = 0; surface < mesh.Mesh.GetSurfaceCount(); surface++)
        {
            var arrays = mesh.Mesh.SurfaceGetArrays(surface);
            var vertices = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
            if (vertices.Length == 0) continue;
            if (binds == null)
            {
                foreach (var vertex in vertices) yield return (vertex, inModel);
                continue;
            }
            var joints = arrays[(int)Mesh.ArrayType.Bones].AsInt32Array();
            var weights = arrays[(int)Mesh.ArrayType.Weights].AsFloat32Array();
            int influences = joints.Length / vertices.Length;
            for (int i = 0; i < vertices.Length; i++)
                yield return (SkinVertex(vertices[i], i * influences, influences, joints, weights, binds), inModel);
        }
    }

    private static Transform3D[] RestBinds(Skin skin, Skeleton3D skeleton)
    {
        var binds = new Transform3D[skin.GetBindCount()];
        for (int i = 0; i < binds.Length; i++)
        {
            int bone = skin.GetBindBone(i);
            if (bone < 0) bone = skeleton.FindBone(skin.GetBindName(i));
            if (bone < 0) throw new InvalidOperationException("Model has an unresolved skin binding");
            binds[i] = skeleton.GetBoneGlobalRest(bone) * skin.GetBindPose(i);
        }
        return binds;
    }

    private static Vector3 SkinVertex(Vector3 vertex, int offset, int influences, int[] joints, float[] weights, Transform3D[] binds)
    {
        var point = Vector3.Zero;
        for (int i = offset; i < offset + influences; i++) point += (binds[joints[i]] * vertex) * weights[i];
        return point;
    }

    private static Transform3D ModelTransform(Node3D node)
    {
        var transform = node.Transform;
        for (var parent = node.GetParent(); parent != null; parent = parent.GetParent())
            if (parent is Node3D spatial) transform = spatial.Transform * transform;
        return transform;
    }

    private static void Measure(Node node, Transform3D parent, ref Aabb box, ref bool any)
    {
        var local = parent;
        if (node is Node3D n3)
        {
            if (Collapsed(n3)) return;
            local = parent * n3.Transform;
        }
        if (node is MeshInstance3D { Mesh: not null } mesh)
        {
            var b = Bounds(mesh, local);
            box = any ? box.Merge(b) : b;
            any = true;
        }
        foreach (var child in node.GetChildren()) Measure(child, local, ref box, ref any);
    }
}
