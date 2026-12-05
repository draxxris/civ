using Ariel.Client.Terrain;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>
/// The ground under a city: dark-brown dirt, cobblestone or concrete (<see cref="CityGround"/>), drawn by the
/// city_ground shader. The patch fills the plan's ground outline (<see cref="CityPlan.Ground"/>): the wall line, or a hex
/// that covers the buildings of a city without walls, whose rim feathers out wider. Each building outside the walls gets a
/// small round patch of its own, and a modern grid draws its streets, park lawns and plaza paving over the patch. A
/// street runs from the centre to each road's entry (<see cref="CityPlan.Entries"/>): asphalt in a grid, else a lane
/// trodden into earth or laid in setts, the lanes drawn as one merged network (CityRenderer.Lanes.cs). The city's ground draws over map routes, so a route fades out under its rim and
/// the city's street takes over (MapRenderer.PlanRoute stops the route there). Every
/// vertex is seated on the higher of the height field and the terrain as drawn (MapRenderer.DrawnGroundAt), so no hollow
/// of the drawn terrain shows through. Vertex colour is the fog shade, and alpha is the feathered edge.
/// </summary>
internal sealed partial class CityRenderer
{
    /// <summary>The longest edge of the ground mesh, along the outline, between rings and across streets and open spaces.
    /// The terrain lattice is finer on hills; a coarser patch cuts a chord under every bump, and the hill shows through.</summary>
    private const float EdgeStep = 0.04f;
    private const float Lift = 0.004f, SlopeLift = 0.06f, NormalStep = 0.04f, SeaLevel = 0.0005f;

    /// <summary>Shader ground kinds after the CityGround values, drawn over the city's own ground: the straw patches under
    /// buildings on dirt, and a modern grid's asphalt streets, park lawns and plaza paving.</summary>
    private const int Hay = 3, Asphalt = 4, Lawn = 5, Paving = 6, Trodden = 7, Setts = 8;
    /// <summary>Added to a ground kind for a surface drawn under the map routes rather than over them: the patches under
    /// buildings outside the walls, which can stand beside a road on a neighbour tile.</summary>
    private const int UnderRoutes = 16;
    /// <summary>Half the width of a street of each kind: a grid's asphalt, a trodden lane or a lane of setts.</summary>
    private static float HalfWidthOf(int kind) => kind switch
    {
        Trodden => 0.045f,
        Setts => 0.038f,
        _ => (float)CityLayout.GridStreetHalfWidth,
    };
    private readonly Dictionary<int, ShaderMaterial> _groundMaterials = new();

    /// <summary>Triangles in the last ground mesh (one world copy).</summary>
    public int GroundTriangles { get; private set; }

    private sealed class Surface
    {
        public readonly List<Vector3> Vertices = new(), Normals = new();
        public readonly List<Color> Colours = new();
        public readonly List<int> Indices = new();
        /// <summary>Street coordinates, filled only on the streets' surface (see <see cref="Strip"/>).</summary>
        public readonly List<Vector2> Uvs = new(), Uv2s = new();
    }

    private void AddGround(IReadOnlyList<CitySite> sites)
    {
        GroundTriangles = 0;
        var surfaces = new SortedDictionary<int, Surface>();
        Surface Of(int kind) => surfaces.TryGetValue(kind, out var s) ? s : surfaces[kind] = new Surface();
        foreach (var site in sites)
        {
            Patch(Of((int)site.Ground), site);
            foreach (var lot in site.Plan.Lots.Where(l => l.Outside))
                Spot(Of((int)site.Ground + UnderRoutes), site, lot, 0.025f);
            // Straw and dry grass round the foot of every building on dirt; drawn after the dirt, so on top of it.
            if (site.Ground == CityGround.Dirt)
                foreach (var lot in site.Plan.Lots)
                    Spot(Of(Hay), site, lot, 0.01f);
            foreach (var street in site.Plan.Streets)
                Strip(Of(Asphalt), site, Point(street.X0, street.Z0), Point(street.X1, street.Z1), HalfWidthOf(Asphalt), 0, true);
            if (site.Ground == CityGround.Concrete)
            {
                float feather = Feather(site);
                foreach (var entry in site.Plan.Entries)
                {
                    // Out to the middle of the feathered rim, fading over the rim's width, as the route fades in under it.
                    var (ux, uz) = entry.Unit;
                    var end = new Vector2((float)ux, (float)uz) * ((float)entry.Reach + feather / 2);
                    // A street along a grid axis crosses the grid's streets at the grid's pitch from the centre.
                    bool onGrid = Math.Abs(ux) < 1e-6 || Math.Abs(uz) < 1e-6;
                    // It widens to the route that comes in there, as a lane does (CityRenderer.Lanes.cs).
                    Strip(Of(Asphalt), site, Vector2.Zero, end, HalfWidthOf(Asphalt), feather, onGrid, site.Mouths[entry.Direction]);
                }
            }
            else
            {
                int lane = site.Ground == CityGround.Dirt ? Trodden : Setts;
                Lanes(Of(lane), site, lane);
            }
            foreach (var space in site.Plan.Spaces)
                Square(Of(space.Kind == CitySpaceKind.Park ? Lawn : Paving), site, space);
        }
        var mesh = new ArrayMesh();
        foreach (var (kind, s) in surfaces)
        {
            if (s.Indices.Count == 0) continue;
            var arrays = new Godot.Collections.Array();
            arrays.Resize((int)Mesh.ArrayType.Max);
            arrays[(int)Mesh.ArrayType.Vertex] = s.Vertices.ToArray();
            arrays[(int)Mesh.ArrayType.Normal] = s.Normals.ToArray();
            arrays[(int)Mesh.ArrayType.Color] = s.Colours.ToArray();
            arrays[(int)Mesh.ArrayType.Index] = s.Indices.ToArray();
            if (s.Uvs.Count == s.Vertices.Count)
            {
                arrays[(int)Mesh.ArrayType.TexUV] = s.Uvs.ToArray();
                arrays[(int)Mesh.ArrayType.TexUV2] = s.Uv2s.ToArray();
            }
            mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
            mesh.SurfaceSetMaterial(mesh.GetSurfaceCount() - 1, GroundMaterial(kind));
            GroundTriangles += s.Indices.Count / 3;
        }
        if (mesh.GetSurfaceCount() == 0) return;
        foreach (float offset in copies)
            AddChild(new MeshInstance3D
            {
                Mesh = mesh, Position = new Vector3(offset, 0, 0), CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            });
    }

    private ShaderMaterial GroundMaterial(int key)
    {
        if (_groundMaterials.TryGetValue(key, out var material)) return material;
        int kind = key % UnderRoutes;
        // The grounds differ only in their kind, so each copies the first one and shares its textures.
        material = _groundMaterials.Count > 0 ? (ShaderMaterial)_groundMaterials.Values.First().Duplicate()
            : SurfaceMaterials.Create("city_ground");
        material.SetShaderParameter("ground_kind", kind);
        material.SetShaderParameter("street_half_width", HalfWidthOf(kind));
        material.SetShaderParameter("grid_pitch", (float)CityLayout.GridPitch);
        material.SetShaderParameter("lane_directions", LaneDirections());
        material.SetShaderParameter("lane_fillet", FilletShare * HalfWidthOf(kind));
        // The city's ground covers the map routes, straw lies over the ground, and the streets, lanes and open spaces over
        // both; the patches outside the walls stay under the routes.
        material.RenderPriority = key >= UnderRoutes ? DrawOrder.CityUnderRoutes
            : kind >= Asphalt ? DrawOrder.CityStreets : kind == Hay ? DrawOrder.CityStraw : DrawOrder.CityGround;
        return _groundMaterials[key] = material;
    }

    /// <summary>How far the ground's rim feathers out past its outline.</summary>
    private static float Feather(CitySite site) => site.Walled ? 0.06f : 0.14f;

    private static Vector2 Point(double x, double z) => new((float)x, (float)z);

    /// <summary>The outline patch: a fan of rings out to the full-strength edge, then a feathered rim. The outline is
    /// star-shaped about the tile centre, so every ring is the outline scaled toward it.</summary>
    private void Patch(Surface s, CitySite site)
    {
        if (ground(site.Centre.X, site.Centre.Z) <= SeaLevel) return;
        float feather = Feather(site);
        var corners = site.Plan.Ground;
        var outline = new List<Vector2>();
        for (int k = 0; k < corners.Count; k++)
        {
            var p0 = new Vector2((float)corners[k].X, (float)corners[k].Z);
            var next = corners[(k + 1) % corners.Count];
            var p1 = new Vector2((float)next.X, (float)next.Z);
            int steps = Mathf.Max(1, Mathf.CeilToInt(p0.DistanceTo(p1) / EdgeStep));
            for (int step = 0; step < steps; step++) outline.Add(p0.Lerp(p1, step / (float)steps));
        }
        int count = outline.Count, first = s.Vertices.Count;
        uint seed = (uint)(Mathf.RoundToInt(site.Centre.X * 64) * 73856093 ^ Mathf.RoundToInt(site.Centre.Z * 64) * 19349663);
        int rings = Mathf.Max(2, Mathf.CeilToInt(outline.Max(p => p.Length()) / EdgeStep));
        Seat(s, site.Centre, site.Fog, 1);
        for (int ring = 1; ring <= rings; ring++)
            foreach (var p in outline) Seat(s, site.Centre + Flat(p * ring / rings), site.Fog, 1);
        for (int k = 0; k < count; k++)
        {
            float wobble = 0.6f + 0.8f * Jitter(seed, k);
            var p = outline[k];
            Seat(s, site.Centre + Flat(p + p.Normalized() * feather * wobble), site.Fog, 0);
        }
        Rings(s, first, count, rings + 1);
    }

    /// <summary>Triangles for a centre vertex at <paramref name="first"/> followed by <paramref name="rings"/> rings of
    /// <paramref name="count"/> vertices each, innermost first: a fan to the first ring, then quads between rings.</summary>
    private static void Rings(Surface s, int first, int count, int rings)
    {
        for (int k = 0; k < count; k++)
        {
            int next = (k + 1) % count;
            s.Indices.Add(first); s.Indices.Add(first + 1 + k); s.Indices.Add(first + 1 + next);
            for (int ring = 0; ring + 1 < rings; ring++)
            {
                int inner = first + 1 + ring * count, outer = inner + count;
                s.Indices.Add(inner + k); s.Indices.Add(outer + k); s.Indices.Add(outer + next);
                s.Indices.Add(inner + k); s.Indices.Add(outer + next); s.Indices.Add(inner + next);
            }
        }
    }

    /// <summary>A small round patch under a building: ground outside the walls, or straw on dirt. The patch reaches
    /// <paramref name="margin"/> past the footprint before its rim feathers out.</summary>
    private void Spot(Surface s, CitySite site, CityLot lot, float margin)
    {
        const int n = 12;
        var centre = site.Centre + new Vector3((float)lot.X, 0, (float)lot.Z);
        if (ground(centre.X, centre.Z) <= SeaLevel) return;
        float radius = (float)lot.Reach + margin;
        int first = s.Vertices.Count;
        Seat(s, centre, site.Fog, 1);
        for (int ring = 0; ring < 2; ring++)
            for (int k = 0; k < n; k++)
            {
                float a = k * Mathf.Tau / n;
                float r = ring == 0 ? radius : radius + 0.05f * (0.6f + 0.8f * Jitter((uint)lot.Variant, k));
                Seat(s, centre + new Vector3(Mathf.Cos(a) * r, 0, Mathf.Sin(a) * r), site.Fog, ring == 0 ? 1 : 0);
            }
        for (int k = 0; k < n; k++)
        {
            int next = (k + 1) % n;
            s.Indices.Add(first); s.Indices.Add(first + 1 + k); s.Indices.Add(first + 1 + next);
            int inner = first + 1, outer = inner + n;
            s.Indices.Add(inner + k); s.Indices.Add(outer + k); s.Indices.Add(outer + next);
            s.Indices.Add(inner + k); s.Indices.Add(outer + next); s.Indices.Add(inner + next);
        }
    }

    /// <summary>A street from <paramref name="a"/> to <paramref name="b"/> (tile-local): a strip
    /// <paramref name="halfWidth"/> each side of its centre line, cut into pieces so it follows the ground, fading out over
    /// its last <paramref name="fade"/>. Where a route comes in at its end, it widens over <see cref="FlareLength"/> before
    /// the fade to the route's surface half width (<paramref name="mouth"/>), so street and route meet at one width. UV is
    /// the distance along the street and the side across it (-1 to 1 over the base width, more where it widens), UV2.x the street's length, so the shader paints
    /// lane markings and zebra crossings short of each crossing. On the grid (<paramref name="grid"/>, UV2.y 1) the
    /// distance is the point's coordinate along the street's axis, so crossings lie at whole multiples of
    /// <see cref="CityLayout.GridPitch"/>; elsewhere a street crosses the next at each end.</summary>
    private void Strip(Surface s, CitySite site, Vector2 a, Vector2 b, float halfWidth, float fade, bool grid = false, float mouth = 0)
    {
        var u = (b - a).Normalized();
        var normal = u.Orthogonal();
        float length = a.DistanceTo(b);
        float rim = length - fade, wide = Mathf.Max(halfWidth, mouth);
        int steps = Mathf.Max(1, Mathf.CeilToInt(length / EdgeStep));
        // A piece ends where the widening begins and ends, so the edge bends there and not across a piece.
        var stops = Enumerable.Range(0, steps + 1).Select(k => length * k / steps)
            .Concat(wide > halfWidth ? [rim - FlareLength, rim] : []).Where(d => d >= 0 && d <= length).Distinct().Order().ToList();
        int first = s.Vertices.Count;
        float origin = grid ? a.Dot(u) : 0;
        foreach (float d in stops)
        {
            var p = a + u * d;
            float width = Mathf.Lerp(halfWidth, wide, Mathf.SmoothStep(rim - FlareLength, rim, d));
            float alpha = fade > 0 ? Mathf.Clamp((length - d) / fade, 0, 1) : 1;
            Seat(s, site.Centre + Flat(p - normal * width), site.Fog, alpha);
            Seat(s, site.Centre + Flat(p + normal * width), site.Fog, alpha);
            // Across in base half widths, so markings keep their size where the street widens.
            s.Uvs.Add(new Vector2(origin + d, -width / halfWidth));
            s.Uvs.Add(new Vector2(origin + d, width / halfWidth));
            s.Uv2s.Add(new Vector2(length, grid ? 1 : 0));
            s.Uv2s.Add(new Vector2(length, grid ? 1 : 0));
        }
        for (int k = 0; k + 1 < stops.Count; k++)
        {
            int v = first + 2 * k;
            s.Indices.Add(v); s.Indices.Add(v + 1); s.Indices.Add(v + 3);
            s.Indices.Add(v); s.Indices.Add(v + 3); s.Indices.Add(v + 2);
        }
    }

    /// <summary>An open grid block's lawn or paving: a square lattice seated on the ground.</summary>
    private void Square(Surface s, CitySite site, CitySpace space)
    {
        float half = (float)space.Half;
        int n = Mathf.Max(1, Mathf.CeilToInt(2 * half / EdgeStep));
        int first = s.Vertices.Count;
        for (int j = 0; j <= n; j++)
            for (int i = 0; i <= n; i++)
            {
                var p = new Vector2((float)space.X - half + 2 * half * i / n, (float)space.Z - half + 2 * half * j / n);
                Seat(s, site.Centre + Flat(p), site.Fog, 1);
            }
        for (int j = 0; j < n; j++)
            for (int i = 0; i < n; i++)
            {
                int v = first + j * (n + 1) + i;
                s.Indices.Add(v); s.Indices.Add(v + 1); s.Indices.Add(v + n + 2);
                s.Indices.Add(v); s.Indices.Add(v + n + 2); s.Indices.Add(v + n + 1);
            }
    }

    private static Vector3 Flat(Vector2 p) => new(p.X, 0, p.Y);

    private void Seat(Surface s, Vector3 at, float fog, float alpha)
    {
        float dx = ground(at.X + NormalStep, at.Z) - ground(at.X - NormalStep, at.Z);
        float dz = ground(at.X, at.Z + NormalStep) - ground(at.X, at.Z - NormalStep);
        var normal = new Vector3(-dx, 2 * NormalStep, -dz).Normalized();
        // On the terrain as drawn, not the finer field: in a hollow between hills the drawn terrain is higher.
        at.Y = drapeGround(at.X, at.Z) + Lift + SlopeLift * (1 - normal.Y);
        s.Vertices.Add(at);
        s.Normals.Add(normal);
        s.Colours.Add(new Color(fog, fog, fog, alpha));
    }

    private static float Jitter(uint seed, int k)
    {
        uint x = seed ^ (uint)k * 0x9E3779B9u;
        x ^= x >> 16; x *= 0x7feb352du; x ^= x >> 15; x *= 0x846ca68bu; x ^= x >> 16;
        return (x & 0xffff) / 65535f;
    }
}
