using Godot;

namespace Ariel.Client;

/// <summary>
/// Animals: a part named <c>beast*</c> stands on its feet. It is bent over the ground as a contoured part is
/// (ImprovementRenderer.Contours.cs), but only in the legs: its body keeps its shape, tipped nose up or down with the ground
/// from its hind feet to its fore feet (less than the ground on a steep one) and leaning a little to the side, while each leg
/// reaches down or folds up to the ground under its own foot, and the foot lies flat on it. A contoured body would sag over a hilltop, and a rigid one hold feet in the air. The model's scene extra
/// <c>{"footing": {"feet": [x, z, ...], "foot": r, "leg": h}}</c> gives the four feet in the part's space (fore right, fore
/// left, hind right, hind left), a foot's radius and the height up to which the legs give. Such a part takes one earth
/// patch round its feet and a contact shadow under each of them.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    private const string BeastPrefix = "beast";
    /// <summary>The share of the ground's slope across an animal that its body leans with; its legs take up the rest.</summary>
    private const float Lean = 0.35f;
    /// <summary>The steepest an animal's body ever tips along its length, as a slope; it nears that slowly, and its legs take up
    /// the rest.</summary>
    private const float Steepest = 0.42f;
    /// <summary>The share of the legs' height, from the ground, that moves with the foot as one: hoof and pastern.</summary>
    private const float RigidFoot = 0.15f;
    /// <summary>How strong the earth patch between an animal's feet is, as a share of a building's: grass it has only trodden.</summary>
    private const float Trodden = 0.6f;
    /// <summary>The soft shadow under a foot: flat on the ground, spreading past it.</summary>
    private static readonly ContactShadows.Style FootShadow = new(2.6f, true, 0.75f);

    /// <summary>How tall the foot is taken to be for its shadow, in radii of it.</summary>
    private const float FootShadowHeight = 1.2f;

    private sealed record Footing(Vector2[] Feet, float Foot, float Leg);

    private static bool IsBeast(string name) => name.StartsWith(BeastPrefix, StringComparison.OrdinalIgnoreCase);

    /// <summary>The footing of a part named <c>beast*</c> by its model's scene extra, or null for any other part.</summary>
    private static Footing? FootingOf(string name, Variant? extra)
    {
        if (!IsBeast(name)) return null;
        if (extra is not { VariantType: Variant.Type.Dictionary }) throw new InvalidOperationException($"Part {name} needs the scene extra footing");
        var given = extra.Value.AsGodotDictionary();
        float[] at = given["feet"].AsFloat32Array();
        if (at.Length != 8) throw new InvalidOperationException("Scene extra footing needs four feet");
        return new Footing(Enumerable.Range(0, 4).Select(k => new Vector2(at[2 * k], at[2 * k + 1])).ToArray(),
            given["foot"].AsSingle(), given["leg"].AsSingle());
    }

    /// <summary>An animal standing at one place: where its body and each foot lie over the ground there.</summary>
    private readonly struct Stood
    {
        private readonly Vector2[] _feet;
        private readonly float[] _reach;
        /// <summary>The slope of the ground under each foot beyond the body's own.</summary>
        private readonly Vector2[] _tilt;
        private readonly Vector2 _middle, _slope;
        private readonly float _height, _leg, _foot;

        /// <summary>The way up for the body.</summary>
        public readonly Vector3 Up;

        public Stood(Footing footing, Transform3D at, Func<float, float, float> ground)
        {
            _feet = footing.Feet.Select(f => { var p = at * new Vector3(f.X, 0, f.Y); return new Vector2(p.X, p.Z); }).ToArray();
            float[] land = _feet.Select(f => ground(f.X, f.Y)).ToArray();
            _leg = footing.Leg * at.Basis.Scale.Y;
            _foot = footing.Foot * at.Basis.Scale.X;
            _middle = (_feet[0] + _feet[1] + _feet[2] + _feet[3]) / 4;
            _height = land.Average();
            var length = (_feet[0] + _feet[1] - _feet[2] - _feet[3]) / 2;
            var along = length.Normalized();
            var across = new Vector2(-along.Y, along.X);
            float width = (_feet[0] + _feet[2] - _feet[1] - _feet[3]).Dot(across) / 2;
            float climb = (land[0] + land[1] - land[2] - land[3]) / 2 / length.Length();
            _slope = along * (Steepest * MathF.Tanh(climb / Steepest))
                + across * (Lean * (land[0] + land[2] - land[1] - land[3]) / 2 / width);
            Up = new Vector3(-_slope.X, 1, -_slope.Y).Normalized();
            _reach = new float[4];
            _tilt = new Vector2[4];
            for (int k = 0; k < 4; k++)
            {
                _reach[k] = land[k] - Body(_feet[k]);
                var (x, z) = _feet[k];
                _tilt[k] = new Vector2(ground(x + _foot, z) - ground(x - _foot, z), ground(x, z + _foot) - ground(x, z - _foot)) / (2 * _foot) - _slope;
            }
        }

        private float Body(Vector2 at) => _height + _slope.Dot(at - _middle);

        /// <summary>The height of a point of the animal over (x, z), authored <paramref name="y"/> above its feet.</summary>
        public float Height(float x, float z, float y)
        {
            var at = new Vector2(x, z);
            int nearest = 0;
            for (int k = 1; k < 4; k++)
                if (at.DistanceSquaredTo(_feet[k]) < at.DistanceSquaredTo(_feet[nearest])) nearest = k;
            var off = (at - _feet[nearest]).LimitLength(2 * _foot);
            return Body(at) + y + (_reach[nearest] + _tilt[nearest].Dot(off)) * (1 - Mathf.SmoothStep(RigidFoot * _leg, _leg, y));
        }
    }

    /// <summary>The contact shadows under an animal's feet.</summary>
    private void AddFootShadows(Footing footing, Placement placement, List<(Transform3D Box, float Strength)> shadows)
    {
        // Low, so it darkens the ground and the hoof but does not climb a thick leg.
        var bounds = new Aabb(new Vector3(-footing.Foot, 0, -footing.Foot), new Vector3(2, FootShadowHeight, 2) * footing.Foot);
        foreach (var foot in footing.Feet)
        {
            var at = placement.At + placement.Basis * new Vector3(foot.X, 0, foot.Y);
            at.Y = drawnGround(at.X, at.Z);
            if (at.Y > SeaLevel) shadows.Add((ContactShadows.Box(at, bounds, placement.Basis.Scale.X, FootShadow), placement.Fog * FootShadow.Strength));
        }
    }
}
