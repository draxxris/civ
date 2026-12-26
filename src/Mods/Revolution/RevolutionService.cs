using Ariel.Content;
using Ariel.Game;
using Ariel.Mods.GreatPeople;
using Ariel.Mods.Religion;
using Ariel.Presentation;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Revolution;

internal sealed class RevolutionService : IRevolutionService, IModifierSource
{
    internal static RevolutionRulesDef Rules(Simulation sim) => sim.Content.Get<RevolutionRulesDef>().All.Single();
    internal static RevolutionCityState Read(Simulation sim, City city) => city.Extensions.TryGet<RevolutionCityState>(sim.Content) ?? new();
    internal static RevolutionCityState Edit(Simulation sim, City city)
    {
        var state = city.Extensions.Get<RevolutionCityState>(sim.Content);
        if (state is null) { state = new(); city.Extensions.Set(sim.Content, state); }
        return state;
    }

    public int Unrest(Simulation sim, int city) =>
        sim.State.FindCity(city)?.Extensions.TryGet<RevolutionCityState>(sim.Content)?.InstabilityIndex ?? 0;

    /// <summary>Only a city with a saved record is calmed, even one already at zero.</summary>
    public bool Relieve(Simulation sim, int city, long amount)
    {
        if (sim.State.CityById(city).Extensions.Get<RevolutionCityState>(sim.Content) is not { } state) return false;
        state.InstabilityIndex = (int)Math.Max(0, state.InstabilityIndex - amount);
        return true;
    }

    public CityStabilityDescription DescribeCityStability(Simulation sim, int cityId)
    {
        var city = sim.State.CityById(cityId);
        var state = Read(sim, city);
        var rules = Rules(sim);
        var ledger = InstabilityLedger(sim, city, rules);
        var cooldown = CooldownTimer(sim, city);
        var unrest = UnrestTimer(sim, city);
        var status = state.StabilityStatus(rules.WarningThreshold, rules.MutinyThreshold, rules.RebellionThreshold,
            hasCooldown: cooldown is not null, hasUnrest: unrest is not null);
        return new(cityId, state.InstabilityIndex, status,
            checked((int)ledger.Total("revolution:change")),
            cooldown?.TurnsRemaining(sim.State.Turn) ?? 0,
            unrest?.TurnsRemaining(sim.State.Turn) ?? 0, SuppressionGold(sim, state.InstabilityIndex), ledger)
            { SecessionTurns = RevoltSecession.TurnsLeft(sim, city, state, rules) };
    }

    private static CityStabilityStatus Status(int index, RevolutionRulesDef rules)
    {
        if (index >= rules.RebellionThreshold) return CityStabilityStatus.Rebellion;
        if (index >= rules.MutinyThreshold) return CityStabilityStatus.Mutiny;
        return index >= rules.WarningThreshold ? CityStabilityStatus.Warning : CityStabilityStatus.Stable;
    }

    internal void ResetForNewOwner(Simulation sim, City city)
    {
        var state = Edit(sim, city);
        state.ResetForNewOwner(city.Owner);
        var holder = TimerHolder.OfCity(city.Id);
        var timers = sim.Rules().Timers;
        if (timers.Find(sim, CooldownKind, holder) is { } cooldown) timers.Cancel(sim, cooldown.Id);
        if (timers.Find(sim, UnrestKind, holder) is { } unrest) timers.Cancel(sim, unrest.Id);
    }

    private void SyncOwner(Simulation sim, City city, RevolutionCityState state)
    {
        if (state.TrackedOwner is { } previous && previous != city.Owner)
            ResetForNewOwner(sim, city);
        else if (state.TrackedOwner is null)
            state.TrackedOwner = city.Owner;
    }

    /// <summary>Each term is scaled to the game speed's pace and rounded once, to the nearest point away from zero,
    /// so the displayed lines add up to the displayed total instead of each losing up to a point to truncation.</summary>
    private static Ledger InstabilityLedger(Simulation sim, City city, RevolutionRulesDef rules)
    {
        var lines = new List<LedgerLine>();
        int pace = GamePace.Percent(sim);
        void Add(string source, long amount) => lines.Add(new(source, "revolution:change", Round(amount, pace)));
        var wellbeing = sim.Rules().CityWellbeing.Calculate(sim, city.Id);
        Add("revolution:wellbeing", ((long)wellbeing.Unhappy - wellbeing.Happy) * rules.WellbeingFactor);
        Add("revolution:distance", (long)sim.State.Grid.Distance(CapitalOf(sim, city), city.Position) * rules.DistanceFactor);
        AddReligion(sim, city, rules, Add);
        foreach (var civic in Civics(sim, city.Owner)) Add(civic.Id, rules.CivicFactors.GetValueOrDefault(civic.Id));
        if (GovernmentStatus.IsAnarchy(sim, city.Owner)) Add("revolution:anarchy", rules.AnarchyFactor);
        int garrison = sim.State.UnitsAt(city.Position).Count(u => u.Owner == city.Owner && Military(sim, u));
        Add("revolution:garrison", garrison == 0 ? rules.UndefendedFactor : (long)Math.Min(garrison, rules.MaxGarrison) * rules.GarrisonFactor);
        if (sim.Service<IGreatPeopleService>()?.GoldenAgeTurnsRemaining(sim, city.Owner) > 0)
            Add("revolution:golden_age", rules.GoldenAgeFactor);
        Add("revolution:recovery", rules.NaturalRecovery);
        return new(lines);
    }

    /// <summary>Percent-of with rounding to the nearest point away from zero. Zero stays zero.</summary>
    private static long Round(long amount, int percent) =>
        (long)Math.Round(amount * 100.0 / Math.Max(1, percent), MidpointRounding.AwayFromZero);

    private static IEnumerable<S.CivicDef> Civics(Simulation sim, int player) => sim.State.PlayerById(player).Civics.Values
        .Order(StringComparer.Ordinal).Select(sim.Content.Get<S.CivicDef>);

    private static Hex CapitalOf(Simulation sim, City city)
    {
        var owned = sim.State.Cities.Where(c => c.Owner == city.Owner).OrderBy(c => c.Id).ToArray();
        var capital = Array.Find(owned, c => c.Buildings.Any(b => sim.Content.Get<S.BuildingDef>(b).Capital));
        return (capital ?? owned[0]).Position;
    }

    private static void AddReligion(Simulation sim, City city, RevolutionRulesDef rules, Action<string, long> add)
    {
        var religions = sim.Service<IReligionService>();
        if (religions?.StateReligion(sim, city.Owner) is not { } stateReligion) return;
        var present = religions.Present(sim, city.Id);
        // One civic pass serves both the intolerance multiplier and the rest of the ledger.
        var civics = Civics(sim, city.Owner).ToArray();
        int intolerance = civics.Count(c => sim.Content.Attachment<CivicReligionDef>(c.Id) is { } faith
            && (faith.NoNonStateReligionSpread || faith.AllowInquisitions));
        long nonState = present.Count(r => r != stateReligion) * (long)rules.NonStateReligionFactor;
        add("revolution:non_state_religion", nonState * (100 + intolerance * rules.IntolerancePercent) / 100);
        if (present.Contains(stateReligion)) add("revolution:state_religion", rules.StateReligionFactor);
    }

    /// <summary>
    /// A garrison is a land military unit that can actually fight: positive strength, alive and not an animal.
    /// Air and naval units in the city add nothing, a wounded unit calms as much as a healthy one, and garrisons
    /// past <see cref="RevolutionRulesDef.MaxGarrison"/> add nothing. An undefended city is worse than a garrisoned
    /// one by more than one garrison's worth (<c>UndefendedFactor</c> versus <c>GarrisonFactor</c>), on purpose.
    /// </summary>
    internal static bool Military(Simulation sim, Unit unit)
    {
        var def = sim.Content.Get<S.UnitDef>(unit.Type);
        return unit.Health > 0 && def.Strength > 0 && !def.Animal && def.Domain == "military:domain_land";
    }

    internal void Update(Simulation sim, City city)
    {
        var state = Edit(sim, city);
        SyncOwner(sim, city, state);
        if (state.LastUpdatedTurn == sim.State.Turn) return;
        long change = DescribeCityStability(sim, city.Id).ChangePerTurn;
        // The instability step declares only Revolution's private city state, which modifier sources see only through
        // the mutiny tier (Contribute): a city that starts or stops mutinying is a write beyond it.
        var rules = Rules(sim);
        bool mutiny = Status(state.InstabilityIndex, rules) >= CityStabilityStatus.Mutiny;
        int next = (int)Math.Clamp(state.InstabilityIndex + change, 0, int.MaxValue);
        if ((Status(next, rules) >= CityStabilityStatus.Mutiny) != mutiny) sim.WidenWriteWindow();
        state.RecordInstabilityChange(change, sim.State.Turn);
    }

    public string? ValidateSuppression(Simulation sim, int player, int cityId, int? garrison)
    {
        var city = sim.State.FindCity(cityId);
        if (city is null || city.Owner != player) return "Not your city";
        if (sim.State.PlayerById(player).EndedTurn) return "Turn already ended";
        var state = Read(sim, city);
        if (state.InstabilityIndex <= 0) return "City has no instability";
        if (garrison is { } id) return ValidateGarrison(sim, city, id);
        return sim.State.PlayerById(player).Treasury >= SuppressionGold(sim, state.InstabilityIndex) ? null : $"Insufficient {Currency.Plural}";
    }

    /// <summary>Gold price of the reduction this city can absorb. Suppressing a nearly calm city is cheap, and
    /// suppressing all of a full reduction always costs the rule value.</summary>
    internal static long SuppressionGold(Simulation sim, int instability)
    {
        var rules = Rules(sim);
        int reduction = Math.Min(instability, rules.SuppressionReduction);
        return reduction <= 0 ? 0 : Math.Max(1, checked((long)rules.SuppressionGold * reduction) / rules.SuppressionReduction);
    }

    private static string? ValidateGarrison(Simulation sim, City city, int id)
    {
        var unit = sim.State.FindUnit(id);
        if (unit is null || unit.Owner != city.Owner || unit.Position != city.Position || !Military(sim, unit))
            return "Requires an owned military garrison in the city";
        return unit.MovesLeft > 0 ? null : "Garrison has no moves left";
    }

    public void Suppress(Simulation sim, int player, int cityId, int? garrison)
    {
        if (ValidateSuppression(sim, player, cityId, garrison) is { } error) throw new InvalidOperationException(error);
        var rules = Rules(sim);
        var city = sim.State.CityById(cityId);
        var state = Edit(sim, city);
        SyncOwner(sim, city, state);
        long gold = garrison is null ? SuppressionGold(sim, state.InstabilityIndex) : 0;
        sim.State.PlayerById(player).Treasury -= gold;
        if (garrison is { } unit) sim.State.UnitById(unit).MovesLeft = 0;
        int reduction = Math.Min(state.InstabilityIndex, rules.SuppressionReduction);
        state.ApplySuppression(reduction, rules.MutinyThreshold);
        sim.Events.Publish(new CityRebellionSuppressed(cityId, player, garrison, gold, reduction));
    }

    /// <summary>Outside agents raise pressure without spawning anything themselves: a real rebellion follows
    /// through the normal turn system if the city crosses the threshold. A city already in disorder is immune.</summary>
    public bool Incite(Simulation sim, int cityId)
    {
        var city = sim.State.FindCity(cityId);
        if (city is null || GovernmentStatus.IsDisorder(sim, city)) return false;
        var rules = Rules(sim);
        var state = Edit(sim, city);
        SyncOwner(sim, city, state);
        state.Incite(rules.InciteInstability);
        StartUnrest(sim, city, rules);
        return true;
    }

    /// <summary>The timer kind of the cooldown after a rebellion, during which the city cannot rebel again: a timer on
    /// the city with no modifiers, which ends if the city changes hands.</summary>
    internal const string CooldownKind = "revolution:rebellion_cooldown";

    internal static GameTimer? CooldownTimer(Simulation sim, City city) =>
        sim.Rules().Timers.Find(sim, CooldownKind, TimerHolder.OfCity(city.Id));

    /// <summary>No rebellion for the configured turns after this one.</summary>
    internal static void StartCooldown(Simulation sim, City city, RevolutionRulesDef rules)
    {
        var timers = sim.Rules().Timers;
        timers.Start(sim, new GameTimer { Kind = CooldownKind, Holder = TimerHolder.OfCity(city.Id), ExpiresTurn = timers.Expiry(sim, rules.CooldownTurns, lead: 1) });
    }

    /// <summary>The timer kind, and the ledger source, of the unrest a rebellion or an incited revolt leaves: a timer on
    /// the city that ends if the city changes hands. A new one never shortens one still running.</summary>
    internal const string UnrestKind = "revolution:unrest";

    internal static GameTimer? UnrestTimer(Simulation sim, City city) =>
        sim.Rules().Timers.Find(sim, UnrestKind, TimerHolder.OfCity(city.Id));

    /// <summary>Unrest for the configured turns after this one, for a rebellion or an incited revolt alike.</summary>
    internal static void StartUnrest(Simulation sim, City city, RevolutionRulesDef rules)
    {
        var timers = sim.Rules().Timers;
        timers.Start(sim, new GameTimer
        {
            Kind = UnrestKind, Holder = TimerHolder.OfCity(city.Id), ExpiresTurn = timers.Expiry(sim, rules.UnrestTurns, lead: 1),
            Effects = [new() { Scope = ModifierScope.City, Key = "cities:happiness", Amount = rules.UnrestUnhappiness }],
        });
    }

    public IReadOnlyList<int> CitiesAtRisk(Simulation sim, int player)
    {
        var rules = Rules(sim);
        return sim.State.Cities.Where(c => c.Owner == player)
            .Where(c => Read(sim, c).InstabilityIndex >= rules.WarningThreshold)
            .OrderBy(c => c.Id).Select(c => c.Id).ToArray();
    }

    internal void Rebel(Simulation sim, City city)
    {
        if (!PlayerRules.IsNation(sim, city.Owner)) return;
        var state = Read(sim, city);
        if (state.TrackedOwner is { } previous && previous != city.Owner)
        {
            ResetForNewOwner(sim, city);
            return;
        }
        var rules = Rules(sim);
        if (state.InstabilityIndex < rules.RebellionThreshold || CooldownTimer(sim, city) is not null) return;
        RebellionSpawns.Trigger(sim, city, rules);
    }

    internal static int ApplyRebellionTransition(Simulation sim, City city, RevolutionRulesDef rules, bool spawnedUnits)
    {
        var state = Edit(sim, city);
        state.TrackedOwner = city.Owner;
        int before = state.InstabilityIndex;
        if (spawnedUnits)
        {
            state.TriggerRebellion(rules.RebellionThreshold, rules.RebellionRelease);
            StartCooldown(sim, city, rules);
            StartUnrest(sim, city, rules);
            return before - state.InstabilityIndex;
        }
        int released = Math.Min(state.InstabilityIndex, rules.RebellionRelease);
        state.Suppress(released);
        StartCooldown(sim, city, rules);
        return released;
    }

    /// <summary>Mutiny's unhappiness follows the city's instability, a private domain it reads only through the mutiny
    /// tier, which every writer that declares the domain widens before changing (<see cref="Update"/>), and content. It
    /// never reads a public domain.</summary>
    public IReadOnlyList<string>? UnreadDomains(ContentDb content) => CityStateDomains.AllPublic;
    /// <summary>Only city calculations.</summary>
    public bool ContributesTo(ModifierScope scope) => scope == ModifierScope.City;
    public void Contribute(ModifierContext context, ModifierSink sink)
    {
        if (context.Scope != ModifierScope.City || context.City is not { } city) return;
        var rules = Rules(context.Sim);
        var state = Read(context.Sim, city);
        // Mutiny is the first tier with a gameplay effect: the city's people stop cooperating.
        if (Status(state.InstabilityIndex, rules) >= CityStabilityStatus.Mutiny)
            sink.Add("revolution:mutiny", "cities:happiness", rules.MutinyUnhappiness);
    }
}
