using Godot;

namespace Ariel.Client;

/// <summary>A gesture that moves into a pose, holds it a moment and undoes it.</summary>
internal abstract class PoseGesture(float outTime, float backTime) : IdleGesture
{
    private enum Stage { Out, Held, Back }

    private Stage _stage;
    private float _time, _hold, _share, _arc;

    /// <summary>Choose the pose; returns the seconds it is held.</summary>
    protected abstract float Choose(Random random);

    /// <summary>Move the parts. <paramref name="share"/> is how far into the pose they are, 0..1;
    /// <paramref name="arc"/> rises from 0 to 1 and falls again on the way there and on the way back, for a part that is
    /// lifted to be moved.</summary>
    protected abstract void Pose(float share, float arc);

    /// <summary>Shares a second at which a cancelled gesture is undone.</summary>
    protected abstract float SettleRate { get; }

    public override void Start(Random random)
    {
        _hold = Choose(random);
        _stage = Stage.Out;
        _time = _share = _arc = 0f;
    }

    public override bool Advance(float delta)
    {
        _time += delta;
        float length = _stage switch { Stage.Out => outTime, Stage.Held => _hold, _ => backTime };
        float done = Mathf.Min(_time / length, 1f);
        float eased = Mathf.SmoothStep(0f, 1f, done);
        _share = _stage switch { Stage.Out => eased, Stage.Held => 1f, _ => 1f - eased };
        _arc = _stage == Stage.Held || done >= 1f ? 0f : Mathf.Sin(done * Mathf.Pi);
        Pose(_share, _arc);
        if (done < 1f) return false;
        if (_stage == Stage.Back) return true;
        _stage++;
        _time = 0f;
        return false;
    }

    public override bool Settle(float delta)
    {
        _share = Mathf.MoveToward(_share, 0f, SettleRate * delta);
        _arc = Mathf.MoveToward(_arc, 0f, SettleRate * delta);
        Pose(_share, _arc);
        return _share == 0f && _arc == 0f;
    }

    public override void Drop()
    {
        _share = _arc = 0f;
        Pose(0f, 0f);
    }

    protected static float Range(Random random, float from, float to) => from + (to - from) * random.NextSingle();

    protected static float Either(Random random, float amount) => random.Next(2) == 0 ? amount : -amount;
}
