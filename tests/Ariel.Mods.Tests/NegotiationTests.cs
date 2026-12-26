using Ariel.Ai;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Xunit;
using LeaderDef = Ariel.Content.Schema.LeaderDef;
using TechDef = Ariel.Content.Schema.TechDef;

namespace Ariel.Mods.Tests;

/// <summary>Embargoes, peace treaties, demands, requests and counter-offers: the deal rules and the computer player's
/// answers to them.</summary>
public sealed class NegotiationTests
{
    private static readonly Lazy<ContentDb> Content = new(() => new LoadedMods().Content);

    [Fact]
    public void An_embargo_ends_trade_between_the_giver_and_its_target_and_is_remembered()
    {
        var sim = Scenario();
        Apply(sim, new ProposeDealCommand { Player = 1, Target = 2, Items = [new(1, TradeItemKind.Gold, Amount: 10), new(2, TradeItemKind.Gold, Amount: 5)] });
        int earlier = Diplomacy(sim).Deals(sim).Single().Id;

        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(1, TradeItemKind.Embargo, Against: 2)] });
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = Latest(sim).Id });

        int team1 = sim.TeamOf(1).Id, team2 = sim.TeamOf(2).Id;
        Assert.True(Diplomacy(sim).HasEmbargo(sim, team1, team2));
        Assert.False(sim.Rules().Relations.MayTrade(sim, team1, team2));
        Assert.True(sim.Rules().Relations.MayTrade(sim, sim.TeamOf(0).Id, team2));
        Assert.Equal(DiplomaticDealStatus.Cancelled, Diplomacy(sim).Deals(sim).Single(d => d.Id == earlier).Status);
        Assert.Contains("embargo", Reject(sim, new ProposeDealCommand { Player = 2, Target = 1, Items = [new(2, TradeItemKind.Gold, Amount: 5)] }));
        Assert.Equal(1, Memory(sim, 2, 1, DiplomacyMemories.StoppedTrading));
        Assert.Equal(1, Memory(sim, 2, 0, DiplomacyMemories.HiredTradeEmbargo));
        Assert.Equal(1, Memory(sim, 0, 1, DiplomacyMemories.AcceptedStopTrading));
    }

    [Fact]
    public void An_embargo_names_a_third_team_the_giver_has_met()
    {
        var sim = Scenario();
        Assert.Contains("third team", Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(1, TradeItemKind.Embargo, Against: 0)] }));
        Assert.Contains("only an embargo", Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(1, TradeItemKind.Gold, Amount: 5, Against: 2)] }));
    }

    [Fact]
    public void A_deal_between_enemies_needs_a_peace_treaty_and_the_treaty_ends_the_war()
    {
        var sim = Scenario();
        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        Assert.Contains("at war", Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(1, TradeItemKind.Gold, Amount: 20)] }));
        List<DiplomaticTradeItem> peace = [new(0, TradeItemKind.PeaceTreaty), new(1, TradeItemKind.Gold, Amount: 20)];
        Assert.Contains("too recent", Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = peace }));

        sim.State.Turn += RelationRules.MinimumWarTurns;
        Assert.Contains("after peace", Reject(sim, new ProposeDealCommand { Player = 0, Target = 1,
            Items = [new(0, TradeItemKind.PeaceTreaty), new(0, TradeItemKind.OpenBorders)] }));
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = peace });
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = Latest(sim).Id });
        Assert.DoesNotContain(sim.TeamOf(1).Id, sim.TeamOf(0).Wars);
        Assert.Equal(120, sim.State.PlayerById(0).Treasury);
        Assert.Contains("not at war", Reject(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(0, TradeItemKind.PeaceTreaty)] }));
    }

    [Fact]
    public void Treaties_in_a_deal_bind_both_sides()
    {
        var sim = Scenario();
        foreach (var team in sim.State.Teams) team.Techs.UnionWith(sim.Content.Get<TechDef>().All.Where(t => t.OpenBordersTrading).Select(t => t.Id));
        Apply(sim, new ProposeDealCommand { Player = 1, Target = 0, Items = [new(1, TradeItemKind.OpenBorders)] });
        Apply(sim, new ExecuteDealCommand { Player = 0, Deal = Latest(sim).Id });
        Assert.True(Diplomacy(sim).HasOpenBorders(sim, sim.TeamOf(0).Id, sim.TeamOf(1).Id));
    }

    [Fact]
    public void A_refused_demand_and_a_refused_request_are_remembered()
    {
        var sim = Scenario();
        Assert.Contains("only for what the other side gives", Reject(sim, new ProposeDealCommand { Player = 0, Target = 1,
            Items = [new(0, TradeItemKind.Gold, Amount: 10)], Intent = DealIntent.Demand }));

        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(1, TradeItemKind.Gold, Amount: 30)], Intent = DealIntent.Demand });
        Apply(sim, new CancelDealCommand { Player = 1, Deal = Latest(sim).Id });
        Assert.Equal(1, Memory(sim, 0, 1, DiplomacyMemories.RejectedDemand));
        Assert.Equal(1, Memory(sim, 1, 0, DiplomacyMemories.MadeDemand));

        Apply(sim, new ProposeDealCommand { Player = 2, Target = 1, Items = [new(1, TradeItemKind.Gold, Amount: 30)], Intent = DealIntent.Request });
        Apply(sim, new CancelDealCommand { Player = 1, Deal = Latest(sim).Id });
        Assert.Equal(1, Memory(sim, 2, 1, DiplomacyMemories.RefusedHelp));

        // Withdrawing one's own demand is not a refusal.
        Apply(sim, new ProposeDealCommand { Player = 2, Target = 0, Items = [new(0, TradeItemKind.Gold, Amount: 30)], Intent = DealIntent.Demand });
        Apply(sim, new CancelDealCommand { Player = 2, Deal = Latest(sim).Id });
        Assert.Equal(0, Memory(sim, 2, 0, DiplomacyMemories.RejectedDemand));
    }

    [Fact]
    public void A_demand_given_in_to_is_tribute_not_help()
    {
        var sim = Scenario();
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(1, TradeItemKind.Gold, Amount: 30)], Intent = DealIntent.Demand });
        Apply(sim, new ExecuteDealCommand { Player = 1, Deal = Latest(sim).Id });
        Assert.Equal(1, Memory(sim, 0, 1, DiplomacyMemories.AcceptDemand));
        Assert.Equal(1, Memory(sim, 1, 0, DiplomacyMemories.MadeDemand));
        Assert.Equal(0, Memory(sim, 0, 1, DiplomacyMemories.GiveHelp));
    }

    [Fact]
    public void The_computer_player_gives_in_only_to_a_much_stronger_demander()
    {
        var sim = Scenario();
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(1, TradeItemKind.Gold, Amount: 30)], Intent = DealIntent.Demand });
        Plan(sim, 1);
        Assert.Equal(DiplomaticDealStatus.Cancelled, Latest(sim).Status);

        for (int i = 0; i < 6; i++) AddUnit(sim, 0, "military:swordsman", 4, 4);
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(1, TradeItemKind.Gold, Amount: 30)], Intent = DealIntent.Demand });
        Plan(sim, 1);
        Assert.Equal(DiplomaticDealStatus.Completed, Latest(sim).Status);
        Assert.Equal(130, sim.State.PlayerById(0).Treasury);
    }

    [Fact]
    public void A_short_offer_is_answered_with_a_counter_offer_that_asks_for_more_gold()
    {
        var sim = Scenario();
        sim.State.PlayerById(0).Treasury = 2000;
        var tech = sim.Content.Get<TechDef>().All.Where(t => !t.Disable && !t.Repeat && t.Cost > 0 && !sim.TeamOf(0).Techs.Contains(t.Id))
            .OrderBy(t => t.Cost).ThenBy(t => t.Id, StringComparer.Ordinal).First();
        sim.TeamOf(1).Techs.Add(tech.Id);
        Apply(sim, new ProposeDealCommand { Player = 0, Target = 1, Items = [new(1, TradeItemKind.Technology, tech.Id), new(0, TradeItemKind.Gold, Amount: 10)] });
        int offer = Latest(sim).Id;

        Plan(sim, 1);
        var counter = Latest(sim);
        Assert.Equal(DiplomaticDealStatus.Cancelled, Diplomacy(sim).Deals(sim).Single(d => d.Id == offer).Status);
        Assert.Equal(DiplomaticDealStatus.Proposed, counter.Status);
        Assert.Equal(offer, counter.CounterTo);
        Assert.Equal((1, 0), (counter.Proposer, counter.Recipient));
        Assert.True(counter.Items.Single(i => i.Kind == TradeItemKind.Gold).Amount > 10);
        Assert.Contains(counter.Items, i => i.Kind == TradeItemKind.Technology && i.ContentId == tech.Id);

        // A counter-offer refused by its recipient is not countered again.
        Apply(sim, new CancelDealCommand { Player = 0, Deal = counter.Id });
        Assert.Equal(counter.Id, Latest(sim).Id);
    }

    [Fact]
    public void A_winning_computer_player_offers_peace_for_tribute_and_a_losing_one_pays_it()
    {
        var sim = Scenario();
        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        sim.State.Turn += RelationRules.MinimumWarTurns;
        SetWarScore(sim, sim.TeamOf(0).Id, sim.TeamOf(1).Id, 300);
        for (int i = 0; i < 6; i++) AddUnit(sim, 0, "military:swordsman", 4, 4);
        // Reviews fall on turns where turn plus player is a multiple of the interval.
        while ((sim.State.Turn + 0) % 5 != 0) sim.State.Turn++;

        Plan(sim, 0);
        var offer = Diplomacy(sim).Deals(sim).Single(d => d.Proposer == 0 && d.Recipient == 1);
        Assert.Contains(offer.Items, i => i.Kind == TradeItemKind.PeaceTreaty);
        Assert.Contains(offer.Items, i => i.FromPlayer == 1 && i.Kind is TradeItemKind.Gold or TradeItemKind.Technology);

        Plan(sim, 1);
        Assert.Equal(DiplomaticDealStatus.Completed, Diplomacy(sim).Deals(sim).Single(d => d.Id == offer.Id).Status);
        Assert.DoesNotContain(sim.TeamOf(1).Id, sim.TeamOf(0).Wars);
    }

    [Fact]
    public void Leader_thresholds_refuse_at_or_below_the_named_attitude()
    {
        var cautiousLeader = Content.Value.Get<LeaderDef>().All
            .First(l => string.Equals(l.OpenBordersRefuseAttitudeThreshold, "cautious", StringComparison.OrdinalIgnoreCase));

        DiplomaticDealStatus OfferOpenBorders(Disposition targetTier)
        {
            var sim = Scenario(leader1: cautiousLeader.Id);
            foreach (var team in sim.State.Teams)
                foreach (var tech in sim.Content.Get<TechDef>().All.Where(t => t.OpenBordersTrading)) team.Techs.Add(tech.Id);
            var relations = sim.Rules().Relations;
            for (int step = 0; step < 30 && relations.DispositionToward(sim, 1, 0) != targetTier; step++)
            {
                string memory = relations.DispositionToward(sim, 1, 0) > targetTier
                    ? DiplomacyMemories.MadeDemand
                    : DiplomacyMemories.GiveHelp;
                relations.Remember(sim, 1, 0, memory);
            }
            Assert.Equal(targetTier, relations.DispositionToward(sim, 1, 0));
            Apply(sim, new ProposeDealCommand
            {
                Player = 0,
                Target = 1,
                Items = [new(0, TradeItemKind.OpenBorders), new(0, TradeItemKind.Gold, Amount: 50)],
            });
            Plan(sim, 1);
            return Latest(sim).Status;
        }

        Assert.Equal(DiplomaticDealStatus.Cancelled, OfferOpenBorders(Disposition.Annoyed));
        Assert.Equal(DiplomaticDealStatus.Cancelled, OfferOpenBorders(Disposition.Cautious));
        Assert.Equal(DiplomaticDealStatus.Completed, OfferOpenBorders(Disposition.Pleased));
        Assert.False(DiplomacyPlanner.AtOrBelow(Disposition.Furious, "none"));
        Assert.False(DiplomacyPlanner.AtOrBelow(Disposition.Furious, ""));
    }

    private static IDiplomacyService Diplomacy(Simulation sim) => sim.Rules().Diplomacy;
    private static DiplomaticDeal Latest(Simulation sim) => Diplomacy(sim).Deals(sim).OrderBy(d => d.Id).Last();
    private static int Memory(Simulation sim, int from, int toward, string kind) =>
        sim.Rules().Relations.Memories(sim, from, toward).GetValueOrDefault(kind);

    private static void Apply(Simulation sim, GameCommand command) => Assert.True(sim.TryApply(command, out var error), error);
    private static string Reject(Simulation sim, GameCommand command)
    {
        Assert.False(sim.TryApply(command, out var error));
        return error!;
    }

    private static void Plan(Simulation sim, int player) =>
        new DiplomacyPlanner(new AiContext(sim, player)).Plan();

    private static void SetWarScore(Simulation sim, int team, int enemy, int score)
    {
        foreach (var (a, b, points) in new[] { (team, enemy, score), (enemy, team, -score) })
        {
            var state = new AiTeamState();
            state.WarScore[b] = points;
            sim.State.TeamById(a).Extensions.Set(sim.Content, state);
        }
    }

    /// <summary>Three civilizations without leaders (so no personality thresholds) that have met, with gold, technology
    /// and agreement trading unlocked and a city each.</summary>
    private static Simulation Scenario(string? leader1 = null)
    {
        var sim = Simulation.CreateScenario(Content.Value, GameFactory.Settings(71, "peoples:leader_gjergj_kastrioti", leader1 ?? "peoples:leader_julius_caesar", "peoples:leader_bismarck"), new(24, 10, true),
            Enumerable.Range(0, 240).Select(_ => new Plot { Terrain = "world:grass" }).ToArray(), game =>
            {
                foreach (var plot in game.State.Plots) foreach (var team in game.State.Teams) plot.Revealed.Add(team.Id);
            });
        if (leader1 is null) GameFactory.NeutralPolitics(sim);
        foreach (var player in sim.State.Players) player.Treasury = 100;
        foreach (var team in sim.State.Teams)
            foreach (var tech in sim.Content.Get<TechDef>().All.Where(t => t.GoldTrading || t.TechTrading)) team.Techs.Add(tech.Id);
        AddCity(sim, 0, 4, 4);
        AddCity(sim, 1, 9, 4);
        AddCity(sim, 2, 13, 4);
        foreach (var (a, b) in new[] { (0, 1), (0, 2), (1, 2) })
            sim.Rules().Relations.EstablishContact(sim, sim.TeamOf(a).Id, sim.TeamOf(b).Id);
        return sim;
    }

    private static void AddCity(Simulation sim, int owner, int column, int row)
    {
        var city = new City { Id = sim.State.NextCityId++, Owner = owner, Position = HexGrid.FromOffset(column, row), Population = 3 };
        sim.State.AddCity(city);
        sim.State.PlotAt(city.Position).Owner = owner;
    }

    private static void AddUnit(Simulation sim, int owner, string type, int column, int row)
    {
        var unit = new Unit { Id = sim.State.NextUnitId++, Owner = owner, Type = type, Position = HexGrid.FromOffset(column, row) };
        sim.State.AddUnit(unit);
        sim.Rules().Units.Initialize(sim, unit.Id);
    }
}
