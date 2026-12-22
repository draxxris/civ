using Ariel.Client.Terrain;
using Ariel.Game;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>How an improvement and the resource on its tile are drawn together.</summary>
public sealed class ResourceStanceTests
{
    [Fact]
    public void Named_resources_get_their_own_stance_and_the_rest_the_usual_one()
    {
        var usual = new ResourceStance { Room = 0.4 };
        var hidden = new ResourceStance { Hidden = true };
        var stances = new ResourceStances(usual, new Dictionary<string, ResourceStance> { ["world:a"] = hidden });
        Assert.Same(hidden, stances.To("world:a"));
        Assert.Same(usual, stances.To("world:b"));
        Assert.Equal(ResourceStance.Usual, ResourceStances.None.To("world:a"));
    }

    [Fact]
    public void Parts_are_pushed_straight_out_until_they_clear_the_ring()
    {
        var stance = new ResourceStance { Ring = 0.45 };
        var (x, z) = stance.PushOut(-0.3, 0.4 * 0.75, 0.1);
        Assert.Equal(0.55, Math.Sqrt(x * x + z * z), 9);
        Assert.Equal(-1, x / z, 9);
        Assert.True(x < 0);
        // One that is clear already stays, and one on the centre still gets out.
        Assert.Equal((0.6, 0.0), stance.PushOut(0.6, 0, 0.1));
        Assert.Equal((0.55, 0.0), stance.PushOut(0, 0, 0.1));
        Assert.Equal((0.1, 0.2), ResourceStance.Usual.PushOut(0.1, 0.2, 0.3));
    }

    [Fact]
    public void A_fixed_resource_stays_on_the_centre_of_a_built_tile_whatever_the_ground()
    {
        // Land all round is the worst ground for a resource of the sea: its centre has a fault.
        var snapshot = TerrainTestMaps.Uniform(ReliefClass.Flat);
        var field = new TerrainField(snapshot, 3, new TerrainTuning { WarpAmplitude = 0, FlatNoise = 0 });
        var (x, z) = TerrainTestMaps.Centre(snapshot.Grid.HexOf(new TileId(5 * 16 + 5)));
        const double Reach = 0.5;
        BonusPlace Place(bool built, ResourceStance stance) => BonusSpot.Place(field, x, z, water: true, Reach, built, stance: stance);

        var made = new ResourceStance { Room = 0.6, Fixed = true };
        Assert.NotEqual(BonusSpot.Centre, Place(built: true, made with { Fixed = false }).Spot);
        var place = Place(built: true, made);
        Assert.Equal(BonusSpot.Centre, place.Spot);
        Assert.Equal(0.6, Reach * place.Scale, 9);
        // It is drawn as large as its room, even beyond a resource's usual size.
        Assert.Equal(0.9, Reach * Place(built: true, made with { Room = 0.9 }).Scale, 9);
        // A stance is the improvement's: it says nothing about an unworked tile.
        Assert.Equal(Place(built: false, ResourceStance.Usual), Place(built: false, made));
        // Without one the resource makes way.
        Assert.NotEqual(BonusSpot.Centre, Place(built: true, ResourceStance.Usual).Spot);
    }
}
