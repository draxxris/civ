using Godot;

namespace Ariel.Client;

/// <summary>
/// Turns a unit model's <c>propeller_*</c>, <c>rotor_*</c> and <c>radar_*</c> nodes (a radar about the upright, slowly). Each turns about its own origin, which the model puts
/// at the hub (not at the middle of its bounds: three blades are not centred on their hub), along the thinnest side of its
/// mesh: up for a main rotor or fan, sideways for a tail rotor, forward for a propeller. A node of its own, so a unit with
/// such parts keeps them turning without its actor processing; it updates without allocating.
/// </summary>
internal sealed partial class PartSpinner : Node
{
    /// <summary>Radians a second. Slow enough that four blades, or a fan's eight, do not seem to turn backwards at 30
    /// frames a second.</summary>
    private const float Speed = Mathf.Tau * 2, RadarSpeed = Mathf.Tau * 0.3f;

    private readonly record struct Part(Node3D Node, Basis Rest, Vector3 Axis, bool Radar);

    private readonly Part[] _parts;
    private float _angle, _sweep;

    private PartSpinner(Part[] parts)
    {
        _parts = parts;
        Name = "PartSpinner";
    }

    /// <summary>The spinner for <paramref name="model"/>'s turning parts, or null when it has none.</summary>
    public static PartSpinner? For(Node3D model)
    {
        var parts = new List<Part>();
        Collect(model, parts);
        return parts.Count > 0 ? new PartSpinner(parts.ToArray()) : null;
    }

    private static void Collect(Node node, List<Part> parts)
    {
        if (node is MeshInstance3D { Mesh: not null } mesh)
        {
            string name = mesh.Name;
            if (name.StartsWith("propeller_", StringComparison.Ordinal) || name.StartsWith("rotor_", StringComparison.Ordinal))
            {
                var size = mesh.GetAabb().Size;
                var axis = size.X < size.Y && size.X < size.Z ? Vector3.Right : size.Y < size.Z ? Vector3.Up : Vector3.Back;
                parts.Add(new Part(mesh, mesh.Basis, axis, false));
            }
            else if (name.StartsWith("radar_", StringComparison.Ordinal))
                parts.Add(new Part(mesh, mesh.Basis, Vector3.Up, true));
        }
        foreach (var child in node.GetChildren()) Collect(child, parts);
    }

    public override void _Process(double delta)
    {
        _angle = Mathf.PosMod(_angle + Speed * (float)delta, Mathf.Tau);
        _sweep = Mathf.PosMod(_sweep + RadarSpeed * (float)delta, Mathf.Tau);
        foreach (var part in _parts)
            part.Node.Basis = part.Radar ? new Basis(part.Axis, _sweep) * part.Rest : part.Rest * new Basis(part.Axis, _angle);
    }
}
