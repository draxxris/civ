using System.Numerics;

namespace Ariel.Client.Terrain;

/// <summary>
/// The ground a house keeps to itself, engine-free: crops stand in front of a house (toward the camera, +Z), never beside or
/// behind it. On the house's own ground everything as far back as its front is yard, for the cart, the haystacks and the
/// barrels. Ground that a road parts from the house, or that belongs to the next tile, is a field of its own and only keeps
/// <see cref="Around"/> clear of the house's sides and back.
/// </summary>
public readonly record struct HouseYard(GroundBox House)
{
    /// <summary>Clear ground before the front of the house, and round it on ground that is not its own.</summary>
    public const float Before = 0.08f, Around = 0.35f;

    /// <summary>How far forward the yard reaches: just past the house's foremost corner.</summary>
    public float Front => House.Centre.Y + MathF.Abs(House.Along.Y) * House.Half.X + MathF.Abs(House.Across.Y) * House.Half.Y + Before;

    /// <summary>Whether a point lies in the yard. <paramref name="own"/> says whether it is on the same ground as the
    /// house.</summary>
    public bool Holds(Vector2 p, bool own) => p.Y < Front && (own || House.DistanceSquared(p) < Around * Around);
}
