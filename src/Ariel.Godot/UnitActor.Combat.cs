using System;
using Godot;

namespace Ariel.Client;

/// <summary>Where a unit is hit, and how a flying one comes down.</summary>
internal sealed partial class UnitActor
{
    /// <summary>Seconds a destroyed aircraft takes to reach the ground.</summary>
    public const float CrashTime = 0.8f;
    /// <summary>How far a falling aircraft tips nose down and rolls, in radians, and how far it carries forward.</summary>
    private const float CrashPitch = 0.45f, CrashRoll = 0.7f, CrashCarry = 0.15f;
    /// <summary>How far the wreck digs into the ground.</summary>
    private const float CrashBite = 0.03f;

    private readonly Aabb _bounds;
    private float? _drop;

    /// <summary>The least height, in world units, at which a model counts as flying rather than hovering just off the
    /// ground, as a hover tank does.</summary>
    private const float FlightAltitude = 0.2f;

    /// <summary>Whether the unit flies: it is aimed at where its model is drawn, and what hits it bursts in the air.</summary>
    public bool Airborne => !Footing.Grounded && Footing.Altitude >= FlightAltitude;
    /// <summary>Whether the model is held off the ground at all, and so falls when the unit is destroyed.</summary>
    public bool Aloft => !Footing.Grounded && Footing.Altitude > 0;
    /// <summary>The middle of the model as drawn, in the world.</summary>
    public Vector3 Middle => Position + Vector3.Up * Footing.Pivot;

    private bool Crashing => Fall > 0 && Aloft && !HasClip("die");

    /// <summary>Tumble about the model's own middle while dropping, to lie on the ground when <see cref="Fall"/> is 1.</summary>
    private void PoseCrash(Vector3 motion)
    {
        float fall = Fall;
        var centre = _bounds.GetCenter();
        float drop = _drop ??= DropOf(centre);
        var turn = Basis.FromEuler(new Vector3(CrashPitch * fall, 0, CrashRoll * fall));
        motion.Z += CrashCarry * fall;
        var offset = motion + new Vector3(0, MotionRise(motion) - drop * fall * fall, 0);
        _pivot.Transform = new Transform3D(turn, centre - turn * centre + offset);
        if (fall < 1 || _effects == null) return;
        var wreck = _pivot.GlobalTransform * centre;
        _effects.Burst(wreck, 1.6f, 0);
        _effects.Impact(wreck, 1.8f, 0.05f);
    }

    /// <summary>How far the model must drop for its lowest point to meet the ground in the attitude it lands in. Measured
    /// vertex by vertex, once, as the fall begins: the corners of its box hang well below a rolled hull.</summary>
    private float DropOf(Vector3 centre)
    {
        var rest = Basis.FromEuler(new Vector3(CrashPitch, 0, CrashRoll));
        var landed = new Transform3D(rest, centre - rest * centre);
        float low = float.MaxValue;
        foreach (var child in _pivot.GetChildren()) Visit(child, landed);
        return low == float.MaxValue ? 0 : low + Footing.AnchorLift + CrashBite;

        void Visit(Node node, Transform3D toActor)
        {
            // Blades may bite into the ground: a wreck resting on a rotor tip would hang in the air.
            string name = node.Name;
            if (name.StartsWith("rotor", StringComparison.Ordinal) || name.StartsWith("propeller", StringComparison.Ordinal)) return;
            if (node is Node3D spatial) toActor *= spatial.Transform;
            if (node is MeshInstance3D { Mesh: { } mesh })
                for (int surface = 0; surface < mesh.GetSurfaceCount(); surface++)
                    foreach (var vertex in mesh.SurfaceGetArrays(surface)[(int)Mesh.ArrayType.Vertex].AsVector3Array())
                        low = Mathf.Min(low, (toActor * vertex).Y);
            foreach (var next in node.GetChildren()) Visit(next, toActor);
        }
    }
}
