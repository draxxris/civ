using System.Collections.Immutable;
using System.Text.Json.Serialization;
using Ariel.Content;
using Ariel.Content.Schema;

namespace Ariel.Game;

/// <summary>Saved civic-change timers. Each boundary consumes one anarchy turn at PlayerEnd.</summary>
public sealed class GovernmentPlayerState
{
    private int _anarchyTurns;
    private int _revolutionTimer;

    public int AnarchyTurns
    {
        get => _anarchyTurns;
        set
        {
            _anarchyTurns = Math.Max(0, value);
            if (_revolutionTimer < _anarchyTurns)
                _revolutionTimer = _anarchyTurns;
        }
    }

    /// <summary>Cooldown before the next civic change. Unrelated to city unrest (<see cref="ICityUnrest"/>).</summary>
    public int RevolutionTimer
    {
        get => _revolutionTimer;
        set => _revolutionTimer = Math.Max(_anarchyTurns, Math.Max(0, value));
    }

    [JsonIgnore]
    public bool IsAnarchy => _anarchyTurns > 0;

    public void StartRevolution(int anarchyTurns, int cooldownTurns)
    {
        _anarchyTurns = Math.Max(0, anarchyTurns);
        _revolutionTimer = Math.Max(_anarchyTurns, Math.Max(0, cooldownTurns));
    }

    public void AdvanceTurn()
    {
        _anarchyTurns = Math.Max(0, _anarchyTurns - 1);
        _revolutionTimer = Math.Max(0, _revolutionTimer - 1);
    }
}

public sealed record CivicSwitchResult(int AnarchyTurns, int CooldownTurns, Ledger Ledger);

/// <summary>One city's output and mood.</summary>
public sealed record CivicCityState(int City, long Food, long FoodSurplus, long Production, long Commerce, int Happy,
    int Unhappy, int Angry, int Healthy, int Unhealthy)
{
    public bool Sick => Unhealthy > Healthy;
}

/// <summary>The budget's recurring costs, and the units each turn's upkeep leaves free.</summary>
public sealed record CivicCosts(long Maintenance, long CivicUpkeep, long UnitUpkeep, long Inflation, long FreeUnits,
    long FreeMilitaryUnits);

/// <summary>A player's budget, output and mood under one set of civics, as the rules compute them.</summary>
/// <param name="CommerceHundredths">The empire's output of each commerce type at the current rates.</param>
/// <param name="NetGoldAtFullRate">Net gold per turn with the gold rate as high as the civics allow: what the empire
/// can afford, where <see cref="NetGold"/> depends on where the sliders happen to stand.</param>
/// <param name="Budget">Economy's own ledger summed by key: income, and every expense line a source reports.</param>
/// <param name="Modifiers">Every player and city modifier total, whatever its key, so an effect no base code names is
/// still seen. Source is "player" or "city" (the latter summed over the cities).</param>
/// <param name="Hurries">The ways of hurrying production these civics allow.</param>
public sealed record CivicSnapshot(CommerceVector CommerceHundredths, long Income, long Expenses, long NetGold,
    long NetGoldAtFullRate, Ledger Budget, Ledger Modifiers, ImmutableArray<CivicCityState> Cities,
    ImmutableArray<string> Hurries, CivicCosts Costs)
{
    public long Food => Cities.Sum(c => c.Food);
    public long FoodSurplus => Cities.Sum(c => c.FoodSurplus);
    public long Production => Cities.Sum(c => c.Production);
    public long Commerce => Cities.Sum(c => c.Commerce);
    public int Happy => Cities.Sum(c => c.Happy);
    public int Unhappy => Cities.Sum(c => c.Unhappy);
    public int Healthy => Cities.Sum(c => c.Healthy);
    public int Unhealthy => Cities.Sum(c => c.Unhealthy);
    public int AngryCitizens => Cities.Sum(c => c.Angry);
    public int AngryCities => Cities.Count(c => c.Angry > 0);
    public int SickCities => Cities.Count(c => c.Sick);
    public int StarvingCities => Cities.Count(c => c.FoodSurplus < 0);
}

/// <summary>What changing civics would do, with the cities as they are and their citizens reassigned as a turn would.
/// </summary>
/// <param name="Before">The civics held now.</param>
/// <param name="Anarchy">The turns of anarchy the change starts, or null when it starts none or was not asked.</param>
/// <param name="After">The proposed civics once any anarchy is over.</param>
public sealed record CivicForecast(CivicSwitchResult Switch, CivicSnapshot Before, CivicSnapshot? Anarchy, CivicSnapshot After);

/// <summary>Answers what civic changes would do for one player at one moment (<see cref="IGovernmentService.Forecaster"/>).
/// It works on its own copy of the game, so asking changes nothing and draws no random numbers. Valid until the game
/// changes. Not for use from several threads at once.</summary>
public interface ICivicForecaster
{
    /// <summary>What changing to these civics would do; an option left out keeps its civic. The change need not be legal
    /// now. Ask without <paramref name="anarchy"/> to skip working out the turns of anarchy, and without
    /// <paramref name="detail"/> to leave the snapshots' ledgers empty, which costs much less.</summary>
    CivicForecast Forecast(IReadOnlyList<string> civics, bool anarchy = true, bool detail = true);
}

public interface IGovernmentService
{
    /// <summary>Why the player may not change to these civics now, or null. Asks every <see cref="ICivicRestrictions"/>
    /// about each civic of the resulting cabinet.</summary>
    string? Validate(Simulation sim, int player, IReadOnlyList<string> civics);
    /// <summary>Whether <see cref="Validate"/> would accept these civics, without explaining a refusal: for a caller
    /// weighing many cabinets (the AI's civic review).</summary>
    bool CanAdopt(Simulation sim, int player, IReadOnlyList<string> civics);
    /// <summary>Why the player may not change any civic now, whatever it would choose (anarchy, the cooldown after a
    /// revolution), or null. <see cref="Validate"/> refuses every change with this reason first.</summary>
    string? ValidateRevolution(Simulation sim, int player);
    CivicSwitchResult Calculate(Simulation sim, int player, IReadOnlyList<string> civics);
    /// <summary>A forecaster for the player's civic changes as the game stands now. Ask one forecaster about several
    /// sets rather than making one for each.</summary>
    ICivicForecaster Forecaster(Simulation sim, int player);
    void Adopt(Simulation sim, int player, IReadOnlyList<string> civics);
    /// <summary>Put the player on these civics at once, without anarchy, a cooldown or any requirement: what a rule
    /// that forces a civic does (a council's resolution). The player's timers are left as they are.</summary>
    void Impose(Simulation sim, int player, IReadOnlyList<string> civics);
}

/// <summary>Limits a mod sets on which civics a player may run, beyond the civics' own requirements: a world council's
/// forced civics. Every registered instance is asked (through <see cref="IGovernmentService.Validate"/>); without one,
/// only requirements, anarchy and the cooldown limit a change. Answers are RNG-free and never change state.</summary>
public interface ICivicRestrictions
{
    /// <summary>Why the player may not run this civic, or null.</summary>
    string? Refuse(Simulation sim, int player, CivicDef civic);
}

/// <summary>Read-only identity and the complete imported AI personality. Queries never consume RNG.</summary>
public interface IPeoplesService
{
    LeaderDef? Leader(Simulation sim, int player);
    IReadOnlyList<TraitDef> Traits(Simulation sim, int player);
    /// <summary>The player a faction plays as, created on first use through <see cref="AddPlayer"/>: on its own team,
    /// named after its civilization. Every caller gets the same player for the rest of the game. Changes state, so
    /// call it from rules, never from a query.</summary>
    int EnsureFaction(Simulation sim, FactionDef faction);
    /// <summary>Add a player to a running game and return its id: the next free player id, on a new team unless
    /// <see cref="NewPlayer.Team"/> names one. A nation starts on the civics a new game would give it and knows its
    /// civilization's starting technologies besides <see cref="NewPlayer.Techs"/>; a faction's player has neither and
    /// never takes a turn. War follows the always-at-war restriction in both directions: a faction that has it is at war
    /// with every other team at once, and every such faction already in the game is at war with the newcomer's team.
    /// Publishes <see cref="PlayerJoined"/>. Call it from a global turn step or an event handler, never from inside a
    /// player's own turn steps or while computer players are deciding, and never from a query.</summary>
    int AddPlayer(Simulation sim, NewPlayer player);
    /// <summary>A civilization and leader for a nation that forms during play, or null when every playable civilization
    /// is already in the game. The first of <paramref name="preferred"/> that is free wins; otherwise one free
    /// civilization is drawn at random, then one of its leaders no player uses. Draws random numbers, so call it from
    /// rules, never from a query.</summary>
    (string Civilization, string Leader)? DrawNation(Simulation sim, IEnumerable<string?> preferred);
}

/// <summary>A player to add to a running game (<see cref="IPeoplesService.AddPlayer"/>).</summary>
/// <param name="Civilization">The civilization it plays as; a civilization with a faction row makes it that faction's player.</param>
/// <param name="Leader">Its leader.</param>
/// <param name="Ai">The computer player that runs it, or null for none (a faction, or a seat a human takes).</param>
/// <param name="Name">Its display name, or null for the civilization's short description.</param>
/// <param name="Team">An existing team to join, or null for a team of its own.</param>
/// <param name="Techs">Technologies its team learns on joining.</param>
/// <param name="Treasury">Its starting gold.</param>
public sealed record NewPlayer(string Civilization, string Leader, string? Ai = null, string? Name = null, int? Team = null,
    IReadOnlyCollection<string>? Techs = null, long Treasury = 0);

/// <summary>A player joined a running game.</summary>
public sealed record PlayerJoined(int Player, int Team) : DomainEvent;

public static class GovernmentStatus
{
    public static bool IsAnarchy(Simulation sim, int player) =>
        sim.State.PlayerById(player).Extensions.TryGet<GovernmentPlayerState>(sim.Content)?.IsAnarchy == true;
    public static bool IsDisorder(Simulation sim, City city) =>
        IsAnarchy(sim, city.Owner)
        || (city.Extensions.TryGet<CityRuleState>(sim.Content) is { } state && (state.Disorder || state.OccupationTurns > 0));
}

/// <summary>One atomic revolution. Omitted civic options retain their current choice.</summary>
public sealed class SetCivicsCommand : GameCommand
{
    public List<string> Civics { get; init; } = [];
    public override string? Validate(Simulation sim) => sim.Rules().Government.Validate(sim, Player, Civics);
    public override void Apply(Simulation sim) => sim.Rules().Government.Adopt(sim, Player, Civics);
}
