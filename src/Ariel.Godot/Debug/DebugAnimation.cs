using System.Text.Json;
using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>
/// Stages moves and battles for a recording (<c>--anim</c>), so animations can be reviewed without waiting for the rules
/// to produce them. The file's <c>anim</c> object is
/// <code>
/// { "seconds": 6, "events": [
///     { "at": 0.0, "look": [[5, 5]] },
///     { "at": 0.5, "move": { "from": [5, 5], "path": [[6, 5], [7, 5]] } },
///     { "at": 0.5, "battle": { "attacker": [5, 5], "defender": [6, 5], "winner": "attacker", "died": true, "advance": true } } ] }
/// </code>
/// <c>"fastTravel": true</c> records the moves at the fast travel pace.
/// A move or battle names the units by the tile they stand on; <c>look</c> (a list of tiles) centres the camera between them,
/// for the whole clip or, as an event, from its time on. The HUD is hidden, the clip starts once the scene has
/// settled (the frame is printed for the recorder to cut from) and the game quits when its seconds are up.
/// </summary>
internal sealed partial class DebugAnimation(string file, GameView view, GameSession session) : Node
{
    private const int Settle = 20;
    private readonly JsonElement _script =
        JsonDocument.Parse(System.IO.File.ReadAllText(file)).RootElement.GetProperty("anim").Clone();
    private int _frames, _next;
    private double _time;

    public override void _Process(double delta)
    {
        if (++_frames < Settle) return;
        if (_frames == Settle)
        {
            view.HideHud();
            if (_script.TryGetProperty("fastTravel", out var fast) && fast.GetBoolean()) view.DebugFastTravel();
            if (_script.TryGetProperty("look", out var first)) LookBetween(first);
            return;
        }
        if (_frames == Settle + 2) GD.Print($"anim: clip starts at frame {Engine.GetProcessFrames()}");
        if (_frames < Settle + 2) return;
        var events = _script.GetProperty("events");
        while (_next < events.GetArrayLength() && events[_next].GetProperty("at").GetDouble() <= _time)
            Play(events[_next++]);
        _time += delta;
        if (_time >= _script.GetProperty("seconds").GetDouble()) GetTree().Quit();
    }

    /// <summary>Centre the camera between the tiles <c>look</c> lists, when a scene's action lies between tiles.</summary>
    private void LookBetween(JsonElement look)
    {
        var grid = session.Sim.State.Grid;
        var sum = Vector3.Zero;
        foreach (var at in look.EnumerateArray())
            sum += MapRenderer.PositionOf(grid.HexOf(grid.TileAt(at[0].GetInt32(), at[1].GetInt32())));
        view.DebugFocus(sum / look.GetArrayLength());
    }

    private void Play(JsonElement entry)
    {
        var state = session.Sim.State;
        Hex At(JsonElement point) => state.Grid.HexOf(state.Grid.TileAt(point[0].GetInt32(), point[1].GetInt32()));
        Unit Standing(JsonElement point) => state.Units.FirstOrDefault(u => u.Position == At(point))
            ?? throw new ArgumentException($"{file}: no unit stands at {point}");

        if (entry.TryGetProperty("look", out var look))
        {
            LookBetween(look);
            return;
        }
        if (entry.TryGetProperty("move", out var move))
        {
            var unit = Standing(move.GetProperty("from"));
            foreach (var point in move.GetProperty("path").EnumerateArray())
            {
                var from = unit.Position;
                state.MoveUnit(unit.Id, At(point));
                session.Stage(new StepPlayback(unit.Id, unit.Type, unit.Owner, from, unit.Position, session.ArtOf(unit)));
            }
            return;
        }
        var battle = entry.GetProperty("battle");
        Unit attacker = Standing(battle.GetProperty("attacker")), defender = Standing(battle.GetProperty("defender"));
        bool attackerWins = battle.GetProperty("winner").GetString() == "attacker";
        bool died = battle.TryGetProperty("died", out var d) && d.GetBoolean();
        var loser = attackerWins ? defender : attacker;
        var playback = new BattlePlayback(attacker.Id, attacker.Type, attacker.Owner, attacker.Position,
            defender.Id, defender.Type, defender.Owner, defender.Position,
            attackerWins ? CombatOutcome.AttackerWon : CombatOutcome.DefenderWon,
            attackerWins ? attacker.Id : defender.Id, loser.Id, died, []);
        if (died) state.RemoveUnit(loser.Id);
        // With "advance", a winning attacker takes the fallen defender's tile, as the rules would have it.
        if (died && attackerWins && battle.TryGetProperty("advance", out var on) && on.GetBoolean())
            state.MoveUnit(attacker.Id, playback.DefenderHex);
        session.Stage(playback);
    }
}
