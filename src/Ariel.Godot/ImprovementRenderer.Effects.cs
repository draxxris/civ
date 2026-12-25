using Godot;

namespace Ariel.Client;

/// <summary>
/// Moving effects a model asks for: the scene extra <c>effects</c> is a list of <c>{"kind", "at": [x, y, z], "radius",
/// "height"}</c>, in the model's authored units and turned and scaled with it. One with <c>"where": "land"</c> or
/// <c>"sea"</c> shows only there, for a resource that lies differently on each (an oil pit ashore, a slick at sea). One with
/// <c>"part"</c> (a part's name, or names with a trailing <c>*</c>) stands with that part, wherever its seat, a road or a
/// mirrored layout puts it, and is gone when the part is lost or its improvement is in disrepair; without it the effect stands
/// over the tile centre's layout. The kinds are:
/// <list type="bullet">
/// <item><c>steam</c> (a raymarched column, steam_volume.gdshader), <c>tar</c> (bubbles on a pool of tar, tar_bubbles.gdshader),
/// <c>slick</c> (oil spread over the sea, oil_slick.gdshader), <c>bubbles</c> (gas rising through the sea from <c>height</c>
/// below its surface, rising_bubbles.gdshader) and <c>stain</c> (oil soaked into the ground, oil_stain.gdshader);</item>
/// <item><c>smoke</c>, <c>dust</c>, <c>mist</c>, <c>exhaust</c>, <c>geyser</c> and <c>drift</c> (puffs, motes_puff.gdshader),
/// rising <c>height</c> from a mouth <c>radius</c> wide (these and steam are more see-through with <c>"thin"</c>, the share
/// of their thickness taken away);</item>
/// <item><c>sparks</c> (short bursts of hot streaks from an electrical fault, motes_arc.gdshader);</item>
/// <item><c>sawdust</c>, <c>splash</c> and <c>pebble</c> (thrown bits, motes_spark.gdshader);</item>
/// <item><c>drip</c> (a thick drop that swells, hangs and creeps down <c>height</c>, motes_drip.gdshader; <c>phase</c> sets
/// the taps of one part apart);</item>
/// <item><c>halo</c> (a soft glow of <c>radius</c>, with a light's <c>pattern</c>, <c>color</c> and <c>phase</c>) and
/// <c>glint</c> (a sparkle now and then; <c>"on": "part"</c> with <c>count</c> scatters them over a part's upper faces),
/// halo.gdshader;</item>
/// <item><c>ripple</c> (rings spreading on water) and <c>foam</c> (churned water), ripple.gdshader.</item>
/// </list>
/// Their shaders place everything from the time alone, so an effect costs the processor nothing between rebuilds: every
/// rebuild draws all effects of one kind as one MultiMesh.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    private enum EffectKind
    {
        Steam, Tar, Slick, Bubbles, Stain, Smoke, Dust, Mist, Exhaust, Geyser, Drift, Sparks, Sawdust, Splash, Drip, Pebble,
        Halo, Glint, Ripple, Foam,
    }

    /// <summary>One effect of a model, in the model's authored units. AtSea is where it shows: on sea tiles only, on land
    /// only, or on both when null.</summary>
    private readonly record struct Effect(EffectKind Kind, Vector3 At, float Radius, float Height, bool? AtSea)
    {
        /// <summary>The part it stands with, or -1 for the site's layout.</summary>
        public int Piece { get; init; } = -1;
        /// <summary>For a halo or a glint: its colour (an index of the light colours), the light's pattern and its phase. A
        /// drip takes the phase too.</summary>
        public int Colour { get; init; }
        public int Pattern { get; init; }
        public float Phase { get; init; }
        /// <summary>For thrown bits: the size of one in world units, 0 for its kind's own.</summary>
        public float Size { get; init; }
        /// <summary>For steam and puffs: the share of their thickness taken away, 0 for their kind's own.</summary>
        public float Thin { get; init; }
    }

    /// <summary>How a kind of effect is drawn: its shader, how many motes it takes, and the shader's settings.</summary>
    private sealed record Look(string Shader, int Motes, int Priority, params (string Name, Variant Value)[] Settings);

    /// <summary>Bubbles on a pool of tar and in a column of gas.</summary>
    private const int TarBubbles = 18, GasBubbles = 80;

    private static readonly Dictionary<EffectKind, Look> Looks = new()
    {
        [EffectKind.Smoke] = Puffs(9, new Color(0.66f, 0.65f, 0.66f, 0.78f), period: 3.2f, from: 0.75f, to: 2.4f, wind: 0.55f),
        [EffectKind.Dust] = Puffs(14, new Color(0.78f, 0.63f, 0.42f, 0.85f), period: 1.7f, from: 0.6f, to: 1.9f, wind: 0.35f, every: 3.4f, share: 0.35f, spread: 1.0f),
        [EffectKind.Mist] = Puffs(14, new Color(0.93f, 0.97f, 1.0f, 0.7f), period: 2.2f, from: 0.7f, to: 2.6f, wind: 0.6f, every: 4.2f, share: 0.5f),
        [EffectKind.Exhaust] = Puffs(8, new Color(0.4f, 0.4f, 0.42f, 0.85f), period: 1.4f, from: 0.6f, to: 1.9f, wind: 0.35f, every: 1.6f, share: 0.55f),
        [EffectKind.Geyser] = Puffs(30, new Color(0.96f, 0.97f, 0.98f, 0.9f), period: 1.5f, from: 0.55f, to: 2.0f, wind: 0.25f, every: 7.0f, share: 0.28f),
        [EffectKind.Drift] = Puffs(14, new Color(0.9f, 0.8f, 0.58f, 0.62f), period: 3.4f, from: 0.6f, to: 1.5f, wind: 3.0f, spread: 1.6f),
        [EffectKind.Sparks] = new("motes_arc", 22, DrawOrder.Mist),
        [EffectKind.Sawdust] = Bits(22, new Color(0.93f, 0.74f, 0.44f), period: 0.85f, gravity: 1.6f, size: 0.015f, outward: 1.0f, every: 2.6f, share: 0.45f),
        [EffectKind.Splash] = Bits(30, new Color(0.93f, 0.97f, 1.0f), period: 0.75f, gravity: 1.8f, size: 0.014f, outward: 1.0f),
        [EffectKind.Drip] = new("motes_drip", 1, DrawOrder.Mist, ("colour", new Color(0.9f, 0.83f, 0.66f)), ("period", 32.0f),
            ("bit_size", 0.016f)),
        [EffectKind.Pebble] = Bits(1, new Color(0.45f, 0.42f, 0.4f), period: 4.5f, gravity: 1.2f, size: 0.045f, outward: 1.0f, drop: true, roll: true),
        [EffectKind.Halo] = new("halo", 1, DrawOrder.Mist),
        [EffectKind.Glint] = new("halo", 1, DrawOrder.Mist, ("sparkle", true)),
        [EffectKind.Ripple] = new("ripple", 1, DrawOrder.Falls),
        [EffectKind.Foam] = new("ripple", 1, DrawOrder.Falls, ("churn", true)),
    };

    private static Look Puffs(int count, Color colour, float period, float from, float to, float wind, float every = 0,
        float share = 1, float spread = 0.5f) =>
        new("motes_puff", count, DrawOrder.Mist, ("colour", colour), ("period", period), ("size_from", from), ("size_to", to),
            ("wind", wind), ("burst_every", every), ("burst_share", share), ("spread", spread));

    private static Look Bits(int count, Color colour, float period, float gravity, float size, float outward, float every = 0,
        float share = 1, float glow = 0, bool drop = false, bool roll = false) =>
        new("motes_spark", count, DrawOrder.Mist, ("colour", colour), ("period", period), ("gravity", gravity), ("bit_size", size),
            ("outward", outward), ("burst_every", every), ("burst_share", share), ("glow", glow), ("drop", drop), ("roll", roll));

    /// <summary>The colours of the lights a model's rules name (<c>color</c>), and of their halos; "own" glows warm.</summary>
    private static readonly Color[] HaloColours =
    [
        new(1f, 0.72f, 0.36f), new(1f, 0.68f, 0.3f), new(1f, 0.46f, 0.12f), new(1f, 0.14f, 0.08f), new(0.3f, 0.9f, 1f), new(0.95f, 0.97f, 1f), new(0.8f, 0.35f, 1f),
    ];

    private readonly Dictionary<EffectKind, ArrayMesh> _effectMeshes = new();

    /// <summary>The effects a model's scene extras list; none when it asks for none.</summary>
    private static List<Effect> EffectsOf(GltfState state, List<string> pieceNames, List<Piece> pieces)
    {
        var effects = new List<Effect>();
        if (ExtraOf(state, "effects") is not { } listed) return effects;
        foreach (var entry in listed.AsGodotArray())
        {
            var effect = entry.AsGodotDictionary();
            float Number(string key, float or = 0) => effect.TryGetValue(key, out var v) ? v.AsSingle() : or;
            string name = effect["kind"].AsString();
            if (!Enum.TryParse<EffectKind>(name, ignoreCase: true, out var kind))
                throw new InvalidOperationException($"Unknown effect {name}");
            bool? atSea = !effect.TryGetValue("where", out var where) ? null : where.AsString() switch
            {
                "sea" => true, "land" => false, var other => throw new InvalidOperationException($"Unknown place {other}"),
            };
            var at = effect.TryGetValue("at", out var placed) ? placed.AsGodotArray() : null;
            var made = new Effect(kind, at == null ? Vector3.Zero : new Vector3(at[0].AsSingle(), at[1].AsSingle(), at[2].AsSingle()),
                Number("radius"), Number("height", Number("radius")), atSea)
            {
                Colour = effect.TryGetValue("color", out var colour) ? Math.Max(0, Array.IndexOf(LightColours, colour.AsString())) : 0,
                Pattern = effect.TryGetValue("pattern", out var pattern) ? Math.Max(0, Array.IndexOf(Lights, pattern.AsString()) + 1) : 0,
                Phase = Number("phase"),
                Size = Number("size"),
                Thin = Number("thin"),
            };
            string? part = effect.TryGetValue("on", out var on) ? on.AsString() : effect.TryGetValue("part", out var named) ? named.AsString() : null;
            if (part == null)
            {
                effects.Add(made);
                continue;
            }
            var matching = Enumerable.Range(0, pieceNames.Count).Where(i => Names(part, pieceNames[i])).ToArray();
            if (matching.Length == 0) throw new InvalidOperationException($"Effect {name} names no part {part}");
            if (effect.ContainsKey("on"))
            {
                int count = (int)Number("count", 4);
                var spots = Spots(matching.Select(i => pieces[i]).ToArray(), effect.TryGetValue("material", out var m) ? m.AsString() : null, count);
                for (int k = 0; k < spots.Count; k++)
                    effects.Add(made with { At = spots[k].At, Piece = matching[spots[k].Of], Phase = k / (float)count });
            }
            else
                foreach (int i in matching) effects.Add(made with { Piece = i });
        }
        return effects;
    }

    /// <summary>Places spread over the upper faces of parts, in the model's space, each with the part it is on.</summary>
    private static List<(Vector3 At, int Of)> Spots(Piece[] pieces, string? material, int count)
    {
        var found = new List<(Vector3 At, int Of)>();
        for (int i = 0; i < pieces.Length; i++)
            for (int s = 0; s < pieces[i].Mesh.GetSurfaceCount(); s++)
            {
                if (material != null && pieces[i].Mesh.SurfaceGetMaterial(s)?.ResourceName.Contains(material, StringComparison.OrdinalIgnoreCase) != true)
                    continue;
                var arrays = pieces[i].Mesh.SurfaceGetArrays(s);
                var normals = arrays[(int)Mesh.ArrayType.Normal].AsVector3Array();
                var points = arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array();
                for (int v = 0; v < points.Length; v++)
                    if (normals.Length == points.Length && (pieces[i].Basis * normals[v]).Dot(new Vector3(0, 0.8f, 0.6f)) > 0.5f)
                        found.Add((InModel(pieces[i], points[v]), i));
            }
        if (found.Count == 0) return found;
        // The highest first, then each as far from those taken as can be, among the upper ones.
        float top = found.Max(p => p.At.Y), low = found.Min(p => p.At.Y);
        var upper = found.Where(p => p.At.Y > low + (top - low) * 0.4f).ToList();
        var taken = new List<(Vector3 At, int Of)> { upper.MaxBy(p => p.At.Y) };
        while (taken.Count < count) taken.Add(upper.MaxBy(p => taken.Min(t => p.At.DistanceSquaredTo(t.At))));
        return taken;
    }

    private void AddEffects(IReadOnlyList<ImprovementSite> sites, List<Placement> placements)
    {
        var batches = new Dictionary<EffectKind, List<(Transform3D At, Color Custom, Color Tint)>>();
        void Add(in Effect effect, Vector3 at, float scale, float fog, float seed)
        {
            if (!batches.TryGetValue(effect.Kind, out var list)) batches[effect.Kind] = list = new();
            // The steam's box is 1 wide before it is scaled; the others' unit shapes are 1 in radius.
            float across = effect.Radius * scale * (effect.Kind == EffectKind.Steam ? 2 : 1);
            var basis = Basis.FromScale(new Vector3(across, effect.Height * scale, across));
            var fall = Vector2.Zero;
            if (effect.Kind == EffectKind.Stain)
            {
                // Sheared along the slope under it, which the shader spreads it down.
                var up = NormalAt(at.X, at.Z);
                fall = new Vector2(up.X, up.Z) / up.Y;
                basis = new Basis(new Vector3(across, -fall.X * across, 0), Vector3.Up, new Vector3(0, -fall.Y * across, across));
                at.Y += Lift;
            }
            var colour = HaloColours[effect.Colour];
            colour.A = effect.Pattern + Mathf.PosMod(effect.Phase, 0.999f);
            // Only a stain spreads down a slope; in that place steam and puffs take their thinning, thrown bits their size.
            bool airy = effect.Kind is EffectKind.Steam or EffectKind.Smoke or EffectKind.Dust or EffectKind.Mist
                or EffectKind.Exhaust or EffectKind.Geyser or EffectKind.Drift;
            var custom = effect.Kind == EffectKind.Stain ? new Color(fog, seed, fall.X, fall.Y)
                : new Color(fog, seed, airy ? effect.Thin : effect.Size, effect.Kind == EffectKind.Drip ? effect.Phase : 0);
            list.Add((new Transform3D(basis, at), custom, colour));
        }

        foreach (var site in sites)
        {
            if (ModelOf(site.Id) is not { Effects.Length: > 0 } model) continue;
            var turn = new Basis(Vector3.Up, site.Yaw);
            for (int i = 0; i < model.Effects.Length; i++)
            {
                var effect = model.Effects[i];
                if (effect.Piece >= 0 || (effect.AtSea is { } sea && sea != IsAtSea(site)) || site.Stance.Without.Contains(effect.Kind.ToString())) continue;
                var at = site.Centre + turn * (effect.At * site.Scale);
                at.Y = ground(at.X, at.Z) + effect.At.Y * site.Scale;
                Add(effect, at, site.Scale, site.Fog, Seed(site.Centre, i) % 1000 / 1000f);
            }
        }
        foreach (var placement in placements)
        {
            var model = _models[placement.Id]!;
            if (placement.Lost || placement.Decayed || model.Effects.Length == 0) continue;
            var piece = model.Pieces[placement.Piece];
            var seat = Seat(piece, placement);
            float scale = seat.Basis.Scale.Abs().X;
            for (int i = 0; i < model.Effects.Length; i++)
            {
                var effect = model.Effects[i];
                if (effect.Piece != placement.Piece || (effect.AtSea is { } sea && sea != ground(seat.Origin.X, seat.Origin.Z) <= SeaLevel)
                    || placement.Without?.Contains(effect.Kind.ToString()) == true) continue;
                var at = seat * (piece.Basis.Inverse() * (effect.At - piece.Offset));
                // The drips of one part share its seed, so that their phases keep them taking turns.
                uint seed = effect.Kind == EffectKind.Drip ? Seed(seat.Origin, 0) : Seed(at, i);
                Add(effect, at, scale, placement.Fog, seed % 1000 / 1000f);
            }
        }
        foreach (var (kind, list) in batches)
        {
            bool tinted = kind is EffectKind.Halo or EffectKind.Glint;
            var multi = new MultiMesh
            {
                TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseCustomData = true, UseColors = tinted,
                Mesh = EffectMesh(kind), InstanceCount = list.Count,
            };
            for (int i = 0; i < list.Count; i++)
            {
                multi.SetInstanceTransform(i, list[i].At);
                multi.SetInstanceCustomData(i, list[i].Custom);
                if (tinted) multi.SetInstanceColor(i, list[i].Tint);
            }
            foreach (float offset in copies)
                AddChild(new MultiMeshInstance3D
                {
                    Multimesh = multi, Position = new Vector3(offset, 0, 0), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
                });
        }
    }

    private ArrayMesh EffectMesh(EffectKind kind)
    {
        if (_effectMeshes.TryGetValue(kind, out var mesh)) return mesh;
        var around = new Aabb(new Vector3(-6, -3, -6), new Vector3(12, 6, 12));
        mesh = kind switch
        {
            EffectKind.Steam => UnitBox(),
            EffectKind.Slick or EffectKind.Stain or EffectKind.Ripple or EffectKind.Foam => UnitSquare(),
            EffectKind.Tar => Motes(TarBubbles, Dome(), new Aabb(new Vector3(-1.4f, -0.2f, -1.4f), new Vector3(2.8f, 1.2f, 2.8f))),
            EffectKind.Bubbles => Motes(GasBubbles, Quad(), new Aabb(new Vector3(-1.2f, -1.1f, -1.2f), new Vector3(2.4f, 1.3f, 2.4f))),
            _ => Motes(Looks[kind].Motes, Quad(), around, numbered: kind is not (EffectKind.Halo or EffectKind.Glint)),
        };
        mesh.SurfaceSetMaterial(0, EffectMaterial(kind));
        return _effectMeshes[kind] = mesh;
    }

    private ShaderMaterial EffectMaterial(EffectKind kind)
    {
        if (Looks.TryGetValue(kind, out var look))
        {
            var made = new ShaderMaterial { Shader = GD.Load<Shader>($"res://shaders/{look.Shader}.gdshader"), RenderPriority = look.Priority };
            foreach (var (name, value) in look.Settings) made.SetShaderParameter(name, value);
            return made;
        }
        string shader = kind switch
        {
            EffectKind.Steam => "steam_volume", EffectKind.Tar => "tar_bubbles", EffectKind.Slick => "oil_slick",
            EffectKind.Bubbles => "rising_bubbles", EffectKind.Stain => "oil_stain",
            _ => throw new ArgumentOutOfRangeException(nameof(kind)),
        };
        var material = new ShaderMaterial { Shader = GD.Load<Shader>($"res://shaders/{shader}.gdshader") };
        // The gas, the slick and the steam blend over the water; the tar is solid.
        if (kind is EffectKind.Bubbles or EffectKind.Slick) material.RenderPriority = DrawOrder.Falls;
        if (kind == EffectKind.Steam) material.RenderPriority = DrawOrder.Mist;
        if (kind is EffectKind.Steam or EffectKind.Slick or EffectKind.Stain) material.SetShaderParameter("cloud_noise", cloudNoise);
        if (kind is EffectKind.Steam or EffectKind.Tar) material.SetShaderParameter("sun_direction", MapRenderer.SunToward);
        return material;
    }

    /// <summary>A flat square from -1 to 1, facing up.</summary>
    private static ArrayMesh UnitSquare()
    {
        using var tool = new SurfaceTool();
        using var plane = new PlaneMesh { Size = Vector2.One * 2 };
        tool.AppendFrom(plane, 0, Transform3D.Identity);
        return tool.Commit();
    }

    /// <summary>A box from -0.5 to 0.5 across and 0 to 1 up, only its outside drawn.</summary>
    private static ArrayMesh UnitBox()
    {
        using var tool = new SurfaceTool();
        using var box = new BoxMesh { Size = Vector3.One };
        tool.AppendFrom(box, 0, new Transform3D(Basis.Identity, new Vector3(0, 0.5f, 0)));
        return tool.Commit();
    }

    /// <summary>One mote's shape: its points, its corners (UV), and its triangles.</summary>
    private readonly record struct MoteShape(Vector3[] Points, Vector2[] Corners, int[] Triangles);

    /// <summary>A quad whose four points all lie at the origin; the shader spreads them by their corners (-1..1).</summary>
    private static MoteShape Quad() =>
        new(new Vector3[4], [new(-1, -1), new(1, -1), new(-1, 1), new(1, 1)], [0, 1, 2, 2, 1, 3]);

    /// <summary>The upper half of a unit sphere.</summary>
    private static MoteShape Dome()
    {
        const int Sides = 20, Rings = 8;
        var points = new List<Vector3> { Vector3.Up };
        var triangles = new List<int>();
        for (int ring = 1; ring <= Rings; ring++)
            for (int side = 0; side < Sides; side++)
            {
                float down = ring * Mathf.Pi / 2 / Rings, turn = side * Mathf.Tau / Sides;
                points.Add(new Vector3(Mathf.Sin(down) * Mathf.Cos(turn), Mathf.Cos(down), Mathf.Sin(down) * Mathf.Sin(turn)));
                int next = (side + 1) % Sides, at = 1 + (ring - 1) * Sides;
                if (ring == 1) triangles.AddRange([0, at + side, at + next]);
                else triangles.AddRange([at + side - Sides, at + side, at + next, at + side - Sides, at + next, at + next - Sides]);
            }
        return new MoteShape(points.ToArray(), new Vector2[points.Count], triangles.ToArray());
    }

    /// <summary>Many copies of one shape in one mesh, all at the origin, that their shader puts in place: UV2 is a mote's
    /// phase and direction and the colour four random numbers, all the same over one mote; the normals are the points'
    /// own directions. The phases are evenly spaced, so as many are out at any time.</summary>
    private static ArrayMesh Motes(int count, MoteShape shape, Aabb bounds, bool numbered = true)
    {
        var random = new Random(count);
        int size = shape.Points.Length;
        var motion = new Vector2[count * size];
        var colours = new Color[count * size];
        var indices = new List<int>(count * shape.Triangles.Length);
        for (int i = 0; i < count; i++)
        {
            var move = new Vector2(i / (float)count, random.NextSingle());
            var colour = new Color(random.NextSingle(), random.NextSingle(), random.NextSingle(), random.NextSingle());
            Array.Fill(motion, move, i * size, size);
            Array.Fill(colours, colour, i * size, size);
            foreach (int corner in shape.Triangles) indices.Add(i * size + corner);
        }
        T[] Repeat<T>(T[] one) => Enumerable.Repeat(one, count).SelectMany(all => all).ToArray();
        var arrays = new Godot.Collections.Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = Repeat(shape.Points);
        arrays[(int)Mesh.ArrayType.Normal] = Repeat(shape.Points.Select(p => p == Vector3.Zero ? Vector3.Up : p.Normalized()).ToArray());
        arrays[(int)Mesh.ArrayType.TexUV] = Repeat(shape.Corners);
        arrays[(int)Mesh.ArrayType.TexUV2] = motion;
        // Left out where the instance's colour is the light's own: a vertex colour would multiply it.
        if (numbered) arrays[(int)Mesh.ArrayType.Color] = colours;
        arrays[(int)Mesh.ArrayType.Index] = indices.ToArray();
        var mesh = new ArrayMesh { CustomAabb = bounds };
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        return mesh;
    }
}
