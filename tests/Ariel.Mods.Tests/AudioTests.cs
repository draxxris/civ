using Ariel.Client;
using Ariel.Client.Audio;
using Ariel.Game;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>Which sounds the client session queues for the local player, and where the audio library finds their files.</summary>
public sealed class AudioTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private GameSession Scenario()
    {
        var sim = GameFactory.Scenario(mods.Content);
        GameFactory.NeutralPolitics(sim);
        return new GameSession(sim);
    }

    /// <summary>Read the events published since the last read: a refused command collects them.</summary>
    private static void Collect(GameSession session) =>
        session.Submit(new SetUnitActivityCommand { Player = session.LocalPlayer, Unit = -1, Activity = UnitActivity.Sleep });

    private static List<string> Drain(GameSession session)
    {
        var heard = new List<string>();
        while (session.DequeueSound() is { } cue) heard.Add(((EventSound)cue).Cue);
        return heard;
    }

    [Fact]
    public void A_war_on_the_local_team_is_heard_once_and_a_war_between_others_is_not()
    {
        var s = Scenario();
        Drain(s);
        int us = s.MyTeam.Id;
        var others = s.Sim.State.Teams.Select(t => t.Id).Where(t => t != us).ToArray();
        s.Sim.Events.Publish(new WarDeclared(others[0], us, true));
        s.Sim.Events.Publish(new WarDeclared(others[0], us, true));
        if (others.Length > 1) s.Sim.Events.Publish(new WarDeclared(others[0], others[1], true));
        s.Sim.Events.Publish(new WarDeclared(us, others[0], true));
        Collect(s);
        Assert.Equal(["relations:war_declared_on_us", "relations:war_declared"], Drain(s));
    }

    [Fact]
    public void Entering_an_era_changes_the_music_theme_and_is_announced()
    {
        var s = Scenario();
        Assert.Equal(s.Sim.Settings.StartingEra, s.MusicTheme);
        Drain(s);
        var classical = s.Sim.Content.Get<S.TechDef>().All.Where(t => t.Era == "foundation:era_classical").Select(t => t.Id).ToArray();
        s.MyTeam.Techs.UnionWith(classical);
        s.Sim.Events.Publish(new TechDiscovered(s.MyTeam.Id, classical[0]));
        Collect(s);
        Assert.Equal("foundation:era_classical", s.MusicTheme);
        Assert.Equal(["research:tech_discovered", "cities:era_entered"], Drain(s));
        Assert.Contains(s.Notifications, n => n.Kind == "era" && n.Text == "Entered the Classical era");
    }

    [Fact]
    public void A_replaced_simulation_starts_silent()
    {
        var s = Scenario();
        s.Sim.Events.Publish(new VictoryAchieved(s.MyTeam.Id, s.LocalPlayer, "victory:conquest", s.Sim.State.Turn));
        Collect(s);
        s.ReplaceSimulation(SaveGame.Load(s.Sim.Content, SaveGame.Save(s.Sim)));
        Assert.Null(s.DequeueSound());
    }

    [Fact]
    public void A_unit_voice_carries_its_combat_type_for_the_fallback()
    {
        var s = Scenario();
        var voice = s.Voice("military:warrior", UnitSound.Attack);
        Assert.Equal(s.Sim.Content.Get<S.UnitDef>("military:warrior").CombatType, voice.CombatType);
        Assert.NotNull(voice.CombatType);
    }

    [Fact]
    public void The_library_finds_single_files_variations_and_music_and_falls_back_for_units()
    {
        var root = Directory.CreateTempSubdirectory("ariel-audio-").FullName;
        try
        {
            string sounds = Path.Combine(root, "art", "sounds");
            Touch(Path.Combine(sounds, "war_declared.ogg"));
            Touch(Path.Combine(sounds, "city_razed", "b.wav"));
            Touch(Path.Combine(sounds, "city_razed", "a.ogg"));
            Touch(Path.Combine(sounds, "city_razed", "notes.txt"));
            Touch(Path.Combine(sounds, "unitcombat_melee", "attack.ogg"));
            string client = Path.Combine(root, "client");
            Touch(Path.Combine(client, "units", "die.wav"));
            Touch(Path.Combine(client, "ui", "click.ogg"));
            Touch(Path.Combine(client, "music", "menu", "theme.ogg"));
            Touch(Path.Combine(sounds, "warrior", "select.mp3"));
            Touch(Path.Combine(root, "art", "music", "era_ancient", "one.ogg"));
            var library = new AudioLibrary(client, new Dictionary<string, string> { ["military"] = root });

            Assert.Equal([Path.Combine(sounds, "war_declared.ogg")], library.Sounds("military:war_declared"));
            Assert.Equal([Path.Combine(sounds, "city_razed", "a.ogg"), Path.Combine(sounds, "city_razed", "b.wav")],
                library.Sounds("military:city_razed"));
            Assert.Empty(library.Sounds("military:missing"));
            Assert.Empty(library.Sounds("unknown:war_declared"));
            Assert.Empty(library.Sounds("military:../art/sounds/war_declared"));
            Assert.Equal([Path.Combine(root, "art", "music", "era_ancient", "one.ogg")], library.Music("military:era_ancient"));

            Assert.Equal([Path.Combine(client, "ui", "click.ogg")], library.Interface(ClientSounds.Click));
            Assert.Equal([Path.Combine(client, "music", "menu", "theme.ogg")], library.ClientMusic(ClientSounds.MenuTheme));
            Assert.Empty(new AudioLibrary(null, new Dictionary<string, string>()).Interface(ClientSounds.Click));

            // The unit's own sound, then its combat type's, then the client's generic one.
            Assert.Equal([Path.Combine(sounds, "warrior", "select.mp3")], library.Unit("military:warrior", "military:unitcombat_melee", UnitSound.Select));
            Assert.Equal([Path.Combine(sounds, "unitcombat_melee", "attack.ogg")], library.Unit("military:warrior", "military:unitcombat_melee", UnitSound.Attack));
            Assert.Equal([Path.Combine(client, "units", "die.wav")], library.Unit("military:warrior", "military:unitcombat_melee", UnitSound.Die));
            Assert.Empty(library.Unit("military:warrior", null, UnitSound.Move));
        }
        finally { Directory.Delete(root, recursive: true); }
    }

    private static void Touch(string path)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        File.WriteAllBytes(path, []);
    }
}
