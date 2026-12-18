using Ariel.Content;

namespace Ariel.Game;

public sealed record CityCommerceResult(CommerceVector Hundredths, Ledger Ledger);
public sealed record PlayerEconomyResult(CommerceVector CommerceHundredths, long Income, long Expenses, long NetGold, Ledger Ledger);
public interface IPlayerEconomyService
{
    CommerceVector Rates(Simulation sim, int player);
    string? ValidateRates(Simulation sim, int player, CommerceVector rates);
    void SetRates(Simulation sim, int player, CommerceVector rates);
    CityCommerceResult CalculateCity(Simulation sim, int city);
    PlayerEconomyResult Calculate(Simulation sim, int player);
    /// <summary>The player's output of one commerce type this turn, in hundredths: what settlement recorded once the
    /// player settled this turn, else the current calculation. A feature mod reads its own type's output here.</summary>
    long CommerceHundredths(Simulation sim, int player, CommerceType type);
    /// <summary>The player's economy as it stands, with the commerce rates left open: everything the rates do not
    /// change is read once. Read-only; valid until the state changes.</summary>
    IEconomyForecast Forecast(Simulation sim, int player);
}
/// <summary>A player's economy at fixed state for hypothetical commerce rates (<see cref="IPlayerEconomyService.Forecast"/>).</summary>
public interface IEconomyForecast
{
    /// <summary>The net gold <see cref="IPlayerEconomyService.Calculate"/> would report with these rates set, without
    /// setting them. The rates need not be legal.</summary>
    long NetGold(CommerceVector rates);
}
/// <summary>A recurring cost a feature charges a player each turn beside Economy's own (city maintenance, civics,
/// units, supply). Economy adds every source's gold to the expenses before inflation, so settlement, the forecast, the
/// AI's affordability checks and the client total all include it.</summary>
public interface IRecurringCost
{
    /// <summary>The gold per turn this source charges the player now, before inflation, never negative. Add ledger
    /// lines under the source's own id for the breakdown. Read-only, RNG-free and cheap: planners ask it often.</summary>
    long Gold(Simulation sim, int player, List<LedgerLine> lines);
}
/// <summary>A way for a feature to cut a player's recurring costs when the treasury runs dry, before Economy disbands
/// units for the deficit. Economy asks every source, in registration order, on each turn the player ends in debt.</summary>
public interface IDeficitRelief
{
    /// <summary>Shed some of the player's recurring costs. <paramref name="strikeTurns"/> counts the turns in debt in a
    /// row, this one included. Returns whether anything changed; Economy then disbands units only while net gold stays
    /// negative. Runs in the turn's reconcile phase, which declares no write domains.</summary>
    bool Relieve(Simulation sim, int player, int strikeTurns);
}
/// <summary>The recurring cost one worker build would add on a plot, so a player or planner sees the price before
/// building. A feature that charges for what workers build (<see cref="IRecurringCost"/>) answers for its own charge;
/// the total is the sum over every source.</summary>
public interface IBuildUpkeep
{
    /// <summary>The gold per turn the build would add to the player's costs once made on the tile, in hundredths (a
    /// charge per plot is often a fraction of a gold), before inflation; zero when the source charges nothing for it,
    /// negative when it removes a charge. Read-only and RNG-free; the AI
    /// worker planner asks it from several threads at once.</summary>
    long PerTurnHundredths(Simulation sim, int player, TileId tile, string build);
}
/// <summary>Infinite queue items. Conversion uses current production, never stored overflow.</summary>
public interface ICityProcessService
{
    RequirementResult Validate(Simulation sim, int city, string process);
}
public sealed record HurryResult(long Gold, int Population, long Production, Ledger Ledger);
public interface ICityHurryService
{
    HurryResult Calculate(Simulation sim, int city, string hurry);
    string? Validate(Simulation sim, int player, int city, string hurry);
    void Hurry(Simulation sim, int city, string hurry);
}
/// <summary>The Economy module's state domains (<see cref="StateDomain"/>).</summary>
public static class EconomyStateDomains
{
    /// <summary>A player's gold and settlement: the treasury, and the Economy player state (rates, unpaid gold, the last
    /// settlement, the inflation ratio, hurry and strike counts).</summary>
    public const string Treasury = "economy:treasury";
    /// <summary>A city's hurry anger: the Economy city state.</summary>
    public const string HurryAnger = "economy:hurry_anger";
    /// <summary>Declarations, one list each, so the kernel resolves each once.</summary>
    public static readonly IReadOnlyList<string> TreasuryOnly = [Treasury], HurryAngerOnly = [HurryAnger];
}
/// <summary>A player's economy. Its commerce vectors carry every loaded commerce type: the economy creates the state
/// from <see cref="CommerceRoster.InitialRates"/> and <see cref="CommerceRoster.Zero"/>.</summary>
public sealed class EconomyPlayerState
{
    /// <summary>Slider percent by commerce type.</summary>
    public CommerceVector Rates { get; set; }
    public long AccruedCostRatioTimes10000 { get; set; } = 10000;
    public long UnpaidGold { get; set; }
    public int HurriedCount { get; set; }
    public int StrikeTurns { get; set; }
    public int SettledTurn { get; set; }
    /// <summary>Commerce in hundredths by type at the last settlement (<see cref="SettledTurn"/>).</summary>
    public CommerceVector SettledCommerceHundredths { get; set; }
}
public sealed class EconomyCityState
{
    public int HurryAngerTurns { get; set; }
}
/// <summary>Set the commerce slider: percent by commerce type. A type the rates leave out is set to zero.</summary>
public sealed class SetCommerceRatesCommand : GameCommand
{
    public CommerceVector Rates { get; init; }
    /// <summary>The rates live in the Economy player state, inside the treasury domain.</summary>
    public override IReadOnlyList<string>? WriteDomains => EconomyStateDomains.TreasuryOnly;
    public override string? Validate(Simulation sim) => sim.Rules().Economy.ValidateRates(sim, Player, Rates);
    public override void Apply(Simulation sim) => sim.Rules().Economy.SetRates(sim, Player, Rates);
}
public sealed record ProductionHurried(
    int City, int Player, string Kind, string ContentId, string Hurry, long Gold, int Population, long Production) : DomainEvent;

public sealed class HurryCityCommand : GameCommand
{
    public int CityId { get; init; }
    public string HurryId { get; init; } = "";
    public override string? Validate(Simulation sim) => sim.Rules().Hurry.Validate(sim, Player, CityId, HurryId);
    public override void Apply(Simulation sim) => sim.Rules().Hurry.Hurry(sim, CityId, HurryId);
}
