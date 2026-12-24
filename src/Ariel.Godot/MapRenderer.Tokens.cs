using Ariel.Game;
using Godot;

namespace Ariel.Client;

internal sealed partial class MapRenderer
{
    private void BuildTokens()
    {
        var shapes = new MeshBuilder { Ground = GroundAt };
        foreach (var city in _session.KnownCities()) DrawCity(shapes, city);
        _standing.Clear();
        _selectionAt = null;
        foreach (var group in _session.VisibleUnits().Where(u => !_battleIds.Contains(u.Id) && !_walkers.ContainsKey(u.Id)).GroupBy(u => u.Position))
            DrawUnitStack(group.OrderBy(u => u.Id).ToList());
        SyncActors();
        _tokens.Mesh = shapes.Build(_tokenMaterial);
        _tokenIcons.Mesh = null;
        ShowSelection(_selectionAt?.At, _selectionAt?.Radius ?? 0);
    }

    private (Vector3 At, float Radius)? _selectionAt;

    private void DrawCity(MeshBuilder b, City city)
    {
        var owner = Ui.ToColor(MapStyle.PlayerColor(city.Owner));
        var at = PositionOf(city.Position, YTokens);
        b.Ring(at, 0.62f, 0.05f, owner, 24);
        if (_session.City?.Id == city.Id) b.Ring(at, 0.8f, 0.07f, new Color(1f, 0.85f, 0.25f), 24);
        var info = _session.PlateOf(city);
        bool selected = _session.City?.Id == city.Id;
        var icon = _icons.TextureOrMissing(info.ProductionId);
        var anchor = WorldOf(city.Position, YTokens) + new Vector3(0, 0.3f, 0.95f);
        if (!_stalePlates.Remove(city.Id, out var plate) || !plate.Matches(info, owner, selected, icon, anchor))
        {
            // The old plate no longer shows what this city is now: free it and build the replacement facing the camera,
            // so the frame it is first drawn in is already oriented like every frame after it.
            plate?.QueueFree();
            plate = new CityNameplate(city.Id, info, owner, selected, icon, anchor);
            AddChild(plate);
            plate.OrientTo(GetViewport()?.GetCamera3D());
        }
        _plates.Add(plate);
    }

    private Vector3 StandOffsetOf(Hex hex)
    {
        var city = _session.Sim.State.CityAt(hex);
        if (city == null) return Vector3.Zero;
        return _improvements.CityRing(city) != null ? new Vector3(0.25f, 0, 0.2f) : new Vector3(0.42f, 0, 0.36f);
    }

    private void DrawUnitStack(List<Unit> stack)
    {
        var selected = stack.FirstOrDefault(u => u.Id == _session.SelectedUnitId);
        var top = selected ?? stack.OrderByDescending(u => _session.DefOf(u).Strength).First();
        var at = PositionOf(top.Position, YTokens + 0.01f) + StandOffsetOf(top.Position);
        var art = _session.ArtOf(top);
        // Every unit stands as a 3D actor (its .glb model, or UnitActor's generic question-mark mesh when it has none),
        // carrying its own banner and health bar; the flat layer only adds selection and the stack count.
        var anchor = at;
        anchor.Y = GroundAt(anchor.X, anchor.Z) + Footing.AnchorLift;
        _standing.Add((top, art, anchor, StackHealth(stack)));
        const float radius = 0.4f;
        if (selected != null) _selectionAt = (at, 0.48f);
        if (stack.Count > 1) AddLabel($"×{stack.Count}", at + Up(GroundAt(at.X, at.Z)) + new Vector3(radius, 0.2f, -radius), 22, Colors.White);
    }

    /// <summary>The stack's average health as 0..1, or null while every unit is unhurt.</summary>
    private static float? StackHealth(List<Unit> stack)
    {
        float average = (float)stack.Average(u => u.Health);
        return average >= 100 ? null : average / 100f;
    }

    // --- city screen overlay --------------------------------------------------------------------

    /// <summary>Work-tile tints go to the terrain shader (<c>tileB.G</c>); each tile the city can work, and its own,
    /// shows its yields as icons (<see cref="DrawYields"/>), in colour where a citizen works it and grey where none does.</summary>
    private void BuildOverlay()
    {
        var marks = new List<(Hex, byte)>();
        var icons = new MeshBuilder { DefaultUv = _atlas.WhiteUv, Ground = GroundAt };
        foreach (var (hex, mark) in _session.TileMarks())
        {
            if (mark is TileMark.None || _session.SightOf(hex) == Sight.Hidden) continue;
            // The city's own tile is always worked.
            if (mark == TileMark.Selected) { DrawYields(icons, hex, worked: true); continue; }
            marks.Add((hex, mark switch
            {
                TileMark.Worked => TileDataTexture.MarkWorked,
                TileMark.Workable => TileDataTexture.MarkWorkable,
                _ => TileDataTexture.MarkLocked,
            }));
            if (mark != TileMark.Locked) DrawYields(icons, hex, mark == TileMark.Worked);
        }
        _cityYields.Mesh = icons.Build(_yieldIconMaterial);
        _terrain.SetMarks(marks);
    }

    /// <summary>The yields of a work tile as icons (<see cref="YieldStack"/>), greyed where no citizen works it.</summary>
    private void DrawYields(MeshBuilder icons, Hex hex, bool worked) =>
        // The icons rest on the ground under each of them (MeshBuilder.Ground).
        YieldStack.Draw(icons, _atlas, PositionOf(hex, YOverlay), _session.YieldsOf(hex), grey: !worked);
}
