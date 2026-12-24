using Ariel.Content.Schema;
using Godot;

namespace Ariel.Client;

/// <summary>
/// How a unit's model meets the ground, the one place that decides it. <see cref="ModelCache"/> sets the model's height
/// under its actor from <see cref="ModelLift"/>, so that a land unit's base ends a hair below the surface; on uneven ground
/// <see cref="Seat"/> settles and tips the whole figure to fit what it stands on. Ships, aircraft and units that hover
/// (<see cref="UnitFooting.Hover"/>) keep the height their models were authored at, raised by any
/// <see cref="UnitDef.ModelAltitude"/>, and are never settled. Those with a <see cref="Lean"/> still tip a little with the
/// ground below them.
/// </summary>
/// <param name="Grounded">Whether the unit stands on the ground at all.</param>
/// <param name="Middle">The middle of the base that touches the ground (x, z), in actor space.</param>
/// <param name="Half">Half that base's width and length, in actor space.</param>
/// <param name="Bite">How far the base lies below the surface, in world units.</param>
/// <param name="Altitude">How high a model that is not grounded flies above its authored height, in world units.</param>
/// <param name="Lean">The share of the ground's slope a hovering figure or a walker's body tips by, 0..1.</param>
/// <param name="Pivot">The height over the actor's origin that a hovering figure tips about.</param>
internal readonly record struct Footing(bool Grounded, Vector2 Middle, Vector2 Half, float Bite, float Altitude = 0,
    float Lean = 0, float Pivot = 0)
{
    /// <summary>How far a unit's actor stands above the surface, so that what is drawn at its origin (the contact shadow,
    /// the health bar) clears the ground.</summary>
    public const float AnchorLift = 0.015f;
    /// <summary>The height a model that is not grounded has over its actor, less its draught.</summary>
    private const float AuthoredLift = 0.03f;
    /// <summary>How far feet, hooves and fixed bases sink into the turf.</summary>
    public const float FootBite = 0.01f;
    /// <summary>How far wheels and treads sink, which keeps a long rigid vehicle seated over crests.</summary>
    private const float RollingBite = 0.035f;
    /// <summary>A model on a flat ground plate of its own rests it just clear of the surface, where it is not hidden.</summary>
    private const float SurfaceBite = -0.003f;
    /// <summary>A base shorter than this along an axis stays upright along it: a person does not lean with the hill.</summary>
    private const float UprightSpan = 0.35f;
    /// <summary>How far to each side of a leaning figure the slope is measured.</summary>
    private const float LeanReach = 0.3f;
    private const float MaxTilt = 0.42f, MaxSettle = 0.08f, MaxRise = 0.05f;

    /// <summary>The footing of a model that is drawn as authored.</summary>
    public static readonly Footing None = default;

    public static float BiteOf(UnitFooting footing, bool rolls) =>
        footing == UnitFooting.Surface ? SurfaceBite : rolls ? RollingBite : FootBite;

    /// <summary>The model's height over its actor's origin, given the draught its data asks for.</summary>
    public float ModelLift(float draft) => Grounded ? -(AnchorLift + Bite) : AuthoredLift + Altitude - draft;

    /// <summary>
    /// The pose that fits the figure to the ground under its base, about an actor at <paramref name="anchor"/> turned by
    /// <paramref name="basis"/>: a long or wide base tips with the slope, and the whole settles where the ground falls away
    /// under its edges, as on a summit, so that they do not hang in the air. Level ground gives no change.
    /// </summary>
    public Transform3D Seat(Func<float, float, float> ground, Vector3 anchor, Basis basis)
    {
        if (!Grounded)
        {
            if (Lean <= 0) return Transform3D.Identity;
            var (x, z) = LeanOver(ground, anchor, basis);
            var lean = Basis.FromEuler(new Vector3(x, 0, z));
            var centre = new Vector3(0, Pivot, 0);
            return new Transform3D(lean, centre - lean * centre);
        }
        var middle = anchor + basis * new Vector3(Middle.X, 0, Middle.Y);
        Vector3 across = basis.X * Half.X, along = basis.Z * Half.Y;
        float front = ground(middle.X + along.X, middle.Z + along.Z), back = ground(middle.X - along.X, middle.Z - along.Z);
        float right = ground(middle.X + across.X, middle.Z + across.Z), left = ground(middle.X - across.X, middle.Z - across.Z);
        float pitch = Tilt(back - front, 2 * Half.Y), roll = Tilt(right - left, 2 * Half.X);
        float under = Mathf.Min(ground(middle.X, middle.Z), (front + back + right + left) / 4);
        // A surface plate would be buried by settling, so it only tips.
        float settle = Bite < 0 ? 0 : Mathf.Clamp(under - ground(anchor.X, anchor.Z), -MaxSettle, MaxRise);
        var turn = Basis.FromEuler(new Vector3(pitch, 0, roll));
        var pivot = new Vector3(Middle.X, -AnchorLift, Middle.Y);
        return new Transform3D(turn, pivot - turn * pivot + new Vector3(0, settle, 0));
    }

    /// <summary>The pitch and roll, <see cref="Lean"/> of the way to the slope of the ground about
    /// <paramref name="anchor"/>.</summary>
    public (float Pitch, float Roll) LeanOver(Func<float, float, float> ground, Vector3 anchor, Basis basis)
    {
        Vector3 across = basis.X * LeanReach, along = basis.Z * LeanReach;
        float pitch = Slope(ground(anchor.X - along.X, anchor.Z - along.Z) - ground(anchor.X + along.X, anchor.Z + along.Z));
        float roll = Slope(ground(anchor.X + across.X, anchor.Z + across.Z) - ground(anchor.X - across.X, anchor.Z - across.Z));
        return (pitch * Lean, roll * Lean);

        static float Slope(float rise) => Mathf.Clamp(Mathf.Atan2(rise, 2 * LeanReach), -MaxTilt, MaxTilt);
    }

    private static float Tilt(float rise, float span) =>
        span < UprightSpan ? 0 : Mathf.Clamp(Mathf.Atan2(rise, span), -MaxTilt, MaxTilt);
}
