using Godot;

namespace Ariel.Client;

/// <summary>
/// The flicker of a ship's stern lanterns (empty <c>lantern_N</c> nodes), lit as long as it floats, outside the idle
/// scheduler. The flames hang from the model, so they move with the hull, and flicker in their shader: nothing is
/// allocated once built.
/// </summary>
internal sealed class ShipLanterns(Node3D model, int seed)
{
    private const float Size = 0.075f;

    private readonly float _phase = seed % 89 / 89f;
    private readonly List<GeometryInstance3D> _flames = new();
    private bool _built, _lit = true;

    public void Update(bool sinking)
    {
        // Built on the first frame, not with the ship: the turrets' arcs are measured off the model before then.
        if (!_built) Build();
        if (_lit != sinking) return;
        _lit = !sinking;
        foreach (var flame in _flames) flame.Visible = _lit;
    }

    private void Build()
    {
        _built = true;
        foreach (var marker in model.FindChildren("lantern_*", nameof(Node3D), true, false).OfType<Node3D>())
        {
            var flame = ShipGlow.Lantern(Size, _phase + _flames.Count * 0.37f);
            marker.AddChild(flame);
            _flames.Add(flame);
        }
    }
}
