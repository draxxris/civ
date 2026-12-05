using Ariel.Game;

namespace Ariel.Client.Terrain;

/// <summary>A small thing standing on a city's ground: a campfire or a well where its lanes meet, or a street lamp.</summary>
public enum CityPropKind { Campfire, Well, GasLamp, StreetLamp }

/// <summary>A prop at (X, Z), tile-local, turned by Yaw about +Y as a lot is. A lamp's arm reaches along its local +Z,
/// over the street.</summary>
public readonly record struct CityProp(CityPropKind Kind, double X, double Z, double Yaw);

/// <summary>
/// What stands on a city's ground besides its buildings, placed once the buildings are, with a random stream of its own
/// so the buildings never move for it:
/// <list type="bullet">
/// <item>A station where a line enters: an elevated one for a maglev or jumplane line
/// (<see cref="CityLayoutInput.ElevatedStations"/>), a railway station for a railroad
/// (<see cref="CityLayoutInput.RailStations"/>). Each is a lot along the line, its outer end where the line stops
/// (<see cref="RoutePlan.MouthDistance"/>); buildings under it give way.</item>
/// <item>The era's landmark (<see cref="CityLayoutInput.Landmark"/>): a campfire or a well at the free spot nearest the
/// centre, where the lanes meet; gas lamps along each lane; street lamps along the grid's streets, one to a block side.</item>
/// </list>
/// Every prop keeps clear of the buildings, the wall parts and other props, and stands on the city's ground.
/// </summary>
public static partial class CityLayout
{
    /// <summary>An elevated station's length along its line and its breadth (the maglev_station model's,
    /// tools/art/city_towers.py).</summary>
    public const double StationLength = 0.34, StationBreadth = 0.21;
    /// <summary>A railway station's length along its line and its breadth (the rail_station model's,
    /// tools/art/city_buildings.py).</summary>
    public const double RailStationLength = 0.34, RailStationBreadth = 0.28;
    /// <summary>How far a railway station's track lies off the middle of its lot, toward local -Z: the station building
    /// stands beside the track on the +Z side, so the lot is shifted that way to keep the track on the line.</summary>
    public const double RailStationTrackOffset = 0.05;
    /// <summary>How far past the mouth a station's outer end lies. A deck runs a little into an elevated station, so it
    /// meets the platform whatever the curve's small offset at the tile edge. A railway station's track runs out further,
    /// across the city ground's feathered rim (CityRenderer.Ground), which covers the railroad's last stretch before the
    /// mouth, to where the railroad shows in full.</summary>
    public const double StationOverlap = 0.03, RailStationOverlap = 0.12;
    /// <summary>How far apart lamps stand along a town's lane and along a diagonal street across a modern grid.</summary>
    private const double GasLampStep = 0.26, DiagonalLampStep = 0.28;
    /// <summary>From a tile's centre to the middle of its edge (hexes of outer radius 1).</summary>
    private const double HexInside = 0.8660254037844386;
    /// <summary>The space a prop keeps round its centre, half a square's side: the campfire's ring of benches, the well's
    /// roof, a lamp's base (the models' sizes, tools/art/city_props.py).</summary>
    private static double Room(CityPropKind kind) => kind switch
    {
        CityPropKind.Campfire => 0.1,
        CityPropKind.Well => 0.06,
        _ => 0.012,
    };

    /// <summary>The plan with a station on each maglev, jumplane and railroad line; the buildings it would stand on are left
    /// out.</summary>
    private static CityPlan WithStations(CityLayoutInput input, CityPlan plan)
    {
        var stations = new List<CityLot>();
        foreach (var entry in plan.Entries)
        {
            int bit = 1 << entry.Direction;
            if ((input.ElevatedStations & bit) != 0) stations.Add(Station(entry, CityLotKind.ElevatedStation, StationLength, StationBreadth, StationOverlap, 0));
            else if ((input.RailStations & bit) != 0)
                stations.Add(Station(entry, CityLotKind.RailStation, RailStationLength, RailStationBreadth, RailStationOverlap,
                    RailStationTrackOffset));
        }
        if (stations.Count == 0) return plan;
        var lots = plan.Lots.Where(l => !stations.Any(s => Overlaps(Grow(s, 0.01), l.Extent.Corners()))).ToList();
        return plan with { Lots = [.. stations, .. lots] };
    }

    /// <summary>A station on the line of an entry: along the line, its outer end <paramref name="overlap"/> past where
    /// the line stops, its middle <paramref name="offset"/> to the side of the line (toward its local +Z).</summary>
    private static CityLot Station(CityEntry entry, CityLotKind kind, double length, double breadth, double overlap, double offset)
    {
        double mouth = RoutePlan.MouthDistance((float)entry.Reach, (float)HexInside);
        double centre = mouth + overlap - length / 2;
        var (ux, uz) = entry.Unit;
        // Local +X along the line, outward: +X ends at (cos yaw, -sin yaw) and +Z at (sin yaw, cos yaw) = (-uz, ux).
        double yaw = -Math.Atan2(uz, ux);
        return new CityLot(kind, ux * centre - uz * offset, uz * centre + ux * offset, yaw, length, breadth, 0, 0, entry.Direction, false);
    }

    private static List<CityProp> Props(CityLayoutInput input, CityPlan plan)
    {
        var props = new List<CityProp>();
        var random = new Random(input.Seed ^ 0x5a17c0de);
        bool Free(CityPropKind kind, double x, double z)
        {
            double r = Room(kind);
            var square = new (double X, double Z)[] { (x - r, z - r), (x + r, z - r), (x + r, z + r), (x - r, z + r) };
            if (CityWalls.Beyond(plan.Ground, x, z) > -r) return false;
            if (plan.Lots.Any(l => Overlaps(square, l.Extent.Corners()))) return false;
            if (plan.Spaces.Any(o => Overlaps(square, o.Corners()))) return false;
            if (input.Walls is { } walls && walls.Obstacles.Any(o => Overlaps(square, o))) return false;
            if (props.Any(p => Math.Abs(p.X - x) < r + Room(p.Kind) && Math.Abs(p.Z - z) < r + Room(p.Kind))) return false;
            return input.Buildable(x, z);
        }
        void Add(CityPropKind kind, double x, double z, double yaw)
        {
            if (Free(kind, x, z)) props.Add(new CityProp(kind, x, z, yaw));
        }
        switch (input.Landmark)
        {
            case CityLandmark.Campfire or CityLandmark.Well:
                var kind = input.Landmark == CityLandmark.Well ? CityPropKind.Well : CityPropKind.Campfire;
                if (Nearest(kind, Free) is { } spot) props.Add(new CityProp(kind, spot.X, spot.Z, random.NextDouble() * Math.Tau));
                break;
            case CityLandmark.GasLamps:
                foreach (var entry in plan.Entries)
                    LampsAlong(CityPropKind.GasLamp, (0, 0), entry.Unit, 0.15, entry.Reach - 0.06, GasLampStep, StreetHalfWidth + 0.01,
                        entry.Direction % 2 == 0, Add);
                break;
            case CityLandmark.StreetLamps:
                double offset = GridStreetHalfWidth + Sidewalk * 0.55;
                foreach (var street in plan.Streets)
                {
                    double dx = street.X1 - street.X0, dz = street.Z1 - street.Z0, length = Math.Sqrt(dx * dx + dz * dz);
                    var u = (dx / length, dz / length);
                    // One lamp halfway along each block side, on alternate sides from block to block, so none stands
                    // at a crossing. Positions are on the grid's own axis, so lamps of neighbouring runs line up.
                    double origin = street.X0 * u.Item1 + street.Z0 * u.Item2;
                    for (double block = Math.Ceiling(origin / GridPitch - 0.5); (block + 0.5) * GridPitch < origin + length; block++)
                    {
                        double t = (block + 0.5) * GridPitch - origin;
                        if (t < 0) continue;
                        bool left = ((long)block & 1) == 0;
                        LampAt(CityPropKind.StreetLamp, (street.X0 + u.Item1 * t, street.Z0 + u.Item2 * t), u, offset, left, Add);
                    }
                }
                // Entries across the grid run their own streets: lamps along them too.
                foreach (var entry in plan.Entries.Where(e => Math.Abs(e.Unit.X) > 1e-6 && Math.Abs(e.Unit.Z) > 1e-6))
                    LampsAlong(CityPropKind.StreetLamp, (0, 0), entry.Unit, 0.12, entry.Reach - 0.05, DiagonalLampStep,
                        GridStreetHalfWidth + 0.01, true, Add);
                break;
        }
        return props;
    }

    /// <summary>Lamps along a straight street from <paramref name="from"/> along u, every <paramref name="step"/> between
    /// distances <paramref name="start"/> and <paramref name="end"/>, on alternate sides.</summary>
    private static void LampsAlong(CityPropKind kind, (double X, double Z) from, (double X, double Z) u, double start, double end,
        double step, double offset, bool leftFirst, Action<CityPropKind, double, double, double> add)
    {
        bool left = leftFirst;
        for (double t = start; t <= end; t += step, left = !left)
            LampAt(kind, (from.X + u.X * t, from.Z + u.Z * t), u, offset, left, add);
    }

    /// <summary>A lamp beside the street point p (street along u), <paramref name="offset"/> to one side, its arm over the
    /// street.</summary>
    private static void LampAt(CityPropKind kind, (double X, double Z) p, (double X, double Z) u, double offset, bool left,
        Action<CityPropKind, double, double, double> add)
    {
        double s = left ? 1 : -1;
        var (nx, nz) = (-u.Z * s, u.X * s);
        // Local +Z, (sin yaw, cos yaw), points back at the street.
        add(kind, p.X + nx * offset, p.Z + nz * offset, Math.Atan2(-nx, -nz));
    }

    /// <summary>The free spot nearest the centre, on rings outward, or null when none is free within a third of a tile.</summary>
    private static (double X, double Z)? Nearest(CityPropKind kind, Func<CityPropKind, double, double, bool> free)
    {
        if (free(kind, 0, 0)) return (0, 0);
        for (double r = 0.02; r < 0.34; r += 0.02)
        {
            int n = Math.Max(6, (int)Math.Ceiling(Math.Tau * r / 0.02));
            for (int k = 0; k < n; k++)
            {
                double a = k * Math.Tau / n;
                if (free(kind, Math.Cos(a) * r, Math.Sin(a) * r)) return (Math.Cos(a) * r, Math.Sin(a) * r);
            }
        }
        return null;
    }
}
