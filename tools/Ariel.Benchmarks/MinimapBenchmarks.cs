using System.Diagnostics;
using Ariel.Client;
using Ariel.Client.Terrain;
using Ariel.Content;
using Ariel.Game;
using Ariel.Mods.Tests;

/// <summary>What the minimap costs on a crowded Gigantic map, without the engine. Run with --minimap. The model is
/// rebuilt after every change to the world, so its time is paid on each unit move.</summary>
internal static class MinimapBenchmarks
{
    public static void Run(ContentDb content)
    {
        Console.WriteLine($"Minimap CPU benchmarks; {Environment.ProcessorCount} logical CPUs; gigantic, seed=42.");
        Console.WriteLine("One warmup, median of fifteen samples; texture upload is excluded.");
        foreach (bool inSight in new[] { false, true })
        {
            var session = Crowded(content, inSight);
            var model = new MinimapModel();
            var raster = new MinimapRaster();
            model.Update(session);
            Console.WriteLine($"\n{(inSight ? "every tile in sight" : "every tile explored, little in sight")}: "
                + $"{model.Sight.Length} tiles, {model.Cities.Count} cities, {session.Sim.State.Units.Count} units, "
                + $"{model.Units.Count} markers");
            Measure("model update", () => model.Update(session));
            foreach (var (name, width, height, samples) in new[] { ("small", 300, 180, 2), ("large", 1000, 540, 1) })
            {
                var geometry = new MinimapGeometry(model.Map, width, height, samples);
                var pixels = new byte[geometry.Tiles.Length * 4];
                float scale = name == "large" ? 1.8f : 1;
                Measure($"paint {name} {geometry.PixelWidth}x{geometry.PixelHeight}",
                    () => raster.Paint(model, new(), geometry, pixels, scale));
                Measure($"paint {name}, routes and iron",
                    () => raster.Paint(model, new() { Routes = true, Resource = "world:iron" }, geometry, pixels, scale));
                Measure($"geometry {name} (once per map)", () => new MinimapGeometry(model.Map, width, height, samples));
            }
            // For scale: the pass the terrain renderer already makes after every change.
            Measure("terrain snapshot (existing)", () => TerrainSnapshot.From(session, _ => 0, (_, _) => 0));
        }
    }

    /// <summary>A late game's load: all explored, owned and roaded land, 200 cities and 4000 units.</summary>
    private static GameSession Crowded(ContentDb content, bool inSight)
    {
        var session = new GameSession(GameFactory.CreateAi(content, seed: 42, players: 12, world: "foundation:worldsize_gigantic"));
        var state = session.Sim.State;
        var land = state.Grid.Tiles.Where(t => !content.Get<Ariel.Content.Schema.TerrainDef>(state.Plots[t.Value].Terrain).IsWater
            && state.Plots[t.Value].Kind != PlotKind.Peak).ToList();
        foreach (var tile in land)
        {
            var plot = state.Plots[tile.Value];
            plot.Owner = tile.Value / 7 % 12;
            if (tile.Value % 3 != 0) plot.Route = "world:route_route_road";
        }
        for (int i = 0; i < 200; i++)
        {
            var tile = land[i * (land.Count / 200)];
            if (state.CityAtTile(tile) is null)
                state.AddCity(new City
                {
                    Id = state.NextCityId++, Owner = i % 12, Name = $"City {i}", Population = 1 + i % 30,
                    Position = state.Grid.HexOf(tile),
                });
        }
        for (int i = 0; i < 4000; i++)
        {
            var unit = new Unit
            {
                Id = state.NextUnitId++, Owner = i % 12, Type = i % 5 == 0 ? "military:worker" : "military:warrior",
                Position = state.Grid.HexOf(land[i * 7 % land.Count]),
            };
            state.AddUnit(unit);
            session.Sim.Rules().Units.Initialize(session.Sim, unit.Id);
        }
        var visibility = session.Sim.Content.Services.Get<IVisibilityService>().Single();
        foreach (var tile in state.Grid.Tiles)
        {
            visibility.RevealPlot(session.Sim, tile, session.MyTeam.Id);
            if (inSight) state.Plots[tile.Value].Visible.Add(session.MyTeam.Id);
        }
        return session;
    }

    private static void Measure(string name, Action action)
    {
        action();
        var samples = new double[15];
        long before = GC.GetAllocatedBytesForCurrentThread();
        for (int i = 0; i < samples.Length; i++)
        {
            var clock = Stopwatch.StartNew();
            action();
            samples[i] = clock.Elapsed.TotalMilliseconds;
        }
        long bytes = (GC.GetAllocatedBytesForCurrentThread() - before) / samples.Length;
        Array.Sort(samples);
        Console.WriteLine($"  {name,-36} {samples[samples.Length / 2],8:F2} ms  (min {samples[0]:F2}, max {samples[^1]:F2})  {bytes / 1024.0,9:F1} KB");
    }
}
