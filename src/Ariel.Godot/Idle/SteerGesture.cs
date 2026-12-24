using Godot;

namespace Ariel.Client;

/// <summary>The driver of a standing truck nudges the steering to one side, holds it, then straightens.</summary>
internal sealed class SteerGesture(WheelRig wheels) : PoseGesture(SteerTime, SteerTime)
{
    private const float SteerTime = 0.45f, StraightenSpeed = 2.5f;
    private const float MinSteer = 30f, MaxSteer = 36f;

    private float _target;

    public override (float Least, float Most) Rest => (2.5f, 5f);

    protected override float SettleRate => StraightenSpeed / Mathf.Abs(_target);

    protected override float Choose(Random random)
    {
        _target = Either(random, Mathf.DegToRad(Range(random, MinSteer, MaxSteer)));
        return Range(random, 1.2f, 2.2f);
    }

    protected override void Pose(float share, float arc) => wheels.Steer(_target * share);
}
