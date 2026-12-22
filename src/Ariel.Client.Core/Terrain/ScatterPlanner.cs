using System.Collections.Concurrent;
using Ariel.Game;

namespace Ariel.Client.Terrain;

/// <summary>A prop rooted on the terrain. Tile is the containing tile, used for sight updates. Stretch scales height on top
/// of Scale (cliff rock columns). Exact props are placed as given: the renderer neither thins them nor drops them, because a
/// wall of columns with holes is worse than no wall. TiltX/TiltZ lean the prop: the horizontal direction its top moves,
/// with the lean angle in radians as its length (cliff rocks lean into their face). Bury sets that share of the model's
/// height below Y, so it sits in the ground rather than on it. Shadow lays a soft contact shadow on the ground around it.</summary>
public readonly record struct ScatterInstance(string Set, int ModelIndex, float X, float Y, float Z, float Yaw, float Scale, int Tile,
    float Stretch = 1, bool Exact = false, float TiltX = 0, float TiltZ = 0, float Bury = 0, bool Shadow = false);

/// <summary>Deterministic global scatter, blended with the same warped corner triangle as the terrain.
/// Reuse one planner across chunks, from any thread: asset and appearance lookups are cached across chunks in concurrent
/// caches, so chunk workers plan in parallel.</summary>
public sealed class ScatterPlanner(GameCatalog catalog)
{
    /// <summary>Per-tile extras bit: keep the centre clear for a city, unit token or improvement.</summary>
    public const int ClearCentre = 1;
    /// <summary>Per-tile extras bit: suppress all props on a cleared tile.</summary>
    public const int ClearTile = 2;
    public const double ClearRadius = 0.35;
    /// <summary>Per-tile extras bit: keep a disc round the resource model's spot clear; the spot index is in the three
    /// bits from <see cref="BonusShift"/> up and the disc's radius, in hundredths, in the bits above them (see
    /// <see cref="BonusClearing"/>).</summary>
    public const int ClearBonus = 4;
    /// <summary>Per-tile extras bit: keep a disc clear that lies to one side of the tile centre, as <see cref="AsideClearing"/> packed it.
    /// Unlike <see cref="ClearCentre"/> it leaves the centre itself alone, so a unit standing there adds that bit.</summary>
    public const int ClearAside = 8;
    private const int BonusShift = 4, RadiusShift = 7, RadiusBits = 7, DiscShift = 14, DiscBits = 6;
    /// <summary>The unit, in world units, the disc <see cref="CentreClearing"/> is measured in.</summary>
    private const double DiscUnit = 0.02;

    /// <summary>The extras bits that clear the disc round a resource model where it stands (<see cref="BonusPlace"/>); a
    /// radius beyond what the bits hold is cut to it.</summary>
    public static int BonusClearing(BonusPlace place) =>
        ClearBonus | place.Spot << BonusShift | Math.Min((int)Math.Round(place.ClearRadius * 100), (1 << RadiusBits) - 1) << RadiusShift;

    /// <summary>The extras bits that keep the disc of radius <paramref name="radius"/> about (<paramref name="x"/>,
    /// <paramref name="z"/>) from the tile centre clear (<see cref="ClearAside"/>), in place of the usual <see cref="ClearRadius"/>
    /// disc on the centre itself (<see cref="ClearCentre"/>): for an improvement whose parts lie to one side. Each is rounded to
    /// 0.02 and the offsets are cut to about 0.6; the radius is rounded up, so the disc still holds what it was given.</summary>
    public static int AsideClearing(double x, double z, double radius)
    {
        int limit = (1 << (DiscBits - 1)) - 1, mask = (1 << DiscBits) - 1;
        int dx = Math.Clamp((int)Math.Round(x / DiscUnit), -limit, limit), dz = Math.Clamp((int)Math.Round(z / DiscUnit), -limit, limit);
        // Rounding the centre moves it by up to half a unit each way: the radius grows to cover that.
        int r = Math.Min((int)Math.Ceiling((radius + Math.Sqrt(2) / 2 * DiscUnit) / DiscUnit), mask);
        return ClearAside | r << DiscShift | (dx & mask) << (DiscShift + DiscBits) | (dz & mask) << (DiscShift + 2 * DiscBits);
    }

    /// <summary>The disc a <see cref="ClearAside"/> tile keeps clear: about its offset and of its radius, in world units from the
    /// tile centre, as <see cref="AsideClearing"/> packed them.</summary>
    private static (double X, double Z, double Radius) AsideDisc(int flags)
    {
        int mask = (1 << DiscBits) - 1, r = flags >> DiscShift & mask;
        int Signed(int bits) => (bits ^ (1 << (DiscBits - 1))) - (1 << (DiscBits - 1));
        return (Signed(flags >> (DiscShift + DiscBits) & mask) * DiscUnit, Signed(flags >> (DiscShift + 2 * DiscBits) & mask) * DiscUnit, r * DiscUnit);
    }

    private const double Spacing = 0.2;
    /// <summary>Props keep this far from river banks, so no trunk stands in the water.</summary>
    private const double RiverMargin = 0.05;
    /// <summary>Multiplier on every appearance's scatter density (rocks excluded); a debug knob, 1 in normal play.</summary>
    public double DensityScale { get; init; } = 1;
    private readonly ConcurrentDictionary<(string Feature, string Terrain), (string? Set, double Density, FeatureLook? Look)> _appearances = new();
    private PeriodicNoise? _noise;
    private readonly ConcurrentDictionary<string, int> _modelCounts = new(StringComparer.Ordinal);
    /// <summary>A tile's share of a scatter spot: its main set and weight, and its understory set and the weight of
    /// that understory's draw in a spot the main sets leave empty.</summary>
    private readonly record struct Contributor(string? Set, double Weight, string? Understory, double UnderstoryWeight);

    /// <summary>Plan the half-open chunk rectangle. Cells divide the wrap period exactly; hashing wrapped cell
    /// coordinates makes the candidate lattice repeat without an extra row at the seam.</summary>
    public IReadOnlyList<ScatterInstance> Plan(TerrainChunk chunk, TerrainSnapshot snapshot, TerrainField field,
        TerrainPalette palette, IReadOnlyList<int>? extras = null)
    {
        int columns = Math.Max(1, (int)Math.Round(snapshot.Period / Spacing));
        double stepX = snapshot.Period / columns;
        var result = new List<ScatterInstance>();
        var contributors = new List<Contributor>(6);
        for (int row = (int)Math.Floor(chunk.Z0 / Spacing); row < Math.Ceiling(chunk.Z1 / Spacing); row++)
            for (int col = (int)Math.Floor(chunk.X0 / stepX); col < Math.Ceiling(chunk.X1 / stepX); col++)
            {
                int hashCol = snapshot.Grid.Spec.Wrap ? (col % columns + columns) % columns : col;
                double x = (col + 0.1 + 0.8 * Hash(hashCol, row, field.Seed, 1)) * stepX;
                double z = (row + 0.1 + 0.8 * Hash(hashCol, row, field.Seed, 2)) * Spacing;
                if (!chunk.Contains(x, z)) continue;
                var instance = Candidate(x, z, hashCol, row, snapshot, field, palette, extras, contributors);
                if (instance is { } prop) result.Add(prop);
            }
        AddSeaStacks(chunk, snapshot, field, result);
        AddCliffRocks(chunk, snapshot, field, result);
        AddFallLedges(chunk, snapshot, field, result);
        AddMouthClumps(chunk, snapshot, field, palette, result);
        return result;
    }

    /// <summary>Lone rocks off the foot of known cliffs, standing on their shoals with the base just under the surface.</summary>
    private void AddSeaStacks(TerrainChunk chunk, TerrainSnapshot snapshot, TerrainField field, List<ScatterInstance> result)
    {
        int models = ModelCount(SeaStackSet);
        if (models == 0) return;
        foreach (var stack in field.SeaStacks)
        {
            if (!chunk.Contains(stack.X, stack.Z) || Hidden(snapshot, stack.Tile)) continue;
            result.Add(new(SeaStackSet, Math.Min(models - 1, (int)(stack.Model * models)), (float)stack.X,
                (float)Math.Min(stack.Y - 0.01, -0.005), (float)stack.Z, (float)(stack.Yaw * Math.Tau),
                (float)(1.1 + 0.8 * stack.Scale), stack.Tile, Exact: true));
        }
    }

    /// <summary>The rock walls of known cliffs, coastal and inland: stretched rock columns from the ground to just above the
    /// bluff.</summary>
    private void AddCliffRocks(TerrainChunk chunk, TerrainSnapshot snapshot, TerrainField field, List<ScatterInstance> result)
    {
        int models = ModelCount(SeaStackSet);
        if (models == 0) return;
        foreach (var rock in field.CliffRocks(chunk.X0, chunk.X1, chunk.Z0, chunk.Z1))
        {
            if (!chunk.Contains(rock.X, rock.Z) || Hidden(snapshot, rock.Tile)) continue;
            result.Add(new(SeaStackSet, Math.Min(models - 1, (int)(rock.Model * models)), (float)rock.X, (float)rock.Y,
                (float)rock.Z, (float)rock.Yaw, (float)rock.Scale, rock.Tile, (float)rock.Stretch, Exact: true,
                TiltX: (float)rock.TiltX, TiltZ: (float)rock.TiltZ));
        }
    }

    /// <summary>The ledge rock on top of each waterfall's cliff, drawn by the chunk that holds the fall's corner, like its
    /// water (see <see cref="RiverMesher"/>).</summary>
    private void AddFallLedges(TerrainChunk chunk, TerrainSnapshot snapshot, TerrainField field, List<ScatterInstance> result)
    {
        if (field.Rivers.Falls.Count == 0 || ModelCount(FallLedgeSet) == 0) return;
        foreach (var fall in field.Rivers.Falls)
        {
            double x = snapshot.Grid.Spec.Wrap ? fall.X - snapshot.Period * Math.Floor(fall.X / snapshot.Period) : fall.X;
            if (!chunk.Contains(x, fall.Z)) continue;
            var ledge = field.LedgeOf(fall);
            if (Hidden(snapshot, ledge.Tile)) continue;
            result.Add(new(FallLedgeSet, 0, (float)(ledge.X + x - fall.X), (float)ledge.Y, (float)ledge.Z, (float)ledge.Yaw,
                (float)ledge.Scale, ledge.Tile, (float)ledge.Stretch, Exact: true));
        }
    }

    /// <summary>A clump of boulders and reeds over each corner where a river's bank meets the coast's beach (see
    /// <see cref="RiverMouths"/>), which hides the join of the two grounds. The boulders lie down the corner's seam to the
    /// sea in the stone the terrain names (<see cref="TerrainPaletteLayer.Boulders"/>, <see cref="BoulderSet"/>); the reeds stand a little
    /// upstream along the bank, and not on a coast of shore ice. A corner on the raised side of a wall whose foot the river
    /// runs along (see <see cref="UnderWall"/>) gets half the boulders, and none within <see cref="WallClear"/> of the
    /// wall's face: its rock columns stand there, and the boulders still hide the rest of the seam.</summary>
    private void AddMouthClumps(TerrainChunk chunk, TerrainSnapshot snapshot, TerrainField field, TerrainPalette palette,
        List<ScatterInstance> result)
    {
        if (field.Rivers.Curves.Count == 0) return;
        int reeds = ModelCount(ReedSet);
        foreach (var corner in field.MouthCorners)
        {
            if (!chunk.Contains(corner.X, corner.Z) || Hidden(snapshot, corner.Tile)) continue;
            var layer = palette.Layers[snapshot.Layer[corner.Tile]];
            string stone = BoulderSet(layer.Boulders);
            int boulders = ModelCount(stone);
            bool underWall = UnderWall(snapshot, corner.Tile);
            int count = boulders == 0 ? 0 : (int)Math.Clamp(MouthBoulders + BouldersPerSeam * corner.SeamLength, MouthBoulders, MaxMouthBoulders);
            if (underWall) count /= 2;
            for (int b = 0; b < count; b++)
            {
                // Strewn down the seam from the corner to the sea, thickest and biggest at the corner, from the water's
                // edge out over the bank's gravel where it meets the beach; those in the shallows break the sea's surface, and none
                // stands out in deeper water.
                double along = Math.Pow(Hash(corner.Key, b, field.Seed, 11), 1.4);
                var (sx, sz) = corner.AlongSeam(along);
                double across = -0.02 + 0.2 * Hash(corner.Key, b, field.Seed, 12), up = 0.05 * (Hash(corner.Key, b, field.Seed, 16) - 0.5);
                double x = sx + corner.UpX * up + corner.OutX * across, z = sz + corner.UpZ * up + corner.OutZ * across;
                // Under a wall, its rock columns keep the bank next to the face; the boulders cover the rest of the seam.
                if (underWall && field.DrawPoint(x, z, WallClear) is { NX: not 0 } or { NZ: not 0 }) continue;
                double ground = field.HeightAt(x, z);
                if (ground < -MouthBoulderDepth) continue;
                // Half buried on land, set into the slope with a little lean of its own; in the shallows they sit at the
                // surface, less deep so they still break it.
                bool flooded = field.Flooded(x, z);
                var (tiltX, tiltZ) = GroundTilt(field, x, z, Hash(corner.Key, b, field.Seed, 17), Hash(corner.Key, b, field.Seed, 18));
                result.Add(new(stone, Math.Min(boulders - 1, (int)(Hash(corner.Key, b, field.Seed, 13) * boulders)), (float)x,
                    (float)(flooded ? Math.Max(ground, 0) : ground), (float)z, (float)(Hash(corner.Key, b, field.Seed, 14) * Math.Tau),
                    (float)(0.5 + 0.5 * Hash(corner.Key, b, field.Seed, 15) + 0.5 * (1 - along)), corner.Tile, Exact: true,
                    TiltX: tiltX, TiltZ: tiltZ, Bury: (float)((flooded ? 0.15 : 0.3) + 0.15 * Hash(corner.Key, b, field.Seed, 19)),
                    Shadow: true));
            }
            if (reeds == 0 || layer.Shore == Shore.Ice) continue;
            for (int r = 0; r < MouthReeds; r++)
            {
                double up = 0.02 + 0.14 * Hash(corner.Key, r, field.Seed, 21), across = 0.0 + 0.09 * Hash(corner.Key, r, field.Seed, 22);
                double x = corner.X + corner.UpX * up + corner.OutX * across, z = corner.Z + corner.UpZ * up + corner.OutZ * across;
                result.Add(new(ReedSet, Math.Min(reeds - 1, (int)(Hash(corner.Key, r, field.Seed, 23) * reeds)), (float)x,
                    (float)field.HeightAt(x, z), (float)z, (float)(Hash(corner.Key, r, field.Seed, 24) * Math.Tau),
                    (float)(0.7 + 0.4 * Hash(corner.Key, r, field.Seed, 25)), corner.Tile, Exact: true));
            }
        }
    }

    /// <summary>The lean that sets a boulder into the ground at a point: the ground's own slope, plus up to
    /// <see cref="BoulderLean"/> radians in a direction of its own (<paramref name="angle"/> and <paramref name="lean"/> are
    /// hashes in [0, 1)).</summary>
    private static (float X, float Z) GroundTilt(TerrainField field, double x, double z, double angle, double lean)
    {
        var normal = field.NormalAt(x, z);
        double slope = Math.Acos(Math.Clamp(normal.Y, -1, 1)), across = Math.Sqrt(normal.X * normal.X + normal.Z * normal.Z);
        double tx = across > 1e-6 ? normal.X / across * slope : 0, tz = across > 1e-6 ? normal.Z / across * slope : 0;
        double own = lean * BoulderLean, turn = angle * Math.Tau;
        return ((float)(tx + Math.Cos(turn) * own), (float)(tz + Math.Sin(turn) * own));
    }

    /// <summary>Most lean a boulder takes of its own, in radians, on top of the ground's slope.</summary>
    private const double BoulderLean = 0.3;

    /// <summary>Whether a mouth corner's bank, on <paramref name="tile"/>, lies on the raised side of a wall whose foot
    /// carries the river: the tile lifts a cliff over an edge with a river on it. The wall's rock columns stand along that
    /// bank, and they win over the mouth's boulders next to the face, which would only crowd in among them.</summary>
    private static bool UnderWall(TerrainSnapshot snapshot, int tile) => (snapshot.CliffLifts[tile] & snapshot.Rivers[tile]) != 0;

    /// <summary>How far from a wall's drawn face, in world units, a mouth's boulders keep: clear of the rock columns
    /// standing against it.</summary>
    private const double WallClear = 0.2;

    /// <summary>Boulders on each mouth corner at least, more for each world unit of its seam, and at most.</summary>
    private const int MouthBoulders = 10, BouldersPerSeam = 20, MaxMouthBoulders = 30;

    /// <summary>Deepest the sea floor under a mouth boulder lies, in world units.</summary>
    private const double MouthBoulderDepth = 0.07;

    private const int MouthReeds = 6;

    /// <summary>Models of the boulders of each stone.</summary>
    public static string BoulderSet(Boulders stone) => stone == Boulders.Sandstone ? "sandstone" : "river_rocks";

    /// <summary>Models of the reeds at river mouths.</summary>
    public const string ReedSet = "reeds";

    /// <summary>The model of the rock a waterfall pours over; see <see cref="FallLedge"/>.</summary>
    public const string FallLedgeSet = "fall_ledges";

    /// <summary>Default models of sea stacks: the same rocks that lie at mountain feet, standing taller out of the sea.</summary>
    public const string SeaStackSet = "rocks";

    private ScatterInstance? Candidate(double x, double z, int col, int row, TerrainSnapshot snapshot,
        TerrainField field, TerrainPalette palette, IReadOnlyList<int>? extras, List<Contributor> contributors)
    {
        var hex = Hex.FromPixel(x, z, 1);
        if (!snapshot.TryTile(hex, out int tile)) return null;
        if (Hidden(snapshot, tile) || Cleared(x, z, hex, tile, extras)) return null;
        var (ox, oz) = field.Warp.Sample(x, z);
        var tri = HexBlend.CornerTriangle(x + ox * field.Tuning.WarpAmplitude, z + oz * field.Tuning.WarpAmplitude);
        var weights = HexBlend.Weights(tri.Lambda, field.Tuning.MaterialSharpness);
        if (CloudCovered(snapshot, tri, weights)) return null;
        double y = field.HeightAt(x, z);
        if (y <= 0.02 || field.Rivers.Near(x, z, RiverMargin)) return null;
        // Nothing grows on a cliff face.
        if (field.CliffAt(x, z) > 0.2 && field.NormalAt(x, z).Y < 0.8f) return null;
        Gather(contributors, snapshot, field, palette, tri, weights, x, y, z, Grove(field, x, z));
        double total = contributors.Sum(c => c.Weight);
        string set;
        if (Hash(col, row, field.Seed, 3) < total)
            set = Choose(contributors, Hash(col, row, field.Seed, 4) * total, c => c.Weight, c => c.Set);
        else
        {
            // The main draw left the spot empty: an understory may grow in it, on channels of its own, so the main props
            // of every set stay where they were.
            double under = contributors.Sum(c => c.UnderstoryWeight);
            if (Hash(col, row, field.Seed, 8) >= under) return null;
            set = Choose(contributors, Hash(col, row, field.Seed, 9) * under, c => c.UnderstoryWeight, c => c.Understory);
        }
        int model = (int)(Hash(col, row, field.Seed, 5) * ModelCount(set));
        return new(set, model, (float)x, (float)y, (float)z,
            (float)(Hash(col, row, field.Seed, 6) * Math.Tau),
            (float)(0.8 + Hash(col, row, field.Seed, 7) * 0.4), tile);
    }

    /// <summary>Slow noise in [0, 1] that gathers clumping props into groves: low values are glades.</summary>
    private double Grove(TerrainField field, double x, double z)
    {
        var noise = _noise;
        if (noise is null || noise.Period != field.Period) _noise = noise = new PeriodicNoise(field.Seed ^ 0x5ca7, field.Period);
        double n = noise.Fbm(x, z, 1.3, 2, salt: 3);
        return Math.Clamp((n + 0.18) / 0.36, 0, 1);
    }

    private void Gather(List<Contributor> contributors, TerrainSnapshot snapshot, TerrainField field,
        TerrainPalette palette, TileTriangle tri, Blend3 weights, double x, double y, double z, double grove)
    {
        contributors.Clear();
        for (int k = 0; k < 3; k++)
        {
            if (weights[k] <= 0) continue;
            int tile = snapshot.ClampedTile(tri[k]);
            var (set, density, look) = Appearance(snapshot.Feature[tile], snapshot.Terrain[tile], palette);
            if (look is not null)
            {
                if (!InRing(look, tri[k], x, z)) continue;
                double clumping = Math.Clamp(look.Clumping, 0, 100) / 100.0;
                density *= 1 - clumping + clumping * grove * grove * (3 - 2 * grove);
            }
            double main = set != null && ModelCount(set) > 0 ? weights[k] * density * DensityScale : 0;
            string? understory = look?.Understory is { } u && ModelCount(u) > 0 ? u : null;
            double under = understory is null ? 0 : weights[k] * Math.Clamp(look!.UnderstoryPercent, 0, 100) / 100.0;
            if (main > 0 || under > 0) contributors.Add(new(main > 0 ? set : null, main, understory, under));
        }
    }

    private (string? Set, double Density, FeatureLook? Look) Appearance(string? feature, string? terrain, TerrainPalette palette)
    {
        if (feature == null || terrain == null) return (null, 0, null);
        var key = (feature, terrain);
        if (_appearances.TryGetValue(key, out var cached)) return cached;
        var appearance = palette.ScatterFor(feature, terrain);
        return _appearances[key] = (appearance?.Scatter, Math.Clamp(appearance?.ScatterDensity ?? 0, 0, 100) / 100.0, appearance?.Look);
    }

    /// <summary>True when (x, z) lies in the look's prop ring around the tile centre (percent of the hex radius).</summary>
    private static bool InRing(FeatureLook look, Hex hex, double x, double z)
    {
        if (look.ScatterInner <= 0 && look.ScatterOuter >= 100) return true;
        var (cx, cz) = hex.ToPixel(1);
        double r = Math.Sqrt((x - cx) * (x - cx) + (z - cz) * (z - cz)) * 100;
        return r >= look.ScatterInner && r <= look.ScatterOuter;
    }

    private int ModelCount(string set)
    {
        if (_modelCounts.TryGetValue(set, out int count)) return count;
        return _modelCounts[set] = catalog.ScatterModels(set).Count;
    }

    private static bool CloudCovered(TerrainSnapshot snapshot, TileTriangle tri, Blend3 weights)
    {
        for (int k = 0; k < 3; k++)
            if (weights[k] > 0 && Hidden(snapshot, snapshot.ClampedTile(tri[k]))) return true;
        return false;
    }

    private static bool Hidden(TerrainSnapshot snapshot, int tile) =>
        snapshot.Sight[tile] == Sight.Hidden || snapshot.Relief[tile] == ReliefClass.Hidden;

    private static bool Cleared(double x, double z, Hex hex, int tile, IReadOnlyList<int>? extras)
    {
        int flags = extras?[tile] ?? 0;
        if ((flags & ClearTile) != 0) return true;
        if ((flags & (ClearCentre | ClearAside | ClearBonus)) == 0) return false;
        var (cx, cz) = hex.ToPixel(1);
        if ((flags & ClearCentre) != 0 && (x - cx) * (x - cx) + (z - cz) * (z - cz) < ClearRadius * ClearRadius) return true;
        if ((flags & ClearAside) != 0)
        {
            var (ux, uz, reach) = AsideDisc(flags);
            if ((x - cx - ux) * (x - cx - ux) + (z - cz - uz) * (z - cz - uz) < reach * reach) return true;
        }
        if ((flags & ClearBonus) == 0) return false;
        var (ox, oz) = BonusSpot.Offset(flags >> BonusShift & 7);
        double dx = x - cx - ox, dz = z - cz - oz, radius = (flags >> RadiusShift & (1 << RadiusBits) - 1) / 100.0;
        return dx * dx + dz * dz < radius * radius;
    }

    private static string Choose(List<Contributor> contributors, double pick, Func<Contributor, double> weight,
        Func<Contributor, string?> set)
    {
        string? last = null;
        foreach (var contributor in contributors)
        {
            if (weight(contributor) <= 0) continue;
            last = set(contributor);
            pick -= weight(contributor);
            if (pick < 0) return last!;
        }
        return last!;
    }

    private static double Hash(int col, int row, int seed, uint channel)
    {
        uint h = Hash32.Mix((uint)col * 0x8da6b343u ^ Hash32.Mix((uint)row * 0xd8163841u ^ (uint)seed));
        return Hash32.Mix(h ^ channel * 0x9e3779b9u) / 4294967296.0;
    }
}
