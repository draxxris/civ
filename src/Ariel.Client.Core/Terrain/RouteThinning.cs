using Ariel.Game;

namespace Ariel.Client.Terrain;

/// <summary>What <see cref="RouteThinning"/> needs of a tile with a route.</summary>
public readonly record struct RouteNode(RouteLook Look, bool City);

/// <summary>
/// Leaves some links between neighbouring route tiles undrawn, so junctions have fewer arms and filled areas are not a
/// mesh of triangles. Drawing only: movement and trade still use every link.
/// Links rank by the lower look of their two ends, then by axis (<c>Hex.Directions</c> d % 3). A link is hidden when a
/// tile next to both its ends has a route and both links to it outrank this one, so one can still go round in two steps.
/// The three links of such a triangle lie on three axes, so no two rank alike. Every hidden link is stood in for by
/// higher ones, so the drawn network stays connected and no tile is stranded. Where all looks are alike this hides
/// links of the <see cref="WeakAxis"/> only, and leaves a tile at most four.
/// A detour must not look worse than the link it replaces, so these links are drawn even where that gives a tile five or
/// six: a link into a city, and a link whose detour would be through a city or would cross more rivers.
/// </summary>
public static class RouteThinning
{
    /// <summary>The axis whose links rank lowest.</summary>
    public const int WeakAxis = 1;

    /// <summary>Whether the link from <paramref name="tile"/> toward <paramref name="direction"/> is left undrawn. Both
    /// ends of a link get the same answer. <paramref name="node"/> is null for a tile without a route;
    /// <paramref name="river"/> says whether a river runs along the edge of a tile in a direction.</summary>
    public static bool Hidden(HexGrid grid, TileId tile, int direction, Func<TileId, RouteNode?> node,
        Func<TileId, int, bool> river)
    {
        if (grid.Neighbor(tile, direction) is not TileId other) return false;
        if (node(tile) is not { City: false } from || node(other) is not { City: false } to) return false;
        int rank = Rank(from.Look, to.Look, direction);
        int crossings = river(tile, direction) ? 1 : 0;
        foreach (int turn in (ReadOnlySpan<int>)[1, 5])
        {
            // The tile next to both ends lies one direction over from the link; from there the other end is one more over.
            int first = (direction + turn) % 6, second = (direction + 6 - turn) % 6;
            if (grid.Neighbor(tile, first) is not TileId via || node(via) is not { City: false } detour) continue;
            if (Rank(from.Look, detour.Look, first) < rank || Rank(detour.Look, to.Look, second) < rank) continue;
            if ((river(tile, first) ? 1 : 0) + (river(via, second) ? 1 : 0) <= crossings) return true;
        }
        return false;
    }

    private static int Rank(RouteLook a, RouteLook b, int direction) =>
        (int)(a < b ? a : b) * 3 + (direction % 3 - WeakAxis + 3) % 3;
}
