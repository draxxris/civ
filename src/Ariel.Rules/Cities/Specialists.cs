using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Cities;

internal static class Specialists
{
    internal const string Citizen = "foundation:specialist_citizen";
    internal static int Slots(Simulation sim, City city, string id, ModifierSink effects) =>
        id == Citizen || CityData.Effect(effects, "unlimited:" + id) > 0 ? city.Population : (int)Math.Max(0, CityData.Effect(effects, "slots:" + id));
    internal static SortedDictionary<string, int> Free(Simulation sim, City city, ModifierSink effects)
    {
        var result = new SortedDictionary<string, int>(StringComparer.Ordinal);
        foreach (var def in sim.Content.Get<S.SpecialistDef>().All)
        {
            int count = (int)Math.Max(0, CityData.Effect(effects, "free:" + def.Id));
            if (count > 0) result[def.Id] = count;
        }
        int generic = (int)Math.Max(0, CityData.Effect(effects, "free_specialists"));
        if (generic > 0) result[Citizen] = result.GetValueOrDefault(Citizen) + generic;
        return result;
    }
    internal static SortedDictionary<string, int> All(Simulation sim, City city, ModifierSink effects)
    {
        var result = Free(sim, city, effects);
        foreach (var pair in city.Specialists) result[pair.Key] = result.GetValueOrDefault(pair.Key) + pair.Value;
        return result;
    }
    private static void AddModifiers(string id, int count, LedgerLine[] changes, ModifierSink effects)
    {
        // Specialist changes use hundredths of a point, despite their historical percent field names.
        foreach (var line in changes)
        {
            string key = line.Key;
            bool forThis = key.Length > id.Length && key.EndsWith(id, StringComparison.Ordinal) && key[key.Length - id.Length - 1] == ':';
            if (!forThis && !key.EndsWith(":all", StringComparison.Ordinal)) continue;
            string kind = key["cities:specialist_".Length..].Split(':')[0];
            long value = line.Amount * count;
            AddSpecialistValue(line.Source, kind, value, effects);
        }
    }
    /// <summary>The city's specialist change lines. Nothing <see cref="Contribute"/> adds is one, so they are picked
    /// once for every specialist.</summary>
    private static LedgerLine[] SpecialistChanges(ModifierSink effects)
    {
        var changes = new List<LedgerLine>();
        foreach (var line in effects.Lines)
            if (line.Key.StartsWith("cities:specialist_", StringComparison.Ordinal)) changes.Add(line);
        return changes.ToArray();
    }
    private static void AddSpecialistValue(string source, string kind, long value, ModifierSink sink)
    {
        switch (kind)
        {
            case "food_hundredths": sink.AddYield(source, new(value / 100, 0, 0)); break;
            case "production_hundredths": sink.AddYield(source, new(0, value / 100, 0)); break;
            case "commerce_hundredths": sink.AddYield(source, new(0, 0, value / 100)); break;
            default: sink.Add(source, "cities:direct_" + kind, value); break;
        }
    }
    internal static void Contribute(Simulation sim, City city, ModifierSink effects)
    {
        var buildings = CityData.Active(sim, city).ToArray();
        var commerce = sim.Rules().Commerce;
        var directKeys = commerce.Names("cities:direct_", "_hundredths");
        LedgerLine[]? changes = null;
        foreach (var pair in All(sim, city, effects))
        {
            var def = sim.Content.Get<S.SpecialistDef>(pair.Key);
            effects.AddYield(def.Id, def.Yields * pair.Value);
            effects.AddCommerce(def.Id, def.Commerces * pair.Value);
            AddModifiers(def.Id, pair.Value, changes ??= SpecialistChanges(effects), effects);
            foreach (var building in buildings)
            {
                // A zero change adds no line, so the source name is built only for a change that writes one; a zero
                // commerce vector is still added, since adding it can widen the sink's commerce layout.
                var yield = building.SpecialistYieldChanges.GetValueOrDefault(def.Id) * pair.Value;
                var extra = building.SpecialistExtraCommerces * pair.Value;
                string? source = yield == default && extra.IsZero ? null : building.Id + ":" + def.Id;
                if (source is not null) effects.AddYield(source, yield);
                effects.AddCommerce(source ?? building.Id, extra);
                // These source fields are hundredths of a commerce point per specialist, not city rate percentages.
                var fraction = building.SpecialistCommercePercentChanges.GetValueOrDefault(def.Id) * pair.Value;
                for (int i = 0; i < directKeys.Length; i++) effects.Add(building.Id, directKeys[i], fraction[commerce.Types[i]]);
            }
        }
    }
}
