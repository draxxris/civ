using System.Text.Json;
using Ariel.Game;
using Xunit;

namespace Ariel.Tests;

/// <summary>The disrepair state of a plot's route and improvement (<see cref="Plot.Disrepair"/>): what reads as active,
/// what clears it, and that a game without it saves exactly as before.</summary>
public sealed class PlotDisrepairTests
{
    [Fact]
    public void DisrepairHidesOnlyTheActiveReadings()
    {
        var plot = new Plot { Route = "world:route_road", Improvement = "world:improvement_fort" };
        plot.Disrepair = PlotDisrepair.Route;

        Assert.Null(plot.ActiveRoute);
        Assert.Equal("world:route_road", plot.Route);
        Assert.Equal("world:improvement_fort", plot.ActiveImprovement);

        plot.Disrepair |= PlotDisrepair.Improvement;
        Assert.Null(plot.ActiveImprovement);
        Assert.Equal("world:improvement_fort", plot.Improvement);
    }

    [Fact]
    public void ReplacingOrRemovingClearsOnlyItsOwnBit()
    {
        var plot = new Plot { Route = "world:route_road", Improvement = "world:improvement_fort" };
        plot.Disrepair = PlotDisrepair.Route | PlotDisrepair.Improvement;

        plot.Route = "world:route_railroad";
        Assert.Equal(PlotDisrepair.Improvement, plot.Disrepair);
        Assert.Equal("world:route_railroad", plot.ActiveRoute);

        plot.Improvement = null;
        Assert.Equal(PlotDisrepair.None, plot.Disrepair);

        // What is built afterwards starts sound.
        plot.Improvement = "world:improvement_fort";
        Assert.Equal("world:improvement_fort", plot.ActiveImprovement);
    }

    [Fact]
    public void SettingTheSameValueKeepsDisrepair()
    {
        var plot = new Plot { Route = "world:route_road" };
        plot.Disrepair = PlotDisrepair.Route;
        plot.Route = "world:route_road";
        Assert.Equal(PlotDisrepair.Route, plot.Disrepair);
    }

    [Fact]
    public void ABitReadsOnlyWhileItsRouteOrImprovementExists()
    {
        var plot = new Plot { Route = "world:route_road" };
        plot.Disrepair = PlotDisrepair.Route | PlotDisrepair.Improvement;
        Assert.Equal(PlotDisrepair.Route, plot.Disrepair);
    }

    [Fact]
    public void ASoundPlotSavesWithoutTheField()
    {
        var plot = new Plot { Terrain = "world:terrain_grass", Route = "world:route_road" };
        Assert.DoesNotContain("Disrepair", CanonicalJson.Serialize(plot));
        var memory = new RevealedPlotSnapshot("world:terrain_grass", PlotKind.Flat, false, 0, null, null, null,
            "world:route_road", null);
        Assert.DoesNotContain("Disrepair", CanonicalJson.Serialize(memory));
    }

    [Fact]
    public void DisrepairSurvivesASaveInAnyFieldOrder()
    {
        var plot = new Plot { Terrain = "world:terrain_grass", Route = "world:route_road", Improvement = "world:improvement_fort" };
        plot.Disrepair = PlotDisrepair.Route;
        string json = CanonicalJson.Serialize(plot);
        Assert.Contains("Disrepair", json);
        Assert.Equal(PlotDisrepair.Route, JsonSerializer.Deserialize<Plot>(json, CanonicalJson.Options)!.Disrepair);

        // Canonical JSON sorts the keys, so Disrepair loads before Route and Improvement.
        Assert.True(json.IndexOf("\"Disrepair\"", StringComparison.Ordinal) < json.IndexOf("\"Route\"", StringComparison.Ordinal));
        var loaded = JsonSerializer.Deserialize<Plot>(json, CanonicalJson.Options)!;
        Assert.Null(loaded.ActiveRoute);
        Assert.Equal("world:improvement_fort", loaded.ActiveImprovement);
    }

    [Fact]
    public void CloneKeepsDisrepair()
    {
        var plot = new Plot { Route = "world:route_road", Improvement = "world:improvement_fort" };
        plot.Disrepair = PlotDisrepair.Improvement;
        var copy = plot.Clone();
        Assert.Equal(PlotDisrepair.Improvement, copy.Disrepair);
        Assert.Null(copy.ActiveImprovement);
        Assert.Equal("world:route_road", copy.ActiveRoute);
    }
}
