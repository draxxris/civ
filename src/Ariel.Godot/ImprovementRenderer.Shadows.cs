using Godot;

namespace Ariel.Client;

/// <summary>
/// Soft contact shadows (<see cref="ContactShadows"/>) under the parts of models drawn without the improvement shader:
/// the resource models, in their own materials (tools/art/resources). They carry no darkening toward the ground, as the
/// improvement shader's splash and the Blender models' own shading do, so without a shadow at the foot a part reads as
/// set on the ground rather than standing in it. An animal or other figure (a part named <c>nodecal*</c>) takes the lighter shadow
/// right under its feet that units take; any other part that meets the ground takes a prop's, sized to where it meets
/// the ground (its <see cref="Footprint"/>), which also darkens its own base. Parts with a surface of their own
/// (<c>ground*</c>, <c>cover*</c>, <c>contour*</c>), animals (<c>beast*</c>, whose feet take one each,
/// ImprovementRenderer.Footing.cs), parts lost to disrepair and parts at sea take none.
/// </summary>
internal sealed partial class ImprovementRenderer
{
    /// <summary>Where a part meets the ground, in its mesh's own space: the box the contact shadow is sized to (across,
    /// where it touches the ground; up, the whole part), and whether the part is a figure.</summary>
    private sealed record Contact(Aabb Bounds, bool Figure);

    /// <summary>A part's own shadow is lighter than a scatter rock's: the part also casts the sun's shadow. A low part
    /// (a boulder, a heap) takes the rock's shadow, which darkens its own base too; a tall one (a tree, a sheaf), whose
    /// base that would darken most of the way up, takes a flat one on the ground, as a tree does.</summary>
    private static readonly ContactShadows.Style PartShadow = ContactShadows.Rock with { Strength = 0.8f },
        TallPartShadow = ContactShadows.Tree with { Strength = 0.8f };

    /// <summary>A part this many times taller than its footprint is wide counts as tall.</summary>
    private const float TallRatio = 0.75f;

    /// <summary>Where a part meets the ground, or null when it has a surface of its own or never touches the ground.</summary>
    private static Contact? ContactOf(string name, ArrayMesh mesh, Footprint? footprint)
    {
        var bounds = mesh.GetAabb();
        if (IsBeast(name)) return null;
        if (name.StartsWith("nodecal", StringComparison.OrdinalIgnoreCase))
            return bounds.Position.Y <= LowY ? new Contact(bounds, true) : null;
        if (footprint == null) return null;
        var low = footprint.Hull.Aggregate(new Rect2(footprint.Hull[0], Vector2.Zero), (box, p) => box.Expand(p));
        return new Contact(new Aabb(new Vector3(low.Position.X, bounds.Position.Y, low.Position.Y),
            new Vector3(low.Size.X, bounds.Size.Y, low.Size.Y)), false);
    }

    /// <summary>The contact shadows of every placed part of a model without the improvement shader, figures' and others' in a
    /// batch each, added once per world copy.</summary>
    private void AddContactShadows(List<Placement> placements)
    {
        var figures = new List<(Transform3D Box, float Strength)>();
        var props = new List<(Transform3D Box, float Strength)>();
        foreach (var placement in placements)
        {
            var model = _models[placement.Id]!;
            if (model.Shader != null || model.Kit != null || placement.Lost) continue;
            var piece = model.Pieces[placement.Piece];
            if (piece.Footing is { } footing) AddFootShadows(footing, placement, props);
            if (piece.Contact is not { } contact) continue;
            var seat = Seat(piece, placement);
            var centre = seat * contact.Bounds.GetCenter();
            var foot = new Vector3(centre.X, ground(centre.X, centre.Z), centre.Z);
            if (foot.Y <= SeaLevel) continue;
            float scale = Mathf.Max(seat.Basis.Scale.X, seat.Basis.Scale.Z);
            if (contact.Figure)
                figures.Add((new Transform3D(ContactShadows.Foot(contact.Bounds, scale).Basis, foot), placement.Fog));
            else
            {
                var size = contact.Bounds.Size;
                var style = size.Y > TallRatio * Mathf.Max(size.X, size.Z) ? TallPartShadow : PartShadow;
                props.Add((ContactShadows.Box(foot, contact.Bounds, scale, style), placement.Fog * style.Strength));
            }
        }
        AddCropShadows(props);
        AddShadowBatch(figures, ContactShadows.UnderFigures);
        AddShadowBatch(props, ContactShadows.Material);
    }

    private void AddShadowBatch(List<(Transform3D Box, float Strength)> shadows, ShaderMaterial material)
    {
        if (shadows.Count == 0) return;
        var multi = new MultiMesh
        {
            TransformFormat = MultiMesh.TransformFormatEnum.Transform3D, UseColors = true,
            Mesh = ContactShadows.Mesh, InstanceCount = shadows.Count,
        };
        for (int i = 0; i < shadows.Count; i++)
        {
            multi.SetInstanceTransform(i, shadows[i].Box);
            multi.SetInstanceColor(i, new Color(shadows[i].Strength, shadows[i].Strength, shadows[i].Strength));
        }
        foreach (float offset in copies)
            AddChild(new MultiMeshInstance3D
            {
                Multimesh = multi, Position = new Vector3(offset, 0, 0), MaterialOverride = material,
                CastShadow = GeometryInstance3D.ShadowCastingSetting.Off,
            });
    }
}
