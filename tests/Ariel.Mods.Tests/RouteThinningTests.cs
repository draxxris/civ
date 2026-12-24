using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class RouteThinningTests
{
    private static readonly HexGrid Grid = new(new MapSpec(20, 20));

    /// <summary>Random networks of mixed looks with cities and rivers: both ends agree on every link, and hiding links
    /// never splits a network. With one look and no cities or rivers, no tile keeps more than four links.</summary>
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Thinning_keeps_networks_connected_and_junctions_small(bool mixed)
    {
        var random = new Random(1);
        for (int round = 0; round < 40; round++)
        {
            var nodes = new RouteNode?[Grid.Count];
            var rivers = new int[Grid.Count];
            double density = 0.2 + 0.8 * random.NextDouble();
            foreach (var tile in Grid.Tiles)
            {
                if (random.NextDouble() < density)
                    nodes[tile.Value] = mixed
                        ? new RouteNode((RouteLook)random.Next(8), random.Next(10) == 0)
                        : new RouteNode(RouteLook.Road, false);
                if (mixed) rivers[tile.Value] = random.Next(64) & random.Next(64);
            }
            bool River(TileId tile, int d) => (rivers[tile.Value] & 1 << d) != 0
                || Grid.Neighbor(tile, d) is TileId n && (rivers[n.Value] & 1 << (d + 3) % 6) != 0;
            var all = new Union(Grid.Count);
            var drawn = new Union(Grid.Count);
            foreach (var tile in Grid.Tiles)
            {
                if (nodes[tile.Value] == null) continue;
                int links = 0;
                for (int d = 0; d < 6; d++)
                {
                    if (Grid.Neighbor(tile, d) is not TileId other || nodes[other.Value] == null) continue;
                    bool hidden = RouteThinning.Hidden(Grid, tile, d, t => nodes[t.Value], River);
                    Assert.Equal(hidden, RouteThinning.Hidden(Grid, other, (d + 3) % 6, t => nodes[t.Value], River));
                    all.Join(tile.Value, other.Value);
                    if (hidden) continue;
                    drawn.Join(tile.Value, other.Value);
                    links++;
                }
                if (!mixed) Assert.True(links <= 4, $"round {round}: tile {tile.Value} draws {links} links");
            }
            foreach (var tile in Grid.Tiles)
                Assert.True(drawn.Root(tile.Value) == drawn.Root(all.Root(tile.Value)), $"round {round}: tile {tile.Value} cut off");
        }
    }

    /// <summary>A better road through a filled area of a lesser one, along any axis: its tiles keep four arms.</summary>
    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    [InlineData(2)]
    public void A_better_road_through_a_filled_area_keeps_four_arms(int axis)
    {
        var line = new HashSet<TileId> { Grid.TileAt(10, 10) };
        foreach (int d in (int[])[axis, axis + 3])
            for (var (tile, i) = (Grid.TileAt(10, 10), 0); i < 4; i++) line.Add(tile = Grid.Neighbor(tile, d)!.Value);
        RouteNode? Node(TileId t) => new RouteNode(line.Contains(t) ? RouteLook.Railroad : RouteLook.Road, false);

        var middle = Grid.TileAt(10, 10);
        var drawn = Enumerable.Range(0, 6).Where(d => !RouteThinning.Hidden(Grid, middle, d, Node, (_, _) => false)).ToArray();

        Assert.Equal(4, drawn.Length);
        Assert.Contains(axis, drawn);
        Assert.Contains(axis + 3, drawn);
    }

    private sealed class Union(int count)
    {
        private readonly int[] _parent = Enumerable.Range(0, count).ToArray();
        public int Root(int i) => _parent[i] == i ? i : _parent[i] = Root(_parent[i]);
        public void Join(int a, int b) => _parent[Root(a)] = Root(b);
    }
}
