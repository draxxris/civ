using System.Collections.Immutable;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using S = Ariel.Content.Schema;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>City calculations add each building's lines built once from its definition. With
/// <see cref="Simulation.VerifyWrites"/> on, every city calculation also adds them field by field, the way they were
/// added before, and throws unless both give the same lines in the same order and the same typed vectors. This asks
/// every city of a played game, and of the same game with buildings added that reach every kind of line, and of a city
/// whose buildings name several keys in every map, where the shipped content names one or none.</summary>
public sealed class BuildingLinesTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    [Fact]
    public void Built_building_lines_equal_the_field_by_field_lines_in_every_city_of_a_played_game()
    {
        var sim = GameFactory.CreateAi(mods.Content, seed: 5, players: 4, era: "foundation:era_industrial");
        int lines = 0;
        for (int turn = 0; turn < 12; turn++)
        {
            sim.AdvanceTurn();
            if (turn % 4 == 3) lines += CheckEveryCity(sim);
        }
        // Buildings with bonus, vicinity, tech, power, specialist, obsolete, per-building and global lines, so every
        // kind of line meets cities that do and do not have what it needs.
        var special = sim.Content.Get<S.BuildingDef>().All.Where(b => !b.BonusYieldChanges.IsEmpty
            || !b.BonusHappinessChanges.IsEmpty || !b.VicinityBonusYieldChanges.IsEmpty || !b.TechCommerceChanges.IsEmpty
            || !b.TechSpecialistChanges.IsEmpty || !b.TechYieldModifiers.IsEmpty || b.PowerYieldModifiers != default
            || !b.FreeSpecialistCounts.IsEmpty || b.ObsoleteSafeCommerceChanges != default || !b.BuildingHappinessChanges.IsEmpty
            || !b.GlobalBuildingExtraCommerces.IsEmpty || b.AreaHappiness != 0 || b.GlobalYieldModifiers != default)
            .Select(b => b.Id).ToArray();
        Assert.True(special.Length > 50);
        foreach (var (city, i) in sim.State.Cities.Select((c, i) => (c, i)))
            city.Buildings.AddRange(special.Where((_, j) => j % 3 == i % 3 && !city.Buildings.Contains(special[j])));
        int added = CheckEveryCity(sim);
        Assert.True(added > lines / 3, $"{added} lines with the added buildings, {lines} before");
    }

    [Fact]
    public void Built_building_lines_keep_the_order_of_every_map_with_several_keys()
    {
        var loaded = new LoadedMods();
        var content = ModLoader.Build(loaded.Sources.Append(new ModSource
        {
            Manifest = new() { Id = "lines", Version = "1", References = ["research", "foundation", "cities", "world"] },
            Root = loaded.Root, Instance = new ManyKeysMod(),
        }));
        var sim = P7ModFixture.Scenario(content);
        var city = P7ModFixture.City(sim, 39);
        var other = P7ModFixture.City(sim, 44);
        sim.TeamOf(0).Techs.UnionWith(Techs);
        city.Buildings.AddRange(["lines:granter", "lines:plant", "lines:many", "lines:reach"]);
        other.Buildings.AddRange(["lines:reach", "lines:many"]);
        int lines = CheckEveryCity(sim);
        var made = ModifierSink.Collect(ModifierContext.ForCity(sim, 0, city)).Lines;
        // Every map of the building gave lines for more than one key.
        Assert.True(made.Count(l => l.Source.StartsWith("lines:many:research:", StringComparison.Ordinal)) >= 3, $"{lines}");
        Assert.True(made.Count(l => l.Source.StartsWith("lines:many:world:", StringComparison.Ordinal)) >= 3);
        Assert.True(made.Count(l => l.Source.StartsWith("lines:many:vicinity:", StringComparison.Ordinal)) >= 2);
        Assert.True(made.Count(l => l.Source == "lines:many" && l.Key.StartsWith("cities:slots:", StringComparison.Ordinal)) >= 4);
        Assert.Contains(made, l => l.Source == "lines:many:power");
        Assert.Contains(made, l => l.Source == "lines:many:safe");
        Assert.True(made.Count(l => l.Source == "lines:reach" && l.Key.StartsWith("commerce.", StringComparison.Ordinal)) >= 2);
    }
    private static readonly string[] Techs = ["research:absolutism", "research:acoustics", "research:aesthetics"];
    private sealed class ManyKeysMod : IMod
    {
        public void Register(IModContext context)
        {
            static ImmutableDictionary<string, T> Of<T>(params (string Key, T Value)[] pairs) => pairs.ToImmutableDictionary(p => p.Key, p => p.Value);
            string[] t = Techs, b = ["world:alcohol", "world:aluminum", "world:cement"];
            string priest = "foundation:specialist_priest", artist = "foundation:specialist_artist";
            var buildings = context.Content<S.BuildingDef>();
            buildings.Register(new() { Id = "lines:granter", DefaultBuilding = "lines:granter", Cost = 1,
                ExtraFreeBonuses = Of((b[0], 1), (b[1], 2), (b[2], 1)) });
            buildings.Register(new() { Id = "lines:plant", DefaultBuilding = "lines:plant", Cost = 1, ProducesPower = true });
            buildings.Register(new() { Id = "lines:many", DefaultBuilding = "lines:many", Cost = 1,
                YieldChanges = new(1, 2, 0), YieldModifiers = new(0, 10, 5), PowerYieldModifiers = new(5, 25, 0),
                CommerceChanges = TestCommerce.Vector(1, 2, 3), CommerceModifiers = TestCommerce.Vector(10, 0, 20), Happiness = 1, Health = 2,
                TechYieldChanges = Of((t[2], new YieldVector(1, 0, 0)), (t[0], new YieldVector(0, 1, 0))),
                TechYieldModifiers = Of((t[1], new YieldVector(0, 5, 0)), (t[2], new YieldVector(5, 0, 0))),
                TechCommerceChanges = Of((t[1], TestCommerce.Vector(1, 0, 0)), (t[0], TestCommerce.Vector(0, 0, 2))),
                TechSpecialistChanges = Of((t[2], new S.SpecialistSlotsChange { Slots = Of((artist, 1), (priest, 2)) }),
                    (t[0], new S.SpecialistSlotsChange { Slots = Of((priest, 1)) })),
                BonusYieldChanges = Of((b[2], new YieldVector(1, 0, 0)), (b[0], new YieldVector(0, 0, 1))),
                BonusYieldModifiers = Of((b[1], new YieldVector(0, 10, 0)), (b[2], new YieldVector(0, 0, 10))),
                BonusHappinessChanges = Of((b[1], 1), (b[0], 2)), BonusHealthChanges = Of((b[2], 1), (b[1], -1)),
                VicinityBonusYieldChanges = Of((b[2], new YieldVector(0, 1, 0)), (b[0], new YieldVector(1, 0, 0)), (b[1], new YieldVector(0, 0, 0))),
                SpecialistSlots = Of((priest, 1), (artist, 2)), FreeSpecialistCounts = Of((artist, 1), (priest, 1)),
                BuildingHappinessChanges = Of(("lines:plant", 1), ("lines:granter", 2)),
                ObsoleteSafeCommerceChanges = TestCommerce.Vector(0, 1, 2) });
            buildings.Register(new() { Id = "lines:reach", DefaultBuilding = "lines:reach", Cost = 1,
                GlobalYieldModifiers = new(0, 5, 0), GlobalCommerceModifiers = TestCommerce.Vector(5, 5, 0), GlobalHappiness = 1,
                GlobalBuildingExtraCommerces = Of(("lines:many", TestCommerce.Vector(1, 0, 1)), ("lines:plant", TestCommerce.Vector(0, 2, 0))),
                AreaHappiness = 1, AreaHealth = 1, AreaMaintenanceModifier = -10 });
        }
    }

    // Every city's calculation, fresh: outside kernel work nothing is kept, so each source contributes and the
    // building lines are checked against the reference.
    private static int CheckEveryCity(Simulation sim)
    {
        sim.VerifyWrites = true;
        int lines = 0;
        try
        {
            foreach (var city in sim.State.Cities)
                lines += ModifierSink.Collect(ModifierContext.ForCity(sim, city.Owner, city)).Lines.Count;
        }
        finally { sim.VerifyWrites = false; }
        Assert.NotEmpty(sim.State.Cities);
        return lines;
    }
}
