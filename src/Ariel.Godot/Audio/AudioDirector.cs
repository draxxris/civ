using Ariel.Client.Audio;
using Godot;

namespace Ariel.Client;

/// <summary>Everything the player hears, for the whole run: it outlives the setup screen and every game view. It
/// plays background music (the menu theme outside a game, the local player's era in one), the sounds a game session
/// queues (<see cref="GameSession.DequeueSound"/>), the renderers' unit sounds and a click for every button pressed.
/// Files come from the client's sound folder and the modules' art folders through an <see cref="AudioLibrary"/>; a
/// sound without a file is silent.
/// Shuffles and variations use a random generator of their own, never the simulation's, so sound cannot change a game.
/// </summary>
internal sealed partial class AudioDirector : Node, ISoundBoard
{
    public const string MusicBus = "Music", EffectsBus = "Effects", InterfaceBus = "Interface";
    /// <summary>Most sounds playing at once; the oldest is cut off for a new one.</summary>
    private const int Voices = 12;
    private static readonly StringName Hooked = "ariel_click";
    /// <summary>A file started again within this many milliseconds is skipped: ten units moving in one frame make
    /// one sound, not ten at once.</summary>
    private const ulong RepeatMilliseconds = 80;

    private readonly Dictionary<string, AudioStream?> _streams = new(StringComparer.Ordinal);
    private readonly Random _random = new();
    private readonly Dictionary<string, ulong> _started = new(StringComparer.Ordinal);
    private readonly AudioStreamPlayer[] _voices = new AudioStreamPlayer[Voices];
    private int _nextVoice;
    private AudioLibrary _library;
    private MusicDeck _music = null!;
    private ClientPreferences _preferences;
    /// <summary>The theme playing: an era's id, "" for the menu, null before the first frame.</summary>
    private string? _theme;
    private GameSession? _session;
    private int? _selected;

    public AudioDirector(AudioLibrary library, ClientPreferences preferences)
    {
        _library = library;
        _preferences = preferences;
    }

    public override void _Ready()
    {
        foreach (var bus in new[] { MusicBus, EffectsBus, InterfaceBus }) EnsureBus(bus);
        Apply(_preferences);
        for (int i = 0; i < Voices; i++) AddChild(_voices[i] = new AudioStreamPlayer { Bus = EffectsBus });
        _music = new MusicDeck(Load, _random);
        AddChild(_music);
        GetTree().NodeAdded += HookButton;
    }

    public override void _ExitTree() => GetTree().NodeAdded -= HookButton;

    /// <summary>Find sounds in this library from now on: the loaded mods' replaces the client-only one used at start.</summary>
    public void Use(AudioLibrary library)
    {
        _library = library;
        _theme = null; // Look the theme up again: the new modules may have tracks for it.
    }

    /// <summary>Take on changed volume preferences.</summary>
    public void Apply(ClientPreferences preferences)
    {
        _preferences = preferences;
        SetVolume("Master", preferences.MasterVolume);
        SetVolume(MusicBus, preferences.MusicVolume);
        SetVolume(EffectsBus, preferences.EffectsVolume);
        SetVolume(InterfaceBus, preferences.InterfaceVolume);
    }

    /// <summary>Called every frame with the game on screen, or null outside one: follow its music theme, play what it
    /// queued and voice a newly selected unit. Cheap when nothing changed.</summary>
    public void Follow(GameSession? session)
    {
        if (!ReferenceEquals(session, _session)) { _session = session; _selected = session?.SelectedUnitId; }
        Theme(session?.MusicTheme);
        if (session is null) return;
        while (session.DequeueSound() is { } cue) Play(cue);
        if (session.SelectedUnitId == _selected) return;
        _selected = session.SelectedUnitId;
        if (session.Unit is { } unit) Play(session.Voice(unit.Type, UnitSound.Select));
    }

    public void Play(SoundCue cue)
    {
        var files = cue switch
        {
            EventSound e => _library.Sounds(e.Cue),
            UnitVoice v => _library.Unit(v.Type, v.CombatType, v.Sound),
            _ => [],
        };
        Play(files, EffectsBus);
    }

    /// <summary>Outside a game (null) the client's menu theme; in one, the era's tracks, or the client's game theme for
    /// an era without music of its own.</summary>
    private void Theme(string? era)
    {
        string theme = era ?? "";
        if (theme == _theme) return;
        _theme = theme;
        var tracks = era is null ? _library.ClientMusic(ClientSounds.MenuTheme) : _library.Music(era);
        if (era is not null && tracks.Count == 0) tracks = _library.ClientMusic(ClientSounds.GameTheme);
        _music.Play(tracks);
    }

    private void Play(IReadOnlyList<string> files, string bus)
    {
        if (files.Count == 0) return;
        string path = files[files.Count == 1 ? 0 : _random.Next(files.Count)];
        ulong now = Time.GetTicksMsec();
        if (_started.TryGetValue(path, out ulong last) && now - last < RepeatMilliseconds) return;
        if (Load(path) is not { } stream) return;
        _started[path] = now;
        var voice = _voices.FirstOrDefault(v => !v.Playing) ?? _voices[_nextVoice++ % Voices];
        voice.Bus = bus;
        voice.Stream = stream;
        voice.Play();
    }

    /// <summary>Every button, wherever it is built (base screens, mod screens, dialogs), clicks when pressed. A button
    /// may name another of the client's sounds in its <c>ariel_click</c> metadata, or the empty string for none.</summary>
    private void HookButton(Node node)
    {
        if (node is not BaseButton button || button.HasMeta(Hooked)) return;
        button.SetMeta(Hooked, ClientSounds.Click);
        button.Pressed += () =>
        {
            if (IsInstanceValid(button) && button.GetMeta(Hooked).AsString() is { Length: > 0 } sound)
                Play(_library.Interface(sound), InterfaceBus);
        };
    }

    /// <summary>A file's stream, loaded once on first use; null (and one warning) for a file Godot cannot read.</summary>
    private AudioStream? Load(string path)
    {
        if (_streams.TryGetValue(path, out var cached)) return cached;
        AudioStream? stream = System.IO.Path.GetExtension(path).ToLowerInvariant() switch
        {
            ".ogg" => AudioStreamOggVorbis.LoadFromFile(path),
            ".wav" => AudioStreamWav.LoadFromFile(path),
            ".mp3" => AudioStreamMP3.LoadFromFile(path),
            _ => null,
        };
        if (stream is null) GD.PushWarning($"Could not load sound {path}");
        else if (OS.IsStdOutVerbose()) GD.Print($"Loaded sound {path}");
        return _streams[path] = stream;
    }

    private static void EnsureBus(string name)
    {
        if (AudioServer.GetBusIndex(name) >= 0) return;
        AudioServer.AddBus();
        int index = AudioServer.BusCount - 1;
        AudioServer.SetBusName(index, name);
        AudioServer.SetBusSend(index, "Master");
    }

    private static void SetVolume(string bus, int percent)
    {
        int index = AudioServer.GetBusIndex(bus);
        if (index < 0) return;
        float linear = Math.Clamp(percent, 0, 100) / 100f;
        AudioServer.SetBusMute(index, linear <= 0);
        AudioServer.SetBusVolumeDb(index, linear > 0 ? Mathf.LinearToDb(linear) : -80f);
    }
}
