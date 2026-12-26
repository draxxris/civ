using Ariel.Content;
using Ariel.Game;
using Schema = Ariel.Content.Schema;

namespace Ariel.Client;

/// <summary>One number a civic change would move. <see cref="Tone"/> is 1 when it moves the player's way, -1 when it
/// moves against them and 0 when neither or nothing.</summary>
public sealed record CivicEffectRow(string Label, string Before, string After, string Change, int Tone);

/// <summary>What a proposed civic change would do, as the government screen shows it: each turn's budget and output and
/// the cities' mood once any anarchy is over, and the rules the change brings and takes away.</summary>
public sealed record CivicOutlook(IReadOnlyList<CivicEffectRow> Budget, IReadOnlyList<CivicEffectRow> Cities,
    IReadOnlyList<string> Gained, IReadOnlyList<string> Lost, string? Anarchy);

public sealed partial class GameSession
{
    /// <summary>The effects of changing to these civics, computed by the game's rules on a copy of the game, or null
    /// when they are the civics already held. Costs a few milliseconds a city: ask when the proposal changes, not every
    /// frame.</summary>
    public CivicOutlook? Outlook(IReadOnlyList<string> civics)
    {
        var changed = civics.Select(id => Sim.Content.Get<Schema.CivicDef>(id))
            .Where(c => Me.Civics.GetValueOrDefault(c.Option!) != c.Id).ToList();
        if (changed.Count == 0) return null;
        var forecast = Service<IGovernmentService>().Forecaster(Sim, LocalPlayer).Forecast(civics);
        var before = forecast.Before;
        var after = forecast.After;

        var budget = new List<CivicEffectRow> { Row("Gold per turn", before.NetGold, after.NetGold, 1, always: true) };
        void Budget(string label, long from, long to, int better, bool always = false)
        {
            if (always || from != to) budget.Add(Row(label, from, to, better, always));
        }
        Budget("Gold with every coin taxed", before.NetGoldAtFullRate, after.NetGoldAtFullRate, 1, always: true);
        Budget("Income", before.Income, after.Income, 1);
        Budget("Expenses", before.Expenses, after.Expenses, -1);
        Budget("City maintenance", Line(before, "economy:maintenance"), Line(after, "economy:maintenance"), -1);
        Budget("Civic upkeep", Line(before, "economy:civic_upkeep"), Line(after, "economy:civic_upkeep"), -1);
        Budget("Unit upkeep", Line(before, "economy:unit_upkeep"), Line(after, "economy:unit_upkeep"), -1);
        Budget("Inflation", Line(before, "economy:inflation"), Line(after, "economy:inflation"), -1);
        Budget("Free units", Line(before, "economy:free_units"), Line(after, "economy:free_units"), 1);
        Budget("Free military units", Line(before, "economy:free_military_units"), Line(after, "economy:free_military_units"), 1);
        foreach (var type in Sim.Content.Commerce)
            if (type.Key != FoundationCommerce.GoldKey)
                Budget(Labels.Humanize(type.Key), before.CommerceHundredths[type] / 100, after.CommerceHundredths[type] / 100, 1);
        Budget("Commerce", before.Commerce, after.Commerce, 1);
        Budget("Production", before.Production, after.Production, 1);
        Budget("Food surplus", before.FoodSurplus, after.FoodSurplus, 1);

        var cities = new List<CivicEffectRow>();
        void City(string label, long from, long to, int better)
        {
            if (from != to) cities.Add(Row(label, from, to, better, false));
        }
        City("Happiness", before.Happy, after.Happy, 1);
        City("Unhappiness", before.Unhappy, after.Unhappy, -1);
        City("Angry citizens", before.AngryCitizens, after.AngryCitizens, -1);
        City("Cities with angry citizens", before.AngryCities, after.AngryCities, -1);
        City("Health", before.Healthy, after.Healthy, 1);
        City("Sickness", before.Unhealthy, after.Unhealthy, -1);
        City("Unhealthy cities", before.SickCities, after.SickCities, -1);
        City("Starving cities", before.StarvingCities, after.StarvingCities, -1);

        var held = changed.Where(c => Me.Civics.ContainsKey(c.Option!))
            .SelectMany(c => ContentDescription.Of(Sim.Content, Sim.Content.Get<Schema.CivicDef>(Me.Civics[c.Option!]))).ToList();
        var taken = changed.SelectMany(c => ContentDescription.Of(Sim.Content, c)).ToList();
        // A line both the old and the new civic carry is neither gained nor lost.
        var gained = new List<string>(taken);
        var lost = new List<string>();
        foreach (var line in held)
            if (!gained.Remove(line)) lost.Add(line);
        foreach (var hurry in after.Hurries.Except(before.Hurries)) gained.Add($"Can rush: {Labels.Humanize(hurry)}");
        foreach (var hurry in before.Hurries.Except(after.Hurries)) lost.Add($"Can rush: {Labels.Humanize(hurry)}");

        string? anarchy = forecast.Anarchy is { } during
            ? $"During {forecast.Switch.AnarchyTurns} turns of anarchy, each turn: {Signed(during.NetGold)} gold, "
                + $"{during.Commerce} commerce, {during.Production} production."
            : null;
        return new(budget, cities, gained, lost, anarchy);
    }

    private static long Line(CivicSnapshot snapshot, string key)
    {
        long total = 0;
        foreach (var line in snapshot.Budget.Lines)
            if (line.Key == key) total += line.Amount;
        return total;
    }

    private static string Signed(long value) => value > 0 ? $"+{value}" : value.ToString();

    /// <param name="better">1 when more is better for the player, -1 when less is.</param>
    private static CivicEffectRow Row(string label, long before, long after, int better, bool always)
    {
        long change = after - before;
        return new(label, before.ToString(), after.ToString(), change == 0 ? "" : Signed(change), Math.Sign(change) * better);
    }
}
