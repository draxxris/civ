using Ariel.Content.Schema;
using Godot;

namespace Ariel.Client;

/// <summary>
/// One unit standing on the map: a 3D model (or a 3D question-mark placeholder when the unit has no .glb) under a
/// floating faction banner. Plays the model's idle/fortify/attack/hurt/die clips, and falls back to simple code-driven
/// motion for any clip it lacks. A ship (<see cref="ShipRig"/>) moves by its own rig instead of that fallback.
/// </summary>
internal sealed partial class UnitActor : Node3D
{
    private static readonly Dictionary<string, string[]> Aliases = new()
    {
        ["idle"] = ["idle"], ["run"] = ["run", "walk"], ["fortify"] = ["fortify", "fortified", "sentry"],
        ["attack"] = ["attack", "strike"], ["hurt"] = ["hurt", "hit"], ["die"] = ["die", "death"],
    };

    private readonly Node3D _pivot = new() { Name = "Pivot" };
    /// <summary>Holds the pivot and fits it to the ground (<see cref="Client.Footing.Seat"/>); a legged unit places its own
    /// feet instead.</summary>
    private readonly Node3D _seat = new() { Name = "Seat" };
    private readonly AnimationPlayer? _player;
    private readonly Dictionary<string, string> _clips = new();
    private string _state = "";

    /// <summary>The id whose model this actor shows (<see cref="GameSession.ArtOf"/>); a unit whose art changes gets a
    /// new actor.</summary>
    public string Art { get; init; } = "";
    /// <summary>Where the unit stands before any wrap-around shift.</summary>
    public Vector3 Anchor
    {
        get => _anchor;
        set { _anchor = value; _wheels?.MoveTo(value, Basis.Z); SeatBase(); }
    }
    private Vector3 _anchor;
    private readonly WheelRig? _wheels;
    private readonly TurretRig? _turret;
    private readonly IdleScheduler? _idle;
    /// <summary>Visible surface height, used to keep procedural lunges and shakes above slopes.</summary>
    public Func<float, float, float>? Ground { get; init; }
    /// <summary>How the model meets the ground.</summary>
    public Footing Footing { get; }
    /// <summary>Procedural pose: metres toward the facing, sideways shake, and 0..1 fall.</summary>
    public float Lunge { get => _lunge; set => SetMotion(ref _lunge, value); }
    public float Shake { get => _shake; set => SetMotion(ref _shake, value); }
    public float Fall { get => _fall; set => SetMotion(ref _fall, value); }
    /// <summary>How long any turn takes, whatever its angle.</summary>
    private const float TurnSeconds = 0.2f, ClipBlend = 0.2f;
    private float _lunge, _shake, _fall;
    private float? _heading;
    private float _turnSpeed;
    private readonly GeometryInstance3D[] _hull = [];
    private Node3D? _footShadow;
    private readonly AirMotionRig? _air;
    private readonly SeaEffects? _effects;
    private float _fade;

    /// <summary>The ship's motion, or null for a unit that is not drawn as one. A ship processes every frame.</summary>
    public ShipRig? Ship { get; }
    /// <summary>Where the unit's dust and smoke go, or null where nothing draws them.</summary>
    public SeaEffects? Effects => _effects;
    /// <summary>Whether the unit is travelling over water.</summary>
    public bool Wet { get; set; }
    /// <summary>True unless the last clip asked for was a move, a blow, a hurt or a death.</summary>
    public bool Resting => _state is "" or "idle" or "fortify";
    /// <summary>True while a non-ship unit is smoothly turning to face a new direction.</summary>
    public bool Turning => _heading != null;

    /// <summary>The walk cycle for a legged unit, or null when the model has no <c>leg_*</c>/<c>shin_*</c> hierarchy.</summary>
    public WalkRig? Walk { get; }

    /// <summary>What the unit strikes with on screen, a siege engine's parts or its guns; null for a ship that strikes by
    /// its rig or a unit that shows neither.</summary>
    public AttackRig? Weapon { get; }

    /// <summary>The engine exhaust shown while travelling, or null for a model without nozzle markers.</summary>
    public ExhaustRig? Exhaust { get; }

    private void SetMotion(ref float field, float value)
    {
        if (field == value) return;
        field = value;
        SetProcess(true);
    }

    // Only the procedural battle pose, an active turn or an active rig needs this callback. Child animation players keep
    // processing.
    public override void _Ready() =>
        SetProcess(Ship != null || Walk?.Active == true || _heading != null || Lunge != 0 || Shake != 0 || Fall != 0);

    /// <summary>The owner's colour the banner and figurine are drawn in.</summary>
    public Color OwnerColor { get; }

    public UnitActor(Node3D? model, Color owner, ShipAnimation? ship = null, SeaEffects? sea = null, int seed = 0,
        Footing footing = default, bool idles = false, bool turret = false, UnitWeapon weapon = UnitWeapon.None)
    {
        OwnerColor = owner;
        Footing = footing;
        _effects = sea;
        AddChild(_seat);
        _seat.AddChild(_pivot);
        _banner = Banner(owner);
        AddChild(_banner);
        AddChild(_health);
        model ??= QuestionMark(owner);
        _pivot.AddChild(model);
        var bounds = _bounds = AddShadows(model);
        _air = model as AirMotionRig;
        _air?.Start(seed, bounds);
        if (ship != null && sea != null)
        {
            Ship = new ShipRig(this, model, ship, sea, bounds, seed);
            _hull = model.FindChildren("*", nameof(GeometryInstance3D), true, false).OfType<GeometryInstance3D>().ToArray();
        }
        else Walk = WalkRig.For(this, model);
        _player = FindPlayer(model);
        if (_player != null) IndexClips(_player);
        if (PartSpinner.For(model) is { } spinner) AddChild(spinner);
        if (sea != null && ExhaustRig.For(model, sea) is { } exhaust) AddChild(Exhaust = exhaust);
        if (!HasClip("run")) _wheels = WheelRig.For(model);
        if (turret && TurretRig.For(model, seed) is { } gun) AddChild(_turret = gun);
        // What the unit may do while it stands: each gesture only where the model has its parts.
        var gestures = new List<IdleGesture>(3);
        if (idles && Walk != null) gestures.Add(Walk.EnableIdle());
        if (_turret != null) gestures.Add(new TurretRig.Gesture(_turret));
        if (CarriageGesture.For(model) is { } carriage) gestures.Add(carriage);
        Ship?.AddIdleGestures(gestures);
        if (Ship != null && sea != null && FunnelSmoke.For(this, model, Ship, sea, seed) is { } smoke) AddChild(smoke);
        if (sea != null && model.FindChild("puff_*", true, false) is Node3D pipe)
        {
            AddChild(new TruckExhaust(this, pipe, sea, seed));
            if (_wheels != null) gestures.Add(new SteerGesture(_wheels));
        }
        if (IdleScheduler.For(this, gestures, seed) is { } idle) AddChild(_idle = idle);
        // A ship with an attack of its own strikes through its rig; anything else, a ship whose model does included, here.
        if (Ship?.Attack == null && sea != null
            && ((AttackRig?)SiegeRig.For(model, sea) ?? GunRig.For(_pivot, model, weapon, bounds, Airborne, Walk != null, sea)) is { } rig)
            AddChild(Weapon = rig);
    }

    /// <summary>What a unit is drawn in marks its pixels in the stencil buffer, where the selection ring and the target marker,
    /// which show through everything else, are not drawn (shaders/selection.gdshader, destination.gdshader). Opaque units
    /// draw after the other models, so a unit behind a building does not mark the building's pixels.</summary>
    internal static void HideMarkers(BaseMaterial3D material)
    {
        material.StencilMode = BaseMaterial3D.StencilModeEnum.Custom;
        material.StencilFlags = (int)BaseMaterial3D.StencilFlagsEnum.Write;
        material.StencilCompare = BaseMaterial3D.StencilCompareEnum.Always;
        material.StencilReference = 1;
        if (material.Transparency != BaseMaterial3D.TransparencyEnum.Alpha) material.RenderPriority = 1;
    }

    public bool HasClip(string state) => _clips.ContainsKey(state);

    /// <summary>The model casts the sun's shadow (<see cref="SunShadows"/>), and a soft contact shadow under its feet
    /// (<see cref="ContactShadows"/>) keeps it on the ground where the sun's shadow map is too coarse to show a figure.</summary>
    private Aabb AddShadows(Node3D model)
    {
        var bounds = new Aabb();
        bool any = false;
        Visit(model, model.Transform);
        if (!any) return bounds;
        AddChild(_footShadow = new MeshInstance3D
        {
            Name = "FootShadow", Mesh = ContactShadows.Mesh, MaterialOverride = ContactShadows.UnderFigures,
            Transform = ContactShadows.Foot(bounds, 1f), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
        });

        void Visit(Node node, Transform3D toActor)
        {
            if (node is GeometryInstance3D geometry)
            {
                SunShadows.MakeCaster(geometry);
                var box = toActor * geometry.GetAabb();
                bounds = any ? bounds.Merge(box) : box;
                any = true;
            }
            foreach (var child in node.GetChildren())
                Visit(child, child is Node3D spatial ? toActor * spatial.Transform : toActor);
        }
        return bounds;
    }

    /// <summary>Face <paramref name="direction"/>, <paramref name="beam"/> radians off it for a ship, which turns there at its
    /// own pace; anything else turns quickly and smoothly toward it.</summary>
    public void TurnToward(Vector3 direction, float beam = 0)
    {
        if (Ship != null) { Ship.Steer(direction, beam); return; }
        if (direction.X * direction.X + direction.Z * direction.Z <= 1e-6f) return;
        float target = Mathf.Atan2(direction.X, direction.Z);
        _air?.Turn(Rotation.Y, target);
        if (Mathf.Abs(Mathf.AngleDifference(Rotation.Y, target)) <= 1e-3f)
        {
            Rotation = new Vector3(0, target, 0);
            _heading = null;
            SeatBase();
            return;
        }
        // A turn already under way keeps its pace; a new heading gets the whole time.
        if (_heading is not { } old || Mathf.Abs(Mathf.AngleDifference(old, target)) > 1e-3f)
            _turnSpeed = Mathf.Abs(Mathf.AngleDifference(Rotation.Y, target)) / TurnSeconds;
        _heading = target;
        SetProcess(true);
    }

    /// <summary>Fit a standing unit to the ground it now stands and faces on, without enabling per-frame processing.</summary>
    public void SeatOnGround()
    {
        SeatBase();
        if (Walk != null && !Walk.Active) _pivot.Transform = Walk.SeatOnGround();
    }

    private void SeatBase()
    {
        if (Walk == null && Ground != null) _seat.Transform = Footing.Seat(Ground, _anchor, Basis);
    }

    /// <summary>Face a direction on the ground (x, z); zero length keeps the current facing.</summary>
    public void FaceToward(Vector3 direction)
    {
        _heading = null;
        if (direction.X * direction.X + direction.Z * direction.Z > 1e-6f) Rotation = new Vector3(0, Mathf.Atan2(direction.X, direction.Z), 0);
        SeatBase();
    }

    /// <summary>Play a clip by state name (idle, run, fortify, attack, hurt, die); false when the model has none.</summary>
    public bool Play(string state, float duration = 0)
    {
        if (state == "die") _banner.Visible = false;
        _turret?.SetState(state);
        _air?.Follow(state);
        if (Walk != null && Walk.Dying) return true;
        if (state == "die" && Walk != null && _effects != null && !_clips.ContainsKey(state))
        {
            Lunge = Shake = 0;
            Walk.Die(_effects);
            SetProcess(true);
            _state = state;
            return false;
        }
        if (Walk != null)
        {
            Walk.SetWalking(state == "run");
            if (Walk.Active) SetProcess(true);
        }
        if (!_clips.TryGetValue(state, out var clip) && !(state == "fortify" && _clips.TryGetValue("idle", out clip))) { _state = state; return false; }
        if (_player != null && (_state != state || !_player.IsPlaying() || state is "attack" or "hurt" or "die"))
        {
            var length = _player.GetAnimation(clip).Length;
            float speed = duration > 0 ? (float)length / duration : 1;
            bool blend = _state != "" && _player.IsPlaying() && state is not ("attack" or "hurt" or "die");
            if (blend)
            {
                _player.Play(clip, customBlend: ClipBlend, customSpeed: speed);
            }
            else
            {
                // Fresh actors and battle one-shots pose immediately so a new model never renders a frame in its bind
                // pose and each blow restarts cleanly.
                _player.Stop();
                _player.Play(clip, customSpeed: speed);
                _player.Advance(0);
            }
        }
        _state = state;
        return true;
    }

    public override void _Process(double delta)
    {
        if (Ship != null)
        {
            PoseShip(Ship, (float)delta);
            return;
        }
        if (Walk?.Dying == true)
        {
            PoseWreck(Walk, (float)delta);
            return;
        }
        if (_heading is { } heading)
        {
            float yaw = Rotation.Y;
            float diff = Mathf.AngleDifference(yaw, heading);
            float step = _turnSpeed * (float)delta;
            if (Mathf.Abs(diff) <= step)
            {
                Rotation = new Vector3(0, heading, 0);
                _heading = null;
                SeatOnGround(); // A standing legged unit's feet fit the slope it now faces.
            }
            else Rotation = new Vector3(0, yaw + Mathf.Sign(diff) * step, 0);
            SeatBase();
        }
        var motion = new Vector3(Shake, 0, Lunge);
        if (Crashing)
        {
            PoseCrash(motion);
            SetProcess(_heading != null);
            return;
        }
        if (Walk != null && motion == Vector3.Zero && Fall == 0)
        {
            if (Walk.Active || Walk.Stale)
            {
                _pivot.Transform = Walk.Update((float)delta);
                SetProcess(Walk.Active || _heading != null);
                return;
            }
            if (_heading != null)
            {
                _pivot.Transform = Walk.SeatOnGround();
                return;
            }
            if (Walk.Idles) // Posed already: its gesture poses it from here on (PoseStanding).
            {
                SetProcess(false);
                return;
            }
        }
        // A lunge or a shake moves the whole body: no leg is left in the air or leaning.
        if (motion != Vector3.Zero || Fall != 0)
        {
            _idle?.DropBody();
            Walk?.HoldStill();
        }
        float rise = MotionRise(motion);
        _pivot.Position = motion + new Vector3(0, rise + (Walk?.Sink ?? 0) - Fall * 0.2f, 0);
        _pivot.Rotation = new Vector3(0, 0, HasClip("die") ? 0 : Fall * Mathf.Pi / 2);
        SetProcess(motion != Vector3.Zero || _heading != null || ((Walk?.Active == true || Walk?.Stale == true) && Fall == 0));
    }

    /// <summary>Pose a standing walker whose idle gesture has moved, unless something else is posing it.</summary>
    internal void PoseStanding()
    {
        if (Walk is { Active: false, Dying: false } && Lunge == 0 && Shake == 0 && Fall == 0)
            _pivot.Transform = Walk.SeatOnGround();
    }

    private void PoseShip(ShipRig ship, float delta)
    {
        _pivot.Transform = ship.Update(delta);
        if (ship.Sinking && _footShadow != null) _footShadow.Visible = false;
        if (ship.Fade == _fade) return;
        _fade = ship.Fade;
        foreach (var part in _hull) part.Transparency = _fade;
    }

    private void PoseWreck(WalkRig walk, float delta)
    {
        _pivot.Transform = walk.Update(delta);
        // The contact shadow leaves the feet for wherever the body now lies.
        if (_footShadow != null && walk.WreckBounds(out var bounds))
        {
            var shadow = ContactShadows.Foot(bounds, 1f);
            var centre = bounds.GetCenter();
            var world = Anchor + Basis * centre;
            shadow.Origin = new Vector3(centre.X, Ground != null ? Ground(world.X, world.Z) - Anchor.Y : 0, centre.Z);
            _footShadow.Transform = shadow;
            _footShadow.Visible = walk.Fade < 0.5f;
        }
        SetProcess(walk.Active);
    }

    private float MotionRise(Vector3 motion)
    {
        if (Ground == null || motion == Vector3.Zero) return 0;
        var worldMotion = Basis * motion;
        return Ground(Anchor.X + worldMotion.X, Anchor.Z + worldMotion.Z) - Ground(Anchor.X, Anchor.Z);
    }

    private static AnimationPlayer? FindPlayer(Node node)
    {
        if (node is AnimationPlayer p) return p;
        foreach (var child in node.GetChildren())
            if (FindPlayer(child) is { } found) return found;
        return null;
    }

    private void IndexClips(AnimationPlayer player)
    {
        var names = player.GetAnimationList();
        foreach (var (state, aliases) in Aliases)
        {
            foreach (var alias in aliases)
            {
                var name = names.FirstOrDefault(n => string.Equals(n.Split('/')[^1], alias, StringComparison.OrdinalIgnoreCase));
                if (name == null) continue;
                _clips[state] = name;
                if (player.GetAnimation(name) is { } animation)
                    animation.LoopMode = state is "idle" or "run" or "fortify" ? Animation.LoopModeEnum.Linear : Animation.LoopModeEnum.None;
                break;
            }
        }
    }

    /// <summary>The placeholder is enlarged from its authored size to stand as tall as the unit models (ModelCache).</summary>
    private const float GlyphScale = 1.1f, GlyphRadius = 0.052f;
    // Spine of the '?' hook in the XY plane, standing upright above the dot.
    private static readonly Vector3[] Spine =
    [
        new(0.00f, 0.29f, 0),
        new(0.00f, 0.41f, 0),
        new(0.09f, 0.48f, 0),
        new(0.15f, 0.58f, 0),
        new(0.13f, 0.70f, 0),
        new(0.04f, 0.78f, 0),
        new(-0.08f, 0.77f, 0),
        new(-0.15f, 0.68f, 0),
        new(-0.14f, 0.59f, 0),
    ];
    // The placeholder's meshes and materials are shared by every unit that shows it: the glyph material once per
    // owner colour, and one cylinder per spine segment, since each segment has its own length.
    private static readonly StandardMaterial3D PlinthMaterial = Marked(new() { AlbedoColor = new Color(0.14f, 0.13f, 0.15f), Roughness = 0.7f, Metallic = 0.2f });
    private static readonly CylinderMesh PlinthMesh = new() { TopRadius = 0.19f, BottomRadius = 0.22f, Height = 0.05f, RadialSegments = 20 };
    private static readonly SphereMesh DotMesh = new() { Radius = GlyphRadius * 1.15f, Height = GlyphRadius * 2.3f, RadialSegments = 16, Rings = 10 };
    private static readonly SphereMesh JointMesh = new() { Radius = GlyphRadius, Height = GlyphRadius * 2, RadialSegments = 12, Rings = 8 };
    private static readonly CylinderMesh?[] SegmentMeshes = new CylinderMesh?[Spine.Length - 1];
    private static readonly Dictionary<Color, StandardMaterial3D> GlyphMaterials = [];

    /// <summary>Generic 3D question-mark placeholder used when a unit has no dedicated .glb model.</summary>
    private static Node3D QuestionMark(Color owner)
    {
        var root = new Node3D { Name = "QuestionMark", Scale = Vector3.One * GlyphScale };
        if (!GlyphMaterials.TryGetValue(owner, out var glyph))
            GlyphMaterials[owner] = glyph = Marked(new() { AlbedoColor = owner.Lightened(0.18f), Roughness = 0.35f, Metallic = 0.25f });
        root.AddChild(new MeshInstance3D { Mesh = PlinthMesh, Position = new Vector3(0, 0.025f, 0), MaterialOverride = PlinthMaterial });
        root.AddChild(new MeshInstance3D { Mesh = DotMesh, Position = new Vector3(0, 0.16f, 0), MaterialOverride = glyph });
        for (int i = 0; i < Spine.Length; i++)
        {
            root.AddChild(new MeshInstance3D { Mesh = JointMesh, Position = Spine[i], MaterialOverride = glyph });
            if (i + 1 < Spine.Length) AddSegment(root, i, glyph);
        }
        return root;
    }

    private static StandardMaterial3D Marked(StandardMaterial3D material)
    {
        HideMarkers(material);
        return material;
    }

    private static void AddSegment(Node3D root, int index, Material material)
    {
        Vector3 a = Spine[index], b = Spine[index + 1];
        var delta = b - a;
        float length = delta.Length();
        if (length < 1e-5f) return;
        var dir = delta / length;
        // CylinderMesh extends along local +Y: rotate +Y onto dir around the Z axis (spine lies in XY).
        float angle = Mathf.Atan2(-dir.X, dir.Y);
        var mesh = SegmentMeshes[index] ??= new CylinderMesh { TopRadius = GlyphRadius, BottomRadius = GlyphRadius, Height = length, RadialSegments = 12 };
        root.AddChild(new MeshInstance3D
        {
            Mesh = mesh, Position = (a + b) * 0.5f, Rotation = new Vector3(0, 0, angle), MaterialOverride = material,
        });
    }
}
