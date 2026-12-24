using Godot;

namespace Ariel.Client;

/// <summary>
/// Units walking from plot to plot, replayed in the order the session reports steps and battles. Every unit walks its
/// own steps one after another, all units at once; a battle waits for the steps before it, and steps after a battle
/// wait for it. A walking unit leaves its stack and comes back when it has no steps left. Steps the local player
/// cannot see, and units without a 3D model, skip straight to the end.
/// </summary>
internal sealed partial class MapRenderer
{
    /// <summary>Base seconds a step takes, before <see cref="MoveTimeScale"/>; a ship takes longer, so that its oars and wake
    /// can be seen.</summary>
    private const float StepTime = 0.22f, SailTime = 0.6f;
    /// <summary>Longest run of steps a walker plays at full length; longer runs speed up to fit.</summary>
    private const int FullSpeedSteps = 6;
    /// <summary>The player's pace of movement (<see cref="ClientPreferences.MoveTimeScale"/>).</summary>
    public float MoveTimeScale { get; set; } = new ClientPreferences().MoveTimeScale;

    /// <summary>One step of a walk. <paramref name="Art"/> is the unit's art once its move is over, which the session
    /// records for every step of it.</summary>
    private readonly record struct Step(Vector3 From, Vector3 To, Hex ToHex, int After, string Art, bool Wet);

    private sealed class Walker(UnitActor actor, string type)
    {
        public UnitActor Actor { get; set; } = actor;
        /// <summary>The unit type, for its move sound.</summary>
        public string Type { get; } = type;
        /// <summary>Whether the walk has made its move sound: once a walk, when it first sets off.</summary>
        public bool Heard { get; set; }
        public Queue<Step> Steps { get; } = new();
        public Vector3 StepFrom { get; set; }
        public Vector3 StepTo { get; set; }
        public float Time { get; set; } = -1; // The share of the step walked; negative until it may start.
        public bool First { get; set; } = true;
        public bool Moving { get; set; }
    }

    private readonly Dictionary<int, Walker> _walkers = new();
    private readonly List<int> _walked = new();
    private readonly Queue<(BattlePlayback Battle, int StepsBefore)> _pendingBattles = new();
    private int _battlesQueued, _battlesDone, _stepsQueued, _stepsDone;

    /// <summary>Whether units are still walking or waiting to fight on screen.</summary>
    private bool Replaying => _walkers.Count > 0 || _battle != null;

    /// <summary>Take everything the session has to replay. Steps join their unit's walk; battles wait their turn.</summary>
    private void DrainPlayback()
    {
        while (_session.DequeuePlayback() is { } item)
        {
            if (item is BattlePlayback battle)
            {
                _pendingBattles.Enqueue((battle, _stepsQueued));
                _battlesQueued++;
                continue;
            }
            var step = (StepPlayback)item;
            _stepsQueued++;
            if (Clean || (!Seen(step.From) && !Seen(step.To))) { _stepsDone++; continue; }
            if (!_walkers.TryGetValue(step.UnitId, out var walker))
            {
                // Adopt the standing actor when present so clip crossfades, wheel/tread phase, oars and turn state
                // carry seamlessly into the move instead of snapping to a fresh actor.
                if (!_actors.Remove(step.UnitId, out var actor))
                {
                    actor = NewActor(step.Art, step.Owner, step.UnitId);
                    actor.Rotation = new Vector3(0, _facing.GetValueOrDefault(step.UnitId), 0);
                    actor.Anchor = StandAnchor(step.From, actor);
                    actor.Position = actor.Anchor;
                    AddChild(actor);
                    actor.Play("idle");
                    actor.SeatOnGround();
                }
                walker = new Walker(actor, step.Type);
                _walkers[step.UnitId] = walker;
                _revision = -1; // Redraw the stacks without the walker.
            }
            var from = walker.Steps.Count == 0 && walker.Time < 0
                ? walker.Actor.Anchor
                : SurfaceAnchor(PositionOf(step.From), walker.Actor);
            var to = SurfaceAnchor(PositionOf(step.To), walker.Actor);
            if (Period > 0) to.X += Mathf.Round((from.X - to.X) / Period) * Period;
            walker.Steps.Enqueue(new Step(from, to, step.To, _battlesQueued, step.Art, Wet(step.From) || Wet(step.To)));
        }
    }

    private bool Wet(Hex hex)
    {
        var plot = _session.Sim.State.PlotAt(hex);
        return plot.IsLake || _session.Sim.Content.Get<Ariel.Content.Schema.TerrainDef>(plot.Terrain).IsWater;
    }

    /// <summary>Start the next battle once every step before it has finished; ones nobody can see are skipped.</summary>
    private void StartNextBattle()
    {
        while (_battle == null && _pendingBattles.TryPeek(out var next) && _stepsDone >= next.StepsBefore)
        {
            _pendingBattles.Dequeue();
            var p = next.Battle;
            if (!Seen(p.AttackerHex) && !Seen(p.DefenderHex)) { _battlesDone++; continue; }
            SetWalkerVisible(p.AttackerId, false);
            SetWalkerVisible(p.DefenderId, false);
            _battle = Begin(p);
        }
    }

    private void SetWalkerVisible(int unit, bool visible)
    {
        if (_walkers.TryGetValue(unit, out var walker)) walker.Actor.Visible = visible;
    }

    /// <summary>Replace a walker's model with one drawn as <paramref name="art"/>, keeping its colour and visibility.</summary>
    private UnitActor Restyle(Walker walker, int unit, string art)
    {
        var old = walker.Actor;
        var actor = NewActor(art, old.OwnerColor, unit);
        actor.Visible = old.Visible;
        actor.Rotation = old.Rotation;
        actor.Anchor = old.Anchor;
        actor.Position = old.Position;
        AddChild(actor);
        old.QueueFree();
        walker.Actor = actor;
        return actor;
    }

    /// <summary>A ship gathers way over its first step and loses it over its last.</summary>
    private static float Glide(float f, bool first, bool last) => (first, last) switch
    {
        (true, true) => f * f * (3 - 2 * f),
        (true, false) => f * f * (2 - f),
        (false, true) => f * (1 + f - f * f),
        _ => f,
    };

    private void AdvanceWalkers(float delta)
    {
        foreach (var (id, walker) in _walkers)
        {
            var actor = walker.Actor;
            if (!walker.Steps.TryPeek(out var step))
            {
                if (actor.Walk?.Active != true && actor.Exhaust?.Active != true) _walked.Add(id);
                continue;
            }
            if (walker.Time < 0)
            {
                if (step.After > _battlesDone) continue; // A battle before this step is still to play.
                walker.Time = 0;
                walker.Moving = false;
                // Embarking, landing and boarding each end the unit's moves, so its look changes only on the last step
                // of a move: take on the art it ends with there.
                if (walker.Steps.Count == 1 && step.Art != actor.Art) actor = Restyle(walker, id, step.Art);
                walker.StepFrom = SurfaceAnchor(step.From, actor);
                walker.StepTo = walker.Steps.Count == 1
                    ? StandAnchor(step.ToHex, actor, walker.StepFrom.X)
                    : SurfaceAnchor(step.To, actor);
                actor.Anchor = walker.StepFrom;
                actor.TurnToward(walker.StepTo - walker.StepFrom);
                if (actor.Turning && walker.First) actor.Play("idle");
            }
            if (!walker.Moving)
            {
                // It turns on the spot before setting off, and takes later bends on the move.
                if (actor.Turning && walker.First) continue;
                walker.Moving = true;
                actor.Play("run");
                if (!walker.Heard) { walker.Heard = true; _sounds.Play(_session.Voice(walker.Type, Audio.UnitSound.Move)); }
            }
            float baseTime = actor.Ship != null ? SailTime : StepTime;
            float duration = baseTime * MoveTimeScale * Mathf.Min(1f, (float)FullSpeedSteps / walker.Steps.Count);
            walker.Time += delta / duration; // A share, so a change of pace mid-step does not jump the unit.
            float f = Mathf.Clamp(walker.Time, 0f, 1f);
            var at = walker.StepFrom.Lerp(walker.StepTo, Glide(f, walker.First, walker.Steps.Count == 1));
            at.Y = SurfaceY(actor, at.X, at.Z);
            actor.Anchor = at;
            actor.Wet = step.Wet;
            actor.Exhaust?.Drive(step.Wet);
            if (f < 1f) continue;
            walker.Steps.Dequeue();
            walker.Time = -1;
            walker.Moving = false;
            walker.First = false;
            // Keep the facing the unit arrived with, not the bearing from where it started.
            var course = walker.StepTo - walker.StepFrom;
            if (course.X * course.X + course.Z * course.Z > 1e-6f)
                _facing[id] = Mathf.Atan2(course.X, course.Z);
            _lastHex.Remove(id);
            _stepsDone++;
            if (walker.Steps.Count == 0)
            {
                actor.Play("idle");
                if (actor.Walk == null && actor.Exhaust == null) _walked.Add(id); // A plume eases out first.
            }
            else if (walker.Steps.Peek().After > _battlesDone) actor.Play("idle");
        }
        if (_walked.Count == 0) return;
        foreach (int id in _walked)
        {
            _walkers.Remove(id, out var done);
            // Hand the actor back to the standing map so idle crossfades, wheel/tread offsets, oars and turns settle
            // without a swap; SyncActors frees it if the unit is hidden under a stronger stack member.
            if (!_actors.ContainsKey(id)) _actors[id] = done!.Actor;
            else done!.Actor.QueueFree();
        }
        _walked.Clear();
        _revision = -1; // Put the walkers back into their stacks.
    }
}
