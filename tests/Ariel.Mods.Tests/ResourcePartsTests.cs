using Ariel.Client.Terrain;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class ResourcePartsTests
{
    private const int Shed = 0, Granite = 1, Marble = 2;

    private static readonly ResourceParts Quarry = new(new Dictionary<string, IEnumerable<int>>
    {
        [ResourceParts.Otherwise] = [Granite], ["world:marble"] = [Marble],
    });

    [Theory]
    [InlineData("world:marble", false, true)]
    [InlineData("world:stone", true, false)]
    [InlineData(null, true, false)]
    public void Only_the_parts_for_the_tiles_resource_stand(string? resource, bool granite, bool marble)
    {
        Assert.Equal(granite, Quarry.Stands(Granite, resource));
        Assert.Equal(marble, Quarry.Stands(Marble, resource));
        Assert.True(Quarry.Stands(Shed, resource));
    }

    [Fact]
    public void Parts_with_no_fallback_are_absent_beside_other_resources()
    {
        var heaps = new ResourceParts(new Dictionary<string, IEnumerable<int>> { ["world:coal"] = [1] });
        Assert.True(heaps.Stands(1, "world:coal"));
        Assert.False(heaps.Stands(1, "world:iron"));
        Assert.False(heaps.Stands(1, null));
    }

    [Fact]
    public void Every_part_stands_when_none_is_listed() => Assert.True(ResourceParts.None.Stands(3, "world:coal"));
}
