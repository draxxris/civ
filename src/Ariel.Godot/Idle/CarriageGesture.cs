using Godot;

namespace Ariel.Client;

/// <summary>
/// One of a vehicle's separate wheel carriages, picked at random, pitches nose down, holds and levels again. A model
/// names each carriage's housing <c>carriage_*</c>; the <c>track*</c> and <c>wheel*</c> meshes within its outline go with
/// it. It turns about its front axle, so the rounded front of the tread stays where it stands and only the rear lifts.
/// </summary>
internal sealed class CarriageGesture : PoseGesture
{
    /// <summary>Radians (about +X, which raises the rear).</summary>
    private const float Pitch = 0.17f;

    /// <summary>Each carriage's hinges, one for each node its parts hang from: they stay there, so that the housing still
    /// rolls with the body as the vehicle drives (<see cref="RideRig"/>) and the wheels still spin.</summary>
    private readonly Node3D[][] _carriages;
    private Node3D[] _carriage;

    private CarriageGesture(Node3D[][] carriages) : base(0.9f, 1.1f)
    {
        _carriages = carriages;
        _carriage = carriages[0];
    }

    protected override float SettleRate => 4f;

    /// <summary>The gesture for <paramref name="model"/>, or null when it has no separate carriages.</summary>
    public static CarriageGesture? For(Node3D model)
    {
        var housings = Meshes(model, "carriage_*");
        if (housings.Count == 0) return null;
        var running = Meshes(model, "wheel*").Concat(Meshes(model, "track*")).ToList();
        var carriages = new List<Node3D[]>(housings.Count);
        foreach (var housing in housings)
            if (Hinge(model, housing, running) is { } hinges) carriages.Add(hinges);
        return carriages.Count == 0 ? null : new CarriageGesture(carriages.ToArray());
    }

    private static List<MeshInstance3D> Meshes(Node3D model, string pattern) =>
        model.FindChildren(pattern, nameof(MeshInstance3D), true, false).OfType<MeshInstance3D>().ToList();

    /// <summary>Hang <paramref name="housing"/> and the running gear within it on hinges at its front axle, or null when
    /// it has none.</summary>
    private static Node3D[]? Hinge(Node3D model, MeshInstance3D housing, List<MeshInstance3D> running)
    {
        var box = ToModel(model, housing) * housing.GetAabb();
        var parts = new List<Node3D> { housing };
        var axle = new Vector3(0, 0, float.MinValue);
        foreach (var part in running)
        {
            var at = ToModel(model, part).Origin;
            if (at.X < box.Position.X || at.X > box.End.X || at.Z < box.Position.Z || at.Z > box.End.Z) continue;
            parts.Add(part);
            if (WheelRig.Rolls(part.Name) && at.Z > axle.Z) axle = at;
        }
        if (parts.Count == 1) return null;

        var hinges = new List<Node3D>(2);
        foreach (var siblings in parts.GroupBy(part => part.GetParent<Node3D>()))
        {
            var parent = siblings.Key;
            var hinge = new Node3D { Name = "CarriageHinge", Position = ToModel(model, parent).AffineInverse() * axle };
            parent.AddChild(hinge);
            foreach (var part in siblings)
            {
                var at = part.Position - hinge.Position;
                part.Owner = null; // It was the packed scene's; a moved node may not keep an owner that is not above it.
                part.Reparent(hinge, false);
                part.Position = at;
            }
            hinges.Add(hinge);
        }
        return hinges.ToArray();
    }

    private static Transform3D ToModel(Node3D model, Node3D node)
    {
        var transform = Transform3D.Identity;
        for (Node3D? at = node; at != null && at != model; at = at.GetParent() as Node3D) transform = at.Transform * transform;
        return transform;
    }

    protected override float Choose(Random random)
    {
        _carriage = _carriages[random.Next(_carriages.Length)];
        return Range(random, 1.2f, 2.2f);
    }

    protected override void Pose(float share, float arc)
    {
        var basis = new Basis(Vector3.Right, Pitch * share);
        foreach (var hinge in _carriage) hinge.Basis = basis;
    }
}
