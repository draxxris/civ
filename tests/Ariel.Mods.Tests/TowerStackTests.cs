using Ariel.Client.Terrain;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class TowerStackTests
{
    private const double Storey = 0.048;

    [Theory]
    [InlineData(1, 1)]
    [InlineData(4, 3)]
    [InlineData(9, 1)]
    [InlineData(17, 3)]
    [InlineData(26, 3)]
    public void Lobby_and_floors_fill_the_building_height_one_storey_each(int floors, int sections)
    {
        var pieces = TowerStack.Plan(floors, Storey, sections);
        var storeys = pieces.Where(p => p.Kind is StackPartKind.Base or StackPartKind.Floor).ToList();
        Assert.Equal(floors, storeys.Count);
        for (int i = 0; i < storeys.Count; i++) Assert.Equal(i * Storey, storeys[i].Y, 9);
        Assert.Equal(floors * Storey, Assert.Single(pieces, p => p.Kind == StackPartKind.Crown).Y, 9);
    }

    [Fact]
    public void A_one_storey_block_is_its_lobby_and_crown()
    {
        Assert.Equal([new StackPiece(StackPartKind.Base, 0, 0), new StackPiece(StackPartKind.Crown, 0, Storey)],
            TowerStack.Plan(1, Storey, 1));
    }

    [Fact]
    public void A_short_tower_does_not_step_back()
    {
        var pieces = TowerStack.Plan(4, Storey, 3);
        Assert.All(pieces, p => Assert.Equal(0, p.Section));
        Assert.DoesNotContain(pieces, p => p.Kind == StackPartKind.Step);
    }

    [Fact]
    public void A_tall_tower_steps_back_through_every_section_with_a_ledge_at_each()
    {
        var pieces = TowerStack.Plan(26, Storey, 3);
        Assert.Equal([1, 2], pieces.Where(p => p.Kind == StackPartKind.Step).Select(p => p.Section));
        Assert.Equal(2, Assert.Single(pieces, p => p.Kind == StackPartKind.Crown).Section);
        // Sections only ever narrow upward, each upper one has floors, and each ledge sits where its section starts.
        var floors = pieces.Where(p => p.Kind == StackPartKind.Floor).ToList();
        Assert.True(floors.Zip(floors.Skip(1)).All(f => f.First.Section <= f.Second.Section));
        foreach (var step in pieces.Where(p => p.Kind == StackPartKind.Step))
            Assert.Equal(floors.First(f => f.Section == step.Section).Y, step.Y, 9);
        Assert.True(floors.Count(f => f.Section == 0) > floors.Count(f => f.Section == 2));
    }

    [Theory]
    [InlineData(1, 3, 1)]
    [InlineData(8, 3, 1)]
    [InlineData(9, 3, 2)]
    [InlineData(17, 3, 3)]
    [InlineData(40, 3, 3)]
    [InlineData(40, 1, 1)]
    public void Sections_used_grow_with_height_up_to_the_kit(int floors, int sections, int used)
    {
        Assert.Equal(used, TowerStack.SectionsUsed(floors, sections));
        Assert.All(Enumerable.Range(0, used), k =>
            Assert.Contains(TowerStack.Plan(floors, Storey, sections), p => p.Kind == StackPartKind.Floor && p.Section == k
                || k == 0 && p.Kind == StackPartKind.Base));
    }
}
