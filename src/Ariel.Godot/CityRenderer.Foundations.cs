using Ariel.Client.Terrain;
using Godot;

namespace Ariel.Client;

/// <summary>
/// Buildings on slopes stand on foundations. A building whose ground falls more than <see cref="MinDrop"/> under its
/// footprint has its floor raised to the highest ground there (<see cref="FloorOf"/>), so none of it sinks into the hill,
/// and stands on a stone plinth that fills down to the ground. Along the side where the plinth stands tallest, a stair
/// flight climbs beside the wall from the ground to the plinth top. Plinth and steps are the modern kit's unit stone
/// block, stretched; the city_tower shader lays its courses in world units, so stretching does not stretch the stones.
/// </summary>
internal sealed partial class CityRenderer
{
    /// <summary>The fall of the ground under a building beyond which it gets a foundation.</summary>
    private const float MinDrop = 0.008f;
    /// <summary>How far the plinth reaches past the footprint, how far it sinks below the lowest ground, the rise of one
    /// step, the stair flight's width and the longest tread.</summary>
    private const float PlinthMargin = 0.004f, PlinthSink = 0.012f, StepRise = 0.008f, StairWidth = 0.016f, MaxTread = 0.014f;

    private static readonly Color FoundationStone = new(0.78f, 0.75f, 0.68f);

    /// <summary>The height a building's floor stands at: the highest ground under it on a slope, else the lowest (its
    /// models reach a little below their floor, so a gentle slope needs no plinth).</summary>
    private float FloorOf(CitySite site, CityLot lot)
    {
        var (low, high) = GroundSpan(site, lot);
        return high - low > MinDrop ? high : low;
    }

    private void AddFoundation(Dictionary<string, Batch> batches, int siteIndex, CitySite site, CityLot lot)
    {
        var (low, high) = GroundSpan(site, lot);
        if (high - low <= MinDrop) return;
        var turn = new Basis(Vector3.Up, (float)lot.Yaw);
        float w = (float)lot.Width + 2 * PlinthMargin, d = (float)lot.Depth + 2 * PlinthMargin;
        uint seed = (uint)lot.Variant;
        Block(Vector2.Zero, w, d, low - PlinthSink, high);

        // The side whose ground is lowest: (outward normal, half the plinth across it, length along it), in the lot's frame.
        var sides = new[] { (new Vector2(1, 0), w / 2, d), (new Vector2(-1, 0), w / 2, d), (new Vector2(0, 1), d / 2, w), (new Vector2(0, -1), d / 2, w) };
        var (normal, half, length) = sides.MinBy(s => GroundAt(s.Item1 * (s.Item2 + StairWidth / 2)));
        var tangent = new Vector2(-normal.Y, normal.X);
        float foot = Mathf.Min(GroundAt(normal * (half + StairWidth / 2) - tangent * length * 0.42f),
            GroundAt(normal * (half + StairWidth / 2) + tangent * length * 0.42f));
        float height = high - foot;
        if (height < 1.5f * StepRise) return;
        int steps = Mathf.Clamp(Mathf.CeilToInt(height / StepRise), 2, 24);
        float tread = Mathf.Min(MaxTread, length * 0.9f / steps), flight = tread * steps;
        // A solid flight beside the wall: each step a block from below the ground to its tread, rising toward +tangent.
        for (int k = 0; k < steps; k++)
        {
            var at = normal * (half + StairWidth / 2) + tangent * (-flight / 2 + tread * (k + 0.5f));
            var size = normal.X != 0 ? new Vector2(StairWidth, tread) : new Vector2(tread, StairWidth);
            Block(at, size.X, size.Y, foot - PlinthSink, foot + height * (k + 1) / steps);
        }
        return;

        float GroundAt(Vector2 local)
        {
            var p = turn * new Vector3(local.X, 0, local.Y);
            return ground(site.Centre.X + (float)lot.X + p.X, site.Centre.Z + (float)lot.Z + p.Z);
        }

        // A stone block centred on a point of the lot's frame, sx by sz across, from y0 to y1 (world heights).
        void Block(Vector2 local, float sx, float sz, float y0, float y1)
        {
            var p = turn * new Vector3(local.X, 0, local.Y);
            var at = new Transform3D(turn * Basis.FromScale(new Vector3(sx, y1 - y0, sz)),
                new Vector3((float)lot.X + p.X, y0 - site.Centre.Y, (float)lot.Z + p.Z));
            Put(batches, siteIndex, site, _modernModels ??= LotModels.Load(LotModels.ModernPath), ModernMaterial(), "plinth", at,
                FoundationStone, FoundationStone, seed);
        }
    }
}
