namespace Ariel.Client.Terrain;

/// <summary>
/// How a model with its front on its +Z side turns on its tile, so that front looks down the slope and the hill rises behind it. It turns only between <see cref="Least"/> and <see cref="Most"/>
/// from the way it was modelled, facing the default camera: a front the player cannot see is worse than one that looks
/// across the slope, and turned the other way its left end would run into the resource, which stands in the tile's back-left corner. A model laid out
/// the other way round, for a resource on the right, turns the other way.
/// </summary>
public static class DownhillTurn
{
    /// <summary>The furthest the model turns to either side, in radians.</summary>
    public const float Least = -0.08f, Most = 0.3f;
    /// <summary>Turns tried from one to the other.</summary>
    private const int Steps = 6;
    /// <summary>The ground is compared this far behind and in front of the tile centre.</summary>
    private const double Behind = 0.45, Before = 0.65;
    /// <summary>A fall smaller than this over that distance is level ground, where any turn will do.</summary>
    private const double Level = 0.06;

    /// <summary>The turn about the up axis (yaw 0 faces +Z) for the tile centred at (x, z): toward the greatest fall
    /// within reach, the nearer to <paramref name="usual"/> the better, so a lone round hill keeps about that turn; level
    /// ground keeps it, brought within reach.</summary>
    public static float Of(TerrainField field, double x, double z, float usual, bool mirrored = false)
    {
        var (least, most) = mirrored ? (-Most, -Least) : (Least, Most);
        usual = Math.Clamp(usual, least, most);
        float best = usual;
        double greatest = 0;
        for (int step = 0; step <= Steps; step++)
        {
            float yaw = least + (most - least) * step / Steps;
            double dx = Math.Sin(yaw), dz = Math.Cos(yaw);
            double fall = field.HeightAt(x - dx * Behind, z - dz * Behind) - field.HeightAt(x + dx * Before, z + dz * Before);
            if (fall < Level) continue;
            double worth = fall * Math.Cos(yaw - usual);
            if (worth > greatest) (best, greatest) = (yaw, worth);
        }
        return best;
    }

    /// <summary>The furthest down a slope a model stands from its tile's centre: its yard just reaches the tile's edge then.</summary>
    public const double Furthest = 0.13;
    /// <summary>About where a model's opening is, before its centre, and where its yard ends once it has moved.</summary>
    private const double Opening = 0.38, YardEnd = 1.0, WaterLevel = 0.0005;

    /// <summary>How far from its tile's centre toward its front a model turned by <paramref name="yaw"/> stands, so its opening is low in the
    /// slope and not near the hilltop: not at all on level ground, or where its yard would then stand in water.</summary>
    public static double Down(TerrainField field, double x, double z, float yaw)
    {
        double dx = Math.Sin(yaw), dz = Math.Cos(yaw);
        if (field.HeightAt(x + dx * YardEnd, z + dz * YardEnd) <= WaterLevel) return 0;
        return Furthest * DugIn.Hill(field.HeightAt, x + dx * Opening, z + dz * Opening, (dx, dz));
    }
}
