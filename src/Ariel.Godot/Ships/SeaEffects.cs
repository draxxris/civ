using Godot;

namespace Ariel.Client;

/// <summary>
/// What ships throw up: muzzle flashes, gun smoke, shells, splashes, foam, bubbles and wakes. Everything lives in fixed
/// pools drawn as one MultiMesh each and moved on the processor, so it renders wherever meshes do (no GPU particles),
/// outlives the ship that made it, and allocates nothing while it runs. It also keeps the clock ships bob by.
/// </summary>
internal sealed partial class SeaEffects : Node3D
{
    private struct Particle
    {
        public Vector3 At, Velocity;
        public Color Colour;
        public float Age, Life, From, To, Drag, Gravity, Seed, Shape;
    }

    private sealed class Pool
    {
        private readonly Particle[] _live;
        private readonly MultiMesh _mesh;
        private readonly bool _streak;
        private int _count;

        public Pool(Node3D parent, int capacity, string shader, int priority, bool streak = false)
        {
            _live = new Particle[capacity];
            _streak = streak;
            var material = new ShaderMaterial { Shader = GD.Load<Shader>($"res://shaders/{shader}.gdshader"), RenderPriority = priority };
            var quad = new QuadMesh { Size = Vector2.One * 2, Material = material };
            _mesh = new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true, UseCustomData = true,
                Mesh = quad, InstanceCount = capacity, VisibleInstanceCount = 0,
            };
            parent.AddChild(new MultiMeshInstance3D
            {
                Multimesh = _mesh, CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                CustomAabb = new Aabb(new Vector3(-10000, -100, -10000), new Vector3(20000, 200, 20000)),
            });
        }

        public void Add(in Particle particle)
        {
            if (_count < _live.Length) _live[_count++] = particle;
        }

        public void Update(float delta)
        {
            if (_count == 0 && _mesh.VisibleInstanceCount == 0) return;
            int shown = 0;
            for (int i = 0; i < _count; i++)
            {
                ref var p = ref _live[i];
                p.Age += delta;
                if (p.Age >= p.Life) { p = _live[--_count]; i--; continue; }
                if (p.Age < 0) continue; // Not yet: a delayed one waits its turn.
                p.Velocity.Y -= p.Gravity * delta;
                p.Velocity *= Mathf.Max(0, 1 - p.Drag * delta);
                p.At += p.Velocity * delta;
                float age = p.Age / p.Life;
                float size = Mathf.Lerp(p.From, p.To, 1 - (1 - age) * (1 - age));
                var basis = Basis.Identity.Scaled(Vector3.One * size);
                // A streak carries its direction of travel as the X column, for the shader to stretch it along.
                if (_streak) basis = new Basis(p.Velocity.Normalized() * p.Shape, Vector3.Up * size, Vector3.Back * size);
                _mesh.SetInstanceTransform(shown, new Transform3D(basis, p.At));
                _mesh.SetInstanceColor(shown, p.Colour);
                _mesh.SetInstanceCustomData(shown, new Color(p.Seed, age, p.Shape, 0));
                shown++;
            }
            _mesh.VisibleInstanceCount = shown;
        }
    }

    private readonly Random _random = new(5);
    private readonly Pool _smoke, _spray, _flash, _foam, _shells, _arrows, _rails;
    private readonly List<ShipWake> _wakes = new();
    private ShaderMaterial? _wakeMaterial;

    public SeaEffects()
    {
        Name = "SeaEffects";
        // After the ships have moved, so the foam along their hulls does not trail them by a frame.
        ProcessPriority = 1;
        _foam = new Pool(this, 384, "sea_foam", DrawOrder.Falls);
        _smoke = new Pool(this, 1024, "sea_puff", DrawOrder.Mist);
        _spray = new Pool(this, 512, "sea_puff", DrawOrder.Mist);
        _shells = new Pool(this, 64, "sea_shell", DrawOrder.Mist, streak: true);
        _arrows = new Pool(this, 128, "sea_arrow", DrawOrder.Mist, streak: true);
        _rails = new Pool(this, 128, "sea_rail", DrawOrder.Mist, streak: true);
        _flash = new Pool(this, 128, "sea_flash", DrawOrder.Mist);
    }

    /// <summary>Seconds since the map appeared, at the engine's pace (so captures at a fixed frame rate repeat).</summary>
    public float Clock { get; private set; }

    /// <summary>The height ships float at under an actor's feet, below its anchor.</summary>
    public const float WaterBelowAnchor = 0.015f;
    /// <summary>How far above the water foam lies, to be seen over it.</summary>
    public const float FoamLift = 0.012f;

    public float Range(float from, float to) => from + (float)_random.NextDouble() * (to - from);

    /// <summary>A random level offset within a circle.</summary>
    public Vector3 Disc(float radius)
    {
        float angle = Range(0, Mathf.Tau), r = radius * Mathf.Sqrt(Range(0, 1));
        return new Vector3(Mathf.Cos(angle) * r, 0, Mathf.Sin(angle) * r);
    }

    private Particle New(Vector3 at, Vector3 velocity, float from, float to, float life, Color colour, float delay) => new()
    {
        At = at, Velocity = velocity, From = from, To = to, Life = life, Colour = colour, Age = -delay, Seed = Range(0, 1),
    };

    public void Puff(Vector3 at, Vector3 velocity, float from, float to, float life, Color colour, float delay)
    {
        var p = New(at, velocity, from, to, life, colour, delay);
        p.Drag = 0.9f;
        p.Gravity = -0.05f;
        _smoke.Add(p);
    }

    /// <summary>The thick white cloud of a black-powder gun, rolling out from its port.</summary>
    public void GunSmoke(Vector3 at, Vector3 outward, float delay)
    {
        for (int i = 0; i < 7; i++)
        {
            float shade = Range(0.86f, 1f);
            var p = New(at, outward * Range(0.2f, 1.5f) + Disc(0.2f) + Vector3.Up * Range(-0.02f, 0.2f), 0.035f,
                Range(0.09f, 0.21f), Range(1.4f, 2.8f), new Color(shade, shade, shade * 0.97f, 0.9f), delay + 0.012f * i);
            p.Drag = 2.6f;
            p.Gravity = -0.04f;
            _smoke.Add(p);
        }
    }

    public void Flash(Vector3 at, Vector3 outward, float size, float delay)
    {
        _flash.Add(New(at, Vector3.Zero, size * 0.7f, size, 0.11f, new Color(1f, 0.72f, 0.3f), delay));
        _flash.Add(New(at + outward * size * 0.7f, outward * 0.4f, size * 0.4f, size * 0.65f, 0.08f, new Color(1f, 0.5f, 0.15f), delay));
    }

    /// <summary>How hard a shell in flight falls, which sets how high it arcs.</summary>
    private const float ShellGravity = 3.5f;

    /// <summary>A shell that arcs from <paramref name="from"/> onto <paramref name="to"/> in <paramref name="seconds"/>.</summary>
    public void Shell(Vector3 from, Vector3 to, float seconds, float delay)
    {
        var velocity = (to - from) / seconds + Vector3.Up * (ShellGravity * seconds / 2);
        var p = New(from, velocity, 0.022f, 0.022f, seconds, new Color(1f, 0.82f, 0.45f), delay);
        p.Gravity = ShellGravity;
        p.Shape = 0.16f; // The streak's length.
        _shells.Add(p);
    }

    /// <summary>An arrow loosed high from <paramref name="from"/> to fall on <paramref name="to"/>.</summary>
    public void Arrow(Vector3 from, Vector3 to, float seconds, float delay, float halfLength = 0.085f)
    {
        const float Gravity = 6f;
        var velocity = (to - from) / seconds + Vector3.Up * (Gravity * seconds / 2);
        var p = New(from, velocity, 0.012f, 0.012f, seconds, new Color(0.13f, 0.08f, 0.04f), delay);
        p.Gravity = Gravity;
        p.Shape = halfLength;
        _arrows.Add(p);
    }

    /// <summary>The smoke a missile leaves behind it, flying from <paramref name="from"/> to <paramref name="to"/> as
    /// <see cref="Shell"/> does.</summary>
    public void Trail(Vector3 from, Vector3 to, float seconds, float delay)
    {
        const int Puffs = 12;
        for (int i = 0; i < Puffs; i++)
        {
            float f = (float)i / Puffs;
            var at = from.Lerp(to, f) + Vector3.Up * (ShellGravity * seconds * seconds / 2 * f * (1 - f));
            Puff(at, Disc(0.02f), 0.018f, Range(0.045f, 0.065f), 0.55f, new Color(0.86f, 0.85f, 0.83f, 0.8f), delay + f * seconds);
        }
    }

    /// <summary>A bright streak flying flat from <paramref name="from"/> to <paramref name="to"/>.</summary>
    public void Tracer(Vector3 from, Vector3 to, float seconds, float delay)
    {
        var p = New(from, (to - from) / seconds, 0.014f, 0.014f, seconds, new Color(1f, 0.7f, 0.2f), delay);
        p.Shape = 0.11f; // The streak's length.
        _rails.Add(p);
    }

    /// <summary>A bomb let go at <paramref name="from"/> that falls on <paramref name="to"/>.</summary>
    public void Bomb(Vector3 from, Vector3 to, float seconds, float delay)
    {
        float gravity = Mathf.Max(0, 2 * (from.Y - to.Y)) / (seconds * seconds);
        var velocity = (to - from) / seconds + Vector3.Up * (gravity * seconds / 2);
        var p = New(from, velocity, 0.026f, 0.026f, seconds, new Color(0.16f, 0.17f, 0.15f), delay);
        p.Gravity = gravity;
        p.Shape = 0.06f;
        _shells.Add(p);
    }

    /// <summary>A shot bursting in the air: a flash and a knot of dark smoke. <paramref name="scale"/> is 1 for a shell.</summary>
    public void Burst(Vector3 at, float scale, float delay)
    {
        Flash(at, Vector3.Up, 0.19f * scale, delay);
        for (int i = 0; i < 5; i++)
        {
            float shade = Range(0.2f, 0.42f);
            Puff(at + Disc(0.05f * scale), Disc(0.22f * scale) + Vector3.Up * Range(-0.08f, 0.18f), 0.04f * scale,
                Range(0.08f, 0.13f) * scale, Range(0.6f, 1f), new Color(shade, shade, shade, 0.85f), delay);
        }
    }

    /// <summary>A shot striking a unit or the ground beside it: a flash and thrown earth.</summary>
    public void Impact(Vector3 at, float scale, float delay)
    {
        Flash(at, Vector3.Up, 0.13f * scale, delay);
        for (int i = 0; i < 4; i++)
            Puff(at + Disc(0.04f * scale), Disc(0.25f * scale) + Vector3.Up * Range(0.05f, 0.3f), 0.03f * scale,
                Range(0.07f, 0.12f) * scale, Range(0.45f, 0.8f), new Color(0.44f, 0.35f, 0.24f, 0.85f), delay);
    }

    /// <summary>The glow gathering at a rail gun's mouth.</summary>
    public void Charge(Vector3 at, float seconds, float delay)
    {
        var p = New(at, Vector3.Zero, 0.015f, 0.13f, seconds, new Color(0.3f, 0.65f, 1f), delay);
        p.Shape = 1; // A round blue-white glow rather than a powder flash (shaders/sea_flash.gdshader).
        _flash.Add(p);
    }

    /// <summary>A rail gun's rod, flying flat and very fast, and the streak it leaves hanging behind it.</summary>
    public void Rod(Vector3 from, Vector3 to, float seconds, float delay)
    {
        var way = to - from;
        var rod = New(from, way / seconds, 0.022f, 0.022f, seconds, new Color(0.75f, 0.92f, 1f), delay);
        rod.Shape = 0.22f;
        _rails.Add(rod);
        var trail = New(from + way / 2, way.Normalized() * 0.001f, 0.014f, 0.004f, 0.3f, new Color(0.25f, 0.55f, 1f), delay + seconds * 0.5f);
        trail.Shape = way.Length() / 2;
        _rails.Add(trail);
    }

    /// <summary>The burst where a rod strikes.</summary>
    public void Spark(Vector3 at, float size, float delay)
    {
        var p = New(at, Vector3.Zero, size * 0.5f, size, 0.18f, new Color(0.4f, 0.75f, 1f), delay);
        p.Shape = 1;
        _flash.Add(p);
    }

    /// <summary>A shot striking the sea: a white column that falls back, and a ring spreading from it.</summary>
    public void Splash(Vector3 at, float scale, float delay)
    {
        for (int i = 0; i < 9; i++)
        {
            float shade = Range(0.9f, 1f);
            var p = New(at + Disc(0.04f * scale), Disc(0.22f * scale) + Vector3.Up * Range(0.5f, 1.65f) * scale,
                0.04f * scale, Range(0.08f, 0.14f) * scale, Range(0.55f, 0.85f), new Color(shade * 0.95f, shade, 1f, 0.95f), delay);
            p.Gravity = 2.8f * scale;
            _spray.Add(p);
        }
        Foam(at, 0.08f * scale, 0.42f * scale, 1.1f, 0.6f, delay, ring: true);
    }

    /// <summary>A patch of white water lying on the surface, or a spreading ring.</summary>
    public void Foam(Vector3 at, float from, float to, float life, float alpha, float delay, bool ring = false)
    {
        at.Y = Surface(at);
        var p = New(at, Vector3.Zero, from, to, life, new Color(0.94f, 0.98f, 1f, alpha), delay);
        p.Shape = ring ? 1 : 0;
        _foam.Add(p);
    }

    /// <summary>A bubble welling up and bursting on the surface.</summary>
    public void Bubble(Vector3 at, float delay = 0)
    {
        at.Y = Surface(at);
        _spray.Add(New(at, Vector3.Up * Range(0.04f, 0.12f), 0.012f, Range(0.022f, 0.05f), Range(0.25f, 0.6f),
            new Color(0.95f, 0.99f, 1f, 0.95f), delay));
        if (_random.Next(3) == 0) Foam(at, 0.02f, 0.1f, 0.8f, 0.8f, delay + 0.3f, ring: true);
    }

    /// <summary>The water's height at a point: the surface the map seats things on.</summary>
    public Func<float, float, float>? Water { get; init; }

    private float Surface(Vector3 at) => (Water?.Invoke(at.X, at.Z) ?? at.Y - WaterBelowAnchor) + FoamLift;

    public ShipWake StartWake(ShipWaterline hull)
    {
        _wakeMaterial ??= new ShaderMaterial { Shader = GD.Load<Shader>("res://shaders/wake.gdshader"), RenderPriority = DrawOrder.Falls };
        var wake = new ShipWake(hull, _wakeMaterial, Surface);
        _wakes.Add(wake);
        AddChild(wake);
        return wake;
    }

    public override void _Process(double delta)
    {
        float dt = (float)delta;
        Clock += dt;
        _smoke.Update(dt);
        _spray.Update(dt);
        _flash.Update(dt);
        _foam.Update(dt);
        _shells.Update(dt);
        _arrows.Update(dt);
        _rails.Update(dt);
        for (int i = _wakes.Count - 1; i >= 0; i--)
            if (!_wakes[i].Redraw(Clock))
            {
                _wakes[i].QueueFree();
                _wakes.RemoveAt(i);
            }
    }
}
