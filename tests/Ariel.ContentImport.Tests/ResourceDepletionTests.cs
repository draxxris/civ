using Ariel.ContentImport;
using Xunit;
using Schema = Ariel.Content.Schema;

namespace Ariel.ContentImport.Tests;

/// <summary>Resource depletion is not a feature of the game, so a fresh import must not bring back its
/// improvement or its source define.</summary>
public sealed class ResourceDepletionTests
{
    [Fact]
    public void The_depleted_mine_improvement_is_never_shipped()
    {
        Assert.Contains("world:depleted_mine", IdMapping.Unshipped.Keys);
    }

    [Fact]
    public void The_depletion_define_is_kept_out_of_the_raw_constants()
    {
        var defines = new Dictionary<string, DefineValue>
        {
            ["DEPLETION_MOD_ENABLED"] = new("0", "iDefineIntVal", "fixture"),
            ["SOMETHING_ELSE"] = new("2", "iDefineIntVal", "fixture"),
        };
        var raw = Assert.Single(ContentEmission.Constants(defines).Select(d => d.Definition).OfType<Schema.RuleConstantsDef>()).Raw;
        Assert.Equal(["SOMETHING_ELSE"], raw.Keys);
    }
}
