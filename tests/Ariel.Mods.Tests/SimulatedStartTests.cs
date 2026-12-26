using System.Text.Json;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>A simulated start gives every nation its era's cities, joined by road and defended, instead of settlers.</summary>
public sealed class SimulatedStartTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private const string Option = "foundation:gameoption_simulated_start";
    private const string Ancient = "foundation:era_ancient", Industrial = "foundation:era_industrial";
    private static readonly string[] Leaders =
    [
        "peoples:leader_gjergj_kastrioti", "peoples:leader_julius_caesar", "peoples:leader_bismarck",
        "peoples:leader_gandhi",
    ];

    private static Simulation Create(ContentDb content, bool? simulated = true, string era = Ancient, ulong seed = 5) =>
        new(content, GameFactory.Settings(seed, Leaders) with
        {
            StartingEra = era,
            GameOptions = simulated is { } on ? new(StringComparer.Ordinal) { [Option] = on } : new(StringComparer.Ordinal),
        });

    private static bool Founds(Simulation sim, Unit unit) => sim.Content.Get<UnitDef>(unit.Type).CanFoundCity;

    [Fact]
    public void A_nation_with_ships_has_them_in_a_city_on_the_coast_or_not_at_all()
    {
        // The rows as the base module wrote them, without what other mods add to them.
        var originals = JsonSerializer.Deserialize<CivilizationDef[]>(File.ReadAllText(Path.Combine(AppContext.BaseDirectory,
            Ariel.Composition.GameContent.RulesFolder, "Peoples", "data", "civilization.json")), ModLoader.Json)!;
        var source = new ModSource
        {
            Manifest = new() { Id = "fleet_probe", Version = "1", Dependencies = ["peoples", "military"] },
            Root = mods.Root, Instance = new Fleets(originals),
        };
        var content = ModLoader.Build(mods.Sources.Append(source));
        int ships = 0;
        for (ulong seed = 1; seed <= 4; seed++)
        {
            var sim = Create(content, era: Industrial, seed: seed);
            foreach (var player in sim.State.Players)
            {
                bool Coast(City city) => sim.State.Grid.Neighbors(sim.State.Grid.TileAt(city.Position))
                    .Any(t => sim.Content.Get<TerrainDef>(sim.State.Plots[t.Value].Terrain).IsWater && !sim.State.Plots[t.Value].IsLake);
                var cities = sim.State.Cities.Where(c => c.Owner == player.Id).ToArray();
                var fleet = sim.State.Units.Where(u => u.Owner == player.Id && u.Type == "military:trireme").ToArray();
                Assert.Equal(cities.Any(Coast), fleet.Length > 0);
                Assert.All(fleet, ship => Assert.Contains(cities, c => c.Position == ship.Position && Coast(c)));
                ships += fleet.Length;
            }
        }
        Assert.True(ships > 0);
    }

    private sealed class Fleets(CivilizationDef[] originals) : IMod
    {
        public void Register(IModContext context)
        {
            foreach (var civ in originals)
            {
                var copy = JsonSerializer.SerializeToNode(civ, ModLoader.Json)!.AsObject();
                var units = copy.Single(p => p.Key.Equals("startingUnits", StringComparison.OrdinalIgnoreCase)).Value!.AsObject();
                units["military:trireme"] = 1;
                context.Content<CivilizationDef>().Override(copy.Deserialize<CivilizationDef>(ModLoader.Json)!);
            }
        }
    }

    [Theory]
    [InlineData(Ancient)]
    [InlineData(Industrial)]
    public void Every_nation_gets_its_cities_with_roads_and_defenders(string era)
    {
        var sim = Create(mods.Content, era: era);
        var usual = Create(mods.Content, simulated: false, era: era);
        var numbers = mods.Content.Get<EraDef>(era);
        Assert.True(numbers.SimulatedStartCities > 1);
        var connections = sim.Service<ICityConnectionService>()!;
        foreach (var player in sim.State.Players)
        {
            var cities = sim.State.Cities.Where(c => c.Owner == player.Id).OrderBy(c => c.Id).ToArray();
            Assert.Equal(numbers.SimulatedStartCities, cities.Length);
            var capital = sim.State.Grid.TileAt(cities[0].Position);
            Assert.Equal(capital, player.StartingPlot);
            Assert.True(sim.State.Grid.Distance(capital, usual.State.PlayerById(player.Id).StartingPlot!.Value) <= 2);
            Assert.Contains(cities[0].Buildings, b => sim.Content.Get<BuildingDef>(b).Capital);
            Assert.DoesNotContain(sim.State.Units, u => u.Owner == player.Id && Founds(sim, u));
            foreach (var city in cities)
            {
                var plot = sim.State.PlotAt(city.Position);
                Assert.Equal(player.Id, plot.Owner);
                Assert.True(plot.Visible.Contains(player.TeamId));
                Assert.NotNull(plot.Route);
                Assert.True(connections.Connected(sim, cities[0].Id, city.Id), $"{city.Name} is cut off");
                Assert.True(sim.State.UnitsAt(city.Position).Count(u => u.Owner == player.Id
                    && sim.Content.Get<UnitDef>(u.Type).Strength > 0) >= numbers.SimulatedStartDefenders);
            }
        }
    }

    /// <summary>Founding opens cliffs round a city after start normalization has tidied them, so check the rules still
    /// hold over several worlds.</summary>
    [Fact]
    public void Founding_the_cities_leaves_the_map_within_the_height_and_cliff_rules()
    {
        for (ulong seed = 1; seed <= 8; seed++)
        {
            var sim = Create(mods.Content, era: Industrial, seed: seed);
            Assert.Empty(sim.Rules().MapGeometry.Report(sim));
        }
    }

    /// <summary>Each row is an era and the production building a simulated start there gives, from the eras before it.</summary>
    [Theory]
    [InlineData("ancient", null)]
    [InlineData("classical", null)]
    [InlineData("medieval", "cities:forge")]
    [InlineData("renaissance", "cities:forge")]
    [InlineData("industrial", "cities:foundry")]
    [InlineData("modern", "cities:factory")]
    [InlineData("transhuman", "cities:manufacturing_plant")]
    [InlineData("future", "cities:nanofactory")]
    public void Cities_are_sized_to_their_land_and_get_the_earlier_production_building(string era, string? building)
    {
        var sim = Create(mods.Content, era: "foundation:era_" + era);
        var numbers = mods.Content.Get<EraDef>("foundation:era_" + era);
        Assert.True(numbers.SimulatedStartCapitalPopulation > numbers.SimulatedStartPopulation);
        var capitals = sim.State.Cities.Where(c => c.Buildings.Any(b => sim.Content.Get<BuildingDef>(b).Capital))
            .ToDictionary(c => c.Owner);
        foreach (var city in sim.State.Cities)
        {
            bool capital = capitals[city.Owner] == city;
            Assert.InRange(city.Population, 1, capital ? numbers.SimulatedStartCapitalPopulation : numbers.SimulatedStartPopulation);
            if (!capital) Assert.True(city.Population < capitals[city.Owner].Population, city.Name);
            Assert.Equal(0, sim.Rules().CityWellbeing.Calculate(sim, city.Id).Angry);
            Assert.True(sim.Rules().CityGrowth.Calculate(sim, city.Id).Difference >= 0, city.Name);
            if (building is null) continue;
            var civilization = sim.Content.Get<CivilizationDef>(sim.State.PlayerById(city.Owner).Civilization);
            var definition = sim.Content.Get<BuildingDef>(building);
            Assert.Contains(civilization.BuildingOverrides.GetValueOrDefault(definition.DefaultBuilding, definition.Id)!, city.Buildings);
        }
        if (building is null)
            Assert.All(sim.State.Cities, c => Assert.DoesNotContain("cities:forge", c.Buildings));
    }

    /// <summary>A civilization's own building stands in for the general one.</summary>
    [Fact]
    public void A_civilization_gets_its_own_version_of_the_production_building()
    {
        var sim = Create(mods.Content, era: "foundation:era_modern");
        int germany = sim.State.Players.Single(p => p.Leader == "peoples:leader_bismarck").Id;
        Assert.All(sim.State.Cities.Where(c => c.Owner == germany), c =>
        {
            Assert.Contains("cities:german_assembly_plant", c.Buildings);
            Assert.DoesNotContain("cities:factory", c.Buildings);
        });
    }

    /// <summary>Where the newest production building would starve a city, the one before it is given instead.</summary>
    [Fact]
    public void A_city_the_newest_production_building_would_starve_gets_the_one_before()
    {
        var content = WithImprovements(context => context.Content<BuildingDef>().Override(
            Copy(mods.Content.Get<BuildingDef>("cities:factory"), nameof(BuildingDef.Health), -60)));
        var sim = Create(content, era: "foundation:era_modern");
        int germany = sim.State.Players.Single(p => p.Leader == "peoples:leader_bismarck").Id;
        Assert.All(sim.State.Cities.Where(c => c.Owner != germany), c =>
        {
            Assert.DoesNotContain("cities:factory", c.Buildings);
            Assert.Contains("cities:foundry", c.Buildings);
        });
    }

    [Fact]
    public void Later_eras_start_with_wider_borders()
    {
        var sim = Create(mods.Content, era: Industrial);
        var narrow = Create(With(context => context.Content<EraDef>().Override(
            Copy(mods.Content.Get<EraDef>(Industrial), nameof(EraDef.SimulatedStartCultureLevels), 0))), era: Industrial);
        static int Owned(Simulation game) => game.State.Plots.Count(p => p.Owner is not null);
        Assert.True(Owned(sim) > Owned(narrow));
        // The land is known, and remembered with what now stands on it.
        for (int i = 0; i < sim.State.Plots.Length; i++)
        {
            var plot = sim.State.Plots[i];
            if (plot.Owner is not { } owner) continue;
            var seen = sim.Rules().Visibility.SnapshotOf(sim, new TileId(i), sim.State.PlayerById(owner).TeamId);
            Assert.NotNull(seen);
            Assert.Equal((plot.Improvement, plot.Route, plot.Owner), (seen.Improvement, seen.Route, seen.Owner));
        }
        int owned = Owned(sim);
        for (int turn = 0; turn < 3; turn++) sim.AdvanceTurn();
        Assert.True(Owned(sim) >= owned);
    }

    /// <summary>An ancient start has nothing built but its seat of government. Later ones have buildings from earlier
    /// eras for happiness and health, and nothing limited, such as a wonder.</summary>
    [Fact]
    public void Later_starts_have_ordinary_buildings_from_earlier_eras()
    {
        var ancient = Create(mods.Content);
        Assert.All(ancient.State.Cities.SelectMany(c => c.Buildings), b => Assert.True(ancient.Content.Get<BuildingDef>(b).Capital));
        var sim = Create(mods.Content, era: Industrial);
        var eras = mods.Content.Get<EraDef>().All.OrderBy(e => e.StartPercent).Select(e => e.Id).ToList();
        foreach (var city in sim.State.Cities)
        {
            var built = city.Buildings.Select(sim.Content.Get<BuildingDef>).Where(b => !b.Capital).ToArray();
            Assert.Contains(built, b => b.Happiness > 0);
            Assert.Contains(built, b => b.Health > 0);
            Assert.All(built, b =>
            {
                Assert.True(b.Limits.World < 0 && b.Limits.Team < 0 && b.Limits.Player < 0, b.Id);
                Assert.True(eras.IndexOf(b.Era ?? sim.Content.Get<BuildingDef>(b.DefaultBuilding).Era!) < eras.IndexOf(Industrial), b.Id);
            });
        }
    }

    /// <summary>Buildings are chosen by what they do, so a mod's own are used, but not a wonder or one that does more
    /// harm than good.</summary>
    [Fact]
    public void A_mods_own_buildings_are_chosen_by_what_they_do()
    {
        var content = WithImprovements(context =>
        {
            var arena = mods.Content.Get<BuildingDef>("cities:arena");
            BuildingDef Named(string id, int happiness) => Copy(Copy(Copy(arena, nameof(ContentDef.Id), id),
                nameof(BuildingDef.DefaultBuilding), id), nameof(BuildingDef.Happiness), happiness);
            context.Content<BuildingDef>().Register(Named("probe:pavilion", 50));
            context.Content<BuildingDef>().Register(Copy(Named("probe:colossus", 60), nameof(BuildingDef.Limits),
                arena.Limits with { World = 1 }));
            context.Content<BuildingDef>().Register(Copy(Named("probe:plague_pit", 70), nameof(BuildingDef.Health), -80));
        });
        var sim = Create(content, era: Industrial);
        Assert.All(sim.State.Cities, c =>
        {
            Assert.Contains("probe:pavilion", c.Buildings);
            Assert.DoesNotContain("probe:colossus", c.Buildings);
            Assert.DoesNotContain("probe:plague_pit", c.Buildings);
        });
    }

    [Fact]
    public void Later_eras_never_start_with_smaller_cities()
    {
        var eras = mods.Content.Get<EraDef>().All.OrderBy(e => e.StartPercent).ToArray();
        foreach (var (earlier, later) in eras.Zip(eras.Skip(1)))
        {
            Assert.True(later.SimulatedStartPopulation >= earlier.SimulatedStartPopulation, later.Id);
            Assert.True(later.SimulatedStartCapitalPopulation >= earlier.SimulatedStartCapitalPopulation, later.Id);
        }
    }

    /// <summary>A late start knows everything from before it, with or without cities, and so does a nation that joins
    /// later; an ancient start is taught nothing extra.</summary>
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void A_late_start_knows_every_earlier_technology(bool simulated)
    {
        var sim = Create(mods.Content, simulated, Industrial);
        var eras = mods.Content.Get<EraDef>().All.OrderBy(e => e.StartPercent).Select(e => e.Id).ToList();
        var techs = mods.Content.Get<TechDef>().All.Where(t => t.Era is not null).ToArray();
        var earlier = techs.Where(t => !t.Disable && !t.Repeat && eras.IndexOf(t.Era!) < eras.IndexOf(Industrial)).Select(t => t.Id).ToArray();
        Assert.NotEmpty(earlier);
        var joiner = sim.Rules().Peoples.AddPlayer(sim, new("peoples:rome", "peoples:leader_augustus"));
        foreach (var player in sim.State.Players)
        {
            var known = sim.State.TeamById(player.TeamId).Techs;
            Assert.Subset(known.ToHashSet(), earlier.ToHashSet());
            Assert.DoesNotContain(techs, t => (t.Disable || t.Repeat) && known.Contains(t.Id));
        }
        Assert.Contains(sim.State.Players, p => p.Id == joiner);
        var ancient = Create(mods.Content, simulated, Ancient);
        Assert.All(ancient.State.Teams, team => Assert.True(team.Techs.Count < 12));
    }

    [Theory]
    [InlineData(Ancient)]
    [InlineData(Industrial)]
    public void The_same_settings_give_the_same_game(string era)
    {
        var first = Create(mods.Content, era: era);
        Assert.Equal(first.ComputeHash(), Create(mods.Content, era: era).ComputeHash());
        Assert.Equal(first.ComputeHash(), SaveGame.Load(mods.Content, SaveGame.Save(first)).ComputeHash());
    }

    [Fact]
    public void Switched_off_it_changes_nothing()
    {
        var unset = Create(mods.Content, simulated: null);
        Assert.Equal(unset.ComputeHash(), Create(mods.Content, simulated: false).ComputeHash());
        Assert.Empty(unset.State.Cities);
        Assert.All(unset.State.Players, p => Assert.Contains(unset.State.Units, u => u.Owner == p.Id && Founds(unset, u)));
    }

    [Fact]
    public void A_cramped_nation_gets_fewer_cities_and_the_game_still_starts()
    {
        var content = With(context =>
        {
            var era = mods.Content.Get<EraDef>(Ancient);
            context.Content<EraDef>().Override(Copy(era, nameof(EraDef.SimulatedStartCities), 200));
        });
        var sim = Create(content);
        Assert.All(sim.State.Players, p => Assert.InRange(sim.State.Cities.Count(c => c.Owner == p.Id), 1, 199));
        Assert.DoesNotContain(sim.State.Units, u => Founds(sim, u));
        int turn = sim.State.Turn;
        sim.AdvanceTurn();
        Assert.Equal(turn + 1, sim.State.Turn);
    }

    [Fact]
    public void A_nation_with_no_room_for_any_city_keeps_its_settlers()
    {
        var content = With(context =>
        {
            var constants = mods.Content.Get<RuleConstantsDef>().All.Single();
            context.Content<RuleConstantsDef>().Override(new()
            {
                Id = constants.Id, Raw = constants.Raw, Values = constants.Values with { MinCityRange = 1000 },
            });
        });
        var sim = Create(content);
        var city = Assert.Single(sim.State.Cities);
        foreach (var player in sim.State.Players)
            Assert.Equal(player.Id != city.Owner, sim.State.Units.Any(u => u.Owner == player.Id && Founds(sim, u)));
    }

    /// <summary>Improved land is what lets cities grow, and it survives a save with the same food in every city.</summary>
    [Fact]
    public void Improved_land_holds_larger_cities_and_reloads_the_same()
    {
        var sim = Create(mods.Content, era: Industrial);
        var bare = With(context => context.Content<EraDef>().Override(
            Copy(mods.Content.Get<EraDef>(Industrial), nameof(EraDef.SimulatedStartImprovesLand), false)));
        Assert.True(sim.State.Cities.Sum(c => c.Population) > Create(bare, era: Industrial).State.Cities.Sum(c => c.Population));
        foreach (var plot in sim.State.Plots.Where(p => p.Improvement is not null && p.Owner is not null))
            Assert.Null(sim.State.CityAt(sim.State.Grid.HexOf(new TileId(Array.IndexOf(sim.State.Plots, plot)))));
        var loaded = SaveGame.Load(mods.Content, SaveGame.Save(sim));
        foreach (var city in sim.State.Cities)
            Assert.Equal(sim.Rules().CityGrowth.Calculate(sim, city.Id).Difference,
                loaded.Rules().CityGrowth.Calculate(loaded, city.Id).Difference);
    }

    /// <summary>Nothing names an improvement: a mod's better food improvement and its own settlement line are chosen by
    /// what they give, and the line grows as far as it goes.</summary>
    [Fact]
    public void A_mods_own_improvements_are_used_without_being_named()
    {
        var content = WithImprovements(context =>
        {
            var farm = mods.Content.Get<ImprovementDef>("world:improvement_improvement_farm");
            var cottage = mods.Content.Get<ImprovementDef>("world:improvement_improvement_cottage");
            var paddy = Copy(Copy(Copy(farm, nameof(ContentDef.Id), "probe:paddy"), nameof(ImprovementDef.ImprovementUpgrade), null!),
                nameof(ImprovementDef.IrrigatedYieldChange), new YieldVector(5, 0, 0));
            var borough = Copy(Copy(cottage, nameof(ContentDef.Id), "probe:borough"), nameof(ImprovementDef.ImprovementUpgrade), null!);
            var outpost = Copy(Copy(Copy(cottage, nameof(ContentDef.Id), "probe:outpost"), nameof(ImprovementDef.ImprovementUpgrade), "probe:borough"),
                nameof(ImprovementDef.YieldChanges), new YieldVector(0, 0, 9));
            foreach (var improvement in new[] { paddy, borough, outpost }) context.Content<ImprovementDef>().Register(improvement);
            foreach (var (name, from, lays) in new[] { ("probe:build_paddy", "world:build_build_farm", "probe:paddy"),
                         ("probe:build_outpost", "world:build_build_cottage", "probe:outpost") })
                context.Content<BuildDef>().Register(Copy(Copy(mods.Content.Get<BuildDef>(from), nameof(ContentDef.Id), name),
                    nameof(BuildDef.ImprovementType), lays));
            // A mod brings its own worker for its builds: it cannot add to the list of another mod's unit.
            var worker = mods.Content.Get<UnitDef>("military:worker");
            context.Content<UnitDef>().Register(Copy(Copy(worker, nameof(ContentDef.Id), "probe:engineer"), nameof(UnitDef.Builds),
                worker.Builds.SetItem("probe:build_paddy", true).SetItem("probe:build_outpost", true)));
        });
        var laid = Enumerable.Range(1, 3).SelectMany(seed => Create(content, era: Industrial, seed: (ulong)seed).State.Plots)
            .Select(p => p.Improvement).ToHashSet();
        Assert.Contains("probe:paddy", laid);
        // Industrial grows a settlement twice; this line has one step.
        Assert.Contains("probe:borough", laid);
        Assert.DoesNotContain("probe:outpost", laid);
    }

    [Fact]
    public void Content_with_nothing_to_build_still_starts()
    {
        var content = WithImprovements(context =>
        {
            foreach (var unit in mods.Content.Get<UnitDef>().All.Where(u => u.WorkRate > 0))
                context.Content<UnitDef>().Override(Copy(unit, nameof(UnitDef.Builds), unit.Builds.Clear()));
        });
        var sim = Create(content, era: Industrial);
        Assert.NotEmpty(sim.State.Cities);
        Assert.All(sim.State.Plots.Where(p => p.Owner is not null && p.Improvement is not null),
            p => Assert.True(sim.Content.Get<ImprovementDef>(p.Improvement!).Goody));
    }

    /// <summary>The shipped game with a test mod that may refer to the world and military content.</summary>
    private ContentDb WithImprovements(Action<IModContext> changes) => ModLoader.Build(mods.Sources.Append(new ModSource
    {
        Manifest = new() { Id = "probe", Version = "1", Dependencies = ["foundation", "world", "military"], References = ["foundation", "world", "military", "research", "peoples", "cities", "economy"] },
        Root = mods.Root, Instance = new Changes(changes),
    }));

    /// <summary>The shipped game with a test mod's changes on top.</summary>
    private ContentDb With(Action<IModContext> changes) => ModLoader.Build(mods.Sources.Append(new ModSource
    {
        Manifest = new() { Id = "probe", Version = "1", Dependencies = ["foundation"], References = ["foundation", "world"] },
        Root = mods.Root, Instance = new Changes(changes),
    }));

    /// <summary>A copy of a frozen definition with one init-only property replaced.</summary>
    private static T Copy<T>(T definition, string property, object value) where T : ContentDef
    {
        var copy = (T)typeof(object).GetMethod("MemberwiseClone", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)!
            .Invoke(definition, null)!;
        typeof(T).GetProperty(property)!.SetValue(copy, value);
        return copy;
    }

    private sealed class Changes(Action<IModContext> changes) : IMod
    {
        public void Register(IModContext context) => changes(context);
    }
}
