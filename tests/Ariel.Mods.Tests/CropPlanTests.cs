using System.Numerics;
using System.Text;
using System.Text.Json;
using Ariel.Client.Terrain;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>The rows of a crop on a worked tile, and which improvement's rows each resource model is made for.</summary>
public sealed class CropPlanTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private static readonly Vector2 Centre = new(3.2f, -1.7f);
    private static readonly CropRows Plants = new(0.31f, 0.28f, false), Ridges = new(0.25f, 0.21f, true);

    private static Vector2 Heading(float turn) => new(MathF.Cos(turn), MathF.Sin(turn));

    private static bool InTile(Vector2 p) => Enumerable.Range(0, 6).All(k =>
        Vector2.Dot(p - Centre, Heading(k * MathF.PI / 3)) <= MathF.Sqrt(3) / 2);

    private static IReadOnlyList<CropCell> Cells(CropRows rows, float turn = 0.2f, Func<Vector2, bool>? taken = null) =>
        CropPlan.Cells(Centre, Heading(turn), rows, 77, taken ?? (_ => false));

    [Fact]
    public void Rows_fill_an_empty_tile_and_stay_inside_it()
    {
        foreach (var rows in new[] { Plants, Ridges, new CropRows(0.5f, 0.5f, false) })
            for (float turn = -0.45f; turn < 0.5f; turn += 0.15f)
            {
                var cells = Cells(rows, turn);
                // A tile's area is about 2.6; the rows' cells cover over half of it.
                Assert.True(cells.Count * rows.Gap * rows.Step > 1.2f, $"{rows} turned {turn}: {cells.Count} cells");
                Assert.All(cells, c => Assert.True(InTile(c.Centre + c.Along * rows.Step / 2 * (rows.Joined ? 1 : 0))));
            }
    }

    [Fact]
    public void No_plant_stands_on_taken_ground_and_rows_carry_on_past_a_road()
    {
        // A road through the tile's middle, across the rows.
        bool Road(Vector2 p) => Math.Abs(p.X - Centre.X) < 0.1f;
        foreach (var rows in new[] { Plants, Ridges })
        {
            var cells = Cells(rows, 0, Road);
            Assert.All(cells, c => Assert.False(Road(c.Centre)));
            Assert.Contains(cells, c => c.Centre.X < Centre.X);
            Assert.Contains(cells, c => c.Centre.X > Centre.X);
        }
        Assert.Empty(Cells(Plants, taken: _ => true));
    }

    [Fact]
    public void Joined_rows_are_unbroken_runs()
    {
        var cells = Cells(Ridges, 0, p => Math.Abs(p.X - Centre.X) < 0.1f);
        Assert.True(cells[^1].Closes);
        int run = 0;
        for (int i = 0; i < cells.Count; i++)
        {
            bool opens = i == 0 || cells[i - 1].Closes;
            run = opens ? 1 : run + 1;
            if (!opens) Assert.Equal(Ridges.Step, Vector2.Distance(cells[i - 1].Centre, cells[i].Centre), 4);
            if (cells[i].Closes) Assert.True(run >= CropPlan.ShortestRow);
        }
        Assert.All(Cells(Plants), c => Assert.True(c.Closes));
    }

    [Fact]
    public void Layout_is_the_same_every_time() => Assert.Equal(Cells(Plants), Cells(Plants));

    /// <summary>Every resource a plantation, winery or orchard is built for, and every crop of a farm, has row parts made for
    /// that improvement, and the crop each improvement falls back on is one of its own.</summary>
    [Theory]
    [InlineData("farm")]
    [InlineData("plantation")]
    [InlineData("winery")]
    [InlineData("apple_farm")]
    public void Every_crop_has_rows_for_the_improvement_that_grows_it(string name)
    {
        string id = $"world:improvement_improvement_{name}";
        var grown = mods.Content.Get<S.ImprovementDef>(id).BonusEffects.Keys.ToArray();
        Assert.NotEmpty(grown);
        Assert.All(grown, bonus =>
        {
            var crop = SceneExtras(bonus).GetProperty("crop");
            Assert.Equal(id, crop.GetProperty("improvement").GetString());
            Assert.True(crop.GetProperty("gap").GetDouble() > 0.1 && crop.GetProperty("step").GetDouble() > 0.1);
        });
        if (SceneExtras(id).TryGetProperty("crop", out var usual)) Assert.Contains(usual.GetString(), grown);
    }

    /// <summary>The farm, the plantation and the winery have a house with a yard, which nothing is planted beside or behind
    /// (<see cref="HouseYard"/>); an orchard has only a shed among its trees.</summary>
    [Theory]
    [InlineData("farm", true)]
    [InlineData("plantation", true)]
    [InlineData("winery", true)]
    [InlineData("apple_farm", false)]
    public void A_house_has_a_yard(string name, bool house) =>
        Assert.Equal(house, SceneExtras($"world:improvement_improvement_{name}").TryGetProperty("yard", out _));

    private JsonElement SceneExtras(string id)
    {
        byte[] glb = File.ReadAllBytes(mods.Catalog.ModelPath(id)!);
        using var document = JsonDocument.Parse(Encoding.UTF8.GetString(glb, 20, BitConverter.ToInt32(glb, 12)));
        return document.RootElement.GetProperty("scenes")[0].GetProperty("extras").Clone();
    }
}
