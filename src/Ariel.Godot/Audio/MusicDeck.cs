using Godot;

namespace Ariel.Client;

/// <summary>Background music: plays the tracks of one theme in a shuffled order, with a pause between them, and
/// crossfades when the theme changes. A theme without tracks fades to silence.</summary>
internal sealed partial class MusicDeck : Node
{
    private const float FadeSeconds = 2.5f, GapSeconds = 4f, Silent = -40f;

    private readonly Func<string, AudioStream?> _load;
    private readonly Random _random;
    private readonly AudioStreamPlayer[] _decks = new AudioStreamPlayer[2];
    /// <summary>Each deck's fade, killed before the deck is faded again or reused, so an old fade-out never stops a
    /// track that started since.</summary>
    private readonly Tween?[] _fades = new Tween?[2];
    private int _live;
    private IReadOnlyList<string> _tracks = [];
    private string? _last;
    private SceneTreeTimer? _gap;

    public MusicDeck(Func<string, AudioStream?> load, Random random)
    {
        _load = load;
        _random = random;
    }

    public override void _Ready()
    {
        for (int i = 0; i < _decks.Length; i++)
        {
            int index = i;
            var deck = _decks[i] = new AudioStreamPlayer { Bus = AudioDirector.MusicBus, VolumeDb = Silent };
            deck.Finished += () => { if (index == _live) Rest(); };
            AddChild(deck);
        }
    }

    /// <summary>Play these tracks from now on; the same list as before keeps the current track.</summary>
    public void Play(IReadOnlyList<string> tracks)
    {
        if (tracks.SequenceEqual(_tracks)) return;
        _tracks = tracks;
        _last = null;
        _gap = null;
        Next();
    }

    /// <summary>Between tracks: wait, then play another of the current theme's.</summary>
    private void Rest()
    {
        var gap = _gap = GetTree().CreateTimer(GapSeconds);
        gap.Timeout += () => { if (ReferenceEquals(gap, _gap)) Next(); };
    }

    /// <summary>Fade the playing deck out and the next track in on the other deck.</summary>
    private void Next()
    {
        _gap = null;
        FadeTo(_live, Silent, stop: true);
        var stream = Pick() is { } path ? _load(path) : null;
        if (stream is null) return;
        _live = 1 - _live;
        _fades[_live]?.Kill();
        var deck = _decks[_live];
        deck.Stream = stream;
        deck.VolumeDb = Silent;
        deck.Play();
        FadeTo(_live, 0f, stop: false);
    }

    private string? Pick()
    {
        if (_tracks.Count == 0) return null;
        var choices = _tracks.Count > 1 ? _tracks.Where(t => t != _last).ToArray() : _tracks.ToArray();
        return _last = choices[_random.Next(choices.Length)];
    }

    private void FadeTo(int index, float db, bool stop)
    {
        var deck = _decks[index];
        _fades[index]?.Kill();
        _fades[index] = null;
        if (!deck.Playing) return;
        var tween = _fades[index] = CreateTween();
        tween.TweenProperty(deck, AudioStreamPlayer.PropertyName.VolumeDb.ToString(), db, FadeSeconds);
        if (stop) tween.TweenCallback(Callable.From(deck.Stop));
    }
}
