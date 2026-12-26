using System.Collections.Immutable;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Mods.Trade;
using Xunit;
using S = Ariel.Content.Schema;
using Ariel.Mods.Religion;

namespace Ariel.Mods.Tests;

public sealed class DiplomacyRulesTests
{
    private static readonly Lazy<ContentDb> Content = new(() =>
    {
        var mods = new LoadedMods();
        var civic = mods.Content.Get<S.CivicDef>().All.First(c => mods.Content.Attachment<CivicReligionDef>(c.Id)?.RequiresStateReligion == true);
        var constants = mods.Content.Get<S.RuleConstantsDef>().All.Single();
        var probe = new ModSource { Root = mods.Root, Manifest = new() { Id = "diplomacy_probe", Version = "1", Dependencies = ["foundation"], References = ["foundation", "government", "religion"] }, Instance = new Probe(civic, constants) };
        return ModLoader.Build(mods.Sources.Append(probe));
    });
    private static Simulation Scenario(bool unlockTrading = true)
    {
        var settings = GameFactory.Settings(19, "peoples:leader_gjergj_kastrioti", "peoples:leader_julius_caesar", "peoples:leader_bismarck", "peoples:leader_gandhi");
        var sim = Simulation.CreateScenario(Content.Value, settings, new(12, 8, true),
            Enumerable.Range(0, 96).Select(_ => new Plot { Terrain = "world:grass", Route = "world:route_route_road" }).ToArray());
        sim.State.Players = sim.State.Players.Select(p => new Player { Id = p.Id, TeamId = p.TeamId, Civilization = p.Civilization,
            Leader = p.Id == 0 ? "diplomacy_probe:leader_a" : "diplomacy_probe:leader_b" }).ToList();
        foreach (var team in sim.State.Teams)
        {
            team.Techs.Clear();
            if (unlockTrading) team.Techs.UnionWith(["research:writing", "research:currency", "research:alphabet", "research:political_philosophy"]);
        }
        foreach (var player in sim.State.Players) { player.Treasury = 100; player.StartingPlot = null; }
        sim.State.RebuildIndexes();
        return sim;
    }
    private static IDiplomacyService Service(Simulation sim) => sim.Content.Services.Get<IDiplomacyService>().Single();
    private static void Apply(Simulation sim, GameCommand command) => Assert.True(sim.TryApply(command, out var error), error);
    private static void Reject(Simulation sim, GameCommand command, string reason)
    {
        ulong before = sim.ComputeHash();
        Assert.False(sim.TryApply(command, out var error)); Assert.Contains(reason, error!); Assert.Equal(before, sim.ComputeHash());
    }
    private static void Meet(Simulation sim, int a = 0, int b = 1) => sim.Rules().Relations.EstablishContact(sim, sim.TeamOf(a).Id, sim.TeamOf(b).Id);
    private static void Agree(Simulation sim, int proposer, int recipient, TradeItemKind treaty)
    {
        Apply(sim, new ProposeDealCommand { Player = proposer, Target = recipient, Items = [new(proposer, treaty)] });
        Apply(sim, new ExecuteDealCommand { Player = recipient, Deal = Service(sim).Deals(sim).Last().Id });
    }
    private static City City(Simulation sim, int owner, int tile)
    {
        var city = new City { Id = sim.State.NextCityId++, Owner = owner, Position = sim.State.Grid.HexOf(new(tile)), Population = 5 };
        sim.State.AddCity(city); sim.State.Plots[tile].Owner = owner;
        city.Extensions.Set(sim.Content, new CityRuleState { ManualWork = true, AvoidGrowth = true });
        return city;
    }
    /// <summary>One attitude point per remembered count, so a memory's ledger line reads as its count.</summary>
    private static readonly ImmutableDictionary<string, int> Weights = new[]
        { "declared_war", "declared_war_on_friend", "razed_city", "razed_holy_city", "spy_caught", "traded_tech_to_us", "give_help", "stopped_trading" }
        .ToImmutableDictionary(k => k, _ => 100);
    private static long Remembered(Simulation sim, int from, int toward, string memory) =>
        Service(sim).GetAttitude(sim, from, toward).Ledger.Lines.Where(l => l.Source == "diplomacy:memory:" + memory).Sum(l => l.Amount);
    private const string Grain = "diplomacy_probe:grain";
    /// <summary>Foreign, unrevealed columns 0 and 6 split the 12-wide map into two continents.</summary>
    private static void Wall(Simulation sim)
    {
        for (int i = 0; i < sim.State.Plots.Length; i++)
            if (i % 12 is 0 or 6) sim.State.Plots[i].Owner = 1;
    }
    /// <summary>Player 0 offers one copy of a resource to player 1, and player 1 accepts it.</summary>
    private static void Export(Simulation sim, string resource)
    {
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.Resource, resource)] });
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = Service(sim).Deals(sim).Last().Id });
    }
    [Fact]
    public void The_civic_valuer_prices_how_met_computer_leaders_regard_a_player_running_the_civic()
    {
        var sim = Scenario();
        var valuer = sim.Content.Services.Get<Ariel.Ai.IAiValuer<Ariel.Ai.CivicSubject>>().Single(v => v.Id == "ai:diplomacy_civic_valuer");
        int Adjust(string civic) => valuer.Adjust(new Ariel.Ai.AiContext(sim, 0),
            new Ariel.Ai.CivicSubject(sim.Content.Get<S.CivicDef>(civic)));
        const string military = "government:civicoption_military", pacifism = "government:pacifism";
        City(sim, 0, 0);
        City(sim, 1, 40);
        var rival = sim.State.PlayerById(1);
        rival.Civics[military] = "government:mutually_assured_destruction"; // dislikes players running pacifism
        rival.Ai = "ai:standard";
        // What the attitude rule makes of player 0 running pacifism, toward whom the rival judges.
        long Attitude() => Service(sim).GetAttitude(sim, 1, 0).Score;
        sim.State.PlayerById(0).Civics.Remove(military);
        long without = Attitude();
        sim.State.PlayerById(0).Civics[military] = pacifism;
        long change = Attitude() - without;
        Assert.True(change < 0);

        Assert.Equal(0, Adjust(pacifism)); // nobody has met the player
        Meet(sim);
        Assert.Equal(change * 5, Adjust(pacifism));
        sim.State.PlayerById(0).Civics.Remove(military);
        Assert.Equal(change * 5, Adjust(pacifism)); // the same, held or not
        Assert.Equal(0, Adjust("government:mutually_assured_destruction")); // its own dislikes cost the player nothing

        rival.Ai = null;
        Assert.Equal(0, Adjust(pacifism)); // a human's attitude decides nothing
    }
    [Fact]
    public void Current_sight_and_adjacent_borders_discover_teams_but_exploration_and_barbarians_do_not()
    {
        var sim = Scenario(); var diplomacy = sim.Rules().Relations;
        sim.State.Teams.Add(new Team { Id = 17, Members = [17] });
        sim.State.Players.Add(new Player { Id = 17, TeamId = 17 });
        sim.State.Teams.Add(new Team { Id = 18, Members = [18] });
        sim.State.Players.Add(new Player { Id = 18, TeamId = 18 });
        sim.State.RebuildIndexes(); GameFactory.MakeBarbarian(sim, 18);
        sim.State.Plots[40].Owner = 17; sim.State.Plots[40].Revealed.Add(0);
        diplomacy.DiscoverContacts(sim); Assert.False(diplomacy.HasMet(sim, 0, 17));
        sim.State.Plots[40].Visible.Add(0); diplomacy.DiscoverContacts(sim);
        Assert.True(diplomacy.HasMet(sim, 0, 17)); Assert.True(diplomacy.HasMet(sim, 17, 0));
        sim.State.Plots[41].Owner = 1; diplomacy.DiscoverContacts(sim); Assert.True(diplomacy.HasMet(sim, 1, 17));
        sim.State.AddUnit(new Unit { Id = sim.State.NextUnitId++, Owner = 18, Type = "military:warrior", Position = sim.State.Grid.HexOf(new(40)) });
        diplomacy.DiscoverContacts(sim); Assert.False(diplomacy.HasMet(sim, 17, 18));
        var restored = SaveGame.Load(sim.Content, SaveGame.Save(sim)); Assert.True(restored.Rules().Relations.HasMet(restored, 0, 17)); Assert.Equal(sim.ComputeHash(), restored.ComputeHash());
    }
    [Fact]
    public void Personality_religion_shared_favorite_civic_borders_and_war_have_an_explainable_readonly_ledger()
    {
        var sim = Scenario(); Meet(sim);
        string civic = sim.Content.Get<S.LeaderDef>("diplomacy_probe:leader_a").FavoriteCivic!;
        foreach (int p in new[] { 0, 1 })
        {
            sim.State.PlayerById(p).Civics.Clear(); sim.State.PlayerById(p).Civics["religion"] = civic;
            sim.State.PlayerById(p).Extensions.Set(sim.Content, new ReligionPlayerState { LastStateReligion = "religion:buddhism" });
        }
        sim.State.Plots[40].Owner = 0; sim.State.Plots[41].Owner = 1;
        ulong hash = sim.ComputeHash(); var result = Service(sim).GetAttitude(sim, 0, 1);
        long Source(string id) => result.Ledger.Lines.Where(l => l.Source == "diplomacy:" + id).Sum(l => l.Amount);
        Assert.Equal(1, Source("base")); Assert.Equal(2, Source("peace_weight")); Assert.Equal(1, Source("warmonger_respect"));
        Assert.Equal(2, result.Ledger.Lines.Where(l => l.Source == "religion:same_religion").Sum(l => l.Amount)); Assert.Equal(2, Source("favorite_civic")); Assert.Equal(-2, Source("close_borders"));
        Assert.Equal(Disposition.Pleased, result.Tier); Assert.Equal(hash, sim.ComputeHash());
        sim.State.PlayerById(1).Extensions.Get<ReligionPlayerState>(sim.Content)!.LastStateReligion = "religion:hinduism";
        Assert.Contains(Service(sim).GetAttitude(sim, 0, 1).Ledger.Lines, l => l.Source == "religion:different_religion" && l.Amount == -3);
        Apply(sim, new DeclareWarCommand { Player = 1, Target = 0 });
        var war = Service(sim).GetAttitude(sim, 0, 1); Assert.Contains(war.Ledger.Lines, l => l.Source == "diplomacy:war_history" && l.Amount == -3);
        Assert.Contains(war.Ledger.Lines, l => l.Source == "diplomacy:war" && l.Amount == -3);
        sim.State.Turn += 12; Agree(sim, 0, 1, TradeItemKind.PeaceTreaty);
        sim.State.Turn += 10; Assert.Contains(Service(sim).GetAttitude(sim, 0, 1).Ledger.Lines, l => l.Source == "diplomacy:years_of_peace" && l.Amount == 2);
    }
    [Fact]
    public void Open_borders_unlock_foreign_routes_and_unit_passage_but_no_foreign_trade_civics_still_block_routes()
    {
        var sim = Scenario(); var home = City(sim, 0, 40); var foreign = City(sim, 1, 41);
        sim.State.Plots.ToList().ForEach(p => { p.Revealed.Add(0); p.Revealed.Add(1); });
        var trade = sim.Content.Services.Get<ITradeRouteService>().Single();
        Assert.Empty(trade.Calculate(sim, home.Id).Routes);
        Meet(sim); Assert.Empty(trade.Calculate(sim, home.Id).Routes);
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:warrior", Position = home.Position };
        sim.State.AddUnit(unit); sim.Rules().Units.Initialize(sim, unit.Id);
        var movement = sim.Rules().Movement;
        Assert.Equal("Closed borders", movement.CanEnter(sim, unit.Id, new(40), new(41)));
        Agree(sim, 0, 1, TradeItemKind.OpenBorders);
        Assert.Null(movement.CanEnter(sim, unit.Id, new(40), new(41))); Assert.Equal(foreign.Id, Assert.Single(trade.Calculate(sim, home.Id).Routes).PartnerCity);
        var mercantilism = sim.Content.Get<CivicTradeDef>().All.First(c => c.NoForeignTrade);
        sim.State.PlayerById(1).Civics["economy"] = mercantilism.Target;
        Assert.Empty(trade.Calculate(sim, home.Id).Routes);
    }

    [Fact]
    public void Techless_teams_cannot_bypass_content_unlocks()
    {
        var sim = Scenario(false); Meet(sim);
        Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.OpenBorders)] }, "no team has researched the technology enabling open borders");
        Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.DefensivePact)] }, "no team has researched the technology enabling defensive pacts");
        Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.Gold)] },
            "no team has researched the technology enabling dinar trading");
    }
    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    [InlineData(2)]
    public void Only_either_participant_can_supply_the_trading_unlocks(int holder)
    {
        var sim = Scenario(false); Meet(sim);
        sim.TeamOf(0).Techs.Add("research:woodworking");
        var borders = new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.OpenBorders)] };
        var proposal = new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.Technology, "research:woodworking")] };
        Reject(sim, borders, "open borders");
        Reject(sim, proposal, "technology trading");
        sim.TeamOf(holder).Techs.UnionWith(["research:writing", "research:alphabet"]);
        if (holder == 2)
        {
            Reject(sim, borders, "open borders");
            Reject(sim, proposal, "technology trading");
            return;
        }
        Apply(sim, borders);
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = Service(sim).Deals(sim).Last().Id });
        Apply(sim, proposal);
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = Service(sim).Deals(sim).Last().Id });
        Assert.True(sim.KnowsTech(1, "research:woodworking"));
    }
    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    public void No_technology_trading_rejects_either_givers_mixed_proposal_but_allows_gold(int giver)
    {
        var sim = Scenario(); Meet(sim);
        sim.TeamOf(giver).Techs.Add("research:woodworking");
        sim.Settings.GameOptions["foundation:gameoption_no_tech_trading"] = true;
        Reject(sim, new ProposeDealCommand { Player = 0, Target = 1,
            Items = [new(giver, TradeItemKind.Technology, "research:woodworking"), new(1 - giver, TradeItemKind.Gold, Amount: 7)] },
            "technology trading is disabled");
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(giver, TradeItemKind.Gold, Amount: 7)] });
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = Service(sim).Deals(sim).Single().Id });
        Assert.Equal(93, sim.State.PlayerById(giver).Treasury);
        Assert.Equal(107, sim.State.PlayerById(1 - giver).Treasury);
    }
    [Theory]
    [InlineData("option", "technology trading is disabled")]
    [InlineData("unlock", "no team has researched the technology enabling technology trading")]
    [InlineData("giver", "giver does not know technology")]
    [InlineData("recipient", "recipient already knows technology")]
    public void Technology_deals_recheck_eligibility_before_acceptance(string change, string reason)
    {
        var sim = Scenario(); Meet(sim);
        sim.TeamOf(0).Techs.Add("research:woodworking");
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1,
            Items = [new(0, TradeItemKind.Technology, "research:woodworking"), new(1, TradeItemKind.Gold, Amount: 7)] });
        int deal = Service(sim).Deals(sim).Single().Id;
        switch (change)
        {
            case "option": sim.Settings.GameOptions["foundation:gameoption_no_tech_trading"] = true; break;
            case "unlock":
                foreach (var team in sim.State.Teams) team.Techs.Remove("research:alphabet");
                break;
            case "giver": sim.TeamOf(0).Techs.Remove("research:woodworking"); break;
            case "recipient": sim.TeamOf(1).Techs.Add("research:woodworking"); break;
        }
        Reject(sim, new ExecuteDealCommand { Player = 1, Deal = deal }, reason);
        Assert.Equal(DiplomaticDealStatus.Proposed, Service(sim).Deals(sim).Single().Status);
        Assert.Equal(100, sim.State.PlayerById(0).Treasury);
        Assert.Equal(100, sim.State.PlayerById(1).Treasury);
        if (change == "option") sim.Settings.GameOptions["foundation:gameoption_no_tech_trading"] = false;
        if (change == "unlock") sim.TeamOf(1).Techs.Add("research:alphabet");
        if (change == "giver") sim.TeamOf(0).Techs.Add("research:woodworking");
        if (change == "recipient") sim.TeamOf(1).Techs.Remove("research:woodworking");
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = deal });
        Assert.True(sim.KnowsTech(1, "research:woodworking"));
        Assert.Equal(107, sim.State.PlayerById(0).Treasury);
        Assert.Equal(93, sim.State.PlayerById(1).Treasury);
    }
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public void Custom_content_without_unlock_flags_stays_open_but_obeys_the_option_default(bool disabled)
    {
        var mods = new LoadedMods();
        var custom = new ModSource { Root = mods.Root, Manifest = new() { Id = "trading_probe", Version = "1", Dependencies = ["foundation", "research"] },
            Instance = new CustomTradingContent(mods.Content, disabled) };
        var content = ModLoader.Build(mods.Sources.Append(custom));
        var sim = GameFactory.Scenario(content);
        Meet(sim);
        Agree(sim, 0, 1, TradeItemKind.OpenBorders);
        Agree(sim, 0, 1, TradeItemKind.DefensivePact);
        sim.TeamOf(0).Techs.Add("research:mysticism");
        var proposal = new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.Technology, "research:mysticism")] };
        if (disabled) Reject(sim, proposal, "technology trading is disabled");
        else
        {
            Apply(sim, proposal);
            Apply(sim, new ExecuteDealCommand { Player = 1, Deal = Service(sim).Deals(sim).Last().Id });
            Assert.True(sim.KnowsTech(1, "research:mysticism"));
        }
    }
    [Fact]
    public void Defensive_partners_join_against_aggressors_and_offensive_wars_cancel_the_aggressors_pacts()
    {
        var sim = Scenario(); Meet(sim, 0, 1); Meet(sim, 1, 2); Meet(sim, 0, 3);
        Agree(sim, 1, 2, TradeItemKind.DefensivePact); Agree(sim, 0, 3, TradeItemKind.DefensivePact);
        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        Assert.Contains(0, sim.TeamOf(2).Wars); Assert.Contains(2, sim.TeamOf(0).Wars); Assert.DoesNotContain(1, sim.TeamOf(3).Wars);
        Assert.False(Service(sim).HasDefensivePact(sim, 0, 3));
        Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.PeaceTreaty)] }, "recent");
        sim.State.Turn += 12; Agree(sim, 0, 1, TradeItemKind.PeaceTreaty);
        Reject(sim, new DeclareWarCommand { Player = 0, Target = 1 }, "recent");
        sim.State.Turn += 10; Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
    }
    [Fact]
    public void Deals_transfer_assets_reserve_resources_settle_once_and_unlock_cancellation_after_ten_turns()
    {
        var sim = Scenario(); Meet(sim); var home = City(sim, 0, 40); var foreign = City(sim, 1, 41);
        sim.State.Plots[40].Bonus = "diplomacy_probe:grain";
        sim.TeamOf(0).Techs.Add("research:woodworking"); sim.TeamOf(0).Techs.Add("research:currency"); sim.TeamOf(0).Techs.Add("research:alphabet");
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.Resource, "diplomacy_probe:grain"), new(1, TradeItemKind.GoldPerTurn, Amount: 3), new(1, TradeItemKind.Gold, Amount: 7), new(0, TradeItemKind.Technology, "research:woodworking")] });
        int deal = Service(sim).Deals(sim).Last().Id;
        Reject(sim, new ExecuteDealCommand { Player = 0, Deal = deal }, "recipient");
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = deal }); Assert.Equal(107, sim.State.PlayerById(0).Treasury); Assert.Equal(93, sim.State.PlayerById(1).Treasury);
        Assert.True(sim.KnowsTech(1, "research:woodworking"));
        Assert.Equal(0, Service(sim).AvailableResourceCount(sim, 0, home.Id, "diplomacy_probe:grain")); Assert.Equal(1, Service(sim).AvailableResourceCount(sim, 1, foreign.Id, "diplomacy_probe:grain"));
        Reject(sim, new ProposeDealCommand { Player = 0, Target = 2, Items = [new(0, TradeItemKind.Resource, "diplomacy_probe:grain")] }, "met");
        Meet(sim, 0, 2); Reject(sim, new ProposeDealCommand { Player = 0, Target = 2, Items = [new(0, TradeItemKind.Resource, "diplomacy_probe:grain")] }, "unreserved");
        sim.Content.TurnSystems.Get("diplomacy:deals").Run(sim); sim.Content.TurnSystems.Get("diplomacy:deals").Run(sim);
        Assert.Equal(110, sim.State.PlayerById(0).Treasury); Assert.Equal(90, sim.State.PlayerById(1).Treasury);
        Reject(sim, new CancelDealCommand { Player = 0, Deal = deal }, "ten turns");
        sim.State.Turn += 10; Apply(sim, new CancelDealCommand { Player = 0, Deal = deal }); Assert.Equal(0, Service(sim).ResourceBalance(sim, 1, "diplomacy_probe:grain"));
    }
    [Fact]
    public void War_cancels_binding_deals_and_save_load_resumes_contracts_and_turns_with_equal_hashes()
    {
        var sim = Scenario(); Meet(sim);
        Agree(sim, 0, 1, TradeItemKind.OpenBorders);
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.GoldPerTurn, Amount: 2)] });
        int deal = Service(sim).Deals(sim).Last().Id; Apply(sim, new ExecuteDealCommand { Player = 1, Deal = deal });
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim)); Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        for (int i = 0; i < 3; i++) { sim.AdvanceTurn(); loaded.AdvanceTurn(); Assert.Equal(sim.ComputeHash(), loaded.ComputeHash()); }
        foreach (var game in new[] { sim, loaded }) Apply(game, new DeclareWarCommand { Player = 0, Target = 1 });
        Assert.Equal(DiplomaticDealStatus.Cancelled, Service(sim).Deals(sim).Last().Status); Assert.False(Service(sim).HasOpenBorders(sim, 0, 1)); Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
    }
    [Fact]
    public void Gold_per_turn_settles_after_the_turn_income_arrives()
    {
        var sim = Scenario(); Meet(sim);
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.GoldPerTurn, Amount: 3)] });
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = Service(sim).Deals(sim).Last().Id });
        sim.State.PlayerById(0).Treasury = 0;
        sim.AdvanceTurn();
        Assert.Equal(DiplomaticDealStatus.Active, Service(sim).Deals(sim).Last().Status);
        Assert.Equal(2, sim.State.PlayerById(0).Treasury);
    }
    [Theory]
    [InlineData(0)]
    [InlineData(1)]
    public void Incoming_deal_gold_covers_domestic_deficits_without_slider_changes_or_duplicate_credit(int recipient)
    {
        var sim = Scenario(); Meet(sim);
        int giver = 1 - recipient;
        var city = City(sim, recipient, 40);
        for (int i = 0; i < 40; i++)
            sim.State.AddUnit(new Unit { Id = sim.State.NextUnitId++, Owner = recipient, Type = "military:warrior", Position = city.Position });
        var economy = sim.Rules().Economy;
        var rates = TestCommerce.Vector(0, 100, 0, 0);
        economy.SetRates(sim, recipient, rates);
        var domestic = economy.Calculate(sim, recipient);
        Assert.True(domestic.NetGold < 0);
        Apply(sim, new ProposeDealCommand { Player = giver, Target = recipient,
            Items = [new(giver, TradeItemKind.GoldPerTurn, Amount: 100), new(recipient, TradeItemKind.GoldPerTurn, Amount: 7)] });
        int deal = Service(sim).Deals(sim).Last().Id;
        Apply(sim, new ExecuteDealCommand { Player = recipient, Deal = deal });
        var combined = economy.Calculate(sim, recipient);
        Assert.Equal(domestic.Income + 100, combined.Income);
        Assert.Equal(domestic.Expenses + 7, combined.Expenses);
        Assert.Equal(domestic.NetGold + 93, combined.NetGold);
        Assert.Equal(100, combined.Ledger.Total("economy:deal_income"));
        Assert.Equal(7, combined.Ledger.Total("economy:deal_expenses"));
        Assert.Equal(combined.Expenses, combined.Ledger.Total("economy:expenses"));
        long giverNet = economy.Calculate(sim, giver).NetGold;
        sim.State.PlayerById(recipient).Treasury = 0;
        var loaded = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        sim.AdvanceTurn(); loaded.AdvanceTurn();
        Assert.Equal(sim.ComputeHash(), loaded.ComputeHash());
        Assert.Equal(rates, economy.Rates(sim, recipient));
        Assert.Equal(combined.NetGold + 5, sim.State.PlayerById(recipient).Treasury); // The fixture also earns five gold after Gold.
        Assert.Equal(100 + giverNet + 5, sim.State.PlayerById(giver).Treasury);
        Assert.Equal(0, sim.State.PlayerById(recipient).Extensions.Get<EconomyPlayerState>(sim.Content)!.UnpaidGold);
        Assert.Equal(DiplomaticDealStatus.Active, Service(sim).Deals(sim).Last().Status);
        sim.Content.TurnSystems.Get("diplomacy:deals").Run(sim);
        Assert.Equal(combined.NetGold + 5, sim.State.PlayerById(recipient).Treasury);
        sim.State.SetWar(0, 1, true);
        Assert.Equal(0, economy.Calculate(sim, recipient).Ledger.Total("economy:deal_income"));
        Assert.Equal(0, economy.Calculate(sim, recipient).Ledger.Total("economy:deal_expenses"));
    }
    [Fact]
    public void Outgoing_deal_payments_shift_science_only_as_far_as_needed_before_settlement()
    {
        var sim = P6RulesScenario.Create();
        foreach (var city in sim.State.Cities) city.Extensions.Set(sim.Content, new CityRuleState { ManualWork = true });
        sim.State.Cities[0].Buildings.Add("cities:palace");
        var economy = sim.Rules().Economy;
        economy.SetRates(sim, 0, TestCommerce.Vector(0, 100, 0, 0));
        var diplomacy = Service(sim);
        int deal = diplomacy.ProposeDeal(sim, 0, 1, [new(0, TradeItemKind.GoldPerTurn, Amount: 3)]);
        Assert.Null(diplomacy.ValidateExecution(sim, 1, deal)); diplomacy.ExecuteDeal(sim, deal);
        var player = sim.State.PlayerById(0); player.Treasury = 0;
        Assert.True(economy.Calculate(sim, 0).NetGold < 0);
        sim.AdvanceTurn();
        var rates = economy.Rates(sim, 0);
        Assert.True(rates.Gold > 0); Assert.Equal(100, rates.Gold + rates.Research);
        Assert.Equal(0, rates.Culture); Assert.Equal(0, rates["espionage"]);
        var settled = player.Extensions.Get<EconomyPlayerState>(sim.Content)!;
        Assert.Equal(settled.SettledCommerceHundredths.Gold / 100 - economy.Calculate(sim, 0).Expenses, player.Treasury);
        Assert.Equal(0, settled.UnpaidGold); Assert.Equal(0, settled.StrikeTurns);
        Assert.Equal(DiplomaticDealStatus.Active, diplomacy.Deals(sim).Single().Status);
        Assert.True(economy.Calculate(sim, 0).NetGold >= 0);
        economy.SetRates(sim, 0, TestCommerce.Vector(rates.Gold - 5, rates.Research + 5, 0, 0));
        Assert.True(economy.Calculate(sim, 0).NetGold < 0); // One fewer legal slider step cannot fund the payment.
    }
    [Fact]
    public void Imported_resource_satisfies_building_requirements_in_the_receiving_city()
    {
        var sim = Scenario(); Meet(sim);
        City(sim, 0, 40); var foreign = City(sim, 1, 41);
        sim.State.Plots[40].Bonus = Grain;
        var production = sim.Rules().CityProduction;
        Assert.Contains(production.Validate(sim, foreign.Id, "cities:building", "diplomacy_probe:granary").Failures,
            f => f.Explanation == "Requires connected resource: " + Grain);
        Export(sim, Grain);
        Assert.True(production.Validate(sim, foreign.Id, "cities:building", "diplomacy_probe:granary").Success);
    }
    [Fact]
    public void Exports_draw_on_every_disconnected_copy_and_leave_the_capital_network_its_remaining_copy()
    {
        var sim = Scenario(); Meet(sim); Wall(sim);
        var capital = City(sim, 0, 40); var colony = City(sim, 0, 47);
        sim.State.Plots[40].Bonus = Grain; sim.State.Plots[47].Bonus = Grain;
        var diplomacy = Service(sim);
        Export(sim, Grain);
        Assert.Equal(1, diplomacy.AvailableResourceCount(sim, 0, capital.Id, Grain));
        Assert.Equal(0, diplomacy.AvailableResourceCount(sim, 0, colony.Id, Grain));
        Export(sim, Grain);
        Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.Resource, Grain)] }, "unreserved");
    }

    [Fact]
    public void Network_city_groups_equal_the_pairwise_connection_groups_at_peace_and_at_war()
    {
        var sim = Scenario(); Meet(sim); Wall(sim);
        int[] cities = [City(sim, 0, 40).Id, City(sim, 0, 47).Id, City(sim, 1, 43).Id, City(sim, 0, 41).Id,
            City(sim, 0, 50).Id, City(sim, 1, 52).Id, City(sim, 0, 44).Id];
        var network = sim.Rules().CityConnections;
        ICityConnectionService pairwise = new PairwiseConnections(network);
        void Same(IReadOnlyList<int> ids) =>
            Assert.Equal(pairwise.Groups(sim, ids).Select(g => g.ToArray()), network.Groups(sim, ids).Select(g => g.ToArray()));
        int[] own = cities.Where(id => sim.State.CityById(id).Owner == 0).ToArray();
        Assert.True(pairwise.Groups(sim, own).Count > 1, "The wall must split player 0's cities");
        Same(own); Same(cities); Same(cities.Reverse().ToArray()); Same([]);
        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        Same(own); Same(cities); Same(cities.Reverse().ToArray());
    }
    [Fact]
    public void Kept_network_layout_groups_counts_and_tiles_equal_each_city_flooded_alone()
    {
        var sim = Scenario(); Meet(sim); Wall(sim);
        int[] own = [City(sim, 0, 40).Id, City(sim, 0, 47).Id, City(sim, 0, 41).Id, City(sim, 0, 50).Id, City(sim, 0, 44).Id];
        City(sim, 1, 43);
        sim.State.Plots[40].Bonus = Grain; sim.State.Plots[47].Bonus = Grain; sim.State.Plots[41].Bonus = Grain;
        Array.Sort(own);
        var network = sim.Rules().CityConnections;
        var resources = sim.Rules().Resources!;
        // Outside kernel work nothing is kept, so each city is flooded alone.
        var alone = own.Select(id => resources.ConnectedCounts(sim, 0, id).ToArray()).ToArray();
        var tilesAlone = own.Select(id => resources.ConnectedTiles(sim, 0, id).Order().ToArray()).ToArray();
        var groups = network.Groups(sim, own).Select(g => g.ToArray()).ToArray();
        Assert.True(groups.Length > 1, "The wall must split player 0's cities");
        Assert.Contains(alone, counts => counts.Length > 0);
        sim.VerifyWrites = true;
        using (sim.EnterKernel())
        {
            Assert.Equal(groups, network.PlayerGroups(sim, 0).Select(g => g.ToArray()));
            for (int i = 0; i < own.Length; i++) Assert.Equal(alone[i], resources.ConnectedCounts(sim, 0, own[i]).ToArray());
            // A network's cities share its first city's plots, which verification checks against each city's own.
            for (int i = 0; i < own.Length; i++) Assert.Equal(tilesAlone[i], resources.ConnectedTiles(sim, 0, own[i]).Order().ToArray());
            foreach (var group in groups)
                Assert.All(group, id => Assert.Same(resources.ConnectedTiles(sim, 0, group[0]), resources.ConnectedTiles(sim, 0, id)));
            Assert.Empty(resources.ConnectedTiles(sim, 0, own.Max() + 100));
            // A second ask uses the kept layout, which verification checks against a fresh one.
            Assert.Equal(groups, network.PlayerGroups(sim, 0).Select(g => g.ToArray()));
            Assert.Empty(resources.ConnectedCounts(sim, 0, own.Max() + 100));
        }
    }
    /// <summary>Only the pair question, so <see cref="ICityConnectionService.Groups"/> runs its default.</summary>
    private sealed class PairwiseConnections(ICityConnectionService inner) : ICityConnectionService
    {
        public bool Connected(Simulation sim, int firstCity, int secondCity) => inner.Connected(sim, firstCity, secondCity);
        public bool IsTileBlockaded(Simulation sim, TileId tile, int team) => inner.IsTileBlockaded(sim, tile, team);
        public bool IsCityBlockaded(Simulation sim, int city) => inner.IsCityBlockaded(sim, city);
    }

    [Fact]
    public void Declaring_war_consumes_the_victims_defensive_pacts()
    {
        var sim = Scenario(); Meet(sim, 0, 1); Meet(sim, 1, 2);
        Agree(sim, 1, 2, TradeItemKind.DefensivePact);
        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        Assert.Contains(0, sim.TeamOf(2).Wars);
        Assert.False(Service(sim).HasDefensivePact(sim, 1, 2));
    }

    [Fact]
    public void Call_to_arms_also_dissolves_allies_third_party_defensive_pacts()
    {
        var sim = Scenario();
        Meet(sim, 0, 1); Meet(sim, 1, 2); Meet(sim, 2, 3);
        Agree(sim, 1, 2, TradeItemKind.DefensivePact);
        Agree(sim, 2, 3, TradeItemKind.DefensivePact);

        // 0 attacks 1 -> 2 is called to arms against 0 -> 2's defensive pact with 3 must also be dissolved.
        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        Assert.Contains(0, sim.TeamOf(2).Wars);
        Assert.False(Service(sim).HasDefensivePact(sim, 1, 2));
        Assert.False(Service(sim).HasDefensivePact(sim, 2, 3));
    }

    [Fact]
    public void Bilateral_treaties_cannot_be_forced_unilaterally_without_recipient_consent()
    {
        var sim = Scenario();
        Meet(sim, 0, 1);
        var codec = new CommandCodec(sim.Content);

        // Unilateral bilateral treaty commands are not registered.
        Assert.Throws<KeyNotFoundException>(() => codec.Decode("{\"type\":\"relations:make_peace\",\"data\":{\"player\":0,\"target\":1}}"));
        Assert.Throws<KeyNotFoundException>(() => codec.Decode("{\"type\":\"diplomacy:open_borders\",\"data\":{\"player\":0,\"target\":1}}"));
        Assert.Throws<KeyNotFoundException>(() => codec.Decode("{\"type\":\"diplomacy:defensive_pact\",\"data\":{\"player\":0,\"target\":1}}"));

        // Proposing open borders or defensive pact does not activate them until recipient accepts.
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.OpenBorders), new(0, TradeItemKind.DefensivePact)] });
        int dealId = Service(sim).Deals(sim).Last().Id;
        Assert.False(Service(sim).HasOpenBorders(sim, 0, 1));
        Assert.False(Service(sim).HasDefensivePact(sim, 0, 1));
        Reject(sim, new ExecuteDealCommand { Player = 0, Deal = dealId }, "only the recipient");
        Assert.False(Service(sim).HasOpenBorders(sim, 0, 1));
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = dealId });
        Assert.True(Service(sim).HasOpenBorders(sim, 0, 1));
        Assert.True(Service(sim).HasDefensivePact(sim, 0, 1));

        // Same for peace after war.
        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        sim.State.Turn += RelationRules.MinimumWarTurns;
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.PeaceTreaty)] });
        int peaceId = Service(sim).Deals(sim).Last().Id;
        Assert.Contains(1, sim.TeamOf(0).Wars);
        Reject(sim, new ExecuteDealCommand { Player = 0, Deal = peaceId }, "only the recipient");
        Assert.Contains(1, sim.TeamOf(0).Wars);
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = peaceId });
        Assert.DoesNotContain(1, sim.TeamOf(0).Wars);
    }

    [Fact]
    public void ProposeDeal_always_assigns_fresh_unique_item_ids_even_when_caller_supplies_duplicates()
    {
        var sim = Scenario(); Meet(sim);
        sim.TeamOf(0).Techs.Add("research:currency");
        Apply(sim, new ProposeDealCommand
        {
            Player = 0,
            Target = 1,
            Items =
            [
                new(0, TradeItemKind.GoldPerTurn, Amount: 2, Id: 7),
                new(1, TradeItemKind.GoldPerTurn, Amount: 3, Id: 7),
            ]
        });
        var deal = Service(sim).Deals(sim).Last();
        Assert.Equal([1, 2], deal.Items.Select(i => i.Id).ToArray());
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = deal.Id });
        sim.State.Turn += 10;
        Apply(sim, new CancelTradeItemCommand { Player = 0, Deal = deal.Id, ItemId = 1 });
        var remaining = Service(sim).Deals(sim).Single(d => d.Id == deal.Id);
        Assert.Single(remaining.Items);
        Assert.Equal(2, remaining.Items[0].Id);
    }

    [Fact]
    public void Agreements_can_be_cancelled_after_ten_turns_but_are_binding_before()
    {
        var sim = Scenario(); Meet(sim, 0, 1);
        Agree(sim, 0, 1, TradeItemKind.OpenBorders);
        Agree(sim, 0, 1, TradeItemKind.DefensivePact);
        Assert.True(Service(sim).HasOpenBorders(sim, 0, 1));
        Assert.True(Service(sim).HasDefensivePact(sim, 0, 1));

        var cancelBorders = new CancelAgreementCommand { Player = 0, Target = 1, Agreement = DiplomaticAgreement.OpenBorders };
        var cancelPact = new CancelAgreementCommand { Player = 1, Target = 0, Agreement = DiplomaticAgreement.DefensivePact };

        Reject(sim, cancelBorders, "binding for ten turns");
        Reject(sim, cancelPact, "binding for ten turns");

        sim.State.Turn += 10;
        Apply(sim, cancelBorders);
        Assert.False(Service(sim).HasOpenBorders(sim, 0, 1));
        Assert.True(Service(sim).HasDefensivePact(sim, 0, 1));

        Apply(sim, cancelPact);
        Assert.False(Service(sim).HasDefensivePact(sim, 0, 1));
    }

    [Fact]
    public void War_dissolves_pacts_and_pacts_cannot_be_signed_while_at_war()
    {
        var sim = Scenario(); Meet(sim, 0, 1);
        Agree(sim, 0, 1, TradeItemKind.OpenBorders);
        Agree(sim, 0, 1, TradeItemKind.DefensivePact);
        Assert.True(Service(sim).HasOpenBorders(sim, 0, 1));
        Assert.True(Service(sim).HasDefensivePact(sim, 0, 1));

        // War dissolves pacts
        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        Assert.False(Service(sim).HasOpenBorders(sim, 0, 1));
        Assert.False(Service(sim).HasDefensivePact(sim, 0, 1));

        // Pacts cannot be signed while at war
        Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.OpenBorders)] }, "at war");
        Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.DefensivePact)] }, "at war");
    }

    [Fact]
    public void Memories_fade_one_count_at_a_time_by_the_leaders_decay_or_else_the_kinds_own()
    {
        var sim = Scenario();
        var history = sim.Content.TurnSystems.All.Single(s => s.Id == "relations:turn");
        long Memory(string memory) => Service(sim).GetAttitude(sim, 0, 1).Ledger.Lines
            .Where(l => l.Source == "diplomacy:memory:" + memory).Sum(l => l.Amount);
        void Turn() { sim.State.Turn++; history.Run(sim); }
        for (int i = 0; i < 3; i++) sim.Rules().Relations.Remember(sim, 0, 1, ReligionMemories.Inquisition);
        sim.Rules().Relations.Remember(sim, 0, 1, DiplomacyMemories.StoppedTrading);

        // The probe leader forgets one inquisition every turn: a decay of one is a certain roll.
        Turn();
        Assert.Equal(-2, Memory(ReligionMemories.Inquisition));
        Turn(); Turn();
        Assert.Equal(0, Memory(ReligionMemories.Inquisition));

        // The leader has no decay for a stopped trade, so the kind's own 20 turns apply: rare per turn, certain well
        // before 1,000 turns.
        Assert.Equal(1, Memory(DiplomacyMemories.StoppedTrading));
        for (int turn = 3; turn < 1000 && Memory(DiplomacyMemories.StoppedTrading) != 0; turn++) Turn();
        Assert.Equal(0, Memory(DiplomacyMemories.StoppedTrading));
    }

    [Fact]
    public void A_war_declaration_is_remembered_by_the_victim_and_by_its_friends_who_know_the_aggressor()
    {
        var sim = Scenario();
        Meet(sim, 0, 1); Meet(sim, 0, 2); Meet(sim, 1, 2); Meet(sim, 1, 3);
        // Players 2 and 3 share player 1's personality, so both are at least Pleased with it; only 2 has met player 0.
        Assert.True(Service(sim).GetAttitude(sim, 3, 1).Tier >= Disposition.Pleased);

        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });

        Assert.Equal(1, Remembered(sim, 1, 0, BaseMemories.DeclaredWar));
        Assert.Equal(1, Remembered(sim, 2, 0, BaseMemories.DeclaredWarOnFriend));
        Assert.Equal(0, Remembered(sim, 3, 0, BaseMemories.DeclaredWarOnFriend));
        Assert.Equal(0, Remembered(sim, 0, 1, BaseMemories.DeclaredWar));
    }

    [Fact]
    public void Deals_are_remembered_for_given_technology_capped_gifts_and_stopped_trades_but_not_withdrawn_offers()
    {
        var sim = Scenario(); Meet(sim);
        sim.State.PlayerById(0).Treasury = 1000;
        int Deal(int player, int target, params DiplomaticTradeItem[] items)
        {
            Apply(sim, new ProposeDealCommand { Player = player, Target = target, Items = items.ToList() });
            return Service(sim).Deals(sim).Last().Id;
        }
        void Accept(int player, int deal) => Apply(sim, new ExecuteDealCommand { Player = player, Deal = deal });
        for (int i = 0; i < 4; i++) Accept(1, Deal(0, 1, new DiplomaticTradeItem(0, TradeItemKind.Gold, Amount: 1)));
        Assert.Equal(3, Remembered(sim, 1, 0, DiplomacyMemories.GiveHelp));

        sim.State.TeamById(0).Techs.Add("research:mysticism");
        Accept(1, Deal(0, 1, new DiplomaticTradeItem(0, TradeItemKind.Technology, "research:mysticism"), new DiplomaticTradeItem(1, TradeItemKind.Gold, Amount: 1)));
        Assert.Equal(1, Remembered(sim, 1, 0, DiplomacyMemories.TradedTechToUs));
        Assert.Equal(0, Remembered(sim, 0, 1, DiplomacyMemories.GiveHelp));

        Apply(sim, new CancelDealCommand { Player = 0, Deal = Deal(0, 1, new DiplomaticTradeItem(0, TradeItemKind.Gold, Amount: 1)) });
        int ongoing = Deal(0, 1, new DiplomaticTradeItem(0, TradeItemKind.GoldPerTurn, Amount: 1), new DiplomaticTradeItem(1, TradeItemKind.GoldPerTurn, Amount: 1));
        Accept(1, ongoing);
        Assert.Equal(0, Remembered(sim, 1, 0, DiplomacyMemories.StoppedTrading));
        sim.State.Turn += 10;
        Apply(sim, new CancelDealCommand { Player = 0, Deal = ongoing });
        Assert.Equal(1, Remembered(sim, 1, 0, DiplomacyMemories.StoppedTrading));
        Assert.Equal(0, Remembered(sim, 0, 1, DiplomacyMemories.StoppedTrading));
    }

    [Fact]
    public void A_razed_conquest_is_remembered_by_its_previous_owner_and_a_razed_holy_city_by_its_followers()
    {
        var sim = Scenario(); Meet(sim, 0, 1);
        var holy = City(sim, 1, 40);
        GameFactory.FoundReligion(sim, holy, "religion:buddhism");
        string civic = sim.Content.Get<S.LeaderDef>("diplomacy_probe:leader_a").FavoriteCivic!;
        foreach (int p in new[] { 2, 3 })
        {
            sim.State.PlayerById(p).Civics["religion"] = civic;
            sim.State.PlayerById(p).Extensions.Set(sim.Content, new ReligionPlayerState { LastStateReligion = p == 2 ? "religion:buddhism" : "religion:hinduism" });
        }
        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        var capture = sim.Rules().CityCapture;

        capture.Capture(sim, holy.Id, 0);
        capture.Raze(sim, holy.Id);

        Assert.Equal(1, Remembered(sim, 1, 0, BaseMemories.RazedCity));
        Assert.Equal(1, Remembered(sim, 2, 0, ReligionMemories.RazedHolyCity));
        Assert.Equal(0, Remembered(sim, 3, 0, ReligionMemories.RazedHolyCity));
        // A city its own owner founded and razes is no one's loss.
        var own = City(sim, 0, 50);
        capture.Raze(sim, own.Id);
        Assert.Equal(1, Remembered(sim, 1, 0, BaseMemories.RazedCity));
    }

    [Fact]
    public void Team_pair_keys_are_unordered_and_player_direction_keys_are_directed()
    {
        var pair1 = TeamPair.Of(2, 0);
        var pair2 = TeamPair.Of(0, 2);
        Assert.Equal(pair1, pair2);
        Assert.Equal(0, pair1.First);
        Assert.Equal(2, pair1.Second);
        Assert.Equal("0/2", pair1.Key);
        Assert.Equal("0/2", pair1.ToString());

        var dir = PlayerDirection.Of(1, 3);
        Assert.Equal(1, dir.FromPlayer);
        Assert.Equal(3, dir.TowardPlayer);
        Assert.Equal("1/3", dir.Key);
        Assert.Equal("1/3", dir.ToString());
    }

    [Fact]
    public void Individual_trade_items_have_canonical_ids_and_can_be_cancelled_independently()
    {
        var sim = Scenario(); Meet(sim);
        City(sim, 0, 40); City(sim, 1, 41);
        sim.State.Plots[40].Bonus = "diplomacy_probe:grain";
        sim.TeamOf(0).Techs.Add("research:currency");

        // Propose deal with two ongoing items: grain resource and gold per turn
        Apply(sim, new ProposeDealCommand
        {
            Player = 0,
            Target = 1,
            Items = [new(0, TradeItemKind.Resource, "diplomacy_probe:grain"), new(1, TradeItemKind.GoldPerTurn, Amount: 3)]
        });

        var deal = Service(sim).Deals(sim).Last();
        Assert.Equal(2, deal.Items.Count);
        Assert.Equal(1, deal.Items[0].Id);
        Assert.Equal(2, deal.Items[1].Id);

        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = deal.Id });

        // Cannot cancel trade item during 10-turn binding period
        var cancelItem1 = new CancelTradeItemCommand { Player = 0, Deal = deal.Id, ItemId = 1 };
        Reject(sim, cancelItem1, "binding for ten turns");

        // Advance 10 turns
        sim.State.Turn += 10;

        // Non-existent item rejected
        Reject(sim, new CancelTradeItemCommand { Player = 0, Deal = deal.Id, ItemId = 99 }, "unknown trade item");

        // Cancel item 1 (grain resource)
        Apply(sim, cancelItem1);
        Assert.Contains(sim.Events.Published, e => e is TradeItemCancelled t && t.DealId == deal.Id && t.ItemId == 1 && t.Player == 0);

        // Deal remains active with item 2 (gold per turn)
        var updatedDeal = Service(sim).Deals(sim).First(d => d.Id == deal.Id);
        Assert.Equal(DiplomaticDealStatus.Active, updatedDeal.Status);
        Assert.Single(updatedDeal.Items);
        Assert.Equal(2, updatedDeal.Items[0].Id);
        Assert.Equal(0, Service(sim).ResourceBalance(sim, 1, "diplomacy_probe:grain"));

        // Cancel item 2 (last ongoing item) -> completes the deal
        Apply(sim, new CancelTradeItemCommand { Player = 1, Deal = deal.Id, ItemId = 2 });
        var finishedDeal = Service(sim).Deals(sim).First(d => d.Id == deal.Id);
        Assert.Equal(DiplomaticDealStatus.Completed, finishedDeal.Status);
        Assert.Empty(finishedDeal.Items);
    }

    [Fact]
    public void Expired_finished_deals_are_pruned_while_active_proposed_and_recent_deals_stay()
    {
        var sim = Scenario(); Meet(sim);
        sim.TeamOf(0).Techs.Add("research:currency");
        sim.State.PlayerById(0).Treasury = 1000;
        var service = Service(sim);
        // Completed deal, cancelled deal, active deal, and proposed deal all created on turn 1.
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.Gold, Amount: 5)] });
        int completedId = service.Deals(sim).Last().Id;
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = completedId });

        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.Gold, Amount: 5)] });
        int cancelledId = service.Deals(sim).Last().Id;
        Apply(sim, new CancelDealCommand { Player = 1, Deal = cancelledId });

        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.GoldPerTurn, Amount: 1)] });
        int activeId = service.Deals(sim).Last().Id;
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = activeId });

        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.Gold, Amount: 5)] });
        int proposedId = service.Deals(sim).Last().Id;

        Assert.Single(service.ActiveDeals(sim), d => d.Id == activeId);
        Assert.Single(service.ProposedDeals(sim, 1), d => d.Id == proposedId);

        // Within the retention window, finished deals remain visible.
        sim.State.Turn += 20;
        sim.AdvanceTurn();
        Assert.Contains(service.Deals(sim), d => d.Id == completedId);
        Assert.Contains(service.Deals(sim), d => d.Id == cancelledId);

        // Add a recent cancelled deal, then advance past the retention window for the turn-1 deals.
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.Gold, Amount: 5)] });
        int recentCancelledId = service.Deals(sim).Last().Id;
        Apply(sim, new CancelDealCommand { Player = 1, Deal = recentCancelledId });

        sim.State.Turn += 10;
        sim.AdvanceTurn();

        var remaining = service.Deals(sim);
        Assert.DoesNotContain(remaining, d => d.Id == completedId);
        Assert.DoesNotContain(remaining, d => d.Id == cancelledId);
        Assert.Contains(remaining, d => d.Id == activeId && d.Status == DiplomaticDealStatus.Active);
        Assert.Contains(remaining, d => d.Id == proposedId && d.Status == DiplomaticDealStatus.Proposed);
        Assert.Contains(remaining, d => d.Id == recentCancelledId && d.Status == DiplomaticDealStatus.Cancelled);
    }

    [Fact]
    public void Attitude_tier_matches_full_attitude_result()
    {
        var sim = Scenario();
        var service = Service(sim);
        foreach (var from in sim.State.Players)
            foreach (var toward in sim.State.Players)
                if (from.Id != toward.Id)
                    Assert.Equal(service.GetAttitude(sim, from.Id, toward.Id).Tier, service.GetAttitudeTier(sim, from.Id, toward.Id));
    }
    /// <summary>Five gold per player, run after the Gold phase so settlement sees income earned during the turn.</summary>
    private sealed class IncomeProbe : IPlayerTurnSystem
    {
        public string Id => "diplomacy_probe:income";
        public int Order => TurnPhase.Gold + 1;
        public void Run(Simulation sim, int player) => sim.State.PlayerById(player).Treasury += 5;
    }
    /// <summary>The base game with no technology that unlocks trading or agreements, and the no-technology-trading option
    /// defaulting as asked.</summary>
    private sealed class CustomTradingContent(ContentDb baseContent, bool disabled) : IMod
    {
        public void Register(IModContext context)
        {
            foreach (var tech in baseContent.Get<S.TechDef>().All.Where(t => t.GoldTrading || t.TechTrading || t.OpenBordersTrading || t.DefensivePactTrading))
                context.Content<S.TechDef>().Override(new()
                {
                    Id = tech.Id, Name = tech.Name, Requirements = tech.Requirements, Era = tech.Era,
                    Cost = tech.Cost, GridX = tech.GridX, GridY = tech.GridY,
                    DomainExtraMoves = tech.DomainExtraMoves, FirstFreeUnit = tech.FirstFreeUnit,
                    Flavors = tech.Flavors, TradeTerrains = tech.TradeTerrains,
                    UnitClassStrengthChanges = tech.UnitClassStrengthChanges,
                    BridgeBuilding = tech.BridgeBuilding, CanPassPeaks = tech.CanPassPeaks,
                    Disable = tech.Disable, ExtraWaterSeeFrom = tech.ExtraWaterSeeFrom,
                    GoodyTech = tech.GoodyTech, IgnoreIrrigation = tech.IgnoreIrrigation,
                    Irrigation = tech.Irrigation, Repeat = tech.Repeat, RiverTrade = tech.RiverTrade,
                    Trade = tech.Trade, WaterWork = tech.WaterWork, AiWeight = tech.AiWeight,
                    AdvancedStartCost = tech.AdvancedStartCost,
                    AdvancedStartCostIncrease = tech.AdvancedStartCostIncrease,
                    FeatureProductionModifier = tech.FeatureProductionModifier,
                    FirstFreeTechs = tech.FirstFreeTechs, Happiness = tech.Happiness,
                    Health = tech.Health, WorkerSpeedModifier = tech.WorkerSpeedModifier,
                    GoldTrading = false, TechTrading = false,
                    OpenBordersTrading = false, DefensivePactTrading = false,
                });
            var option = baseContent.Get<S.GameOptionDef>("foundation:gameoption_no_tech_trading");
            context.Content<S.GameOptionDef>().Override(new()
            {
                Id = option.Id, Name = option.Name, Visible = option.Visible, Default = disabled,
            });
        }
    }
    private sealed class Probe(S.CivicDef civic, S.RuleConstantsDef constants) : IMod
    {
        public void Register(IModContext context)
        {
            context.Content<S.RuleConstantsDef>().Override(new() { Id = constants.Id, Values = constants.Values, Raw = constants.Raw.SetItem("MAX_TRADE_ROUTES", "1").SetItem("INITIAL_TRADE_ROUTES", "1") });
            context.Content<S.BonusDef>().Register(new() { Id = "diplomacy_probe:grain" });
            context.Content<S.BuildingDef>().Register(new() { Id = "diplomacy_probe:granary", DefaultBuilding = "diplomacy_probe:granary", BonusType = Grain });
            context.TurnSystems.Register(new IncomeProbe());
            context.Content<S.LeaderDef>().Register(new() { Id = "diplomacy_probe:leader_a", BaseAttitude = 1, BasePeaceWeight = 3, WarmongerRespect = 2, FavoriteCivic = civic.Id, FavoriteCivicAttitudeChange = 2, FavoriteCivicAttitudeDivisor = 2, FavoriteCivicAttitudeChangeLimit = 2, CloseBordersAttitudeChange = -2, AtPeaceAttitudeDivisor = 2, AtPeaceAttitudeChangeLimit = 2,
                MemoryAttitudePercents = Weights.SetItem("inquisition", -100),
                MemoryDecays = ImmutableDictionary<string, int>.Empty.Add("inquisition", 1) });
            context.Content<Ariel.Mods.Religion.LeaderReligionDef>().Register(new() { Id = "diplomacy_probe:leader_a_faith", Target = "diplomacy_probe:leader_a",
                SameReligionAttitudeChange = 2, SameReligionAttitudeDivisor = 2, SameReligionAttitudeChangeLimit = 3, DifferentReligionAttitudeChange = -3 });
            context.Content<S.LeaderDef>().Register(new() { Id = "diplomacy_probe:leader_b", BasePeaceWeight = 5, WarmongerRespect = 1, MemoryAttitudePercents = Weights });
        }
    }
}
