using Ariel.Client;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>The minimap's engine-free half: what it may show, where it puts it and how it paints it.</summary>
public sealed class ClientMinimapTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    // A 24 x 12 wrapping grass map; player 0 stands at (3, 3) and sees only the tiles round it.
    private const int Width = 24, Height = 12, Home = 3 * Width + 3, Near = Home + 1, Far = 8 * Width + 15;

    private GameSession Session(params (int Tile, int Owner, string Type)[] units)
    {
        var sim = Simulation.CreateScenario(mods.Content, GameFactory.Settings(3), new(Width, Height, true),
            Enumerable.Range(0, Width * Height).Select(_ => new Plot { Terrain = "world:grass" }).ToArray(),
            game =>
            {
                foreach (var (tile, owner, type) in units.Prepend((Home, 0, "military:settler")))
                    game.State.AddUnit(new Unit
                    {
                        Id = game.State.NextUnitId++, Owner = owner, Type = type,
                        Position = game.State.Grid.HexOf(new TileId(tile)),
                    });
                foreach (var unit in game.State.Units) game.Rules().Units.Initialize(game, unit.Id);
            });
        return new GameSession(sim);
    }

    private static MinimapModel Model(GameSession session)
    {
        var model = new MinimapModel();
        model.Update(session);
        return model;
    }

    private static void Reveal(GameSession session, int tile) =>
        session.Sim.Content.Services.Get<IVisibilityService>().Single()
            .RevealPlot(session.Sim, new TileId(tile), session.MyTeam.Id);

    [Fact]
    public void Unexplored_tiles_carry_nothing_about_what_is_on_them()
    {
        var session = Session();
        var plot = session.Sim.State.Plots[Far];
        plot.Owner = 1;
        plot.Route = "world:road";

        var model = Model(session);

        Assert.Equal(Sight.Hidden, model.Sight[Far]);
        Assert.Equal(0, model.Owner[Far]);
        Assert.False(model.Route[Far]);
        Assert.Equal(Sight.Visible, model.Sight[Home]);
    }

    [Fact]
    public void A_remembered_tile_keeps_its_owner_and_shows_no_units()
    {
        var session = Session((Far, 1, "military:warrior"));
        session.Sim.State.Plots[Far].Owner = 1;
        Reveal(session, Far);

        var model = Model(session);

        Assert.Equal(Sight.Fogged, model.Sight[Far]);
        Assert.Equal(2, model.Owner[Far]);
        Assert.DoesNotContain(model.Units, u => u.Tile == Far);
    }

    [Fact]
    public void A_tile_has_one_marker_and_a_military_unit_wins_it()
    {
        var session = Session((Home, 0, "military:warrior"));

        var marker = Assert.Single(Model(session).Units, u => u.Tile == Home);

        Assert.True(marker.Military);
    }

    [Fact]
    public void Sides_follow_the_wars_of_the_local_team()
    {
        var session = Session();
        var foe = session.Sim.State.PlayerById(1);
        session.MyTeam.Wars.Add(foe.TeamId);

        var model = Model(session);

        Assert.Equal(MinimapSide.Self, model.SideOf(0));
        Assert.Equal(MinimapSide.War, model.SideOf(1));
        Assert.Equal(MinimapSide.Other, model.SideOf(2));
    }

    [Theory]
    [InlineData(40, 24, true)]
    [InlineData(84, 52, true)]
    [InlineData(200, 120, true)]
    [InlineData(30, 30, false)]
    public void Every_tile_of_a_map_has_a_pixel_in_the_small_picture(int width, int height, bool wrap)
    {
        var geometry = new MinimapGeometry(new(width, height, wrap), 300, 180, 2);

        Assert.InRange(geometry.Width, 1, 300);
        Assert.InRange(geometry.Height, 1, 180);
        Assert.Equal(width * height, geometry.Tiles.Where(t => t >= 0).Distinct().Count());
    }

    [Fact]
    public void Scrolling_a_wrapping_map_brings_the_focus_to_the_middle()
    {
        var geometry = new MinimapGeometry(new(Width, Height, true), 300, 180, 1);
        double worldX = 2;

        double onScreen = geometry.Wrapped(geometry.FromWorld(worldX, 0).X - geometry.ScrollFor(worldX));

        Assert.Equal(geometry.Width / 2.0, onScreen, 6);
        Assert.Equal(0, new MinimapGeometry(new(Width, Height), 300, 180, 1).ScrollFor(worldX));
    }

    [Fact]
    public void A_position_on_the_picture_reads_back_as_the_same_world_position()
    {
        var geometry = new MinimapGeometry(new(Width, Height, true), 300, 180, 2);
        var (px, py) = geometry.FromWorld(11.5, 7.25);

        var (x, z) = geometry.ToWorld(px, py);

        Assert.Equal(11.5, x, 6);
        Assert.Equal(7.25, z, 6);
    }

    /// <summary>Tiles only, so a marker cannot colour the pixels under test.</summary>
    private static readonly MinimapOptions Bare = new() { Cities = false, Military = false, Civilian = false };

    private static byte[] Paint(MinimapModel model, MinimapOptions options, MinimapGeometry geometry, float markerScale = 1)
    {
        var pixels = new byte[geometry.Tiles.Length * 4];
        new MinimapRaster().Paint(model, options, geometry, pixels, markerScale);
        return pixels;
    }

    private static List<(byte R, byte G, byte B)> ColoursOf(byte[] pixels, MinimapGeometry geometry, int tile) =>
        Enumerable.Range(0, geometry.Tiles.Length).Where(i => geometry.Tiles[i] == tile)
            .Select(i => (pixels[i * 4], pixels[i * 4 + 1], pixels[i * 4 + 2])).Distinct().ToList();

    private static int Brightness((byte R, byte G, byte B) c) => c.R + c.G + c.B;

    [Fact]
    public void Remembered_ground_is_dimmer_than_ground_in_sight_and_unexplored_is_darkest()
    {
        var session = Session();
        Reveal(session, Far);
        var model = Model(session);
        var geometry = new MinimapGeometry(model.Map, 300, 180, 1);

        var pixels = Paint(model, Bare, geometry);

        int seen = Brightness(ColoursOf(pixels, geometry, Home)[0]);
        int remembered = Brightness(ColoursOf(pixels, geometry, Far)[0]);
        int unknown = Brightness(ColoursOf(pixels, geometry, Far + 6)[0]);
        Assert.True(seen > remembered && remembered > unknown, $"{seen} > {remembered} > {unknown}");
    }

    [Fact]
    public void Borders_outline_owned_ground_only_while_the_layer_is_on()
    {
        var session = Session();
        session.Sim.State.Plots[Home].Owner = 0;
        var model = Model(session);
        var geometry = new MinimapGeometry(model.Map, 300, 180, 2);

        var on = Paint(model, Bare with { Borders = true }, geometry);
        var off = Paint(model, Bare with { Borders = false }, geometry);

        Assert.True(ColoursOf(on, geometry, Home).Count > 1);
        Assert.Single(ColoursOf(off, geometry, Home));
        Assert.Equal(ColoursOf(off, geometry, Near), ColoursOf(on, geometry, Near));
    }

    [Fact]
    public void A_unit_marks_its_tile_only_while_its_layer_is_on()
    {
        var session = Session((Near, 0, "military:warrior"));
        var model = Model(session);
        var geometry = new MinimapGeometry(model.Map, 300, 180, 2);

        var bare = Paint(model, Bare, geometry);
        var marked = Paint(model, Bare with { Military = true }, geometry);

        Assert.NotEqual(ColoursOf(bare, geometry, Near), ColoursOf(marked, geometry, Near));
        Assert.Equal(ColoursOf(bare, geometry, Far), ColoursOf(marked, geometry, Far));
    }

    [Fact]
    public void A_marker_on_the_seam_of_a_wrapping_map_shows_at_both_edges()
    {
        // Column 0 of an even row stands half a column inside the left edge, so a large marker there crosses it.
        const int Seam = 4 * Width;
        var session = Session((Seam, 0, "military:warrior"));
        var model = Model(session);
        var geometry = new MinimapGeometry(model.Map, 300, 180, 2);

        var bare = Paint(model, Bare, geometry);
        var marked = Paint(model, Bare with { Military = true }, geometry, markerScale: 3);

        int y = (int)geometry.CentreOf(Seam).Y;
        bool Changed(int x) => !bare.AsSpan((y * geometry.PixelWidth + x) * 4, 3)
            .SequenceEqual(marked.AsSpan((y * geometry.PixelWidth + x) * 4, 3));
        Assert.True(Changed(1));
        Assert.True(Changed(geometry.PixelWidth - 2));
    }

    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void A_city_marker_fills_its_middle_with_the_owners_colour(bool capital)
    {
        var session = Session();
        var model = Model(session);
        model.Cities.Add(new(Near, 99, 1, "Test", 8, capital));
        var geometry = new MinimapGeometry(model.Map, 300, 180, 2);

        var pixels = Paint(model, Bare with { Cities = true }, geometry);

        var (x, y) = geometry.CentreOf(Near);
        int at = ((int)y * geometry.PixelWidth + (int)x) * 4;
        var owner = MapStyle.PlayerColor(1);
        Assert.Equal((owner.R, owner.G, owner.B), (pixels[at] / 255f, pixels[at + 1] / 255f, pixels[at + 2] / 255f));
    }

    [Fact]
    public void A_route_is_drawn_from_tile_to_tile_only_while_its_layer_is_on()
    {
        var session = Session();
        session.Sim.State.Plots[Home].Route = session.Sim.State.Plots[Near].Route = "world:route_route_road";
        var model = Model(session);
        var geometry = new MinimapGeometry(model.Map, 300, 180, 2);

        var bare = Paint(model, Bare, geometry);
        var drawn = Paint(model, Bare with { Routes = true }, geometry);

        Assert.NotEqual(ColoursOf(bare, geometry, Home), ColoursOf(drawn, geometry, Home));
        Assert.NotEqual(ColoursOf(bare, geometry, Near), ColoursOf(drawn, geometry, Near));
        Assert.Equal(ColoursOf(bare, geometry, Far), ColoursOf(drawn, geometry, Far));
    }

    [Fact]
    public void The_resource_list_leaves_out_what_the_team_cannot_see_yet()
    {
        var session = Session();

        var names = MinimapResources.List(session, Model(session)).Select(r => r.Id).ToList();

        Assert.Contains("world:wheat", names);
        Assert.DoesNotContain("world:uranium", names);
        Assert.DoesNotContain("world:alcohol", names);
    }

    [Theory]
    [InlineData("Iron", "ir", true)]
    [InlineData("Iron", " RON ", true)]
    [InlineData("Iron", "", true)]
    [InlineData("Iron", "oil", false)]
    public void The_name_filter_ignores_case_and_surrounding_space(string name, string filter, bool shown) =>
        Assert.Equal(shown, MinimapResources.Matches(name, filter));

    [Fact]
    public void Minimap_choices_survive_a_round_trip_and_one_bad_value_keeps_the_rest()
    {
        var loaded = ClientPreferences.Parse("""
            { "Minimap": { "View": "Political", "Routes": true, "Cities": "nonsense", "Resource": "world:iron" } }
            """);

        Assert.Equal(new MinimapOptions { View = MinimapView.Political, Routes = true, Resource = "world:iron" }, loaded.Minimap);
    }

    [Fact]
    public void News_already_there_does_not_flash_and_a_new_founding_does()
    {
        var session = Session();
        var pings = new MinimapPings();
        var model = Model(session);
        var tiles = new List<int>();
        pings.Collect(session, model, tiles);
        Assert.Empty(tiles);

        session.SelectUnit(session.Sim.State.Units.First(u => u.Owner == 0).Id);
        session.RunAction("found");
        model.Update(session);
        pings.Collect(session, model, tiles);

        Assert.Equal([Home], tiles);
        var city = Assert.Single(model.Cities);
        Assert.True(city.Capital);

        // Notifications carry strictly increasing SequenceId and re-collecting emits no duplicates.
        Assert.True(session.Notifications.Count > 0);
        for (int i = 1; i < session.Notifications.Count; i++)
            Assert.True(session.Notifications[i].SequenceId > session.Notifications[i - 1].SequenceId);
        Assert.True(session.Notifications[0].SequenceId > 0);

        tiles.Clear();
        pings.Collect(session, model, tiles);
        Assert.Empty(tiles);
    }
}
