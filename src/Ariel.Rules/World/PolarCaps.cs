using Ariel.Content;
using Ariel.Game;

namespace Ariel.Rules.World;

/// <summary>What a world's top and bottom edges are, and what the generator does about them. A whole globe made from
/// noise has true poles at its edges (<see cref="Globe"/>): its land thins toward them and the seas join over them. A
/// regional map, such as one continent, is cut out of a larger world (<see cref="Open"/>): its edges are not poles, so
/// nothing thins toward them and nothing caps them. A globe drawn from real geography but cropped short of the poles
/// (<see cref="Capped"/>) lays a cap of ice and snow along its edges, because its true poles lie beyond the map.
///
/// Climate itself is not decided here: every rule reads latitude from the map (<see cref="HexGrid.Latitude"/>), so a
/// regional map's band of latitudes already gives it the right snow, tundra and desert.
///
/// A mod's <see cref="IWorldShape"/> picks one of the three; the set is closed, as the generator relies on each.</summary>
public abstract class PolarCaps
{
    private protected PolarCaps() { }

    /// <summary>True poles at the top and bottom edges, as on a whole globe made from noise.</summary>
    public static PolarCaps Globe { get; } = new GlobeCaps();

    /// <summary>No poles: the edges cut through a larger world.</summary>
    public static PolarCaps Open { get; } = new OpenCaps();

    /// <summary>Poles beyond the edges of a cropped globe, capped with ice on the water and snow on the land of every row
    /// within <paramref name="degrees"/> of latitude of the top or bottom edge (at least the edge row itself).</summary>
    public static PolarCaps Capped(int degrees) => new EdgeCaps(degrees);

    /// <summary>How polar a tile is for land drawn from noise, from 0 at the equator to 90 at a pole: the generator lowers
    /// such land by it, so the seas open toward the poles.</summary>
    internal abstract int Polarity(HexGrid grid, TileId tile);

    /// <summary>Whether a tile lies on a polar edge, which land drawn from noise keeps away from.</summary>
    internal abstract bool AtPole(HexGrid grid, TileId tile);

    /// <summary>Lay the caps over the finished terrain, before features grow, so nothing else claims the capped tiles.</summary>
    internal virtual void Cover(HexGrid grid, Plot[] plots, ContentDb content) { }

    private static bool EdgeRow(HexGrid grid, TileId tile)
    {
        int row = grid.OffsetOf(tile).Row;
        return row == 0 || row == grid.Spec.Height - 1;
    }

    private sealed class GlobeCaps : PolarCaps
    {
        internal override int Polarity(HexGrid grid, TileId tile) => grid.Latitude(tile);
        internal override bool AtPole(HexGrid grid, TileId tile) => EdgeRow(grid, tile);
    }

    private sealed class OpenCaps : PolarCaps
    {
        internal override int Polarity(HexGrid grid, TileId tile) => 0;
        internal override bool AtPole(HexGrid grid, TileId tile) => false;
    }

    private sealed class EdgeCaps(int degrees) : PolarCaps
    {
        internal override int Polarity(HexGrid grid, TileId tile) => grid.Latitude(tile);
        internal override bool AtPole(HexGrid grid, TileId tile) => EdgeRow(grid, tile);

        internal override void Cover(HexGrid grid, Plot[] plots, ContentDb content)
        {
            int rows = CapRows(grid);
            foreach (var tile in grid.Tiles)
            {
                int row = grid.OffsetOf(tile).Row;
                if (row >= rows && row < grid.Spec.Height - rows) continue;
                var plot = plots[tile.Value];
                if (Geography.Water(content, plot)) plot.Feature = "world:ice";
                else if (plot.Kind != PlotKind.Peak) plot.Terrain = "world:snow";
            }
        }

        /// <summary>Rows each cap covers: those whose latitude lies within the cap's degrees of the edge row's.</summary>
        private int CapRows(HexGrid grid)
        {
            var spec = grid.Spec;
            int span = Math.Max(1, spec.NorthLatitude - spec.SouthLatitude);
            return Math.Max(1, degrees * (spec.Height - 1) / span);
        }
    }
}
