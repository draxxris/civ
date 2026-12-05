using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>
/// The lanes of a town without a grid: a trodden lane or a lane of setts from the centre to each road's entry
/// (<see cref="CityPlan.Entries"/>), drawn as one network so they merge where they meet instead of drawing over each other.
/// <list type="bullet">
/// <item>A hub round the centre: there the city_ground shader takes the lanes' smooth union, the distance to the nearest
/// lane's centre line eased into its neighbours' (lane_fillet), so a kerb or a frayed edge bends round each corner in a
/// curve and the lanes' surfaces meet once. UV is the point from the centre; UV2 = (lane mask, 0).</item>
/// <item>A strip along each lane from the hub's rim, where the lanes no longer touch, out to the ground's rim. It
/// widens over its last stretch to the surface of the route that comes in there (<see cref="CitySite.Mouths"/>), so the
/// lane and the road meet at one width, and fades over the rim as the road fades in under it. UV = (along, across) in
/// world units; UV2 = (lane mask, half width).</item>
/// </list>
/// The hub's outline passes through the corners of each strip's inner end, so the two never overlap.
/// </summary>
internal sealed partial class CityRenderer
{
    /// <summary>How far the corners between lanes round off, in lane half widths: the smooth union's blend width.</summary>
    private const float FilletShare = 2f;
    /// <summary>A lane widens to its road over this length before the ground's rim.</summary>
    private const float FlareLength = 0.14f;
    /// <summary>The hub's outline is sampled at least this often (radians) between strips.</summary>
    private const float HubArc = Mathf.Tau / 36;

    /// <summary>The share of a lane's half width that shows as its surface: a trodden lane frays out before its edge.</summary>
    private static float VisibleShare(int kind) => kind == Trodden ? 0.75f : 1f;

    /// <summary>The lane directions the city_ground shader takes the union of, in <c>Hex.Directions</c> order.</summary>
    private static Vector2[] LaneDirections() =>
        Enumerable.Range(0, 6).Select(d => new Vector2(Mathf.Cos((float)CityLayout.DirectionAngle(d)),
            Mathf.Sin((float)CityLayout.DirectionAngle(d)))).ToArray();

    /// <summary>The hub radius past which neighbouring lanes, a sixth of a turn apart, and their rounded corner no longer
    /// touch: along a lane's edge the next lane's centre line lies beyond the union's blend.</summary>
    private static float HubRadius(float half) =>
        (half * (1 + Mathf.Cos(Mathf.Tau / 6)) + FilletShare * half) / Mathf.Sin(Mathf.Tau / 6) + half;

    private void Lanes(Surface s, CitySite site, int kind)
    {
        var entries = site.Plan.Entries;
        if (entries.Count == 0) return;
        float half = HalfWidthOf(kind), feather = Feather(site);
        int mask = entries.Aggregate(0, (m, e) => m | 1 << e.Direction);
        float hub = Mathf.Max(Mathf.Min(HubRadius(half), (float)entries.Min(e => e.Reach) - feather), 1.5f * half);
        Hub(s, site, entries, hub, half, mask);
        foreach (var entry in entries)
        {
            float mouth = Mathf.Max(half, site.Mouths[entry.Direction] / VisibleShare(kind));
            LaneStrip(s, site, entry, hub, half, mouth, feather, mask);
        }
    }

    /// <summary>The hub: rings of its outline scaled toward the centre, the outline a circle of <paramref name="radius"/>
    /// broken by each strip's inner end.</summary>
    private void Hub(Surface s, CitySite site, IReadOnlyList<CityEntry> entries, float radius, float half, int mask)
    {
        float span = Mathf.Asin(Mathf.Min(half / radius, 1f));
        var outline = new List<(float Angle, Vector2 Point)>();
        foreach (var entry in entries)
        {
            float angle = (float)CityLayout.DirectionAngle(entry.Direction);
            var (ux, uz) = entry.Unit;
            var u = new Vector2((float)ux, (float)uz);
            var side = new Vector2(-u.Y, u.X) * half;
            var foot = u * Mathf.Sqrt(Mathf.Max(radius * radius - half * half, 0));
            outline.Add((angle - span, foot - side));
            outline.Add((angle + span, foot + side));
        }
        bool InStrip(float a) => entries.Any(e => Mathf.Abs(Mathf.AngleDifference((float)CityLayout.DirectionAngle(e.Direction), a)) <= span * 1.05f);
        int samples = Mathf.CeilToInt(Mathf.Tau / HubArc);
        for (int k = 0; k < samples; k++)
        {
            float a = k * Mathf.Tau / samples;
            if (!InStrip(a)) outline.Add((a, new Vector2(Mathf.Cos(a), Mathf.Sin(a)) * radius));
        }
        var points = outline.OrderBy(p => Mathf.PosMod(p.Angle, Mathf.Tau)).Select(p => p.Point).ToList();
        int rings = Mathf.Max(2, Mathf.CeilToInt(radius / EdgeStep));
        int first = s.Vertices.Count;
        HubVertex(s, site, Vector2.Zero, mask);
        for (int ring = 1; ring <= rings; ring++)
            foreach (var p in points) HubVertex(s, site, p * ring / rings, mask);
        Rings(s, first, points.Count, rings);
    }

    private void HubVertex(Surface s, CitySite site, Vector2 p, int mask)
    {
        Seat(s, site.Centre + Flat(p), site.Fog, 1);
        s.Uvs.Add(p);
        s.Uv2s.Add(new Vector2(mask, 0));
    }

    /// <summary>A lane's strip from the hub's rim (where its inner corners lie on the rim) to the middle of the ground's
    /// feathered rim, widening from <paramref name="half"/> to <paramref name="mouth"/> just inside the rim and fading over
    /// it.</summary>
    private void LaneStrip(Surface s, CitySite site, CityEntry entry, float hub, float half, float mouth, float feather, int mask)
    {
        var (ux, uz) = entry.Unit;
        var u = new Vector2((float)ux, (float)uz);
        var normal = new Vector2(-u.Y, u.X);
        float start = Mathf.Sqrt(Mathf.Max(hub * hub - half * half, 0));
        float rim = (float)entry.Reach - feather / 2, end = (float)entry.Reach + feather / 2;
        if (end <= start) return;
        int steps = Mathf.Max(1, Mathf.CeilToInt((end - start) / EdgeStep));
        // A step ends where the widening begins and ends, so the edge bends there and not across a step.
        var stops = Enumerable.Range(0, steps + 1).Select(k => Mathf.Lerp(start, end, k / (float)steps))
            .Concat([rim - FlareLength, rim]).Where(t => t >= start && t <= end).Distinct().Order().ToList();
        int first = s.Vertices.Count;
        foreach (float t in stops)
        {
            float width = Mathf.Lerp(half, mouth, Mathf.SmoothStep(rim - FlareLength, rim, t));
            float alpha = Mathf.Clamp((end - t) / feather, 0, 1);
            foreach (float sign in (ReadOnlySpan<float>)[-1f, 1f])
            {
                Seat(s, site.Centre + Flat(u * t + normal * width * sign), site.Fog, alpha);
                s.Uvs.Add(new Vector2(t, width * sign));
                s.Uv2s.Add(new Vector2(mask, width));
            }
        }
        for (int k = 0; k + 1 < stops.Count; k++)
        {
            // Wound as the hub is: the shader lights a back face from below.
            int v = first + 2 * k;
            s.Indices.Add(v); s.Indices.Add(v + 3); s.Indices.Add(v + 1);
            s.Indices.Add(v); s.Indices.Add(v + 2); s.Indices.Add(v + 3);
        }
    }
}
