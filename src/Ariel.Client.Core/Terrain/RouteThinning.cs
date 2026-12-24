using Ariel.Game;

namespace Ariel.Client.Terrain;

/// <summary>What <see cref="RouteThinning"/> needs of a tile with a route.</summary>
public readonly record struct RouteNode(RouteLook Look, bool City);

/// <summary>
/// Leaves some links between neighbouring route tiles undrawn, so junctions have fewer arms and filled areas are not a
/// mesh of triangles. Drawing only: movement and trade still use every link.
/// Links rank by the lower look of their two ends, then by a draw fixed for that pair of tiles, so a filled area comes
/// out irregular and never changes between redraws. A link is hidden when a tile next to both its ends has a route and
/// both links to it outrank this one, so one can still go round in two steps. Every hidden link is stood in for by higher
/// ones, so the drawn network stays connected and no tile is stranded. Most tiles keep four links or fewer, but not all:
/// in a filled area of one look about one in seventeen keeps five or six.
/// A detour must not look worse than the link it replaces, so a link into a city is always drawn, as is one whose detour
/// would be through a city or would cross more rivers.
/// </summary>
public static class RouteThinning
{
    /// <summary>Whether the link from <paramref name="tile"/> toward <paramref name="direction"/> is left undrawn. Both
    /// ends of a link get the same answer. <paramref name="node"/> is null for a tile without a route;
    /// <paramref name="river"/> says whether a river runs along the edge of a tile in a direction.</summary>
    public static bool Hidden(HexGrid grid, TileId tile, int direction, Func<TileId, RouteNode?> node,
        Func<TileId, int, bool> river)
    {
        if (grid.Neighbor(tile, direction) is not TileId other) return false;
        if (node(tile) is not { City: false } from || node(other) is not { City: false } to) return false;
        long rank = Rank(from.Look, to.Look, tile, other, direction);
        int crossings = river(tile, direction) ? 1 : 0;
        foreach (int turn in (ReadOnlySpan<int>)[1, 5])
        {
            // The tile next to both ends lies one direction over from the link; from there the other end is one more over.
            int first = (direction + turn) % 6, second = (direction + 6 - turn) % 6;
            if (grid.Neighbor(tile, first) is not TileId via || node(via) is not { City: false } detour) continue;
            if (Rank(from.Look, detour.Look, tile, via, first) < rank || Rank(detour.Look, to.Look, via, other, second) < rank) continue;
            if ((river(tile, first) ? 1 : 0) + (river(via, second) ? 1 : 0) <= crossings) return true;
        }
        return false;
    }

    /// <summary>The three links of a triangle lie on three axes (direction % 3), which settles equal draws.</summary>
    private static long Rank(RouteLook a, RouteLook b, TileId from, TileId to, int direction)
    {
        uint draw = Hash32.Mix(Hash32.Mix((uint)Math.Min(from.Value, to.Value)) ^ (uint)Math.Max(from.Value, to.Value));
        return (long)(a < b ? a : b) << 40 | (long)draw << 2 | (uint)(direction % 3);
    }
}
