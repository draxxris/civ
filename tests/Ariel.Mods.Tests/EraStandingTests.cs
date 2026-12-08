using Ariel.Content;
using Ariel.Game;
using Xunit;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Tests;

/// <summary>A team reaches an era once it knows 15% of the era's technologies; scaled era numbers slide towards the
/// next era by the share of that threshold reached there.</summary>
public sealed class EraStandingTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private const string Ancient = "foundation:era_ancient", Classical = "foundation:era_classical",
        Medieval = "foundation:era_medieval", Renaissance = "foundation:era_renaissance", Transhuman = "foundation:era_transhuman";

    private Simulation Create(string startingEra = Ancient) => new(mods.Content, new SimulationSettings
    {
        Seed = 5, WorldSize = "foundation:worldsize_standard", MapGenerator = "world:continents",
        GameSpeed = "foundation:gamespeed_normal", Handicap = "foundation:handicap_noble",
        StartingEra = startingEra, PlayerCount = 2, Leaders = ["peoples:leader_julius_caesar", "peoples:leader_godwinson"],
    });

    private static string[] TechsOf(Simulation sim, string era) => sim.Content.Get<S.TechDef>().All
        .Where(t => t.Era == era).Select(t => t.Id).Order(StringComparer.Ordinal).ToArray();

    /// <summary>Teach the team <paramref name="count"/> of an era's technologies, announcing the last as a discovery.</summary>
    private static void Learn(Simulation sim, string era, int count)
    {
        var techs = TechsOf(sim, era).Take(count).ToArray();
        sim.TeamOf(0).Techs.UnionWith(techs);
        sim.Events.Publish(new TechDiscovered(sim.TeamOf(0).Id, techs[^1]));
    }

    private static CityPlayerState State(Simulation sim) => sim.State.PlayerById(0).Extensions.Get<CityPlayerState>(sim.Content)!;

    [Fact]
    public void Shipped_threshold_is_fifteen_percent()
    {
        Assert.Equal(15, mods.Content.Get<S.RuleConstantsDef>().All.Single().Values.EraTransitionPercent);
    }

    [Fact]
    public void One_technology_of_a_later_era_does_not_move_the_era()
    {
        var sim = Create();
        Learn(sim, Transhuman, 1);
        Assert.Equal(Ancient, EraStanding.Current(sim, 0).Id);
        Assert.Equal(Classical, State(sim).NextEra);
        Assert.Equal(0, State(sim).NextEraPermille);
    }

    [Fact]
    public void The_era_moves_on_at_fifteen_percent_of_its_technologies_and_not_one_below()
    {
        var sim = Create();
        int total = TechsOf(sim, Classical).Length;
        int needed = (15 * total + 99) / 100;
        Learn(sim, Classical, needed - 1);
        Assert.Equal(Ancient, EraStanding.Current(sim, 0).Id);
        Assert.Equal((needed - 1) * 100_000 / (15 * total), State(sim).NextEraPermille);
        Learn(sim, Classical, needed);
        Assert.Equal(Classical, EraStanding.Current(sim, 0).Id);
        Assert.Equal(Medieval, State(sim).NextEra);
    }

    [Fact]
    public void Scaled_era_numbers_slide_towards_the_next_era_and_round_towards_the_full_one()
    {
        var sim = Create();
        Learn(sim, Classical, TechsOf(sim, Classical).Length);
        int medieval = TechsOf(sim, Medieval).Length;
        Learn(sim, Medieval, 3);
        int permille = 3 * 100_000 / (15 * medieval);
        Assert.Equal(permille, State(sim).NextEraPermille);
        var classical = sim.Content.Get<S.EraDef>(Classical);
        var next = sim.Content.Get<S.EraDef>(Medieval);
        // Classical grows at 85% and medieval at 75%: part of the way there grows at a share of the difference.
        int growth = classical.GrowthPercent + (next.GrowthPercent - classical.GrowthPercent) * permille / 1000;
        Assert.Equal(growth, EraStanding.Blend(sim, 0, e => e.GrowthPercent));
        Assert.InRange(growth, next.GrowthPercent + 1, classical.GrowthPercent - 1);
        Assert.Equal(classical.AnarchyPercent + (next.AnarchyPercent - classical.AnarchyPercent) * permille / 1000,
            EraStanding.Blend(sim, 0, e => e.AnarchyPercent));

        var tile = sim.State.Players[0].StartingPlot!.Value;
        var city = new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(tile), Name = "T" };
        sim.State.AddCity(city);
        var result = sim.Content.Services.Get<ICityGrowthService>().Single().Calculate(sim, city.Id);
        Assert.Equal(growth, result.Ledger.Lines.Single(l => l.Source == "cities:era").Amount);
    }

    [Fact]
    public void Teammates_share_the_team_standing()
    {
        var sim = new Simulation(mods.Content, new SimulationSettings
        {
            Seed = 5, WorldSize = "foundation:worldsize_standard", MapGenerator = "world:continents",
            GameSpeed = "foundation:gamespeed_normal", Handicap = "foundation:handicap_noble",
            StartingEra = Ancient, PlayerCount = 2, Leaders = ["peoples:leader_julius_caesar", "peoples:leader_godwinson"],
            PlayerTeams = [0, 0],
        });
        Learn(sim, Classical, TechsOf(sim, Classical).Length);
        Assert.Equal(Classical, EraStanding.Current(sim, 0).Id);
        Assert.Equal(Classical, EraStanding.Current(sim, 1).Id);
    }

    [Fact]
    public void A_later_starting_era_is_never_lost_for_want_of_its_technologies()
    {
        var sim = Create(Medieval);
        Learn(sim, Renaissance, 1);
        Assert.Equal(Medieval, EraStanding.Current(sim, 0).Id);
        Assert.Equal(Renaissance, State(sim).NextEra);
        Assert.True(State(sim).NextEraPermille > 0);
    }

    [Fact]
    public void Technologies_granted_without_a_discovery_count_at_the_next_one()
    {
        var sim = Create();
        // Techs granted without an event (barbarian catch-up, debug scenes) count at the next discovery.
        sim.TeamOf(0).Techs.UnionWith(TechsOf(sim, Classical).Skip(1));
        Learn(sim, Classical, 1);
        Assert.Equal(Classical, EraStanding.Current(sim, 0).Id);
    }
}
