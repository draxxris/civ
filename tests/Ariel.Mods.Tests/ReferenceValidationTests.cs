using Ariel.Content;
using Ariel.Modding;
using Xunit;
using Schema = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>Reference validation checks definitions on the thread pool; what it reports must be what one walk over
/// them in id order reports.</summary>
public sealed class ReferenceValidationTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private const int Broken = 40;

    [Fact]
    public void Every_dangling_reference_is_reported_once_in_ordinal_order()
    {
        var error = Assert.Throws<InvalidDataException>(() => Build(new DanglingMod()));
        var lines = error.Message.Split('\n').Skip(1).ToArray();
        var expected = Enumerable.Range(0, Broken)
            .Select(i => $"probe:broken_{i}.Requirements: 'cities:missing_{i}' does not resolve to {typeof(Schema.BuildingDef).FullName}")
            .Order(StringComparer.Ordinal).ToArray();
        Assert.Equal(expected, lines);
    }

    private ContentDb Build(IMod probe)
    {
        var sources = mods.Sources.Append(new ModSource
        {
            Manifest = new() { Id = "probe", Version = "1", References = ["cities", "military", "foundation"] },
            Root = mods.Root, Instance = probe,
        });
        var content = ModLoader.Build(sources);
        content.ValidateReferences(sources.Select(s => s.Manifest));
        return content;
    }

    private sealed class DanglingMod : IMod
    {
        public void Register(IModContext context)
        {
            for (int i = 0; i < Broken; i++)
                context.Content<Schema.UnitDef>().Register(new()
                {
                    Id = $"probe:broken_{i}", Name = "Broken", DefaultUnit = $"probe:broken_{i}", Cost = 10,
                    Requirements = new Requirement.Leaf("building", $"cities:missing_{i}"),
                });
        }
    }
}
