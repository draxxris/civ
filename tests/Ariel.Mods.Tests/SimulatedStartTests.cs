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
    public void Cities_start_at_their_era_size_with_the_earlier_production_building(string era, string? building)
    {
        var sim = Create(mods.Content, era: "foundation:era_" + era);
        var numbers = mods.Content.Get<EraDef>("foundation:era_" + era);
        Assert.True(numbers.SimulatedStartCapitalPopulation > numbers.SimulatedStartPopulation);
        foreach (var city in sim.State.Cities)
        {
            bool capital = city.Buildings.Any(b => sim.Content.Get<BuildingDef>(b).Capital);
            Assert.Equal(capital ? numbers.SimulatedStartCapitalPopulation : numbers.SimulatedStartPopulation, city.Population);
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

    [Fact]
    public void The_same_settings_give_the_same_game()
    {
        var first = Create(mods.Content);
        Assert.Equal(first.ComputeHash(), Create(mods.Content).ComputeHash());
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
