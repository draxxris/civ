using Godot;

namespace Ariel.Client;

/// <summary>What the minimap needs of the map camera: where it looks, what it sees and a way to send it elsewhere.</summary>
internal interface IMapCamera
{
    /// <summary>Changes whenever the view does.</summary>
    CameraRig.Pose CurrentPose { get; }
    void FocusOn(Vector3 world);
    /// <summary>The ground under the window's corners, clockwise from the top left, as world x and z around the focus
    /// (not wrapped). A corner that looks past the horizon stops a few camera distances out.</summary>
    void GroundFootprint(Span<Vector2> corners);
}
