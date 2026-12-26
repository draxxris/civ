using System.Collections.Immutable;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Rules.Cities;
using Ariel.Rules.Economy;
using CivicDef = Ariel.Content.Schema.CivicDef;

namespace Ariel.Rules.Government;

/// <summary>Holds no rule of its own: it changes the civics of a copy of the game, reassigns the citizens there as a turn
/// would, and asks the real economy, city and modifier services what it then sees.</summary>
internal sealed class CivicForecaster(IGovernmentService government, Simulation source, int player) : ICivicForecaster
{
    private readonly SortedDictionary<string, string> _held =
        new(source.State.PlayerById(player).Civics, StringComparer.Ordinal);
    private readonly int _anarchy = source.State.PlayerById(player).Extensions
        .TryGet<GovernmentPlayerState>(source.Content)?.AnarchyTurns ?? 0;
    // A hand-worked city loses what a cabinet forbids and does not get it back, so such a player gets a fresh copy each
    // time.
    private readonly bool _reuse = !source.State.Cities.Any(c => c.Owner == player
        && c.Extensions.TryGet<CityRuleState>(source.Content)?.ManualWork == true);
    private readonly int _rateStep = Math.Max(1, int.TryParse(source.Content.Get<RuleConstantsDef>().All.Single().Raw
        .GetValueOrDefault("COMMERCE_PERCENT_CHANGE_INCREMENTS", "5"), out int step) ? step : 5);
    private Simulation? _fork;
    private string? _lastCabinet;
    private readonly Dictionary<string, CivicSnapshot> _answered = new(StringComparer.Ordinal);
    private CivicSnapshot? _before;
    private bool _detailed;

    public CivicForecast Forecast(IReadOnlyList<string> civics, bool anarchy = true, bool detail = true)
    {
        var proposed = new SortedDictionary<string, string>(_held, StringComparer.Ordinal);
        foreach (var id in civics) proposed[source.Content.Get<CivicDef>(id).Option!] = id;
        var cost = government.Calculate(source, player, civics);
        // The present cabinet is measured once; asked for in detail after a plain answer, it is measured again.
        if (_before is null || detail && !_detailed) (_before, _detailed) = (Evaluate(_held, _anarchy, detail), detail);
        var during = anarchy && cost.AnarchyTurns > 0 ? Evaluate(proposed, cost.AnarchyTurns, detail) : null;
        return new(cost, _before, during, Evaluate(proposed, 0, detail));
    }

    private CivicSnapshot Evaluate(SortedDictionary<string, string> cabinet, int anarchyTurns, bool detail)
    {
        // A caller that builds a cabinet up asks about the one it settled on again.
        string cabinetKey = string.Join(' ', cabinet.Values);
        string asked = $"{anarchyTurns} {detail} {cabinetKey}";
        if (_answered.TryGetValue(asked, out var answer)) return answer;
        bool fresh = _fork is null || !_reuse;
        if (fresh) { _fork = source.ForkPlayerPreview(player); _lastCabinet = null; }
        bool assignWork = fresh || _lastCabinet != cabinetKey;
        // Through a command, so the copy drops whatever it had worked out under the civics asked about before.
        if (!_fork!.TryApply(new PreviewCivicsCommand { Player = player, Cabinet = cabinet, AnarchyTurns = anarchyTurns, AssignWork = assignWork },
                out var error))
            throw new InvalidOperationException(error);
        _lastCabinet = cabinetKey;
        return _answered[asked] = Measure(_fork, detail);
    }

    private CivicSnapshot Measure(Simulation sim, bool detail)
    {
        using var span = sim.OpenReadSpan();
        var rules = sim.Rules();
        var economy = rules.Economy;
        var (result, economyForecast) = economy is PlayerEconomy pe
            ? pe.CalculateWithForecast(sim, player)
            : (economy.Calculate(sim, player), economy.Forecast(sim, player));
        var owned = sim.State.Cities.Where(c => c.Owner == player).OrderBy(c => c.Id).ToArray();
        SortedDictionary<string, long>? budget = detail ? new(StringComparer.Ordinal) : null;
        static void Add(SortedDictionary<string, long> into, string key, long amount) => into[key] = into.GetValueOrDefault(key) + amount;
        if (budget is not null)
            foreach (var line in result.Ledger.Lines)
                if (line.Key.StartsWith("economy:", StringComparison.Ordinal)
                        ? !line.Key.EndsWith("_percent", StringComparison.Ordinal) || line.Source == "economy:rules"
                        : true)
                    Add(budget, line.Key, line.Amount);
        var cities = ImmutableArray.CreateBuilder<CivicCityState>(owned.Length);
        SortedDictionary<string, long>? modifiers = detail ? new(StringComparer.Ordinal) : null;
        foreach (var city in owned)
        {
            // Where the income comes from: the sliders' share of the city's commerce, or what buildings and specialists
            // give of their own.
            if (budget is not null) foreach (var line in economy.CalculateCity(sim, city.Id).Ledger.Lines)
                if (line.Source is "economy:slider" or "economy:direct" or "economy:process") Add(budget, line.Key, line.Amount);
            var yields = rules.CityYields.Calculate(sim, city.Id).Yields;
            var mood = rules.CityWellbeing.Calculate(sim, city.Id);
            cities.Add(new(city.Id, yields.Food, rules.CityGrowth.Calculate(sim, city.Id).Difference, yields.Production,
                yields.Commerce, mood.Happy, mood.Unhappy, mood.Angry, mood.Healthy, mood.Unhealthy));
            if (modifiers is not null) foreach (var (key, amount) in CityData.Effects(sim, city).Ledger.Totals) Add(modifiers, key, amount);
        }
        Ledger budgetLedger = budget is not null ? new(budget.Select(p => new LedgerLine("economy", p.Key, p.Value))) : new([]);
        Ledger effectsLedger = modifiers is not null
            ? new(modifiers.Select(p => new LedgerLine("city", p.Key, p.Value)).Concat(PlayerEffects(sim)))
            : new([]);
        var hurries = sim.State.PlayerById(player).Civics.Values.SelectMany(id => sim.Content.Get<CivicDef>(id).Hurrys)
            .Where(h => h.Value).Select(h => h.Key).Distinct().Order(StringComparer.Ordinal).ToImmutableArray();
        return new(result.CommerceHundredths, result.Income, result.Expenses, result.NetGold, FullRate(sim, economy, economyForecast),
            budgetLedger, effectsLedger, cities.ToImmutable(), hurries,
            Costs(result));
    }

    private static CivicCosts Costs(PlayerEconomyResult result)
    {
        long Total(string key) => result.Ledger.Total(key);
        return new(Total("economy:maintenance"), Total("economy:civic_upkeep"), Total("economy:unit_upkeep"),
            Total("economy:inflation"), Total("economy:free_units"), Total("economy:free_military_units"));
    }

    private IEnumerable<LedgerLine> PlayerEffects(Simulation sim) =>
        ModifierSink.Collect(new(sim, ModifierScope.Player, player)).Ledger.Totals
            .OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => new LedgerLine("player", p.Key, p.Value));

    private long FullRate(Simulation sim, IPlayerEconomyService economy, IEconomyForecast forecast)
    {
        var commerce = sim.Rules().Commerce;
        for (int gold = 100; gold > 0; gold -= _rateStep)
        {
            var rates = commerce.Zero.With(FoundationCommerce.GoldKey, gold).With(FoundationCommerce.ResearchKey, 100 - gold);
            if (economy.ValidateRates(sim, player, rates) is null) return forecast.NetGold(rates);
        }
        return forecast.NetGold(economy.Rates(sim, player));
    }
}

/// <summary>Puts a player of a preview copy on a whole cabinet, with so many turns of anarchy left, and reassigns its
/// citizens. Never issued on a live game, so it is neither registered nor validated.</summary>
internal sealed class PreviewCivicsCommand : GameCommand
{
    public required IReadOnlyDictionary<string, string> Cabinet { get; init; }
    public int AnarchyTurns { get; init; }
    public bool AssignWork { get; init; } = true;
    public override string? Validate(Simulation sim) => null;
    public override void Apply(Simulation sim)
    {
        var owner = sim.State.PlayerById(Player);
        foreach (var (option, civic) in Cabinet) owner.Civics[option] = civic;
        var state = owner.Extensions.Get<GovernmentPlayerState>(sim.Content) ?? new();
        state.StartRevolution(AnarchyTurns, AnarchyTurns);
        owner.Extensions.Set(sim.Content, state);
        if (AssignWork) sim.Rules().CityWork.AssignPlayer(sim, Player);
    }
}
