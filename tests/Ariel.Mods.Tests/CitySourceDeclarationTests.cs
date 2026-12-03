using Ariel.Content;
using Ariel.Game;
using Ariel.Mods.GreatPeople;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Every source of a city calculation declares what it never reads (<see cref="IStateReader.UnreadDomains"/>),
/// so that the kernel keeps its lines across the writes it never reads. Conscription reads the city's conscription
/// anger and no other public domain, great people and revolution read none, and trade routes, which weigh the trade
/// lines of every other source, never read who works a city or what it builds. A verified turn in which a city's anger
/// turns and golden age count down holds every kept line to its source's declaration. The content includes the
/// optional Revolution and Scripted Wonders mods.</summary>
public sealed class CitySourceDeclarationTests(P7ModFixture mods) : IClassFixture<P7ModFixture>
{
    // The base game with the optional Revolution and Scripted Wonders mods, so that every city source is loaded.
    private ContentDb Content => mods.Combined;

    private IModifierSource Source(string type) =>
        Content.Services.Get<IModifierSource>().Single(s => s.GetType().Name == type);

    // The public domains a source reads: those it does not declare unread (private domains always count as unread).
    private string[] PublicRead(IModifierSource source)
    {
        var registry = Content.StateDomains;
        ulong unread = registry.UnreadMask(source, Content);
        return CityStateDomains.AllPublic.Where(id => (registry.Mask([id], out _) & unread) == 0).ToArray();
    }

    [Fact]
    public void Every_source_of_a_city_calculation_declares_what_it_never_reads()
    {
        var undeclared = Content.Services.Get<IModifierSource>()
            .Where(s => s.ContributesTo(ModifierScope.City) && s.UnreadDomains(Content) is not { Count: > 0 })
            .Select(s => s.GetType().Name).ToArray();
        Assert.Empty(undeclared);
    }

    [Fact]
    public void Conscription_reads_only_its_anger_turns_and_great_people_and_revolution_read_no_public_domain()
    {
        Assert.Equal([CityStateDomains.ConscriptAnger], PublicRead(Source("CityConscript")));
        Assert.Empty(PublicRead(Source("GreatPeopleEffects")));
        Assert.Empty(PublicRead(Source("RevolutionService")));
    }

    [Fact]
    public void Trade_routes_never_read_who_works_a_city_or_what_it_builds()
    {
        var read = PublicRead(Source("TradeEffects"));
        Assert.DoesNotContain(CityStateDomains.Work, read);
        Assert.DoesNotContain(CityStateDomains.Queue, read);
        Assert.DoesNotContain(CityStateDomains.Production, read);
        // City sizes set route profits.
        Assert.Contains(CityStateDomains.Growth, read);
    }

    [Fact]
    public void A_verified_turn_with_anger_and_a_golden_age_counting_down_keeps_only_honest_lines()
    {
        (Simulation Sim, City Angry) Game()
        {
            var sim = GameFactory.Scenario(Content);
            var angry = new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(new(39)), Population = 4 };
            var calm = new City { Id = sim.State.NextCityId++, Owner = 0, Position = sim.State.Grid.HexOf(new(44)), Population = 3 };
            sim.State.AddCity(angry);
            sim.State.AddCity(calm);
            angry.Extensions.Set(sim.Content, new CityRuleState { ConscriptAngerTurns = 3 });
            angry.Extensions.Set(sim.Content, new EconomyCityState { HurryAngerTurns = 2 });
            calm.Extensions.Set(sim.Content, new CityRuleState());
            calm.Extensions.Set(sim.Content, new GreatPeopleCityState { SettledSpecialists = { ["foundation:specialist_great_engineer"] = 1 } });
            sim.State.PlayerById(0).Extensions.Set(sim.Content, new GreatPeoplePlayerState { GoldenAgeTurns = 2 });
            return (sim, angry);
        }
        var (verified, angry) = Game();
        verified.VerifyWrites = true;
        var plain = Game().Sim;
        for (int turn = 0; turn < 4; turn++)
        {
            verified.AdvanceTurn(); plain.AdvanceTurn(); // Verification throws on a stale kept line or an undeclared write.
            Assert.Equal(plain.ComputeHash(), verified.ComputeHash());
        }
        Assert.Equal(0, angry.Extensions.Get<CityRuleState>(verified.Content)!.ConscriptAngerTurns);
        Assert.Equal(0, angry.Extensions.Get<EconomyCityState>(verified.Content)!.HurryAngerTurns);
        Assert.Equal(0, verified.State.PlayerById(0).Extensions.Get<GreatPeoplePlayerState>(verified.Content)!.GoldenAgeTurns);
    }
}
