using System.Numerics;
using System.Runtime.CompilerServices;

namespace Ariel.Client.Terrain;

/// <summary>
/// The free ground of one tile that roads run through, engine-free: a raster over the tile whose places are numbered by the
/// piece of ground they belong to. Roads (and rivers and the sea) cut the tile into pieces; two places are in the same
/// piece when free ground joins them, so whatever keeps to one piece never crosses a road. Buildings are taken out later
/// (<see cref="Clear"/>) and leave the pieces as they are.
/// </summary>
public sealed class TileGround
{
    /// <summary>The distance between two places of the raster. A point is judged by its nearest place, at most
    /// <see cref="Error"/> away, which whoever says what is taken has to allow for.</summary>
    public const float Step = 0.03f;
    /// <summary>How far a point may lie from the place that answers for it.</summary>
    public const float Error = Step * 0.7072f;
    /// <summary>Two roads whose lines differ by less than this (radians) share one axis: the two halves of a road straight
    /// through the tile, which swerves a little.</summary>
    private const float SameAxis = 0.3f;
    private const int Half = 33, Side = 2 * Half + 1;
    private const sbyte Unmarked = -2;

    private readonly sbyte[] _piece = new sbyte[Side * Side];

    /// <summary>The tile's centre.</summary>
    public Vector2 Centre { get; }

    /// <summary>The pieces the roads leave, numbered from 0.</summary>
    public int Pieces { get; }

    /// <summary>The lines of the tile's roads, each a unit vector pointing to the right of the screen: from where the roads
    /// meet to where each leaves the tile; or the usual line of a tile whose road leads nowhere.</summary>
    public IReadOnlyList<Vector2> Axes { get; }

    /// <summary>The ground of the tile of <paramref name="roads"/>. <paramref name="taken"/> says whether a point of it is not free:
    /// a road, a river, the sea. <paramref name="usual"/> is the line things are set along where no road gives one (a unit vector).</summary>
    public TileGround(RouteTilePlan roads, Vector2 usual, Func<Vector2, bool> taken)
    {
        Centre = roads.Centre;
        Axes = AxesOf(roads) is { Count: > 0 } axes ? axes : [Rightward(usual)];
        for (int i = 0; i < _piece.Length; i++)
        {
            var p = PlaceAt(i);
            _piece[i] = CropPlan.Inside(p - Centre) && !taken(p) ? Unmarked : (sbyte)-1;
        }
        var reached = new Stack<int>();
        for (int i = 0; i < _piece.Length; i++)
        {
            // A tile has six roads at most; whatever a river cuts off beyond the last number stays unused.
            if (_piece[i] != Unmarked || Pieces == sbyte.MaxValue) continue;
            var piece = (sbyte)Pieces++;
            void Reach(int to)
            {
                if (_piece[to] != Unmarked) return;
                _piece[to] = piece;
                reached.Push(to);
            }
            Reach(i);
            // The raster's rim lies outside the tile, so every place reached has all four neighbours.
            while (reached.TryPop(out int at))
            {
                Reach(at - 1);
                Reach(at + 1);
                Reach(at - Side);
                Reach(at + Side);
            }
        }
        for (int i = 0; i < _piece.Length; i++) _piece[i] = Math.Max(_piece[i], (sbyte)-1);
    }

    /// <summary>The piece of ground a point lies on, or -1 where it is not free or outside the tile.</summary>
    [MethodImpl(MethodImplOptions.AggressiveInlining)]
    public int PieceAt(Vector2 p)
    {
        int x = (int)MathF.Round((p.X - Centre.X) / Step) + Half, y = (int)MathF.Round((p.Y - Centre.Y) / Step) + Half;
        return (uint)x < Side && (uint)y < Side ? _piece[y * Side + x] : -1;
    }

    /// <summary>The places of the raster, <paramref name="every"/>th in each direction, that lie on free ground.</summary>
    public IEnumerable<Vector2> Places(int every)
    {
        for (int y = Half % every; y < Side; y += every)
            for (int x = Half % every; x < Side; x += every)
                if (_piece[y * Side + x] >= 0) yield return PlaceAt(y * Side + x);
    }

    /// <summary>Takes more ground out of the pieces: what buildings stand on.</summary>
    public void Clear(Func<Vector2, bool> taken)
    {
        for (int i = 0; i < _piece.Length; i++)
            if (_piece[i] >= 0 && taken(PlaceAt(i))) _piece[i] = -1;
    }

    private Vector2 PlaceAt(int index) => Centre + new Vector2(index % Side - Half, index / Side - Half) * Step;

    private static List<Vector2> AxesOf(RouteTilePlan roads)
    {
        var axes = new List<Vector2>();
        foreach (var road in roads.Paths)
        {
            var along = road.Samples[0].Position - road.Samples[^1].Position;
            if (along.LengthSquared() < 1e-6f) continue;
            along = Rightward(Vector2.Normalize(along));
            int same = axes.FindIndex(a => MathF.Abs(Vector2.Dot(Vector2.Normalize(a), along)) > MathF.Cos(SameAxis));
            if (same < 0) axes.Add(along);
            else axes[same] += Vector2.Dot(axes[same], along) < 0 ? -along : along;
        }
        return axes.ConvertAll(a => Rightward(Vector2.Normalize(a)));
    }

    private static Vector2 Rightward(Vector2 along) => along.X < 0 ? -along : along;
}
