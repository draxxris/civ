using Godot;

namespace Ariel.Client;

/// <summary>
/// Idle movement and light, declared by a model in its scene extra <c>anim</c>: a list of rules, each naming the part (or
/// parts, with a trailing <c>*</c>) it applies to, or a node below a part (<c>turret_*/barrel_*</c>), and picking some of its triangles, which it then makes move (<c>move</c>)
/// or shine (<c>light</c>). A rule without a filter takes the whole part. All positions are in the model's authored space.
/// <list type="bullet">
/// <item>Filters: <c>kind</c> (surface kinds of tools/art/improvements_blender/surface.py), <c>material</c> (part of a glTF
/// material's name), <c>rgb</c> (vertex colour, [r, g, b, tolerance]), <c>box</c> ([x0, y0, z0, x1, y1, z1]) and <c>cyl</c>
/// ([x, y, z, ax, ay, az, from, to, radius], a slice of a cylinder round a line). <c>box</c> and <c>cyl</c> take each
/// connected piece of the filtered triangles that lies in them (a box by its middle, a cylinder by all its corners), or,
/// with <c>"loose": false</c>, the single vertices inside.</item>
/// <item><c>move</c>: <c>spin</c> and <c>gust</c> (turning about <c>axis</c> at <c>speed</c> turns a second), <c>sway</c>
/// (to and fro by <c>amp</c> radians), <c>turn</c> (now and then to somewhere within <c>amp</c> radians either side, and
/// stays there; <c>speed</c> moves a second) and <c>aim</c> (the same between <c>low</c> and <c>amp</c>, <c>low</c> at most
/// 0.4 either way and 0 unless given: a barrel lifting), <c>flick</c> (a quick twitch now and then), <c>bob</c> (along <c>axis</c> by
/// <c>amp</c>), <c>wave</c> and <c>billow</c> (cloth), <c>float</c> (<c>axis</c> = heave, tilt and yaw), <c>stretch</c>
/// (netting and line in water: points shift to and fro along <c>axis</c> by up to <c>amp</c> in a wave running along that
/// same direction, so the material gathers in places and draws out in others, what lies together moves together and
/// nothing comes apart; its <c>ramp</c> holds still an end tied to something that does not stretch). <c>pivot</c> is a
/// point, or <c>"self"</c> (each piece's own middle) or <c>"base"</c> (the middle of its foot). <c>ramp</c>
/// ([dx, dy, dz, from, to]) lets the movement grow from nothing to full along a direction. A vertex takes at most two
/// moves; the second rule that names it carries the first (a sail on a rocking boat).</item>
/// <item><c>light</c>: <c>window</c>, <c>fire</c>, <c>blink</c>, <c>pulse</c>, <c>chase</c> or <c>band</c>, in <c>color</c>
/// (<c>own</c>, <c>warm</c>, <c>fire</c>, <c>red</c>, <c>cyan</c>, <c>white</c>, <c>violet</c>), <c>phase</c> setting it
/// apart from others, and <c>halo</c> a soft glow of that radius round each piece.</item>
/// </list>
/// The rules are written into the part's vertices once, on load: CUSTOM0 and CUSTOM1 hold the first move (pivot and code;
/// axis and speed), CUSTOM2 and CUSTOM3 the second, UV2 the move's weight and the light. The shaders (motion.gdshaderinc)
/// move everything from TIME, with a phase of each instance's own, so nothing costs the processor between rebuilds.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    private static readonly string[] Moves = ["spin", "gust", "sway", "flick", "bob", "wave", "billow", "float", "turn", "aim", "stretch"];
    private static readonly string[] Lights = ["window", "fire", "blink", "pulse", "chase", "band"];
    private static readonly string[] LightColours = ["own", "warm", "fire", "red", "cyan", "white", "violet"];
    /// <summary>The first move's and light's codes in the vertex data: a mesh without the data reads as zero or one.</summary>
    private const int MoveCode = 10, LightCode = 100;

    private sealed record Rule(string Part, int Move, int Light, Vector3 Axis, float Amp, float Speed, Vector3? Pivot, string PivotOf,
        int[] Kinds, string? Material, float[]? Rgb, float[]? Box, float[]? Cyl, bool Loose, float[]? Ramp, int Colour, float Phase, float Halo, float Low);

    /// <summary>The data one vertex takes to the shaders.</summary>
    private struct VertexMotion
    {
        public Vector4 Pivot1, Axis1, Pivot2, Axis2;
        public Vector2 Extra;
    }

    private readonly Dictionary<Material, ShaderMaterial> _motionMaterials = new();

    private static List<Rule> RulesOf(GltfState state)
    {
        var rules = new List<Rule>();
        if (ExtraOf(state, "anim") is not { } listed) return rules;
        foreach (var entry in listed.AsGodotArray())
        {
            var rule = entry.AsGodotDictionary();
            float Number(string key, float or) => rule.TryGetValue(key, out var v) ? v.AsSingle() : or;
            string Text(string key, string or) => rule.TryGetValue(key, out var v) ? v.AsString() : or;
            float[]? Numbers(string key) => rule.TryGetValue(key, out var v) ? v.AsGodotArray().Select(n => n.AsSingle()).ToArray() : null;
            int Code(string[] names, string key, string name) => Array.IndexOf(names, name) is >= 0 and var i ? i
                : throw new InvalidOperationException($"Unknown {key} {name}");
            var axis = Numbers("axis") is { } a ? new Vector3(a[0], a[1], a[2]) : Vector3.Up;
            Vector3? pivot = null;
            string pivotOf = "self";
            if (rule.TryGetValue("pivot", out var p))
            {
                if (p.VariantType == Variant.Type.String) pivotOf = p.AsString();
                else if (p.AsGodotArray() is var at) pivot = new Vector3(at[0].AsSingle(), at[1].AsSingle(), at[2].AsSingle());
            }
            rules.Add(new Rule(rule["part"].AsString(),
                rule.ContainsKey("move") ? MoveCode + 1 + Code(Moves, "move", Text("move", "")) : 0,
                rule.ContainsKey("light") ? 1 + Code(Lights, "light", Text("light", "")) : 0,
                axis, Number("amp", 0), Number("speed", 1), pivot, pivotOf,
                Numbers("kind")?.Select(k => (int)k).ToArray() ?? [], rule.ContainsKey("material") ? Text("material", "") : null,
                Numbers("rgb"), Numbers("box"), Numbers("cyl"), !rule.TryGetValue("loose", out var loose) || loose.AsBool(),
                Numbers("ramp"), Code(LightColours, "color", Text("color", "own")), Number("phase", 0), Number("halo", 0), Number("low", 0)));
        }
        return rules;
    }

    /// <summary>Whether a move code turns about its axis (spin, gust, sway, flick, turn, aim) rather than shifting.</summary>
    private static bool Turns(float code) => code - MoveCode - 1 is (>= 0 and <= 3) or (>= 8 and <= 9);

    /// <summary>The top-level part a rule's part names: what comes before a node below it.</summary>
    private static string PartOf(string rule) => rule.Split('/', 2)[0];

    private static bool Names(string rule, string part) =>
        rule.EndsWith('*') ? part.StartsWith(rule[..^1], StringComparison.Ordinal) : part == rule;

    /// <summary>Write the rules that name this part into its vertices and give it materials that move them. Glows asked
    /// for by a rule's <c>halo</c> are added to <paramref name="effects"/>.</summary>
    private Piece Animated(string name, Piece piece, List<string> nodes, List<Rule> rules, List<Effect> effects, int index, bool ownMaterials)
    {
        var named = rules.Where(rule => Names(PartOf(rule.Part), name)).ToArray();
        if (named.Length == 0) return piece;
        var mesh = piece.Mesh;
        var surfaces = Enumerable.Range(0, mesh.GetSurfaceCount()).Select(s => mesh.SurfaceGetArrays(s)).ToArray();
        var materials = Enumerable.Range(0, mesh.GetSurfaceCount()).Select(s => mesh.SurfaceGetMaterial(s)).ToArray();
        var data = surfaces.Select(arrays => new VertexMotion[arrays[(int)Mesh.ArrayType.Vertex].AsVector3Array().Length]).ToArray();
        var touched = new bool[surfaces.Length];
        var toPart = piece.Basis.Inverse();
        foreach (var rule in named)
        {
            var groups = Select(rule, piece, surfaces, materials, nodes);
            if (groups.Count == 0) GD.PushWarning($"Animation rule for {rule.Part} picks nothing of {name}");
            foreach (var group in groups)
            {
                var low = Vector3.Inf;
                var high = -Vector3.Inf;
                foreach (var (s, v) in group)
                {
                    var at = InModel(piece, surfaces[s][(int)Mesh.ArrayType.Vertex].AsVector3Array()[v]);
                    low = low.Min(at);
                    high = high.Max(at);
                }
                var middle = (low + high) / 2;
                var pivot = rule.Pivot ?? (rule.PivotOf == "base" ? new Vector3(middle.X, low.Y, middle.Z) : middle);
                if (rule.Halo > 0)
                    effects.Add(new Effect(EffectKind.Halo, middle, rule.Halo, rule.Halo, null)
                    {
                        Piece = index, Colour = rule.Colour, Pattern = rule.Light, Phase = rule.Phase,
                    });
                var local = toPart * (pivot - piece.Offset);
                // A turn keeps a unit axis and its angle apart; a shift is the axis as long as it goes.
                var turns = Turns(rule.Move);
                var axis = rule.Move == MoveCode + 8 ? rule.Axis
                    : toPart * (turns ? rule.Axis.Normalized() * (rule.Move - MoveCode - 1 <= 1 ? 1 : rule.Amp) : rule.Axis.Normalized() * rule.Amp);
                foreach (var (s, v) in group)
                {
                    ref var vertex = ref data[s][v];
                    touched[s] = true;
                    float weight = 1;
                    if (rule.Ramp is { } ramp)
                    {
                        var at = InModel(piece, surfaces[s][(int)Mesh.ArrayType.Vertex].AsVector3Array()[v]);
                        weight = Mathf.Clamp((at.Dot(new Vector3(ramp[0], ramp[1], ramp[2])) - ramp[3]) / (ramp[4] - ramp[3]), 0, 1);
                    }
                    if (rule.Light > 0)
                    {
                        vertex.Extra.Y = LightCode + rule.Light + 16 * rule.Colour + Mathf.PosMod(rule.Phase, 0.999f);
                        if (rule.Move == 0 && vertex.Pivot1.W == 0) vertex.Pivot1 = new Vector4(local.X, local.Y, local.Z, 0);
                        // The band sweeps by height.
                        if (rule.Ramp != null && vertex.Pivot1.W == 0) vertex.Extra.X = weight;
                    }
                    if (rule.Move == 0) continue;
                    // An aim's low end rides on its code, which is read to the nearest whole number.
                    var moved = new Vector4(local.X, local.Y, local.Z, rule.Move + (rule.Move == MoveCode + 10 ? rule.Low : 0));
                    var by = new Vector4(axis.X, axis.Y, axis.Z, rule.Speed);
                    if (vertex.Pivot1.W == 0)
                    {
                        vertex.Pivot1 = moved;
                        vertex.Axis1 = by;
                        vertex.Extra.X = weight;
                    }
                    else
                    {
                        vertex.Pivot2 = moved;
                        vertex.Axis2 = by;
                    }
                }
            }
        }
        var animated = new ArrayMesh();
        var rigid = new ContourSurface[surfaces.Length];
        for (int s = 0; s < surfaces.Length; s++)
        {
            var arrays = surfaces[s];
            var material = touched[s] && ownMaterials && materials[s] is BaseMaterial3D own ? MotionMaterial(own) : materials[s];
            Mesh.ArrayFormat format = 0;
            if (touched[s])
            {
                var custom = new float[4][];
                for (int c = 0; c < 4; c++) custom[c] = new float[data[s].Length * 4];
                var extra = new Vector2[data[s].Length];
                for (int v = 0; v < data[s].Length; v++)
                {
                    var one = data[s][v];
                    ReadOnlySpan<Vector4> four = [one.Pivot1, one.Axis1, one.Pivot2, one.Axis2];
                    for (int c = 0; c < 4; c++)
                        for (int k = 0; k < 4; k++) custom[c][v * 4 + k] = four[c][k];
                    extra[v] = one.Extra;
                }
                arrays[(int)Mesh.ArrayType.TexUV2] = extra;
                for (int c = 0; c < 4; c++) arrays[(int)Mesh.ArrayType.Custom0 + c] = custom[c];
                format = CustomFormat;
            }
            animated.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays, flags: format);
            animated.SurfaceSetMaterial(s, material);
        }
        var contour = piece.Contour;
        if (contour != null)
            contour = contour.Select((surface, s) => !touched[s] ? surface : surface with
            {
                Material = ownMaterials && surface.Material is BaseMaterial3D own ? MotionMaterial(own) : surface.Material,
                Motion = data[s],
            }).ToArray();
        return piece with { Mesh = animated, Contour = contour };
    }

    private static Mesh.ArrayFormat CustomFormat
    {
        get
        {
            long format = 0;
            foreach (var shift in (ReadOnlySpan<Mesh.ArrayFormat>)[Mesh.ArrayFormat.FormatCustom0Shift, Mesh.ArrayFormat.FormatCustom1Shift,
                Mesh.ArrayFormat.FormatCustom2Shift, Mesh.ArrayFormat.FormatCustom3Shift])
                format |= (long)Mesh.ArrayCustomFormat.RgbaFloat << (int)shift;
            return (Mesh.ArrayFormat)format;
        }
    }

    private static Vector3 InModel(Piece piece, Vector3 vertex) => piece.Offset + piece.Basis * vertex;

    /// <summary>The vertices a rule picks, as groups that move as one: (surface, vertex).</summary>
    private static List<List<(int Surface, int Vertex)>> Select(Rule rule, Piece piece, Godot.Collections.Array[] surfaces, Material[] materials, List<string> nodes)
    {
        var triangles = new List<(int Surface, int A, int B, int C)>();
        var points = surfaces.Select(a => a[(int)Mesh.ArrayType.Vertex].AsVector3Array()).ToArray();
        for (int s = 0; s < surfaces.Length; s++)
        {
            if (rule.Part.Split('/', 2) is [_, var below] && !Names(below, nodes[s])) continue;
            if (rule.Material != null && materials[s]?.ResourceName.Contains(rule.Material, StringComparison.OrdinalIgnoreCase) != true) continue;
            var colours = surfaces[s][(int)Mesh.ArrayType.Color].AsColorArray();
            var indices = surfaces[s][(int)Mesh.ArrayType.Index].AsInt32Array();
            if (indices.Length == 0) indices = Enumerable.Range(0, points[s].Length).ToArray();
            for (int i = 0; i + 2 < indices.Length; i += 3)
            {
                var c = colours.Length > 0 ? colours[indices[i]] : Colors.White;
                if (rule.Kinds.Length > 0 && !rule.Kinds.Contains((int)Mathf.Round((1 - c.A) * 16))) continue;
                if (rule.Rgb is { } rgb && Mathf.Max(Mathf.Abs(c.R - rgb[0]), Mathf.Max(Mathf.Abs(c.G - rgb[1]), Mathf.Abs(c.B - rgb[2]))) > rgb[3]) continue;
                triangles.Add((s, indices[i], indices[i + 1], indices[i + 2]));
            }
        }

        if (!rule.Loose)
        {
            var inside = new List<(int, int)>();
            foreach (var (s, v) in triangles.SelectMany(t => new[] { (t.Surface, t.A), (t.Surface, t.B), (t.Surface, t.C) }).Distinct())
                if (Holds(rule, InModel(piece, points[s][v]))) inside.Add((s, v));
            return inside.Count > 0 ? [inside] : [];
        }

        // Connected pieces: triangles that share a corner's place.
        var places = new Dictionary<Vector3I, int>();
        var parent = new List<int>();
        int Find(int a)
        {
            while (parent[a] != a) a = parent[a] = parent[parent[a]];
            return a;
        }
        int Place(Vector3 p)
        {
            var key = new Vector3I(Mathf.RoundToInt(p.X * 4000), Mathf.RoundToInt(p.Y * 4000), Mathf.RoundToInt(p.Z * 4000));
            if (places.TryGetValue(key, out int at)) return at;
            parent.Add(parent.Count);
            return places[key] = parent.Count - 1;
        }
        var first = new int[triangles.Count];
        for (int i = 0; i < triangles.Count; i++)
        {
            var (s, a, b, c) = triangles[i];
            first[i] = Place(points[s][a]);
            int root = Find(first[i]);
            parent[Find(Place(points[s][b]))] = root;
            parent[Find(Place(points[s][c]))] = root;
        }
        var groups = new Dictionary<int, HashSet<(int, int)>>();
        for (int i = 0; i < triangles.Count; i++)
        {
            var (s, a, b, c) = triangles[i];
            // A rule without a box or a cylinder takes its triangles as one thing, unless they pivot each about itself.
            int root = rule.Box == null && rule.Cyl == null && (rule.Pivot != null || rule.Move == 0 && rule.Halo == 0) ? 0 : Find(first[i]);
            if (!groups.TryGetValue(root, out var group)) groups[root] = group = new();
            group.Add((s, a));
            group.Add((s, b));
            group.Add((s, c));
        }
        var taken = new List<List<(int, int)>>();
        foreach (var group in groups.Values)
        {
            var at = group.Select(g => InModel(piece, points[g.Item1][g.Item2])).ToArray();
            var low = at.Aggregate((a, b) => a.Min(b));
            var high = at.Aggregate((a, b) => a.Max(b));
            if (rule.Box != null && !Holds(rule with { Cyl = null }, (low + high) / 2)) continue;
            if (rule.Cyl != null && !at.All(p => Holds(rule with { Box = null }, p))) continue;
            taken.Add(group.ToList());
        }
        return taken;
    }

    private static bool Holds(Rule rule, Vector3 p)
    {
        if (rule.Box is { } b && (p.X < b[0] || p.Y < b[1] || p.Z < b[2] || p.X > b[3] || p.Y > b[4] || p.Z > b[5])) return false;
        if (rule.Cyl is not { } c) return true;
        var axis = new Vector3(c[3], c[4], c[5]).Normalized();
        var off = p - new Vector3(c[0], c[1], c[2]);
        float along = off.Dot(axis);
        return along >= c[6] && along <= c[7] && (off - axis * along).Length() <= c[8];
    }

    /// <summary>A model's own material as own_motion.gdshader draws it, which moves and lights its vertices.</summary>
    private ShaderMaterial MotionMaterial(BaseMaterial3D source)
    {
        if (_motionMaterials.TryGetValue(source, out var made)) return made;
        string shader = source.Transparency == BaseMaterial3D.TransparencyEnum.AlphaScissor || source.CullMode == BaseMaterial3D.CullModeEnum.Disabled
            ? "own_motion_leaves" : "own_motion";
        made = new ShaderMaterial { Shader = GD.Load<Shader>($"res://shaders/{shader}.gdshader") };
        made.SetShaderParameter("tint", source.AlbedoColor);
        if (source.AlbedoTexture != null) made.SetShaderParameter("albedo_map", Mipmapped(source.AlbedoTexture));
        if (source.NormalEnabled && source.NormalTexture != null) made.SetShaderParameter("normal_map", Mipmapped(source.NormalTexture, normals: true));
        made.SetShaderParameter("roughness", source.Roughness);
        made.SetShaderParameter("metallic", source.Metallic);
        made.SetShaderParameter("specular", source.MetallicSpecular);
        if (source.EmissionEnabled)
        {
            made.SetShaderParameter("emission", source.Emission);
            made.SetShaderParameter("emission_energy", source.EmissionEnergyMultiplier);
        }
        if (source.Transparency == BaseMaterial3D.TransparencyEnum.AlphaScissor) made.SetShaderParameter("cut", source.AlphaScissorThreshold);
        return _motionMaterials[source] = made;
    }
}
