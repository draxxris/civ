using System;
using System.Collections.Generic;
using Godot;

namespace Ariel.Client;

/// <summary>
/// The gait of a squat radial walker (hips low over wide-set feet). The measured strides of a taller walker would be a few
/// pixels long on legs this short, so it walks like a crab instead: diagonal pairs take turns, each foot lifting, reaching
/// well ahead and pushing back, while the chassis rolls slowly from side to side and the gun it carries swings a little with it.
/// </summary>
internal sealed partial class WalkRig
{
    /// <summary>Hips lower than this over their ankles (world units) make a radial walker squat.</summary>
    private const float SquatDrop = 0.15f;

    private const float CrabDuty = 0.6f, CrabCycleDistance = 1.1f;
    private const float TurretSway = 0.035f, BarrelNod = 0.07f;

    private Node3D? _turret;
    private Basis _restTurret;
    private (Node3D Node, Basis Start)[] _barrels = [];

    private void FindGun(Node model)
    {
        if (!_squat && !_hauler) return;
        // The mortar's mount is turret_0, a twin gun house turret_1.
        _turret = model.FindChild("turret_*", true, false) as Node3D;
        if (_turret == null) return;
        _restTurret = _turret.Basis;
        if (!_hauler) return;
        var barrels = new List<(Node3D, Basis)>(2);
        foreach (var child in _turret.GetChildren())
            if (child is Node3D barrel && ((string)barrel.Name).StartsWith("barrel_", StringComparison.Ordinal))
                barrels.Add((barrel, barrel.Basis));
        _barrels = barrels.ToArray();
    }

    /// <summary>The turret, and the barrels with it, swings slowly a little behind the hull's roll. A hauler's barrels also
    /// dip and rise, once with each group's step.</summary>
    private void SwayGun(float weight)
    {
        if (_turret != null)
            _turret.Basis = new Basis(Vector3.Up, TurretSway * weight * Mathf.Sin(_phase * Mathf.Tau - 0.9f)) * _restTurret;
        float nod = BarrelNod * weight * Mathf.Sin(_phase * Mathf.Tau * 2 - 0.6f);
        foreach (var (barrel, start) in _barrels) barrel.Basis = new Basis(Vector3.Right, nod) * start;
    }

    /// <summary>The colour a lamp's own paint dulls to once it is out.</summary>
    private static readonly Color Unlit = new(0.22f, 0.25f, 0.3f);

    private (StandardMaterial3D Lamp, float Energy, Color Albedo)[] _lamps = [];

    /// <summary>Give the dying walker its own copies of its glowing materials. Living units share the originals.</summary>
    private void TakeLamps(List<GeometryInstance3D> meshes)
    {
        var copies = new Dictionary<Material, StandardMaterial3D>();
        var lamps = new List<(StandardMaterial3D, float, Color)>();
        foreach (var geometry in meshes)
        {
            if (geometry is not MeshInstance3D { Mesh: { } mesh } instance) continue;
            for (int i = 0; i < mesh.GetSurfaceCount(); i++)
            {
                if (instance.GetActiveMaterial(i) is not StandardMaterial3D { EmissionEnabled: true } shared) continue;
                if (!copies.TryGetValue(shared, out var own))
                {
                    copies[shared] = own = (StandardMaterial3D)shared.Duplicate();
                    lamps.Add((own, own.EmissionEnergyMultiplier, own.AlbedoColor));
                }
                instance.SetSurfaceOverrideMaterial(i, own);
            }
        }
        _lamps = lamps.ToArray();
    }

    /// <summary>The lamps fail as the legs give, with one last flicker, and are out by the time the hull lands.</summary>
    private void DimLamps(float time)
    {
        float lit = 1f - Ease(time, 0.3f, 1.9f) + 0.25f * Bounce(time, 1.2f);
        lit = Mathf.Clamp(lit, 0f, 1f);
        foreach (var (lamp, energy, albedo) in _lamps)
        {
            lamp.EmissionEnergyMultiplier = energy * lit;
            lamp.AlbedoColor = (albedo * Unlit).Lerp(albedo, lit);
        }
    }
}
