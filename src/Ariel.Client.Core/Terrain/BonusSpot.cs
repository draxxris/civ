using Ariel.Content.Schema;

namespace Ariel.Client.Terrain;

/// <summary>
/// Where a resource (bonus) model stands on its tile, and how large it is drawn there. On an unworked land tile (no
/// improvement and no road) the model stands on the tile centre, at <see cref="ModelScale"/> times its authored size,
/// and may spread out to <see cref="OpenReach"/>: the resource fills the tile. Once something is built on the tile, the
/// model moves to one of six spots toward the tile corners (the back-left one first), so the improvement can stand on
/// the centre, and is drawn smaller where it would otherwise reach out of its tile (<see cref="CornerReach"/>). Sea
/// resources always stand on a corner spot. The centre is skipped when the model's footprint there meets a river, the
/// shore or a steep face; a corner spot is skipped when it is near a river, on the wrong side of the shore (a land
/// resource in the water, a sea resource on the beach) or on a steep face. The scatter planner keeps a disc around the
/// model (<see cref="BonusPlace.ClearRadius"/>) free of trees and rocks.
/// </summary>
public static class BonusSpot
{
    /// <summary>Corner spots, in order of preference; <see cref="Centre"/> is the spot after them.</summary>
    public const int Count = 6;
    /// <summary>The tile centre, where a resource on an unworked land tile stands.</summary>
    public const int Centre = Count;
    /// <summary>Distance of a corner spot from the tile centre (corner radius 1, inner radius ~0.87).</summary>
    public const double Distance = 0.42;
    /// <summary>How much larger than authored the map draws a resource model, so it reads from the strategy camera
    /// (tools/art/resources authors them in the bonus kit's units).</summary>
    public const double ModelScale = 1.4;
    /// <summary>How far a centred land model may reach from the tile centre, drawn: inside the tile's inner radius by
    /// a margin, so it never stands on the next tile's ground.</summary>
    public static readonly double OpenReach = Math.Sqrt(3) / 2 - 0.06;
    /// <summary>How far a model may reach from a corner spot, drawn, staying inside its own tile.</summary>
    public static readonly double CornerReach = Math.Sqrt(3) / 2 - Distance;
    /// <summary>How much further a sea model may reach from its corner spot, over open water.</summary>
    public const double SeaOverreach = 0.2;
    /// <summary>The share of a model's reach kept clear of scatter props: a tree may stand among its outermost
    /// stones.</summary>
    private const double ClearShare = 0.85;
    /// <summary>The share of a centred model's reach checked against rivers and the shore.</summary>
    private const double FootprintShare = 0.8;
    /// <summary>Radius of a corner model's footprint checked against rivers and the shore.</summary>
    public const double Footprint = 0.16 * ModelScale;
    private const double RiverMargin = 0.06;
    /// <summary>A corner model needs ground above Shore; sea models need the seabed below <see cref="SeaFloor"/>. A
    /// centred model's wide footprint need only stay out of the water (above Waterline): flat lowland lies near
    /// Shore, so most of it would fail a footprint that wide.</summary>
    private const double Shore = 0.02, Waterline = 0.002, SeaFloor = -0.04;
    private const float Steep = 0.55f;

    // Back-left, back-right, front-left, front-right, back, front: +Z faces the default camera.
    private static readonly double[] Angles = [210, 330, 150, 30, 270, 90];

    /// <summary>The offset of a spot from the tile centre.</summary>
    public static (double X, double Z) Offset(int spot)
    {
        if (spot == Centre) return (0, 0);
        double a = Angles[spot] * Math.PI / 180;
        return (Math.Cos(a) * Distance, Math.Sin(a) * Distance);
    }

    /// <summary>How much larger than authored a model reaching <paramref name="reach"/> (authored units, from its
    /// origin across the ground) is drawn on a spot: <see cref="ModelScale"/> on the centre, and on a corner as much of
    /// it as keeps the model inside its tile.</summary>
    public static double Scale(int spot, double reach, bool water)
    {
        if (spot == Centre || reach <= 0) return ModelScale;
        double room = CornerReach + (water ? SeaOverreach : 0);
        return Math.Min(ModelScale, room / reach);
    }

    /// <summary>Where a resource model reaching <paramref name="reach"/> (authored units) stands on the tile centred at
    /// (x, z) and how large it is drawn: on the centre when the tile is unworked land (<paramref name="built"/> false)
    /// and the centre has no fault, otherwise on the best corner spot (<see cref="Choose"/>). A model that asks for a
    /// clearing (<paramref name="clearing"/>, authored units) wider than its own reach gets it.</summary>
    public static BonusPlace Place(TerrainField field, double x, double z, bool water, double reach, bool built,
        double clearing = 0)
    {
        int spot = !water && !built && Penalty(field, x, z, water, reach * ModelScale * FootprintShare, Waterline) == 0
            ? Centre : Choose(field, x, z, water);
        double scale = Scale(spot, reach, water);
        return new BonusPlace(spot, scale, Math.Max(reach * ClearShare, clearing) * scale);
    }

    /// <summary>True for a resource that can appear on the map: one that some terrain or feature may carry. Manufactured
    /// resources (and future goods that only buildings make) have neither and never get a model.</summary>
    public static bool OnMap(BonusDef bonus) => bonus.Terrains.Values.Any(v => v) || bonus.Features.Values.Any(v => v);

    /// <summary>The best corner spot on the tile centred at (x, z): the first one without a fault, otherwise the one
    /// with the lightest faults (river, then shore, then slope).</summary>
    public static int Choose(TerrainField field, double x, double z, bool water)
    {
        int best = 0, bestPenalty = int.MaxValue;
        for (int spot = 0; spot < Count; spot++)
        {
            var (ox, oz) = Offset(spot);
            int penalty = Penalty(field, x + ox, z + oz, water, Footprint, Shore);
            if (penalty == 0) return spot;
            if (penalty < bestPenalty) (best, bestPenalty) = (spot, penalty);
        }
        return best;
    }

    /// <summary>The faults of a spot whose model's footprint reaches <paramref name="footprint"/> round it: 4 for a
    /// river, 2 for the wrong side of the shore (land at or below <paramref name="shore"/>), 1 for a steep face.</summary>
    private static int Penalty(TerrainField field, double x, double z, bool water, double footprint, double shore)
    {
        int penalty = 0;
        for (int k = -1; k < 6; k++)
        {
            double px = x, pz = z;
            if (k >= 0)
            {
                double a = k * Math.PI / 3;
                px += Math.Cos(a) * footprint;
                pz += Math.Sin(a) * footprint;
            }
            if (field.Rivers.Near(px, pz, RiverMargin)) penalty |= 4;
            double h = field.HeightAt(px, pz);
            if (water ? h > SeaFloor : h <= shore) penalty |= 2;
        }
        if (!water && field.NormalAt(x, z).Y < Steep) penalty |= 1;
        return penalty;
    }
}

/// <summary>Where a resource model stands on its tile (a <see cref="BonusSpot"/> spot: a corner or
/// <see cref="BonusSpot.Centre"/>), how much larger than authored it is drawn there, and the radius round the spot
/// kept clear of scatter props.</summary>
public readonly record struct BonusPlace(int Spot, double Scale, double ClearRadius);
