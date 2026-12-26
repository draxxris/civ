using Godot;

namespace Ariel.Client;

/// <summary>
/// What a unit strikes with on screen, unless a ship's own rig does (<see cref="SiegeRig"/>, <see cref="GunRig"/>): one timed blow at
/// a time. It processes only while a blow is running.
/// </summary>
internal abstract partial class AttackRig : Node
{
    private float _time = -1;

    protected AttackRig(SeaEffects effects) => Effects = effects;

    protected SeaEffects Effects { get; }

    /// <summary>Seconds one blow lasts.</summary>
    public abstract float Duration { get; }
    /// <summary>Seconds into the blow at which the target is struck.</summary>
    public abstract float HitAt { get; }
    /// <summary>How far the unit moves toward its target and back during the blow in hand, negative to recoil.</summary>
    public virtual float Advance => 0;

    /// <summary>Begin a blow at <paramref name="victim"/>.</summary>
    public void Strike(UnitActor victim)
    {
        _time = 0;
        Begin(victim);
        Pose(0);
        SetProcess(true);
    }

    public override void _Ready() => SetProcess(_time >= 0);

    public override void _Process(double delta)
    {
        _time = Mathf.Min(_time + (float)delta, Duration);
        Pose(_time);
        if (_time < Duration) return;
        _time = -1;
        SetProcess(false);
    }

    protected abstract void Begin(UnitActor victim);

    /// <summary>Act out the blow <paramref name="time"/> seconds in; at <see cref="Duration"/> everything is back at rest.</summary>
    protected abstract void Pose(float time);
}
