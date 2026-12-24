using Ariel.Client;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The preferences file: it round-trips, an older file still loads, and one unreadable value costs only itself.</summary>
public sealed class ClientPreferencesTests
{
    [Fact]
    public void Preferences_round_trip_with_graphics_written_as_names()
    {
        var path = Path.Combine(Path.GetTempPath(), $"ariel-prefs-{Guid.NewGuid():N}.json");
        try
        {
            var chosen = new ClientPreferences
            {
                MusicVolume = 15,
                Graphics = new GraphicsPreferences
                {
                    Shadows = ShadowQuality.Low, Scenery = SceneryDensity.High, Haze = false, Glow = false, RenderScale = 75,
                    AntiAliasing = AntiAliasing.Msaa4, Window = WindowMode.Fullscreen, VSync = false,
                },
            };
            chosen.Save(path);
            Assert.Contains("\"Shadows\": \"Low\"", File.ReadAllText(path));
            Assert.Equal(chosen, ClientPreferences.Load(path));
        }
        finally { File.Delete(path); }
    }

    [Fact]
    public void Fast_travel_is_off_by_default_is_remembered_and_paces_movement()
    {
        var path = Path.Combine(Path.GetTempPath(), $"ariel-prefs-{Guid.NewGuid():N}.json");
        try
        {
            Assert.False(new ClientPreferences().FastTravel);
            Assert.Equal(2f, new ClientPreferences().MoveTimeScale);
            new ClientPreferences { FastTravel = true }.Save(path);
            var loaded = ClientPreferences.Load(path);
            Assert.True(loaded.FastTravel);
            Assert.Equal(0.9f, loaded.MoveTimeScale);
        }
        finally { File.Delete(path); }
    }

    [Fact]
    public void A_file_from_before_the_graphics_settings_loads_with_their_defaults()
    {
        var loaded = ClientPreferences.Parse("""{ "ParallelAiPlanning": true, "MasterVolume": 40 }""");
        Assert.True(loaded.ParallelAiPlanning);
        Assert.Equal(40, loaded.MasterVolume);
        Assert.Equal(new GraphicsPreferences(), loaded.Graphics);
    }

    [Fact]
    public void An_unreadable_value_falls_back_alone_and_unknown_names_are_ignored()
    {
        var loaded = ClientPreferences.Parse("""
            { "MasterVolume": "loud", "MusicVolume": 20, "Retired": 3,
              "Graphics": { "Shadows": "Ultra", "Haze": false, "RenderScale": 67 } }
            """);
        Assert.Equal(new ClientPreferences().MasterVolume, loaded.MasterVolume);
        Assert.Equal(20, loaded.MusicVolume);
        Assert.Equal(ShadowQuality.High, loaded.Graphics.Shadows);
        Assert.False(loaded.Graphics.Haze);
        Assert.Equal(67, loaded.Graphics.RenderScale);
    }

    [Theory]
    [InlineData("")]
    [InlineData("{ not json")]
    [InlineData("[1, 2]")]
    [InlineData("null")]
    public void Text_that_is_no_preferences_object_gives_the_defaults(string text) =>
        Assert.Equal(new ClientPreferences(), ClientPreferences.Parse(text));
}
