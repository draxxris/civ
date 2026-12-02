using Ariel.Client;
using Ariel.Game;
using Ariel.Modding;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>A mod draws a unit with other art by registering an <see cref="IUnitAppearanceService"/>; the client asks
/// it for the unit's state as it stands, so the art follows the unit onto the water and back without the client
/// knowing why.</summary>
public sealed class UnitAppearanceTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    [Fact]
    public void Without_a_provider_a_unit_is_drawn_as_its_own_type()
    {
        Assert.Empty(mods.Content.Services.Get<IUnitAppearanceService>());
        var session = new GameSession(GameFactory.Create(mods.Content, 3));
        foreach (var unit in session.Sim.State.Units) Assert.Equal(unit.Type, session.ArtOf(unit));
    }

    [Fact]
    public void The_first_provider_that_answers_picks_the_art_and_the_answer_follows_the_unit()
    {
        var probe = new ModSource
        {
            Root = mods.Root, Manifest = new() { Id = "appearance_probe", Version = "1", Dependencies = ["military"] },
            Instance = new Probe(),
        };
        var session = new GameSession(GameFactory.Scenario(ModLoader.Build(mods.Sources.Append(probe))));
        var sim = session.Sim;
        var land = new TileId(40);
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:warrior", Position = sim.State.Grid.HexOf(land) };
        sim.State.AddUnit(unit);
        Assert.Equal("military:warrior", session.ArtOf(unit));

        var water = sim.State.Grid.Neighbors(land).First();
        sim.State.Plots[water.Value].Terrain = "world:coast";
        sim.State.MoveUnit(unit.Id, sim.State.Grid.HexOf(water));
        Assert.Equal("appearance_probe:boat", session.ArtOf(unit));

        sim.State.MoveUnit(unit.Id, sim.State.Grid.HexOf(land));
        Assert.Equal("military:warrior", session.ArtOf(unit));
    }

    private sealed class Probe : IMod
    {
        public void Register(IModContext context)
        {
            context.RegisterService<IUnitAppearanceService>("silent", new Silent());
            context.RegisterService<IUnitAppearanceService>("afloat", new Afloat());
        }
    }

    /// <summary>Leaves every unit to the other providers.</summary>
    private sealed class Silent : IUnitAppearanceService
    {
        public string? Art(Simulation sim, Unit unit) => null;
    }

    /// <summary>Draws any unit standing on water as a boat.</summary>
    private sealed class Afloat : IUnitAppearanceService
    {
        public string? Art(Simulation sim, Unit unit) =>
            sim.Content.Get<Ariel.Content.Schema.TerrainDef>(sim.State.PlotAt(unit.Position).Terrain).IsWater ? "appearance_probe:boat" : null;
    }
}
