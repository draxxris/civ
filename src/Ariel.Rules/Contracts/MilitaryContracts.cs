using System.Text.Json;
using System.Text.Json.Serialization;
using Ariel.Content;

namespace Ariel.Game;

/// <summary>Movement points are integer sub-moves, scaled by RuleConstants.MoveDenominator.</summary>
public interface IMovementService
{
    string? CanEnter(Simulation sim, int unit, TileId from, TileId to, bool attack = false);
    /// <summary>The plots next to <paramref name="from"/> that <see cref="CanEnter"/> lets the unit enter, in
    /// <see cref="HexGrid.Neighbors(TileId)"/> order. One question for every neighbour, so an implementation can work out
    /// the unit's own inputs (its ledger) once instead of once a neighbour.</summary>
    IReadOnlyList<TileId> EnterableNeighbors(Simulation sim, int unit, TileId from, bool attack = false)
    {
        var enterable = new List<TileId>(6);
        foreach (var to in sim.State.Grid.Neighbors(from))
            if (CanEnter(sim, unit, from, to, attack) is null) enterable.Add(to);
        return enterable;
    }
    int StepCost(Simulation sim, int unit, TileId from, TileId to);
    string? ValidatePath(Simulation sim, int player, int unit, IReadOnlyList<TileId> path);
    string? ValidatePath(Simulation sim, int player, int unit, IReadOnlyList<Hex> path);
    /// <summary>Traverse until moves run out or combat interrupts. Path excludes the starting plot.</summary>
    void Move(Simulation sim, int unit, IReadOnlyList<TileId> path);
    /// <summary>Traverse until moves run out or combat interrupts. Path excludes the starting plot.</summary>
    void Move(Simulation sim, int unit, IReadOnlyList<Hex> path);
}
/// <summary>
/// A route excluding the starting tile. StepTurns aligns with Steps: 1 means this turn, 2 means next turn.
/// Arrival estimates use current moves and a full allowance on later turns, with unchanged movement rules.
/// An attack's final arrival assumes success; combat and subsequent world changes can interrupt the route.
/// </summary>
public sealed record UnitPath(IReadOnlyList<Hex> Steps, long Cost, IReadOnlyList<int> StepTurns)
{
    public int Turns => StepTurns.Count == 0 ? 1 : StepTurns[^1];
}
/// <summary>Deterministic minimum-cost paths. Queries use no RNG and do not mutate state.</summary>
public interface IPathfindingService
{
    UnitPath? FindPath(Simulation sim, int unit, Hex destination, bool attack = false);
    /// <summary>The same search. When a move that does not attack searches and finds no path, <paramref name="reach"/>
    /// is every tile the unit can reach by such moves, so until the state changes no destination outside it has a path
    /// either; otherwise, when the goal is refused without a search (another landmass, a plot the unit may not enter)
    /// or the service cannot tell, it is null.</summary>
    UnitPath? FindPath(Simulation sim, int unit, Hex destination, bool attack, out IReadOnlySet<TileId>? reach)
    {
        reach = null;
        return FindPath(sim, unit, destination, attack);
    }
    /// <summary>The path <see cref="FindPath(Simulation, int, Hex, bool)"/> finds for a move that does not attack, when
    /// its cost is at most <paramref name="maxCost"/>; null when it costs more or there is none. A caller that only
    /// wants a path cheaper than one it already holds (the nearest of several units) lets the search stop there instead
    /// of flooding the map.</summary>
    UnitPath? FindPathWithin(Simulation sim, int unit, Hex destination, long maxCost) =>
        FindPath(sim, unit, destination) is { } path && path.Cost <= maxCost ? path : null;
}
public sealed record CombatStrength(int Maximum, int Current, int Firepower, Ledger Ledger);
/// <summary>Odds are millionths. Success includes reaching the combat damage limit, not withdrawal.</summary>
public sealed record CombatPreview(int Attacker, int Defender, CombatStrength AttackStrength, CombatStrength DefenseStrength,
    int DefenderRoundOdds, int DieSides, int DamageToAttacker, int DamageToDefender, int SuccessOdds,
    int WithdrawalOdds, int AttackerFirstStrikes, int AttackerChanceFirstStrikes, int DefenderFirstStrikes,
    int DefenderChanceFirstStrikes, int WithdrawalPercent, int CombatLimit);
public enum CombatOutcome { AttackerWon, DefenderWon, Withdrawn, LimitedDamage, DefenderWithdrawn }
public sealed record CombatRound(int Number, int AttackerHealth, int DefenderHealth, bool FirstStrike);
public sealed record CollateralHit(int Unit, int Damage);
/// <summary>One fight. Unit fields are captured as it resolves, so they stay true after a loser is removed or a winner moves.</summary>
public sealed record CombatReport(int Turn, int Attacker, int Defender, CombatOutcome Outcome,
    IReadOnlyList<CombatRound> Rounds, IReadOnlyList<CollateralHit> Collateral,
    string AttackerType = "", int AttackerOwner = -1, Hex AttackerHex = default,
    string DefenderType = "", int DefenderOwner = -1, Hex DefenderHex = default, bool LoserDied = false, IReadOnlyList<CollateralHit>? Flanking = null,
    int Id = 0);
public interface ICombatService
{
    int? BestDefender(Simulation sim, int attacker, Hex target);
    CombatPreview Preview(Simulation sim, int attacker, int defender);
    CombatReport Resolve(Simulation sim, int attacker, int defender);
    /// <summary>A city's defence bonus as it stands, after the damage its defences have taken. Zero or less means
    /// there is nothing left to knock down.</summary>
    int CityDefense(Simulation sim, int city);
    /// <summary>The percentage of bombardment a city's working buildings absorb.</summary>
    int BombardResistance(Simulation sim, int city);
    /// <summary>Knock a city's defences down by <paramref name="reduction"/> defence points on behalf of a unit, mark
    /// the city bombarded this turn so it does not recover, and publish <see cref="CityBombarded"/>. Returns the
    /// reduction applied.</summary>
    int DamageCityDefense(Simulation sim, int unit, int city, int reduction);
    /// <summary>Apply an attacker's collateral damage to the units stacked with a defender, and return the hits.
    /// Consumes random numbers.</summary>
    IReadOnlyList<CollateralHit> Collateral(Simulation sim, int attacker, int defender);
    /// <summary>Close a strike that was not a fight between two units, after its damage is applied: remove a
    /// defender it killed, add the report to the combat history, publish <see cref="CombatResolved"/> when a unit was
    /// hit, and refresh sight. A null defender is fire that only reached a city.</summary>
    CombatReport RecordStrike(Simulation sim, int attacker, int? defender, Hex target, IReadOnlyList<CollateralHit> collateral);
    IReadOnlyList<CombatReport> History(Simulation sim);
    /// <summary>Whether <paramref name="defender"/> could defend against <paramref name="attacker"/>: a visible, living
    /// enemy that fights, is not an aircraft, and is not cargo at sea.</summary>
    bool CanDefend(Simulation sim, int attacker, int defender);
    /// <summary>The percentage a city's working buildings add to (or take from) air strikes on units inside it.</summary>
    int AirStrikeModifier(Simulation sim, int city);
    /// <summary>Award <paramref name="amount"/> experience to <paramref name="winner"/> for a fight against
    /// <paramref name="opponent"/> at <paramref name="plot"/>, within the caps for barbarian and animal opponents, as
    /// a fight the combat service resolved would.</summary>
    void AwardExperience(Simulation sim, int winner, int opponent, Hex plot, int amount);
}
/// <summary>The state a plain unit move writes, as state domains (<see cref="Content.StateDomain"/>), so that city,
/// player and team ledgers kept across writes survive moves (<see cref="MoveUnitPathCommand.WriteDomains"/>).</summary>
public static class UnitStateDomains
{
    /// <summary>What units are and where they stand, how far they may still move and how healthy they are: every unit's
    /// type, position, moves left, hit points, experience, promotions and Military unit state (activity, transport,
    /// whether it moved or attacked, level, experience bookkeeping). A reader of a city, player or team calculation
    /// that sees units only through naval blockades (<see cref="INavalBlockadeService"/>) may count this domain as
    /// unread, because every writer that declares it widens its window (<see cref="Simulation.WidenWriteWindow()"/>)
    /// before it changes what a blockade reads of a unit whose activity is <see cref="UnitActivity.Blockade"/>: its
    /// type (whether it is a ship that may blockade), position, activity or transport, or its health falling to zero.
    /// A reader that counts the units in a city does read it.</summary>
    public const string Units = "military:units";
    /// <summary>What each team sees now and remembers of each plot: plots' visible teams and revealed memories, but
    /// not which teams have revealed a plot (<see cref="Revealed"/>).</summary>
    public const string Sight = "world:sight";
    /// <summary>Which teams have revealed each plot. The resource network reads it, so a move that declares
    /// <see cref="Sight"/> widens by this domain only when it reveals a plot for the first time.</summary>
    public const string Revealed = "world:revealed";
    /// <summary>Workers' current build orders.</summary>
    public const string WorkerOrders = "world:worker_orders";
    /// <summary>What a plain move writes: units, sight and worker orders. A move that fights, captures a city or a
    /// unit, opens a goody hut, makes a contact or moves a blockading unit widens to everything first, and one that
    /// reveals a plot widens by <see cref="RevealedOnly"/>.</summary>
    public static readonly IReadOnlyList<string> MoveWrites = [Units, Sight, WorkerOrders];
    /// <summary>What an upgrade writes: the unit (its type, experience, moves, promotions and Military unit state), the
    /// sight it recomputes, the owner's treasury, and the unit list's order (<see cref="KernelStateDomains.UnitOrder"/>),
    /// since the converted unit replaces the old one at the end of the list under the same id. Upgrading a blockading
    /// unit widens to everything first (<see cref="Units"/>), and sight widens as after a move.</summary>
    public static readonly IReadOnlyList<string> UpgradeWrites = [Units, Sight, EconomyStateDomains.Treasury, KernelStateDomains.UnitOrder, WorkerOrders];
    /// <summary>Declarations, one list each, so the kernel resolves each once.</summary>
    public static readonly IReadOnlyList<string> UnitsOnly = [Units], UnitsAndSight = [Units, Sight], UnitsAndWorkerOrders = [Units, WorkerOrders];
    public static readonly IReadOnlyList<string> RevealedOnly = [Revealed];
}

/// <summary>Optional naval rules. Queries use current units and wars, with no saved blockade counters. An
/// implementation reads units only through those whose activity is <see cref="UnitActivity.Blockade"/>: the resource
/// network asks it for every city's connections, and readers of city ledgers count
/// <see cref="UnitStateDomains.Units"/> unread on that promise.</summary>
public interface INavalBlockadeService
{
    bool IsBlockaded(Simulation sim, TileId tile, int team);
    /// <summary>Every tile where <see cref="IsBlockaded"/> is true for the team. Whole-map queries use this once instead of once per tile.</summary>
    IReadOnlySet<TileId> BlockadedTiles(Simulation sim, int team) =>
        sim.State.Grid.Tiles.Where(t => IsBlockaded(sim, t, team)).ToHashSet();
}
public enum UnitActivity { Awake, Fortify, Sleep, Sentry, Intercept, Blockade }
/// <summary>Canonical key for an active aerial reconnaissance sector.</summary>
[JsonConverter(typeof(ReconKeyJsonConverter))]
public readonly record struct ReconKey(int Team, TileId Center) : IComparable<ReconKey>
{
    public int CompareTo(ReconKey other)
    {
        int cmp = Team.CompareTo(other.Team);
        return cmp != 0 ? cmp : Center.Value.CompareTo(other.Center.Value);
    }

    public override string ToString() => $"{Team}:{Center.Value}";

    public static ReconKey Parse(string key)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(key);
        int colon = key.IndexOf(':');
        if (colon <= 0 || colon >= key.Length - 1) throw new FormatException($"Invalid recon key: {key}");
        return new(int.Parse(key.AsSpan(0, colon)), new TileId(int.Parse(key.AsSpan(colon + 1))));
    }
}

public sealed class ReconKeyJsonConverter : JsonConverter<ReconKey>
{
    public override ReconKey Read(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
    {
        if (reader.TokenType == JsonTokenType.String)
        {
            var text = reader.GetString() ?? throw new JsonException("Null recon key");
            try { return ReconKey.Parse(text); }
            catch (FormatException e) { throw new JsonException(e.Message, e); }
        }
        throw new JsonException($"Expected string for ReconKey, got {reader.TokenType}");
    }

    public override void Write(Utf8JsonWriter writer, ReconKey value, JsonSerializerOptions options) =>
        writer.WriteStringValue(value.ToString());

    public override ReconKey ReadAsPropertyName(ref Utf8JsonReader reader, Type typeToConvert, JsonSerializerOptions options)
    {
        var text = reader.GetString() ?? throw new JsonException("Null recon key");
        try { return ReconKey.Parse(text); }
        catch (FormatException e) { throw new JsonException(e.Message, e); }
    }

    public override void WriteAsPropertyName(Utf8JsonWriter writer, ReconKey value, JsonSerializerOptions options) =>
        writer.WritePropertyName(value.ToString());
}

/// <summary>An area a team sees from the air this turn (<see cref="MilitaryGameState.ReconSights"/>); visibility
/// reveals it and the turn clears it.</summary>
public sealed record ReconSight(int Team, TileId Center, int Radius)
{
    [JsonIgnore]
    public ReconKey Key => new(Team, Center);
}
/// <summary>What the base game asks of the feature that flies aircraft (the AirCombat mod), read through
/// <c>GameRules.AirOperations</c>. With no provider, aircraft cannot be trained and no unit can stand on intercept.</summary>
public interface IAirOperations
{
    /// <summary>The percent chance that <paramref name="unit"/>, standing on intercept, stops an air mission in range;
    /// zero when it cannot intercept.</summary>
    int InterceptionProbability(Simulation sim, int unit);
}
public enum UnitAction { Promote, Activity, Pillage, Upgrade, Disband }
public interface IUnitService
{
    int MaximumMoves(Simulation sim, int unit);
    /// <summary>The total a unit's promotions and other modifier sources give it for one military effect, by the
    /// effect's name without the module prefix (for example "bombard_rate").</summary>
    int Effect(Simulation sim, int unit, string effect);
    /// <summary>Use up a unit's attack for the turn at a cost in movement points: it counts as having moved and
    /// attacked, and stops fortifying or sleeping.</summary>
    void SpendAttack(Simulation sim, int unit, int moves);
    int ExperienceNeeded(Simulation sim, int unit);
    /// <summary>Whether the player's unit may take the promotion now: true exactly when <see cref="Validate"/> of
    /// <see cref="UnitAction.Promote"/> returns null, without explaining a refusal, for a caller weighing every
    /// promotion.</summary>
    bool CanPromote(Simulation sim, int player, int unit, string promotion);
    int HealRate(Simulation sim, int unit);
    /// <summary>How the unit stands on its plot (<see cref="UnitCarriage"/>).</summary>
    UnitCarriage Carriage(Simulation sim, int unit);
    int CargoCapacity(Simulation sim, int transport);
    IReadOnlyList<int> CargoUnits(Simulation sim, int transport);
    string? ValidateLoad(Simulation sim, int player, int unit, int transport);
    void Load(Simulation sim, int unit, int transport);
    string? ValidateUnload(Simulation sim, int player, int unit, Hex? destination = null);
    void Unload(Simulation sim, int unit, Hex? destination = null);
    /// <summary>Remove a unit its owner gave up. Its cargo goes ashore where it can stand, on the unit's plot or a
    /// neighbour (a ship beside land, an airship over land); cargo with nowhere to stand is lost with it. Returns every
    /// unit removed, the disbanded unit last.</summary>
    IReadOnlyList<int> Disband(Simulation sim, int unit);
    /// <summary>Remove a unit killed outright, with any cargo aboard. Sight is left for the caller to refresh.</summary>
    void Destroy(Simulation sim, int unit);
    /// <summary>Hand a unit to another player where it stands, with the cargo it carries: same id, type, health,
    /// experience and promotions; its activity and any worker build end. Sight is left for the caller to refresh.</summary>
    void Transfer(Simulation sim, int unit, int player);
    /// <summary>Move every unit of <paramref name="player"/> off a plot as one stack, to a random adjacent plot all of
    /// them could step onto without fighting, boarding or taking a city; with no such plot the stack is lost. Cargo
    /// rides with its carrier. Draws one random number when there is somewhere to go. Returns whether any unit stood
    /// there. Sight is left for the caller to refresh.</summary>
    bool Expel(Simulation sim, Hex plot, int player);
    /// <summary>Why an aircraft cannot be based at <paramref name="target"/>, or null when a friendly land base with room,
    /// or a carrier there that can take it, would hold it.</summary>
    string? ValidateRebase(Simulation sim, int unit, Hex target);
    /// <summary>Move an aircraft, and anything it carries, to a base at <paramref name="target"/>
    /// (<see cref="ValidateRebase"/>). A land base takes precedence over a carrier on the same plot; otherwise it boards
    /// the first carrier there by id.</summary>
    void Rebase(Simulation sim, int unit, Hex target);
    /// <summary>Relocate a unit (for example a spy returning to a friendly city after a mission), clearing any transport
    /// pairing, posture and worker order, spending its remaining moves, and moving any cargo with it.</summary>
    void Extract(Simulation sim, int unit, Hex destination);
    /// <summary>Check every unit's transport/cargo pairing invariants (existence, alive, non-self, non-nested,
    /// co-located, friendly team, compatible domain/category, and transport capacity). Returns any violations.</summary>
    IReadOnlyList<string> ValidateCargoInvariants(Simulation sim);
    long UpgradePrice(Simulation sim, int unit, string target);
    /// <summary>Whether <paramref name="unit"/> might be upgraded to <paramref name="target"/>: false only when the
    /// upgrade's validation must refuse, because the unit has no moves left, the target is no unit that can be trained,
    /// or the target needs a technology the owner's team lacks, so that no city of the owner could train it. True
    /// promises nothing. It reads the content, the unit's moves and the team's technologies, never the treasury, the
    /// cities or any other unit, so a caller weighing many upgrades may ask it before pricing them.</summary>
    bool MayUpgrade(Simulation sim, int unit, string target);
    string? Validate(Simulation sim, int player, int unit, UnitAction action, string argument);
    void Execute(Simulation sim, int unit, UnitAction action, string argument);
    void Initialize(Simulation sim, int unit);
    /// <summary>The one way rules and mods bring a new unit into play. It allocates the id, adds the unit and
    /// initialises it (<see cref="Initialize"/>: free promotions, initial experience and full movement), then runs
    /// <paramref name="prepare"/> for what only the caller knows (a city's local experience, a unit that arrives spent),
    /// refreshes team sight and contacts, and last publishes <see cref="UnitCreated"/>.</summary>
    Unit Create(Simulation sim, int owner, string type, Hex position, Action<Unit>? prepare = null);
}
public sealed record UnitSupportCount(int Total, int Military, int OutsideBorders);
/// <summary>Counts only. Economy owns free allowances and prices.</summary>
public interface IUnitSupportService
{
    UnitSupportCount Count(Simulation sim, int player);
}
/// <summary>Saved unit timers and activity. Earned levels do not count free promotions.</summary>
public sealed class MilitaryUnitState
{
    public int Level { get; set; } = 1;
    public int ExperienceRemainder { get; set; }
    /// <summary>Completed turn boundaries rested while fortified, granting defense bonuses on subsequent turns.</summary>
    public int FortifyTurns { get; set; }
    public bool Moved { get; set; }
    public bool Attacked { get; set; }
    public bool InterceptedThisTurn { get; set; }
    public UnitActivity Activity { get; set; }
    public int CreatedTurn { get; set; }
    public string? AttachedLeaderUnitType { get; set; }
    public int? TransportId { get; set; }

    /// <summary>Transition to <paramref name="activity"/>, clearing any fortification turns when leaving Fortify.</summary>
    public void EnterPosture(UnitActivity activity)
    {
        Activity = activity;
        if (activity != UnitActivity.Fortify) FortifyTurns = 0;
    }

    /// <summary>Advance fortification turns by one, up to <paramref name="maxTurns"/>, when currently fortified.</summary>
    public void AdvanceFortify(int maxTurns)
    {
        if (Activity == UnitActivity.Fortify)
            FortifyTurns = Math.Min(maxTurns, FortifyTurns + 1);
    }

    /// <summary>Board <paramref name="transportId"/>: sets <see cref="TransportId"/>, puts the unit to sleep, and clears fortification.</summary>
    public void Board(int transportId)
    {
        TransportId = transportId;
        Activity = UnitActivity.Sleep;
        FortifyTurns = 0;
    }

    /// <summary>Leave any transport: clears <see cref="TransportId"/>, wakes the unit, and clears fortification.</summary>
    public void Disembark()
    {
        TransportId = null;
        Activity = UnitActivity.Awake;
        FortifyTurns = 0;
    }

    /// <summary>Wake the unit (or keep it asleep if aboard a transport) and clear any ongoing fortification counter.</summary>
    public void BreakActivity()
    {
        Activity = TransportId is not null ? UnitActivity.Sleep : UnitActivity.Awake;
        FortifyTurns = 0;
    }

    /// <summary>Reset per-turn action flags at turn refresh.</summary>
    public void ClearForNewTurn()
    {
        Moved = false;
        Attacked = false;
        InterceptedThisTurn = false;
    }
}
/// <summary>Whether something bars a unit from a plot it could otherwise enter. Any feature registers one as a
/// service (<c>context.RegisterService&lt;IMovementBarrier&gt;(name, barrier)</c>); movement asks every registered
/// barrier (<c>GameRules.MovementBarriers</c>), in registration order, before any unit moves without attacking, and
/// each barrier decides for itself which units it applies to. An attack is never barred. Queries never change state
/// or use the RNG.</summary>
public interface IMovementBarrier
{
    /// <summary>Whether this unit may not enter the target plot.</summary>
    bool Blocks(Simulation sim, int unit, Hex target);
}
/// <summary>How a unit stands on its plot: on terrain its domain allows (<see cref="Native"/>), aboard a transport
/// (<see cref="Cargo"/>), or on its own on a plot its domain forbids, such as a land unit afloat on water
/// (<see cref="Embarked"/>). Derived from the unit's plot and transport, never saved.</summary>
public enum UnitCarriage { Native, Cargo, Embarked }
/// <summary>Lets units travel on their own over plots their domain keeps them off: a land unit that embarks onto water
/// rather than boarding a transport. Any feature registers one as a service
/// (<c>context.RegisterService&lt;IEmbarkRule&gt;(name, rule)</c>); the base game binds them as
/// <c>GameRules.EmbarkRules</c> and, with none, no unit embarks. A transport on the plot always takes precedence over
/// embarking. Queries never change state or use the RNG, and read only the unit, its owner's team and the plot, so
/// movement may keep their answers for one path search.</summary>
public interface IEmbarkRule
{
    /// <summary>Whether this rule may ever let the unit embark as things stand (its owner knows the technology, its
    /// type may embark): a cheap guard the pathfinder asks before searching across water at all.</summary>
    bool CanEmbark(Simulation sim, Unit unit);
    /// <summary>The cost in sub-moves of entering <paramref name="tile"/> embarked, or null when this rule does not let
    /// the unit onto it. <paramref name="fullMoves"/> is the unit's full allowance in sub-moves, so returning it moves
    /// the unit one plot per turn. Several rules that allow a plot charge the least of their costs.</summary>
    int? EntryCost(Simulation sim, Unit unit, TileId tile, int fullMoves);
    /// <summary>A floor under every cost <see cref="EntryCost"/> charges the unit, for an allowance of
    /// <paramref name="fullMoves"/>. A path search bounded by cost (<see cref="IPathfindingService.FindPathWithin"/>)
    /// prunes by the least a step can cost, so it searches without its bound when a rule may charge less than that. The
    /// default promises nothing above a single sub-move. A bounded search that meets a step charged below the floors
    /// throws; one the bound prunes first goes unseen.</summary>
    int LeastEntryCost(Simulation sim, Unit unit, int fullMoves) => 1;
    /// <summary>Whether stepping from an embarked plot onto one its domain allows ends the unit's moves, as landing
    /// from a transport does without the amphibious effect. Ends them when any rule says so.</summary>
    bool LandingEndsMoves(Simulation sim, Unit unit);
    /// <summary>Whether <paramref name="attacker"/> may attack from <paramref name="from"/> into <paramref name="to"/>
    /// when it stands embarked or the target plot is one it could only enter embarked. Allowed only when every rule
    /// allows it.</summary>
    bool MayAttack(Simulation sim, Unit attacker, TileId from, TileId to);
    /// <summary>Whether <paramref name="unit"/>, which stands embarked, has no combat strength there, as a civilian has
    /// none: it never defends, and an enemy that enters its plot destroys it without a fight and without capturing it.
    /// Defenceless when any rule says so.</summary>
    bool Defenceless(Simulation sim, Unit unit);
}
/// <summary>Combat counters of one player. Combat wins against civilizations earn <see cref="GeneralPoints"/>; the
/// feature that turns them into leaders (<see cref="ICombatLeaders"/>) spends them and keeps the other two counts.</summary>
public sealed class MilitaryPlayerState
{
    public int WinsAgainstBarbarians { get; set; }
    public long GeneralPoints { get; set; }
    public int GreatGeneralsCreated { get; set; }
    public int GeneralThresholdModifier { get; set; }
}
/// <summary>Leaders that emerge from the general points a player's combat wins earn, answered by the feature that has
/// such leaders, or null without one (<see cref="GameRules.CombatLeaders"/>). Combat adds the points to
/// <see cref="MilitaryPlayerState.GeneralPoints"/> and asks at once; without an answer the points just accumulate.</summary>
public interface ICombatLeaders
{
    /// <summary>The winner's player has just earned general points: spend every threshold they cover on a leader.
    /// Runs inside combat resolution, so any randomness it draws is part of the fight.</summary>
    void Emerge(Simulation sim, Unit winner);
}
/// <summary>Combat is atomic. Reports survive saving between commands within the turn.</summary>
public sealed class MilitaryGameState
{
    public int NextCombatId { get; set; } = 1;
    public List<CombatReport> Combats { get; set; } = [];
    public SortedDictionary<ReconKey, int> ReconSights { get; set; } = new();

    /// <summary>
    /// Adds or updates an active recon sector for a team, deduplicating by canonical <see cref="ReconKey"/>
    /// and retaining the larger radius.
    /// </summary>
    public bool AddReconSight(ReconSight sight)
    {
        ArgumentNullException.ThrowIfNull(sight);
        var key = sight.Key;
        if (ReconSights.TryGetValue(key, out int existing) && existing >= sight.Radius) return false;
        ReconSights[key] = sight.Radius;
        return true;
    }

    /// <summary>Adds or updates an active recon sector for a team.</summary>
    public bool AddReconSight(int team, TileId center, int radius) =>
        AddReconSight(new ReconSight(team, center, radius));
}
/// <summary>Minimal ownership and razing boundary; Cities owns city state changes.</summary>
public interface ICityCaptureService
{
    void Capture(Simulation sim, int city, int player);
    string? ValidateRaze(Simulation sim, int city, int player);
    void Raze(Simulation sim, int city);
    /// <summary>Why this city cannot break away as a new nation, or null when it can: a nation keeps its capital and
    /// its last city, a free civilization must be left, and a computer player must exist to lead the newcomer.
    /// Changes nothing and draws no random numbers.</summary>
    string? ValidateSecession(Simulation sim, int city);
    /// <summary>The city breaks away from its owner and becomes the capital of a new nation, whose player id is
    /// returned (<see cref="IPeoplesService.AddPlayer"/>). Nothing is fought over: the city keeps its people, food,
    /// buildings (but the old capital building) and culture, and takes the land around it that only it held for its
    /// former owner. The newcomer knows what its former owner's team knew and is led by a computer player. A faction's
    /// units in the city go over to the newcomer; a nation's are put out of the city
    /// (<see cref="IUnitService.Expel"/>); then <see cref="SecessionTerms.Garrison"/> free defenders are created. Publishes <see cref="CitySeceded"/>, not <see cref="CityCaptured"/>. Throws when
    /// <see cref="ValidateSecession"/> refuses. Call it from a global turn step, like any rule that adds a player.</summary>
    int Secede(Simulation sim, int city, SecessionTerms terms);
}
/// <summary>How a city breaks away (<see cref="ICityCaptureService.Secede"/>).</summary>
/// <param name="WarWithFormerOwner">Whether the new nation starts at war with the player it left. Otherwise they start
/// at peace; a former owner that is always at war is at war with it either way.</param>
/// <param name="Garrison">How many defenders the new nation is given in the city, free: the best city defender its
/// civilization can train with the technologies it starts with (the ones its former owner's team knew), the unit
/// new-game setup grants. Zero for none.</param>
public sealed record SecessionTerms(bool WarWithFormerOwner = false, int Garrison = 0);
/// <summary>A city broke away from <paramref name="PreviousOwner"/> and founded the nation <paramref name="Player"/>.</summary>
public sealed record CitySeceded(int City, int PreviousOwner, int Player) : DomainEvent;
public sealed record CityBombarded(int Unit, int City, int DefenseReduction, int TotalDefenseDamage) : DomainEvent;
public sealed record CityCaptured(int City, int PreviousOwner, int Player, int CaptureGold = 0, bool AutoRazed = false) : DomainEvent;
/// <summary>A city was destroyed by its owner <paramref name="Player"/>. <paramref name="CapturedFrom"/> is the player it was
/// last captured from, if any.</summary>
public sealed record CityRazed(int City, int Player, Hex Position, int? CapturedFrom = null) : DomainEvent;
public sealed record PlotPillaged(int Unit, int Player, TileId Plot, string? Improvement, string? ReplacementImprovement, string? Route, int Gold) : DomainEvent;
public sealed record GoodyReceived(int Unit, string Goody) : DomainEvent;

/// <summary>A combat finished; the loser was removed. Report is the fight as it resolved, so presentation can replay it after the turn rolls over.</summary>
public sealed record CombatResolved(int Attacker, int Defender, int Winner, int LoserOwner = -1, CombatReport? Report = null) : DomainEvent;
