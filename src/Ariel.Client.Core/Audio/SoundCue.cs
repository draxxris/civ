namespace Ariel.Client.Audio;

/// <summary>Something the local player should hear.</summary>
public abstract record SoundCue;

/// <summary>A game sound named by a module: a cue id <c>module:path</c>, the module that owns the sound and its path
/// under that module's <c>art/sounds</c> folder (<see cref="AudioLibrary.Sounds"/>). The modules name them through
/// their sound sources (<c>ISoundSource</c>); the client never spells one.</summary>
public sealed record EventSound(string Cue) : SoundCue;

/// <summary>A unit of type <paramref name="Type"/> (with combat type <paramref name="CombatType"/>, for the fallback)
/// making one of its sounds.</summary>
public sealed record UnitVoice(string Type, string? CombatType, UnitSound Sound) : SoundCue;

/// <summary>What a unit says or does audibly. Each names the file a unit's sound folder holds for it.</summary>
public enum UnitSound { Select, Move, Attack, Hurt, Die }

/// <summary>The sounds and music the client owns itself, by path under its own sound folder
/// (<see cref="AudioLibrary.Interface"/>, <see cref="AudioLibrary.ClientMusic"/>): they belong to no game rules and
/// play before any module loads.</summary>
public static class ClientSounds
{
    /// <summary>Any button pressed.</summary>
    public const string Click = "ui/click";
    /// <summary>Music outside a game: mod manager, setup, lobby.</summary>
    public const string MenuTheme = "menu";
    /// <summary>Music in a game whose era has none of its own.</summary>
    public const string GameTheme = "game";
    /// <summary>The folder of last-resort unit sounds, when neither a unit type nor its combat type has one.</summary>
    public const string Units = "units";

    /// <summary>The file name (without extension) a unit sound folder holds for <paramref name="sound"/>.</summary>
    public static string FileName(UnitSound sound) => sound switch
    {
        UnitSound.Select => "select",
        UnitSound.Move => "move",
        UnitSound.Attack => "attack",
        UnitSound.Hurt => "hurt",
        UnitSound.Die => "die",
        _ => throw new ArgumentOutOfRangeException(nameof(sound)),
    };
}
