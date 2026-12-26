using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Rules.Cities;

namespace Ariel.Rules.Foundation;

/// <summary>Gives the cities of a simulated start some buildings of earlier eras. It names none: every ordinary building
/// the city could produce is tried in it, and kept according to what it changes there, so a mod's own buildings take part.</summary>
internal sealed class SimulatedStartBuildings
{
    /// <summary>What a building changes in a city: happiness and health to spare, food surplus, gold and research.</summary>
    private readonly record struct Change(string Building, long Mood, long Health, long Food, long Commerce);

    private readonly Simulation _sim;
    private readonly EraDef _era;
    private readonly BuildingDef[] _candidates;
    private readonly Dictionary<int, BuildingDef[]> _playerCandidates = new();

    internal SimulatedStartBuildings(Simulation sim, EraDef era)
    {
        _sim = sim;
        _era = era;
        var eras = sim.Content.Get<EraDef>().All.OrderBy(e => e.StartPercent).ThenBy(e => e.Id, StringComparer.Ordinal).ToList();
        var earlier = eras.TakeWhile(e => e.Id != era.Id).Select(e => e.Id).ToHashSet(StringComparer.Ordinal);
        // The production buildings have their own rule.
        var production = eras.Select(e => e.ProductionBuilding).OfType<string>().ToHashSet(StringComparer.Ordinal);
        var all = sim.Content.Get<BuildingDef>();
        // Ordinary buildings only: no wonder or other limited building, seat of government or founder of anything. A
        // civilization's replacement may state no era of its own and then counts from the one it replaces.
        _candidates = all.All.Where(b => b.Limits.World < 0 && b.Limits.Team < 0 && b.Limits.Player < 0 && !b.Capital
                && !b.GovernmentCenter && b.Founds is null && !production.Contains(b.DefaultBuilding)
                && (b.Era ?? all.Get(b.DefaultBuilding).Era) is { } of && earlier.Contains(of))
            .OrderBy(b => b.Id, StringComparer.Ordinal).ToArray();
    }

    /// <summary>What each building would change in the first city of a nation that could produce it. Nations' cities are
    /// alike enough to rank them by; every building is measured again in the city that is about to be given it.</summary>
    private readonly Dictionary<(int Player, string Building), Change> _trials = new();

    /// <summary>What each city could produce before it was given anything, which is costly to ask.</summary>
    private readonly Dictionary<int, string[]> _open = new();

    /// <summary>The era's happiness and health buildings, best first. Neither kind may cost the city food, or more of the
    /// other than it gives.</summary>
    internal void Welfare(City city)
    {
        var changes = Trial(city);
        Give(city, _era.SimulatedStartHappinessBuildings,
            changes.Where(Cheers).OrderByDescending(c => c.Mood + c.Health).ThenByDescending(c => c.Mood)
                .ThenByDescending(c => c.Commerce), Cheers);
        Give(city, _era.SimulatedStartHealthBuildings,
            changes.Where(Heals).OrderByDescending(c => c.Health + c.Mood).ThenByDescending(c => c.Health)
                .ThenByDescending(c => c.Commerce), Heals);
    }

    /// <summary>The era's commerce buildings, best first, none of which may cost the city happiness, health or food.</summary>
    internal void Commerce(City city) =>
        Give(city, _era.SimulatedStartCommerceBuildings,
            Trial(city).Where(Pays).OrderByDescending(c => c.Commerce), Pays);

    private static bool Cheers(Change c) => c.Mood > 0 && c.Mood + c.Health > 0 && c.Food >= 0;
    private static bool Heals(Change c) => c.Health > 0 && c.Mood + c.Health > 0 && c.Food >= 0;
    private static bool Pays(Change c) => c.Commerce > 0 && c.Mood >= 0 && c.Health >= 0 && c.Food >= 0;

    /// <summary>Add up to <paramref name="count"/> of the ranked buildings, each asked again in the city as it now is.</summary>
    private void Give(City city, int count, IOrderedEnumerable<Change> ranked, Func<Change, bool> accept)
    {
        if (count <= 0) return;
        (long Mood, long Health, long Food, long Commerce)? before = null;
        foreach (var change in ranked.ThenBy(c => c.Building, StringComparer.Ordinal).ToArray())
        {
            if (count == 0) return;
            if (!CityReadScope.Run(_sim, _ => Available(city, change.Building)) || !accept(Measure(city, change.Building, before ??= Read(city)))) continue;
            if (_sim.Rules().CityCommands.Grant(_sim, city, change.Building) is not null)
            {
                count--;
                before = null;
            }
        }
    }

    private BuildingDef[] CandidatesFor(int player)
    {
        if (_playerCandidates.TryGetValue(player, out var list)) return list;
        var civ = _sim.Content.Get<CivilizationDef>(_sim.State.PlayerById(player).Civilization);
        var filtered = new List<BuildingDef>(_candidates.Length);
        foreach (var b in _candidates)
        {
            string? resolved = civ.BuildingOverrides.GetValueOrDefault(b.DefaultBuilding, b.DefaultBuilding);
            if (resolved != b.Id) continue;
            if (b.ObsoleteTech is { } obs && _sim.KnowsTech(player, obs)) continue;
            filtered.Add(b);
        }
        return _playerCandidates[player] = filtered.ToArray();
    }

    private Change[] Trial(City city)
    {
        if (_era.SimulatedStartHappinessBuildings + _era.SimulatedStartHealthBuildings + _era.SimulatedStartCommerceBuildings <= 0)
            return [];
        if (!_open.TryGetValue(city.Id, out var open))
        {
            var candidates = CandidatesFor(city.Owner);
            _open[city.Id] = open = CityReadScope.Run(_sim, _ =>
            {
                var production = _sim.Rules().CityProduction;
                var can = new Dictionary<string, bool>(candidates.Length, StringComparer.Ordinal);
                bool CanProduce(string id)
                {
                    if (!can.TryGetValue(id, out bool ok))
                        can[id] = ok = production.CanProduce(_sim, city.Id, "cities:building", id);
                    return ok;
                }
                var available = new List<string>();
                foreach (var b in candidates)
                {
                    if (!CanProduce(b.Id)) continue;
                    bool replaced = false;
                    foreach (var r in b.ReplacedBy)
                        if (CanProduce(r)) { replaced = true; break; }
                    if (!replaced) available.Add(b.Id);
                }
                return available.ToArray();
            });
        }
        var changes = new List<Change>(open.Length);
        (long, long, long, long)? before = null;
        foreach (var building in open)
        {
            if (!_trials.TryGetValue((city.Owner, building), out var change))
                _trials[(city.Owner, building)] = change = Measure(city, building, before ??= Read(city));
            changes.Add(change);
        }
        return changes.ToArray();
    }

    /// <summary>Whether the city could produce it, and could not produce a building that would replace it instead.</summary>
    private bool Available(City city, string building)
    {
        var production = _sim.Rules().CityProduction;
        return production.CanProduce(_sim, city.Id, "cities:building", building)
            && !_sim.Content.Get<BuildingDef>(building).ReplacedBy.Any(r => production.CanProduce(_sim, city.Id, "cities:building", r));
    }

    private Change Measure(City city, string building, (long Mood, long Health, long Food, long Commerce) before)
    {
        city.Buildings.Add(building);
        var after = Read(city);
        city.Buildings.Remove(building);
        return new(building, after.Mood - before.Mood, after.Health - before.Health, after.Food - before.Food,
            after.Commerce - before.Commerce);
    }

    /// <summary>One read scope, so the three questions work the city out once between them.</summary>
    private (long Mood, long Health, long Food, long Commerce) Read(City city) => CityReadScope.Run(_sim, _ =>
    {
        var mood = _sim.Rules().CityWellbeing.Calculate(_sim, city.Id);
        var yields = _sim.Rules().CityYields.Calculate(_sim, city.Id);
        // Gold and research in hundredths, taking the city's commerce as split evenly between the three.
        long share = yields.Yields.Commerce * 100 / 3;
        long commerce = (share + yields.DirectCommerceHundredths.Gold) * (100 + yields.CommercePercent.Gold) / 100
            + (share + yields.DirectCommerceHundredths.Research) * (100 + yields.CommercePercent.Research) / 100;
        return (mood.Happy - mood.Unhappy, mood.Healthy - mood.Unhealthy,
            _sim.Rules().CityGrowth.Calculate(_sim, city.Id).Difference, commerce);
    });
}
