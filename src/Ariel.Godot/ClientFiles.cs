using System.Reflection;
using Godot;

namespace Ariel.Client;

/// <summary>Where the game's loose files are: the client's art and sounds, the base modules and the mods. Running from
/// the project that is the project folder; in an exported build it is the folder of the executable, where the release
/// packaging puts them (tools/release/package.sh). They are never inside the .pck, so everything that reads one as a
/// plain file asks here: <c>res://</c> does not globalize to a real folder once packed.</summary>
internal static class ClientFiles
{
    /// <summary>Whether this is an exported build, as a player runs it.</summary>
    public static bool Exported { get; } = OS.HasFeature("template");

    public static string Root { get; } = Exported
        ? System.IO.Path.GetDirectoryName(OS.GetExecutablePath())!
        : ProjectSettings.GlobalizePath("res://");

    /// <summary>The version an exported build was released as (the tag without its <c>v</c>, which packaging passes to
    /// the build as <c>Version</c>), or null when running from the project.</summary>
    public static string? ReleaseVersion { get; } = !Exported ? null
        : typeof(ClientFiles).Assembly.GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion.Split('+')[0];

    /// <summary>The file or folder at <paramref name="relative"/> under <see cref="Root"/>, with forward slashes.</summary>
    public static string Path(string relative) => System.IO.Path.Combine(Root, relative);
}
