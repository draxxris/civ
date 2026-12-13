using Ariel.Content.Schema;

namespace Ariel.Rules.World;

/// <summary>The named biomes a map of real geography knows (the Gobi, the Great Plains, the Amazon), in the order an atlas
/// lays them: a later kind wins a cell where two overlap.</summary>
internal enum Biome : byte { None, Plains, Grassland, Tundra, Desert, Wetland, Rainforest }

/// <summary>How much of each tile lies in each named biome, 0..1000 by kind (<see cref="IWorldShape.Biomes"/>), and the
/// lean that gives the world pipeline: it moves the moisture and climate fields toward the biome, so the seed's noise
/// still draws each tile and the biome's ragged edge. Plains and grassland pull the moisture into their terrain's band,
/// and so does a rainforest, into the grassland's, where it grows jungle; tundra makes the land colder; a desert dries
/// it, even outside the usual desert latitudes (the Gobi lies far north of them); a wetland soaks it toward marsh. Open land (plains, desert) grows less
/// forest.</summary>
internal sealed class BiomeLeans
{
    /// <summary>How far plains, grassland and rainforest pull a tile's moisture toward the middle of their band, in
    /// percent, for a tile wholly inside one.</summary>
    private const int PullPercent = 80;
    /// <summary>Moisture taken from a tile wholly inside a desert, on the 0..999 noise scale.</summary>
    private const int DesertDrying = 450;
    /// <summary>Moisture added to a tile wholly inside a wetland.</summary>
    private const int WetlandSoak = 350;
    /// <summary>Degrees of latitude added to a tile's climate wholly inside a tundra.</summary>
    private const int TundraChill = 12;
    /// <summary>Share of a tile, of 1000, a biome must cover to stand outside its usual latitudes (a desert north of the
    /// desert band, jungle outside the jungle band).</summary>
    private const int Holds = 500;
    /// <summary>Forest a tile wholly inside open land (plains or desert) keeps, in percent of its usual chance.</summary>
    private const int OpenForestPercent = 20;
    private const string Jungle = "world:jungle", Forest = "world:forest";

    private readonly int[][] _shares;

    internal BiomeLeans(int count)
    {
        _shares = Enumerable.Range(0, Enum.GetValues<Biome>().Length).Select(_ => new int[count]).ToArray();
        ClimateDegrees = new int[count];
    }

    /// <summary>Degrees each tile's climate lies from its map latitude, added to its distance from the equator: land the
    /// map draws away from where it really lies keeps its real climate.</summary>
    internal int[] ClimateDegrees { get; }

    /// <summary>Share of a tile, 0..1000, inside a biome.</summary>
    internal int[] this[Biome biome] => _shares[(int)biome];

    /// <summary>Lean the moisture noise (0..999) and the climate shifts (degrees of latitude) toward each tile's biomes.</summary>
    internal void Lean(int[] moisture, int[] climate, HexOverridesDef tuning)
    {
        int plains = (tuning.DesertMoisture + tuning.PlainsMoisture) / 2, grass = (tuning.PlainsMoisture + tuning.MarshMoisture) / 2;
        for (int i = 0; i < moisture.Length; i++)
        {
            int m = moisture[i];
            m += (plains - m) * this[Biome.Plains][i] * PullPercent / 100_000;
            m += (grass - m) * Math.Min(1000, this[Biome.Grassland][i] + this[Biome.Rainforest][i]) * PullPercent / 100_000;
            m -= this[Biome.Desert][i] * DesertDrying / 1000;
            m += this[Biome.Wetland][i] * WetlandSoak / 1000;
            moisture[i] = Math.Clamp(m, 0, 999);
            climate[i] += this[Biome.Tundra][i] * TundraChill / 1000 + ClimateDegrees[i];
        }
    }

    /// <summary>Whether a tile lies far enough inside a desert to be desert at any latitude short of the tundra.</summary>
    internal bool DesertAnywhere(int tile) => this[Biome.Desert][tile] >= Holds;

    /// <summary>A feature's chance on a tile (of 10000) leaned toward its biomes, and whether the tile lies in the feature's
    /// climate band: jungle grows thick in a rainforest, whatever its latitude, and forest thins on open land.</summary>
    internal (int Appearance, bool InBand) Feature(string feature, int tile, int appearance, bool inBand)
    {
        int rain = this[Biome.Rainforest][tile];
        if (feature == Jungle && rain > 0)
            return (appearance + (10_000 - appearance) * rain / 1000, inBand || rain >= Holds);
        int open = Math.Min(1000, this[Biome.Plains][tile] + this[Biome.Desert][tile]);
        if (feature == Forest && open > 0)
            return (appearance * (1000 - open * (100 - OpenForestPercent) / 100) / 1000, inBand);
        return (appearance, inBand);
    }
}
