using Ariel.Content.Schema;

namespace Ariel.Client.Terrain;

/// <summary>
/// Where a resource (bonus) model stands on its tile, and how large it is drawn there. On an unworked tile, land or
/// sea (no improvement and no road), the model stands on the tile centre, at <see cref="ModelScale"/> times its authored size,
/// and may spread out to <see cref="OpenReach"/>: the resource fills the tile. Once something is built on the tile, the
/// model moves to one of six spots toward the tile corners (the back-left one first), so the improvement can stand on
/// the centre, and is drawn smaller where it would otherwise reach out of its tile (<see cref="CornerReach"/>). An
/// improvement whose parts ring the tile and leave its middle free (boats round a shoal) says how much room is there,
/// and the resource stays on the centre, drawn small enough to fit it (<see cref="ResourceStance"/>). The
/// centre is skipped when the model's footprint there meets a river, the shore or a steep face; a corner spot is skipped when it is near a river, on the wrong side of the shore (a land
/// resource in the water, a sea resource on the beach) or on a steep face. The scatter planner keeps a disc around the
/// model (<see cref="BonusPlace.ClearRadius"/>) free of trees and rocks.
/// </summary>
public static class BonusSpot
{
    /// <summary>Corner spots, in order of preference; <see cref="Centre"/> is the spot after them.</summary>
    public const int Count = 6;
    /// <summary>The first of them are the two back corners (<see cref="ResourceStance.Behind"/>).</summary>
    private const int Back = 2;
    /// <summary>The tile centre, where a resource on an unworked tile stands.</summary>
    public const int Centre = Count;
    /// <summary>Distance of a corner spot from the tile centre (corner radius 1, inner radius ~0.87).</summary>
    public const double Distance = 0.42;
    /// <summary>How much larger than authored the map draws a resource model, so it reads from the strategy camera
    /// (tools/art/resources authors them in the bonus kit's units).</summary>
    public const double ModelScale = 1.4;
    /// <summary>How far a centred model may reach from the tile centre, drawn: inside the tile's inner radius by
    /// a margin, so it never stands on the next tile's ground.</summary>
    public static readonly double OpenReach = Math.Sqrt(3) / 2 - 0.06;
    /// <summary>How far a model may reach from a corner spot, drawn, staying inside its own tile.</summary>
    public static readonly double CornerReach = Math.Sqrt(3) / 2 - Distance;
    /// <summary>The share of a model's reach kept clear of scatter props: a tree may stand among its outermost
    /// stones.</summary>
    private const double ClearShare = 0.85;
    /// <summary>The share of a centred model's reach checked against rivers and the shore.</summary>
    private const double FootprintShare = 0.8;
    /// <summary>Radius of a corner model's footprint checked against rivers and the shore.</summary>
    public const double Footprint = 0.16 * ModelScale;
    private const double RiverMargin = 0.06;
    /// <summary>A corner model needs ground above Shore; a sea model there needs the seabed below
    /// <see cref="SeaFloor"/>. A centred model's wide footprint need only stay on its own side of the water's edge
    /// (Waterline): flat lowland lies near Shore, and a coast's seabed shelves up to its beach, so most tiles would fail
    /// a footprint that wide.</summary>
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

    /// <summary>True when the spot lies on the right of its tile, so an improvement laid out for a resource on the left is
    /// laid out the other way round (see <see cref="ResourceStance.Behind"/>).</summary>
    public static bool OnRight(int spot) => Offset(spot).X > 0.1;

    /// <summary>How much larger than authored a model reaching <paramref name="reach"/> (authored units, from its
    /// origin across the ground) is drawn on a spot: <see cref="ModelScale"/> on the centre, and on a corner as much of
    /// it as keeps the model inside its tile. <paramref name="centreRoom"/> is the radius an improvement leaves free
    /// round the centre, which the model must fit; 0 when nothing is built there.</summary>
    public static double Scale(int spot, double reach, double centreRoom = 0)
    {
        if (reach <= 0) return ModelScale;
        if (spot == Centre) return centreRoom > 0 ? Math.Min(ModelScale, centreRoom / reach) : ModelScale;
        return Math.Min(ModelScale, CornerReach / reach);
    }

    /// <summary>Where a resource model reaching <paramref name="reach"/> (authored units) stands on the tile centred at
    /// (x, z) and how large it is drawn: on the centre when the tile is unworked (<paramref name="built"/> false)
    /// and the centre has no fault, otherwise on the best corner spot (<see cref="Choose"/>). A model that asks for a
    /// clearing (<paramref name="clearing"/>, authored units) wider than its own reach gets it. On a built tile the
    /// improvement's <paramref name="stance"/> may leave room for the model on the centre, where it then stays.</summary>
    public static BonusPlace Place(TerrainField field, double x, double z, bool water, double reach, bool built,
        double clearing = 0, ResourceStance? stance = null)
    {
        stance ??= ResourceStance.Usual;
        // One made for its improvement fills the room it is given, however large.
        double centred = built && stance.Fixed && stance.Room > 0 && reach > 0 ? stance.Room / reach : Scale(Centre, reach, built ? stance.Room : 0);
        bool open = (built && stance.Fixed) || ((!built || stance.Room > 0)
            && Penalty(field, x, z, water, reach * centred * FootprintShare, water ? -Waterline : Waterline) == 0);
        int spot = open ? Centre : Choose(field, x, z, water, built && stance.Behind ? Back : Count);
        double scale = open ? centred : Scale(spot, reach);
        return new BonusPlace(spot, scale, Math.Max(reach * ClearShare, clearing) * scale);
    }

    /// <summary>True for a resource that can appear on the map: one that some terrain or feature may carry. Manufactured
    /// resources (and future goods that only buildings make) have neither and never get a model.</summary>
    public static bool OnMap(BonusDef bonus) => bonus.Terrains.Values.Any(v => v) || bonus.Features.Values.Any(v => v);

    /// <summary>The best corner spot on the tile centred at (x, z): the first one without a fault, otherwise the one
    /// with the lightest faults (river, then shore, then slope). Only the first <paramref name="spots"/> are tried.</summary>
    public static int Choose(TerrainField field, double x, double z, bool water, int spots = Count)
    {
        int best = 0, bestPenalty = int.MaxValue;
        for (int spot = 0; spot < spots; spot++)
        {
            var (ox, oz) = Offset(spot);
            int penalty = Penalty(field, x + ox, z + oz, water, Footprint, water ? SeaFloor : Shore);
            if (penalty == 0) return spot;
            if (penalty < bestPenalty) (best, bestPenalty) = (spot, penalty);
        }
        return best;
    }

    /// <summary>The faults of a spot whose model's footprint reaches <paramref name="footprint"/> round it: 4 for a
    /// river, 2 for the wrong side of the shore (land at or below <paramref name="shore"/>, a seabed above it), 1 for a steep face.</summary>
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
            if (water ? h > shore : h <= shore) penalty |= 2;
        }
        if (!water && field.NormalAt(x, z).Y < Steep) penalty |= 1;
        return penalty;
    }
}

/// <summary>Where a resource model stands on its tile (a <see cref="BonusSpot"/> spot: a corner or
/// <see cref="BonusSpot.Centre"/>), how much larger than authored it is drawn there, and the radius round the spot
/// kept clear of scatter props.</summary>
public readonly record struct BonusPlace(int Spot, double Scale, double ClearRadius);
