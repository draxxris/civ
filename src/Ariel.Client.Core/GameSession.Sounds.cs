using Ariel.Client.Audio;
using Ariel.Game;
using Schema = Ariel.Content.Schema;

namespace Ariel.Client;

public sealed partial class GameSession
{
    /// <summary>Most sounds kept waiting; a long AI turn's oldest give way.</summary>
    private const int MaxSounds = 32;

    private readonly Queue<SoundCue> _sounds = new();
    private readonly HashSet<string> _heardThisCollect = new(StringComparer.Ordinal);
    private NoticeContext? _soundContext;
    private IReadOnlyList<ISoundSource> _soundSources = [];

    /// <summary>The music theme for the local player: the id of the era they have reached in full
    /// (<see cref="EraStanding"/>). Kept current as events are read, so a front end can compare it every frame.</summary>
    public string MusicTheme { get; private set; } = "";

    /// <summary>A unit type's sound, with the combat type its fallback needs.</summary>
    public UnitVoice Voice(string type, UnitSound sound) =>
        new(type, Sim.Content.TryGet<Schema.UnitDef>(type, out var unit) ? unit.CombatType : null, sound);

    /// <summary>Take the oldest sound to play, or null when none is waiting.</summary>
    public SoundCue? DequeueSound() => _sounds.Count > 0 ? _sounds.Dequeue() : null;

    /// <summary>A load or a new game starts silent, in the era it stands in.</summary>
    private void ResetSounds()
    {
        _sounds.Clear();
        MusicTheme = EraStanding.CurrentId(Sim, LocalPlayer);
    }

    /// <summary>Before a batch of events: a cue plays at most once per batch, however many events ask for it.</summary>
    private void BeginSounds()
    {
        _heardThisCollect.Clear();
        _soundContext = null;
        _soundSources = Sim.Content.Services.Get<ISoundSource>();
    }

    /// <summary>The sound the modules name for an event (the first source that names one), queued for the front end.
    /// The modules decide what the local player hears, as they do for notices; fights and moves are heard as the map
    /// replays them, not here (steps never reach this).</summary>
    private void HearEvent(DomainEvent e)
    {
        if (e is EraEntered entered && entered.Player == LocalPlayer) MusicTheme = entered.Era;
        if (_soundSources.Count == 0) return;
        _soundContext ??= new NoticeContext(Sim, LocalPlayer, _myUnits);
        foreach (var source in _soundSources)
        {
            if (source.Cue(_soundContext, e) is not { } cue) continue;
            if (_heardThisCollect.Add(cue))
            {
                _sounds.Enqueue(new EventSound(cue));
                while (_sounds.Count > MaxSounds) _sounds.Dequeue();
            }
            return;
        }
    }
}
