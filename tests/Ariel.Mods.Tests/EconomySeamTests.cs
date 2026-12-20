using Ariel.Client;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Content with a probe feature that charges a recurring cost, sheds it in debt and prices one build, built
/// once for <see cref="EconomySeamTests"/>. Each test sets the probe up afresh.</summary>
public sealed class EconomySeamMods
{
    public LoadedMods Mods { get; } = new();
    public UpkeepProbe Probe { get; } = new();
    public ContentDb Content { get; }
    public EconomySeamMods()
    {
        var source = new ModSource
        {
            Root = Mods.Root, Manifest = new() { Id = "upkeep_probe", Version = "1", Dependencies = ["economy", "world"] },
            Instance = new Module(Probe),
        };
        Content = ModLoader.Build(Mods.Sources.Append(source));
    }

    private sealed class Module(UpkeepProbe probe) : IMod
    {
        public void Register(IModContext context)
        {
            context.RegisterService<IRecurringCost>("upkeep", probe);
            context.RegisterService<IDeficitRelief>("relief", probe);
            context.RegisterService<IBuildUpkeep>("price", probe);
        }
    }
}

/// <summary>Charges <see cref="Charge"/> gold to player 0. In debt it drops the charge when <see cref="Sheds"/>.</summary>
public sealed class UpkeepProbe : IRecurringCost, IDeficitRelief, IBuildUpkeep
{
    public long Charge { get; set; }
    public bool Sheds { get; set; }
    public List<int> Strikes { get; } = [];
    /// <summary>The upkeep a build would add, in hundredths; by default a road costs 0.25 and nothing else anything.</summary>
    public Func<string, long> Price { get; set; } = DefaultPrice;
    private static long DefaultPrice(string build) => build == "world:build_build_road" ? 25 : 0;
    public void Reset() { Charge = 0; Sheds = false; Strikes.Clear(); Price = DefaultPrice; }

    public long Gold(Simulation sim, int player, List<LedgerLine> lines)
    {
        long gold = player == 0 ? Charge : 0;
        lines.Add(new("upkeep_probe:roads", "upkeep_probe:upkeep", gold));
        return gold;
    }
    public bool Relieve(Simulation sim, int player, int strikeTurns)
    {
        if (player != 0) return false;
        Strikes.Add(strikeTurns);
        if (!Sheds || Charge == 0) return false;
        Charge = 0;
        return true;
    }
    public long PerTurnHundredths(Simulation sim, int player, TileId tile, string build) => Price(build);
}

public sealed class EconomySeamTests(EconomySeamMods mods) : IClassFixture<EconomySeamMods>
{
    private Simulation Scenario(bool city = true)
    {
        mods.Probe.Reset();
        var sim = GameFactory.Scenario(mods.Content);
        GameFactory.NeutralPolitics(sim);
        if (city) sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(new TileId(39)), Name = "Test" });
        return sim;
    }

    [Fact]
    public void A_feature_cost_joins_the_expenses_the_ledger_and_the_forecast()
    {
        var sim = Scenario();
        var economy = sim.Rules().Economy;
        var before = economy.Calculate(sim, 0);
        mods.Probe.Charge = 7;
        var after = economy.Calculate(sim, 0);
        int inflation = (int)after.Ledger.Total("economy:inflation_percent");
        Assert.Equal(7 * (100 + inflation) / 100, after.Expenses - before.Expenses);
        Assert.Equal(7, after.Ledger.Total("economy:feature_costs"));
        Assert.Equal(7, after.Ledger.Total("upkeep_probe:upkeep"));
        Assert.Equal(after.NetGold, economy.Forecast(sim, 0).NetGold(economy.Rates(sim, 0)));
    }

    [Fact]
    public void Debt_asks_every_relief_first_and_disbands_no_unit_once_net_gold_recovers()
    {
        var sim = Scenario();
        var player = sim.State.PlayerById(0); player.Treasury = 0;
        for (int i = 0; i < 5; i++) sim.State.AddUnit(new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:warrior", Position = sim.State.Cities[0].Position });
        mods.Probe.Charge = 1000;
        sim.AdvanceTurn();
        Assert.Equal([1], mods.Probe.Strikes);
        mods.Probe.Sheds = true;
        int units = sim.State.Units.Count(u => u.Owner == 0);
        sim.AdvanceTurn();
        Assert.Equal([1, 2], mods.Probe.Strikes);
        Assert.Equal(0, mods.Probe.Charge);
        Assert.Empty(sim.Events.PreviousTurn.OfType<UnitDisbandedForDeficit>());
        Assert.Equal(units, sim.State.Units.Count(u => u.Owner == 0));
    }

    [Fact]
    public void Debt_that_no_relief_cuts_still_disbands_units_from_the_second_turn()
    {
        var sim = Scenario();
        var player = sim.State.PlayerById(0); player.Treasury = 0;
        for (int i = 0; i < 5; i++) sim.State.AddUnit(new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:warrior", Position = sim.State.Cities[0].Position });
        mods.Probe.Charge = 1000;
        sim.AdvanceTurn();
        Assert.Empty(sim.Events.PreviousTurn.OfType<UnitDisbandedForDeficit>());
        sim.AdvanceTurn();
        Assert.Equal([1, 2], mods.Probe.Strikes);
        Assert.NotEmpty(sim.Events.PreviousTurn.OfType<UnitDisbandedForDeficit>());
    }

    [Fact]
    public void A_worker_build_tooltip_shows_the_upkeep_it_would_add()
    {
        var sim = Scenario(city: false);
        var tile = new TileId(39);
        sim.State.Plots[tile.Value].Owner = 0;
        sim.TeamOf(0).Techs.Add("research:the_wheel");
        sim.State.PlayerById(0).Treasury = 100;
        var worker = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:worker", Position = sim.State.Grid.HexOf(tile) };
        sim.State.AddUnit(worker); sim.Rules().Units.Initialize(sim, worker.Id);
        Assert.Null(sim.Rules().WorkerBuilds.Validate(sim, 0, worker.Id, "world:build_build_road"));
        var session = new GameSession(sim);
        session.SelectUnit(worker.Id);
        var road = Assert.Single(session.DescribeUnit(worker)!.Actions, a => a.Id == "build:world:build_build_road");
        Assert.EndsWith(", +0.25 dinars per turn", road.Tooltip);
    }
}
