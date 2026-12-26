using Ariel.Game;
using Godot;

namespace Ariel.Client;

/// <summary>3D unit models standing on the map, and the Ariel 4 style attack and death animations played over them.</summary>
internal sealed partial class MapRenderer
{
    private const float StrikeTime = 0.3f, FinaleTime = 0.45f, HoldTime = 0.15f, MaxLunge = 0.35f;
    private const float FacingStep = Mathf.Pi / 3, FacingOffset = Mathf.Pi / 6;

    /// <summary>A battle with a ship that turns to fight starts with this long to come round.</summary>
    private const float TurnTime = 0.55f;

    private sealed class Battle(BattlePlayback playback, UnitActor attacker, UnitActor defender, Vector3 from, Vector3 to, bool[] strikes, bool slides)
    {
        public BattlePlayback Playback { get; } = playback;
        public UnitActor Attacker { get; } = attacker;
        public UnitActor Defender { get; } = defender;
        public Vector3 From { get; } = from;
        public Vector3 To { get; } = to;
        public bool[] Strikes { get; } = strikes;
        public bool Slides { get; } = slides;
        public float Time { get; set; }
        public int Strike { get; set; } = -1;
        public bool Finale { get; set; }
        /// <summary>Whether the current blow has landed on its target.</summary>
        public bool Landed { get; set; }
        /// <summary>Seconds before the first blow, and each blow's length.</summary>
        public float Prelude { get; init; }
        public float[] Durations { get; init; } = [];
        public float StrikesEnd { get; init; }
        public float FinaleDuration { get; init; }
        /// <summary>Seconds the winner takes to move up, when it <see cref="Slides"/>.</summary>
        public float SlideTime { get; init; }
    }

    private readonly Dictionary<int, UnitActor> _actors = new();
    private readonly Dictionary<int, Hex> _lastHex = new();
    private readonly Dictionary<int, float> _facing = new();
    private readonly List<(Unit Unit, string Art, Vector3 At, float? Health)> _standing = new();
    private readonly HashSet<int> _battleIds = new();
    private Battle? _battle;

    /// <summary>True while a battle animation is on screen.</summary>
    public bool Fighting => _battle != null;

    private static Color OwnerColor(int owner) => Ui.ToColor(MapStyle.PlayerColor(owner));

    private void SyncActors()
    {
        var wanted = new HashSet<int>();
        foreach (var (unit, art, at, health) in _standing)
        {
            wanted.Add(unit.Id);
            if (_actors.TryGetValue(unit.Id, out var actor) && actor.Art != art)
            {
                // The unit's look changed (it embarked or landed, say): replace the model, keeping its facing.
                actor.QueueFree();
                _actors.Remove(unit.Id);
                actor = null;
            }
            bool reused = actor != null;
            if (actor == null)
            {
                actor = NewActor(art, unit.Owner, unit.Id);
                _actors[unit.Id] = actor;
                AddChild(actor);
            }
            actor.Anchor = SurfaceAnchor(at, actor);
            actor.Position = actor.Anchor;
            float yaw = FacingOf(unit);
            if (reused && actor.Ship != null) actor.Ship.SteerTo(yaw);
            else actor.Rotation = new Vector3(0, yaw, 0);
            actor.SetHealth(health);
            actor.Play(_session.ActivityOf(unit) is UnitActivity.Fortify or UnitActivity.Sentry ? "fortify" : "idle");
            actor.SeatOnGround();
        }
        foreach (var id in _actors.Keys.Where(id => !wanted.Contains(id)).ToList())
        {
            _actors[id].QueueFree();
            _actors.Remove(id);
            // Keep facing across walks, battles and stack hiding; only forget units removed from the game.
            if (_session.Sim.State.FindUnit(id) == null)
            {
                _lastHex.Remove(id);
                _facing.Remove(id);
            }
        }
    }

    /// <summary>A unit that stands on the ground follows the terrain as drawn; one afloat or aloft, the height field.</summary>
    private float SurfaceY(UnitActor actor, float x, float z) =>
        (actor.Footing.Grounded ? DrawnAt(x, z) : GroundAt(x, z)) + Footing.AnchorLift;

    private Vector3 SurfaceAnchor(Vector3 at, UnitActor actor) =>
        new(at.X, SurfaceY(actor, at.X, at.Z), at.Z);

    private Vector3 StandAnchor(Hex hex, UnitActor actor, float? nearX = null)
    {
        var at = PositionOf(hex) + StandOffsetOf(hex);
        if (nearX is { } x && Period > 0) at.X += Mathf.Round((x - at.X) / Period) * Period;
        at.Y = SurfaceY(actor, at.X, at.Z);
        return at;
    }

    /// <summary>An actor showing <paramref name="art"/> in the owner's colour; <paramref name="unit"/> keeps a ship's idle
    /// bob in step from one actor to the next.</summary>
    private UnitActor NewActor(string art, int owner, int unit) => NewActor(art, OwnerColor(owner), unit);

    private UnitActor NewActor(string art, Color colour, int unit) =>
        new(_models.Instantiate(art, colour), colour, _models.ShipOf(art), _sea, unit, _models.FootingOf(art), _models.IdlesOf(art),
            _models.TurretOf(art), _models.WeaponOf(art))
            { Ground = DrawnAt, Art = art };

    /// <summary>One of the six hex facings: the direction of the unit's last step, or the previous facing.</summary>
    private float FacingOf(Unit unit)
    {
        float yaw = _facing.GetValueOrDefault(unit.Id, 0f);
        if (_lastHex.TryGetValue(unit.Id, out var previous) && previous != unit.Position)
        {
            var d = WorldOf(unit.Position) - WorldOf(previous);
            if (Period > 0 && Mathf.Abs(d.X) > Period / 2) d.X -= Mathf.Sign(d.X) * Period;
            yaw = Mathf.Round((Mathf.Atan2(d.X, d.Z) - FacingOffset) / FacingStep) * FacingStep + FacingOffset;
        }
        _lastHex[unit.Id] = unit.Position;
        return _facing[unit.Id] = yaw;
    }

    /// <summary>Keep every actor on the world copy nearest the camera, like the labels.</summary>
    private void PlaceActors(float focusX)
    {
        foreach (var actor in _actors.Values) Place(actor, focusX);
        foreach (var walker in _walkers.Values) Place(walker.Actor, focusX);
        if (_battle == null) return;
        Place(_battle.Attacker, focusX);
        Place(_battle.Defender, focusX);
    }

    private void Place(UnitActor actor, float focusX)
    {
        var p = actor.Anchor;
        if (Period > 0) p.X += Mathf.Round((focusX - p.X) / Period) * Period;
        actor.Position = p;
    }

    // --- battles --------------------------------------------------------------------------------

    private bool Seen(Hex hex) => _session.SightOf(_session.Sim.State.PlotAt(hex)) == Sight.Visible;

    private Battle Begin(BattlePlayback p)
    {
        foreach (var id in new[] { p.AttackerId, p.DefenderId })
        {
            _battleIds.Add(id);
            if (_actors.Remove(id, out var old)) old.QueueFree();
        }
        _revision = -1; // Redraw the flat layer without the two fighters.
        var from = WorldOf(p.AttackerHex, Footing.AnchorLift);
        var to = WorldOf(p.DefenderHex, Footing.AnchorLift);
        if (Period > 0) to.X += Mathf.Round((from.X - to.X) / Period) * Period;
        var attacker = NewActor(p.AttackerType, p.AttackerOwner, p.AttackerId);
        var defender = NewActor(p.DefenderType, p.DefenderOwner, p.DefenderId);
        StandIn(attacker, p.AttackerId, from, to - from);
        StandIn(defender, p.DefenderId, to, from - to);
        attacker.Play("idle");
        defender.Play("idle");
        bool slides = p.WinnerId == p.AttackerId && _session.Sim.State.FindUnit(p.AttackerId)?.Position == p.DefenderHex;
        var strikes = Strikes(p);
        // An unarmed ship strikes no blows.
        strikes = strikes.Where(byAttacker => (byAttacker ? attacker : defender).Ship?.Attack?.Armed != false).ToArray();
        var durations = strikes.Select(byAttacker => DurationOf(byAttacker ? attacker : defender)).ToArray();
        float prelude = attacker.Ship?.Attack?.Armed == true || defender.Ship?.Attack?.Armed == true ? TurnTime : 0;
        var loser = p.LoserId == p.AttackerId ? attacker : defender;
        ComeAbout(attacker, defender);
        ComeAbout(defender, attacker);
        return new Battle(p, attacker, defender, from, to, strikes, slides)
        {
            Prelude = prelude, Durations = durations, StrikesEnd = prelude + durations.Sum(),
            FinaleDuration = !p.LoserDied ? FinaleTime
                : loser.Aloft && !loser.HasClip("die") ? UnitActor.CrashTime + HoldTime * 2
                : loser.Ship is { } sunk ? sunk.SinkDuration
                : loser.Walk is { } legs && !loser.HasClip("die") ? legs.DeathDuration : FinaleTime,
            SlideTime = FinaleTime * MoveTimeScale,
        };
    }

    private static float DurationOf(UnitActor actor) => actor.Ship?.Attack?.Duration ?? actor.Weapon?.Duration ?? StrikeTime;

    /// <summary>Put a fighter on its plot. A ship that fights by its rig keeps the way it was lying and comes round from
    /// there; any other unit faces its enemy.</summary>
    private void StandIn(UnitActor actor, int unit, Vector3 at, Vector3 toEnemy)
    {
        at = SurfaceAnchor(at, actor);
        actor.Anchor = at;
        actor.Position = at;
        AddChild(actor);
        if (actor.Ship?.Attack != null) actor.Rotation = new Vector3(0, _facing.GetValueOrDefault(unit), 0);
        else actor.FaceToward(toEnemy);
    }

    private static void ComeAbout(UnitActor ship, UnitActor enemy)
    {
        if (ship.Ship is not { Attack.Armed: true } rig) return;
        ship.TurnToward(enemy.Anchor - ship.Anchor, rig.Beam);
        rig.Aim(enemy.Anchor + (ship.Position - ship.Anchor));
    }

    /// <summary>Who lands each blow, true for the attacker; at most four, ending with the winner's.</summary>
    private static bool[] Strikes(BattlePlayback p)
    {
        bool attackerWon = p.WinnerId == p.AttackerId;
        var hits = new List<bool>();
        int attacker = 100, defender = 100;
        foreach (var round in p.Rounds)
        {
            if (round.DefenderHealth < defender) hits.Add(true);
            else if (round.AttackerHealth < attacker) hits.Add(false);
            attacker = round.AttackerHealth; defender = round.DefenderHealth;
        }
        if (hits.Count == 0) hits.AddRange([true, false, true]);
        var sampled = hits.Count <= 4 ? hits : Enumerable.Range(0, 4).Select(i => hits[i * (hits.Count - 1) / 3]).ToList();
        sampled[^1] = attackerWon;
        if (sampled.Count < 2) sampled.Insert(0, !attackerWon);
        return sampled.ToArray();
    }

    public override void _Process(double delta)
    {
        if (_battle != null) Advance(_battle, (float)delta);
        if (_walkers.Count > 0) AdvanceWalkers((float)delta);
    }

    private void Advance(Battle b, float delta)
    {
        b.Time += delta;
        var a = b.Attacker; var d = b.Defender;
        if (b.Time < b.Prelude) return;
        if (b.Time < b.StrikesEnd) { Exchange(b); return; }
        if (!b.Finale) StartFinale(b);
        float since = b.Time - b.StrikesEnd;
        float f = Mathf.Clamp(since / FinaleTime, 0f, 1f);
        if (b.Playback.LoserDied)
        {
            var loser = b.Playback.LoserId == b.Playback.AttackerId ? a : d;
            if (!loser.HasClip("die") && loser.Walk?.Dying != true)
                loser.Fall = loser.Aloft ? Mathf.Clamp(since / UnitActor.CrashTime, 0f, 1f) : f;
        }
        float done = b.FinaleDuration;
        if (b.Slides)
        {
            // The winner moves up once the loser is out of its way: at the end of a long finale.
            float start = b.FinaleDuration - FinaleTime;
            done = Mathf.Max(done, start + b.SlideTime);
            float s = Mathf.Clamp((since - start) / b.SlideTime, 0f, 1f);
            if (s > 0)
            {
                a.TurnToward(b.To - b.From);
                a.Play(s < 1f ? "run" : "idle");
            }
            var at = b.From.Lerp(b.To, s * s * (3 - 2 * s));
            at.Y = SurfaceY(a, at.X, at.Z);
            a.Anchor = at;
        }
        if (since >= done + HoldTime) EndBattle(b);
    }

    private void StartFinale(Battle b)
    {
        b.Finale = true;
        var a = b.Attacker; var d = b.Defender;
        a.Lunge = d.Lunge = a.Shake = d.Shake = 0;
        bool attackerWon = b.Playback.WinnerId == b.Playback.AttackerId;
        var (winner, loser) = attackerWon ? (a, d) : (d, a);
        winner.Play("idle");
        Resume(winner, b.Playback.WinnerId);
        if (b.Playback.LoserDied)
        {
            loser.Play("die", FinaleTime);
            loser.Ship?.Sink();
            var p = b.Playback;
            _sounds.Play(_session.Voice(p.LoserId == p.AttackerId ? p.AttackerType : p.DefenderType, Audio.UnitSound.Die));
        }
        else
        {
            loser.Play("idle");
            Resume(loser, b.Playback.LoserId);
        }
    }

    /// <summary>A ship done fighting trains its guns fore and aft and comes back to the way it was lying.</summary>
    private void Resume(UnitActor actor, int unit)
    {
        if (actor.Ship is not { } rig) return;
        rig.Relax();
        rig.SteerTo(_facing.GetValueOrDefault(unit));
    }

    private void Exchange(Battle b)
    {
        int i = 0;
        float start = b.Prelude;
        while (i < b.Strikes.Length - 1 && b.Time >= start + b.Durations[i]) start += b.Durations[i++];
        float into = b.Time - start, f = Mathf.Clamp(into / b.Durations[i], 0f, 1f);
        bool attackerHits = b.Strikes[i];
        var hitter = attackerHits ? b.Attacker : b.Defender;
        var victim = attackerHits ? b.Defender : b.Attacker;
        if (i != b.Strike)
        {
            b.Strike = i;
            b.Landed = false;
            hitter.Play("attack", b.Durations[i]);
            victim.Play("hurt", b.Durations[i]);
            hitter.Ship?.Attack?.Fire(hitter.Ship, victim.Airborne ? victim.Middle : victim.Position, victim.Airborne, _sea);
            hitter.Weapon?.Strike(victim);
            var p = b.Playback;
            _sounds.Play(_session.Voice(attackerHits ? p.AttackerType : p.DefenderType, Audio.UnitSound.Attack));
            _sounds.Play(_session.Voice(attackerHits ? p.DefenderType : p.AttackerType, Audio.UnitSound.Hurt));
        }
        if (!b.Landed && into >= (hitter.Ship?.Attack?.HitAt ?? hitter.Weapon?.HitAt ?? b.Durations[i] * 0.4f))
        {
            b.Landed = true;
            victim.Ship?.Hit(hitter.Position, hitter.Ship?.Attack?.Impact ?? 1);
        }
        bool lunges = hitter.Ship == null && !hitter.HasClip("attack");
        hitter.Lunge = lunges ? Mathf.Sin(f * Mathf.Pi) * (hitter.Weapon?.Advance ?? MaxLunge) : 0;
        hitter.Shake = 0;
        victim.Lunge = 0;
        victim.Shake = !victim.HasClip("hurt") && b.Landed ? Mathf.Sin(f * 50f) * 0.05f * (1 - f) : 0;
    }

    private void EndBattle(Battle b)
    {
        var p = b.Playback;
        var dir = b.To - b.From;
        if (dir.X * dir.X + dir.Z * dir.Z > 1e-6f)
        {
            if (b.Attacker.Ship == null || b.Slides)
            {
                _facing[p.AttackerId] = Mathf.Atan2(dir.X, dir.Z);
                _lastHex.Remove(p.AttackerId);
            }
            if (b.Defender.Ship == null)
            {
                _facing[p.DefenderId] = Mathf.Atan2(-dir.X, -dir.Z);
                _lastHex.Remove(p.DefenderId);
            }
        }
        if (p.LoserDied)
        {
            _facing.Remove(p.LoserId);
            _lastHex.Remove(p.LoserId);
        }
        b.Attacker.QueueFree();
        b.Defender.QueueFree();
        _battleIds.Remove(p.AttackerId);
        _battleIds.Remove(p.DefenderId);
        SetWalkerVisible(p.AttackerId, true);
        SetWalkerVisible(p.DefenderId, true);
        if (_walkers.TryGetValue(p.AttackerId, out var aw)) aw.Actor.Rotation = new Vector3(0, _facing.GetValueOrDefault(p.AttackerId), 0);
        if (_walkers.TryGetValue(p.DefenderId, out var dw)) dw.Actor.Rotation = new Vector3(0, _facing.GetValueOrDefault(p.DefenderId), 0);
        _battle = null;
        _battlesDone++;
        _revision = -1;
    }
}
