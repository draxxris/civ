using Godot;

namespace Ariel.Client;

/// <summary>
/// Rolls one bone of a skinned cart about the model's long axis, after its animation has posed it, holding any wheel bones
/// beneath that bone where the animation put them.
/// </summary>
internal sealed partial class BoneSway : SkeletonModifier3D
{
    private int _bone;
    private int[] _wheels = [];
    private Transform3D[] _held = [];
    private Vector3 _axis;

    /// <summary>Radians.</summary>
    public float Roll { get; set; }

    /// <summary>The modifier on <paramref name="model"/>'s bone of that name, or null (with a warning) without one.</summary>
    public static BoneSway? Attach(Node3D model, string name)
    {
        foreach (var skeleton in model.FindChildren("*", nameof(Skeleton3D), true, false).OfType<Skeleton3D>())
        {
            int bone = skeleton.FindBone(name);
            if (bone < 0) continue;
            var toModel = Basis.Identity;
            for (Node3D? node = skeleton; node != null && node != model; node = node.GetParent() as Node3D)
                toModel = node.Basis * toModel;
            var wheels = Enumerable.Range(0, skeleton.GetBoneCount())
                .Where(b => skeleton.GetBoneName(b).Contains("wheel", StringComparison.OrdinalIgnoreCase) && Under(skeleton, b, bone))
                .ToArray();
            var sway = new BoneSway
            {
                Name = "BoneSway", _bone = bone, _wheels = wheels, _held = new Transform3D[wheels.Length],
                _axis = (toModel.Inverse() * Vector3.Back).Normalized(),
            };
            skeleton.AddChild(sway);
            return sway;
        }
        GD.PushWarning($"{model.Name}: no bone {name} to sway");
        return null;
    }

    private static bool Under(Skeleton3D skeleton, int bone, int ancestor)
    {
        for (int b = skeleton.GetBoneParent(bone); b >= 0; b = skeleton.GetBoneParent(b))
            if (b == ancestor) return true;
        return false;
    }

    public override void _ProcessModificationWithDelta(double delta)
    {
        if (Roll == 0 || GetSkeleton() is not { } skeleton) return;
        for (int i = 0; i < _wheels.Length; i++) _held[i] = skeleton.GetBoneGlobalPose(_wheels[i]);
        var pose = skeleton.GetBoneGlobalPose(_bone);
        skeleton.SetBoneGlobalPose(_bone, new Transform3D(new Basis(_axis, Roll) * pose.Basis, pose.Origin));
        for (int i = 0; i < _wheels.Length; i++) skeleton.SetBoneGlobalPose(_wheels[i], _held[i]);
    }
}
