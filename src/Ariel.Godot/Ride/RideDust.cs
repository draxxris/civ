using Godot;

namespace Ariel.Client;

/// <summary>
/// The dust a driving vehicle leaves behind: a puff every so far along the way, from behind one side and then the other,
/// into <see cref="SeaEffects"/>' pooled smoke, which outlives the actor.
/// </summary>
internal sealed class RideDust(UnitActor actor, SeaEffects effects)
{
    /// <summary>World distance between puffs.</summary>
    private const float Spacing = 0.07f;
    private static readonly Color Earth = new(0.67f, 0.54f, 0.34f, 0.6f);

    private float _travelled;
    private int _side = 1;

    /// <summary>The unit drove <paramref name="distance"/> this frame.</summary>
    public void Travel(float distance)
    {
        if (!actor.IsVisibleInTree()) return;
        var footing = actor.Footing;
        for (_travelled += distance; _travelled >= Spacing; _travelled -= Spacing)
        {
            _side = -_side;
            var at = actor.ToGlobal(new Vector3(footing.Middle.X + _side * footing.Half.X * 0.75f, 0.02f,
                footing.Middle.Y - footing.Half.Y));
            var back = -actor.GlobalBasis.Z.Normalized();
            // Where this puff was due, back along the frame's travel.
            at += back * (_travelled - Spacing) + effects.Disc(0.05f);
            effects.Puff(at, back * 0.08f + Vector3.Up * effects.Range(0.06f, 0.14f), 0.035f, effects.Range(0.08f, 0.15f),
                effects.Range(0.7f, 1f), Earth, 0);
        }
    }
}
