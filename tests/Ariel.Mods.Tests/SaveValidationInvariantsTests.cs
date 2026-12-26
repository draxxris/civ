using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Mods.Events;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class SaveValidationInvariantsTests(LoadedMods mods) : IClassFixture<LoadedMods>
{
    private static readonly Lazy<ContentDb> EventsContent = new(() =>
        ModLoader.Build(new LoadedMods().Sources.Append(
            ModLoader.FromDirectory(Path.Combine(AppContext.BaseDirectory, "optional-mods", "Events")))));

    private Simulation BaseScenario(ContentDb? content = null)
    {
        var sim = GameFactory.Scenario(content ?? mods.Content);
        sim.State.AddCity(new City { Owner = 0, Name = "Capital", Position = new Hex(0, 0) });
        sim.State.AddUnit(new Unit { Owner = 0, Type = "military:warrior", Position = new Hex(1, 0) });
        return sim;
    }

    // CA12: SaveGame.Load invokes Ruleset.Validate even with force: true
    [Fact]
    public void SaveGame_Load_validates_city_unit_player_and_team_content_ids_even_when_forced()
    {
        void AssertRejected(Action<Simulation> corrupt)
        {
            var sim = BaseScenario();
            corrupt(sim);
            string json = SaveGame.Save(sim);
            Assert.Throws<InvalidDataException>(() => SaveGame.Load(sim.Content, json, force: true));
        }

        AssertRejected(s => s.State.Cities[0].Buildings.Add("nonexistent:building"));
        AssertRejected(s => s.State.Cities[0].Specialists["nonexistent:specialist"] = 1);
        AssertRejected(s => s.State.Units[0].Promotions.Add("nonexistent:promotion"));
        AssertRejected(s => s.State.PlayerById(0).Civics["nonexistent:category"] = "government:despotism");
        AssertRejected(s => s.State.PlayerById(0).Civics["government:civicoption_government"] = "nonexistent:civic");
        AssertRejected(s => s.State.TeamOf(0).Techs.Add("nonexistent:tech"));
        AssertRejected(s => s.State.TeamOf(0).Researching = "nonexistent:tech");
    }

    // CA12 & CA17: Post-load extension-state validation and watermark reconciliation
    [Fact]
    public void SaveGame_Load_validates_and_reconciles_diplomacy_timer_and_event_state()
    {
        // DiplomacyState: nonexistent team rejected, stale NextDealId reconciled
        var badAgreement = BaseScenario();
        var dipBad = new DiplomacyState();
        dipBad.Agreements[new TeamPair(0, 999)] = new TeamAgreement { OpenBordersStarted = 1 };
        badAgreement.State.Extensions.Set(badAgreement.Content, dipBad);
        Assert.Throws<InvalidDataException>(() => SaveGame.Load(badAgreement.Content, SaveGame.Save(badAgreement), force: true));

        var badHistory = BaseScenario();
        var dipBadHist = new DiplomacyState();
        dipBadHist.Histories[new PlayerDirection(0, 999)] = new AttitudeHistory { FavoriteCivicTurns = 3 };
        badHistory.State.Extensions.Set(badHistory.Content, dipBadHist);
        Assert.Throws<InvalidDataException>(() => SaveGame.Load(badHistory.Content, SaveGame.Save(badHistory), force: true));

        var staleWatermarks = BaseScenario(EventsContent.Value);
        var dip = new DiplomacyState
        {
            NextDealId = 0,
            Deals = [new DiplomaticDeal { Id = 7, Proposer = 0, Recipient = 1, ProposedTurn = 1, StartedTurn = 1, Status = DiplomaticDealStatus.Active }],
        };
        staleWatermarks.State.Extensions.Set(staleWatermarks.Content, dip);
        var timers = new TimerState
        {
            NextId = 0,
            Timers = [new GameTimer { Id = 12, Kind = "events:option_effect", Holder = TimerHolder.OfPlayer(0), ExpiresTurn = 10 }],
        };
        staleWatermarks.State.Extensions.Set(staleWatermarks.Content, timers);
        var events = new EventState
        {
            NextEventId = -1,
            Pending = [new PendingEvent(9, 0, "events:test", -1, null, 1)],
        };
        staleWatermarks.State.Extensions.Set(staleWatermarks.Content, events);

        var loaded = SaveGame.Load(staleWatermarks.Content, SaveGame.Save(staleWatermarks));
        Assert.Equal(8, loaded.State.Extensions.Get<DiplomacyState>(loaded.Content)!.NextDealId);
        Assert.Equal(13, loaded.State.Extensions.Get<TimerState>(loaded.Content)!.NextId);
        Assert.Equal(10, loaded.State.Extensions.Get<EventState>(loaded.Content)!.NextEventId);

        // Duplicate timer id rejected
        var dupTimer = BaseScenario();
        dupTimer.State.Extensions.Set(dupTimer.Content, new TimerState
        {
            NextId = 5,
            Timers =
            [
                new GameTimer { Id = 2, Kind = "events:option_effect", Holder = TimerHolder.OfPlayer(0), ExpiresTurn = 10 },
                new GameTimer { Id = 2, Kind = "events:option_effect", Holder = TimerHolder.OfPlayer(0), ExpiresTurn = 12 },
            ],
        });
        Assert.Throws<InvalidDataException>(() => SaveGame.Load(dupTimer.Content, SaveGame.Save(dupTimer), force: true));
    }

    // CA43: Rejected MoveCityQueueCommand under VerifyReadEpochs never mutates state
    [Fact]
    public void Rejected_MoveCityQueueCommand_under_VerifyReadEpochs_never_mutates_unnormalized_city()
    {
        var sim = BaseScenario();
        var city = sim.State.Cities[0];
        city.NextOrderId = 1;
        city.ProductionQueue.Add(new ProductionOrder(0, "cities:unit", "military:warrior", 0));
        sim.VerifyReadEpochs = true;

        ulong before = sim.ComputeHash();
        bool ok = sim.TryApply(new MoveCityQueueCommand
        {
            Player = 0,
            CityId = city.Id,
            OrderId = 999,
            TargetOrderId = 1,
        }, out var error);

        Assert.False(ok);
        Assert.NotNull(error);
        Assert.Equal(before, sim.ComputeHash());
        Assert.Equal(0, city.ProductionQueue[0].Id);
        Assert.Equal(1, city.NextOrderId);
    }
}
