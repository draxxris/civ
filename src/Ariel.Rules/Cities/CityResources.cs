using Ariel.Content;
using Ariel.Game;
using Ariel.Presentation;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

/// <summary>The resources a city has on its screen: how many copies, where they come from, and what each one gives the
/// city, with every building, trait or mod effect that changes that benefit. The benefits are read from the city's own
/// yield and wellbeing ledgers, so the panel shows exactly what the totals count. A ledger line belongs to a resource
/// when its source is the resource's id (its own happiness and health) or ends in <c>:</c> and the id, as
/// <see cref="ResourceSources"/> describes; a mod that keys its resource effects that way is listed here without any
/// change.</summary>
internal sealed class CityResourcesPanel : ICityPanel
{
    public string Id => "cities:resources";
    public CityPanelSlot Slot => CityPanelSlot.Ledgers;

    public IReadOnlyList<ViewElement> Describe(ScreenContext context, City city)
    {
        var sim = context.Sim;
        if (city.Owner != context.Player) return [];
        var running = CityData.Active(sim, city).ToArray();
        var bonuses = BuildingEffects.Bonuses(sim, city, running);
        var available = BuildingEffects.Available(sim, city);
        var own = sim.Rules().Resources.ConnectedCounts(sim, city.Owner, city.Id);
        var supplied = ResourceAccess.Supplied(sim, city.Owner, city.Id);
        var benefits = Benefits(sim, city, bonuses.Keys);

        var items = new List<ViewElement> { new Heading("heading", $"Resources ({bonuses.Count})") };
        foreach (var (bonus, copies) in bonuses)
        {
            string name = Labels.Name<S.BonusDef>(sim.Content, bonus);
            var lines = benefits.GetValueOrDefault(bonus) ?? [];
            string origin = Origin(sim, running, bonus, own.GetValueOrDefault(bonus), available.GetValueOrDefault(bonus),
                supplied.GetValueOrDefault(bonus));
            var net = Sum(lines.SelectMany(l => l.Effects));
            // The line shows the net benefit with icons; the tooltip says where the copies come from and what each
            // source adds, the resource's own effect first.
            var tip = new List<string> { $"{name}: {copies} {(copies == 1 ? "copy" : "copies")} ({origin})" };
            foreach (var line in lines) tip.Add($"{line.Label}: {Effects(Sum(line.Effects), icons: false)}");
            if (lines.Count == 0) tip.Add("No effect in this city.");
            if (copies > 1) tip.Add("Extra copies add no more here, but can be traded.");
            items.Add(new StatLine("bonus:" + bonus, copies > 1 ? $"{name} ×{copies}" : name,
                net.Count > 0 ? Effects(net, icons: true) : "no effect", ToneOf(net), string.Join("\n", tip), bonus));
        }
        foreach (var (bonus, copies) in own)
            if (!bonuses.ContainsKey(bonus) && copies > 0) items.Add(Missing(sim, running, bonus, copies));
        if (items.Count == 1) items.Add(new Paragraph("none", "No resources reach this city.", Tone.Dim));
        return items;
    }

    /// <summary>Where the city's copies come from: its own network, deals, what its rules supply, and free copies.</summary>
    private static string Origin(Simulation sim, IReadOnlyList<S.BuildingDef> running, string bonus, int own, int available, long supplied)
    {
        var parts = new List<string>();
        if (own > 0) parts.Add($"{own} from your tiles");
        long traded = available - own - supplied;
        if (traded > 0) parts.Add($"{traded} by trade");
        if (traded < 0) parts.Add($"{-traded} traded away");
        if (supplied > 0) parts.Add($"{supplied} supplied");
        foreach (var building in running)
            if (BuildingEffects.FreeBonusCount(sim, building, bonus) is var free and > 0) parts.Add($"{free} from {building.Name}");
        return parts.Count == 0 ? "no source" : string.Join(", ", parts);
    }

    /// <summary>A resource the city's network collects but that it does not have: traded away or blocked by a building.</summary>
    private static Paragraph Missing(Simulation sim, IReadOnlyList<S.BuildingDef> running, string bonus, int copies)
    {
        string name = Labels.Name<S.BonusDef>(sim.Content, bonus);
        string why = running.FirstOrDefault(b => b.NoBonus == bonus) is { } blocker ? $"cancelled by {blocker.Name}" : "all traded away";
        return new Paragraph("missing:" + bonus, $"{name} ×{copies}: {why}", Tone.Dim, TextSize.Small, bonus);
    }

    private sealed record Benefit(string Source, string Label, List<(string Kind, long Amount, bool Percent)> Effects);

    /// <summary>Each resource's ledger lines grouped by source, its own effect first and then in ledger order.</summary>
    private static Dictionary<string, List<Benefit>> Benefits(Simulation sim, City city, IEnumerable<string> bonuses)
    {
        var owners = bonuses.ToArray();
        var result = new Dictionary<string, List<Benefit>>(StringComparer.Ordinal);
        void Add(LedgerLine line, string kind, long amount, bool percent)
        {
            if (amount == 0 || ResourceSources.Split(line.Source, owners) is not { } split) return;
            if (!result.TryGetValue(split.Bonus, out var list)) result[split.Bonus] = list = [];
            var benefit = list.FirstOrDefault(b => b.Source == line.Source);
            if (benefit is null)
            {
                benefit = new(line.Source, split.Holder is null ? "Base" : Labels.Source(sim, split.Holder) + (split.Vicinity ? " (nearby)" : ""), []);
                if (split.Holder is null) list.Insert(0, benefit); else list.Add(benefit);
            }
            benefit.Effects.Add((kind, amount, percent));
        }
        foreach (var line in sim.Service<ICityYieldService>()!.Calculate(sim, city.Id).Ledger.Lines)
        {
            var parts = line.Key.Split('.');
            if (parts.Length == 3 && parts[0] is "yield" or "commerce") Add(line, parts[2], line.Amount, parts[1] == "percent");
        }
        foreach (var line in sim.Service<ICityWellbeingService>()!.Calculate(sim, city.Id).Ledger.Lines)
        {
            switch (line.Key)
            {
                case "cities:happiness_good": Add(line, Symbols.Happy, line.Amount, false); break;
                case "cities:happiness_bad": Add(line, Symbols.Happy, -line.Amount, false); break;
                case "cities:health_good": Add(line, Symbols.Health, line.Amount, false); break;
                case "cities:health_bad": Add(line, Symbols.Health, -line.Amount, false); break;
            }
        }
        return result;
    }

    /// <summary>The effects netted per kind: unhappiness counts against happiness and unhealthiness against health.</summary>
    private static List<(string Kind, long Amount, bool Percent)> Sum(IEnumerable<(string Kind, long Amount, bool Percent)> effects) =>
        effects.GroupBy(e => (e.Kind, e.Percent)).Select(g => (g.Key.Kind, g.Sum(e => e.Amount), g.Key.Percent))
            .Where(e => e.Item2 != 0).ToList();

    /// <summary>Effects as the player reads them: a loss of happiness or health as so much unhappiness or
    /// unhealthiness, each with its icon or, for a tooltip, its word.</summary>
    private static string Effects(IEnumerable<(string Kind, long Amount, bool Percent)> effects, bool icons) =>
        string.Join(icons ? "  " : ", ", effects.Select(e =>
        {
            var (kind, amount) = e.Amount < 0 && e.Kind is Symbols.Happy or Symbols.Health
                ? (e.Kind == Symbols.Happy ? Symbols.Unhappy : Symbols.Unhealthy, -e.Amount) : (e.Kind, e.Amount);
            return $"{Labels.Signed(amount)}{(e.Percent ? "%" : "")} {(icons ? Symbols.Of(kind) : Symbols.Word(kind))}";
        }));

    /// <summary>Good for a pure gain, bad for a pure loss, a warning for a mix.</summary>
    private static Tone ToneOf(IReadOnlyList<(string Kind, long Amount, bool Percent)> net) =>
        (net.Any(e => e.Amount > 0), net.Any(e => e.Amount < 0)) switch
        {
            (true, false) => Tone.Good, (false, true) => Tone.Bad, (true, true) => Tone.Warn, _ => Tone.Dim,
        };
}

/// <summary>How a ledger source names the resource it comes from: the resource's id alone for its own effect,
/// <c>holder:resource</c> for a building's or trait's effect while the city has it, and
/// <c>holder:vicinity:resource</c> for a building's effect of the resource worked nearby.</summary>
internal static class ResourceSources
{
    /// <summary>The resource among <paramref name="bonuses"/> that the source names, and who holds the effect (null for
    /// the resource's own), or null when the source names none of them.</summary>
    public static (string Bonus, string? Holder, bool Vicinity)? Split(string source, IReadOnlyCollection<string> bonuses)
    {
        foreach (var bonus in bonuses)
        {
            if (source == bonus) return (bonus, null, false);
            if (source.Length <= bonus.Length + 1 || !source.EndsWith(bonus, StringComparison.Ordinal) || source[^(bonus.Length + 1)] != ':') continue;
            var holder = source[..^(bonus.Length + 1)];
            const string vicinity = ":vicinity";
            return holder.EndsWith(vicinity, StringComparison.Ordinal) ? (bonus, holder[..^vicinity.Length], true) : (bonus, holder, false);
        }
        return null;
    }
}

/// <summary>Names a ledger source that carries a resource (<see cref="ResourceSources"/>) as its holder with the
/// resource: "Market (Wine)", or "Harbour (Fish nearby)".</summary>
internal sealed class ResourceSourceLabel : ILedgerSourceLabel
{
    public string? Label(Simulation sim, string source)
    {
        int colon = source.IndexOf(':');
        // Every suffix that could be a resource id, longest first: ids carry their mod's prefix and a colon.
        for (int at = colon; at >= 0 && at < source.Length - 1; at = source.IndexOf(':', at + 1))
        {
            var bonus = source[(at + 1)..];
            if (!sim.Content.TryGet<S.BonusDef>(bonus, out var def)) continue;
            if (ResourceSources.Split(source, [bonus]) is not { Holder: { } holder } split) return null;
            return $"{Labels.Source(sim, holder)} ({def.Name}{(split.Vicinity ? " nearby" : "")})";
        }
        return null;
    }
}
