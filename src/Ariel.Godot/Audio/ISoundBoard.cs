using Ariel.Client.Audio;

namespace Ariel.Client;

/// <summary>What the in-game renderers may play. <see cref="Silent"/> stands in when audio is off (unattended runs and
/// headless), so callers never check.</summary>
internal interface ISoundBoard
{
    void Play(SoundCue cue);

    static ISoundBoard Silent { get; } = new SilentBoard();

    private sealed class SilentBoard : ISoundBoard
    {
        public void Play(SoundCue cue) { }
    }
}
