using Godot;

namespace Ariel.Client;

/// <summary>
/// A leg may carry a hydraulic strut: <c>piston_*</c> under its <c>leg_*</c>, pivoting at the upper mount, and <c>rod_*</c>
/// under its <c>shin_*</c>, pivoting at the lower one. Whatever the joints do, each is turned to point at the other's
/// pivot, so the rod slides in the cylinder and neither end comes adrift.
/// </summary>
internal sealed partial class WalkRig
{
    private struct Strut
    {
        public Node3D Piston, Rod;
        public Basis RestPiston, RestRod;
        /// <summary>Where each pointed at rest, in its parent's frame.</summary>
        public Vector3 PistonAim, RodAim;
    }

    private static Strut? FindStrut(Node3D hip, Node3D shin, string suffix)
    {
        if (FindChild(hip, "piston_" + suffix) is not { } piston || FindChild(shin, "rod_" + suffix) is not { } rod) return null;
        var lower = shin.Transform * rod.Position;
        var upper = shin.Transform.AffineInverse() * piston.Position;
        return new Strut
        {
            Piston = piston, Rod = rod, RestPiston = piston.Basis, RestRod = rod.Basis,
            PistonAim = (lower - piston.Position).Normalized(), RodAim = (upper - rod.Position).Normalized(),
        };
    }

    private void AimStruts()
    {
        foreach (var leg in _legs)
        {
            if (leg.Strut is not { } s) continue;
            var shin = leg.Shin.Transform;
            var lower = shin * s.Rod.Position;
            var upper = shin.AffineInverse() * s.Piston.Position;
            s.Piston.Basis = new Basis(new Quaternion(s.PistonAim, (lower - s.Piston.Position).Normalized())) * s.RestPiston;
            s.Rod.Basis = new Basis(new Quaternion(s.RodAim, (upper - s.Rod.Position).Normalized())) * s.RestRod;
        }
    }
}
