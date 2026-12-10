using Ariel.Presentation;
using Xunit;

namespace Ariel.Mods.Tests;

public class SymbolsTests
{
    [Fact]
    public void A_marker_reads_as_its_word_without_icons()
    {
        Assert.Equal("+1 food, +2 great people", Symbols.Plain($"+1 {Symbols.Of(Symbols.Food)}, +2 {Symbols.Of(Symbols.GreatPeople)}"));
        Assert.Equal("No markers [here]", Symbols.Plain("No markers [here]"));
    }

    [Fact]
    public void An_icon_counts_as_its_width_in_a_length_budget() =>
        Assert.Equal("+15% ".Length + Symbols.IconWidth, Symbols.VisibleLength($"+15% {Symbols.Of("research")}"));

    [Fact]
    public void Parts_split_text_and_icons_in_order() =>
        Assert.Equal([("+1 ", false), ("food", true), (" with ", false), ("power", true)],
            Symbols.Parts("+1 [icon=food] with [icon=power]"));
}
