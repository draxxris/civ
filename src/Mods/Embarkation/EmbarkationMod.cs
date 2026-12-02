using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;

namespace Ariel.Mods.Embarkation;

/// <summary>Embarkation: land units step onto water on their own once their team knows a technology, and cross it one
/// plot a turn, without combat strength and unable to attack. It answers the base game's embark seam
/// (<see cref="IEmbarkRule"/>) and draws embarked units as boats. Transports are unchanged and
/// stay faster and safer.</summary>
public sealed class EmbarkationMod : IPreparableMod
{
    private static readonly ModJsonFile<EmbarkationRulesDef> RulesFile = new("data/embarkation.json");
    public IReadOnlyList<ModJsonFile> PreparationFiles => [RulesFile];

    public void Register(IModContext context)
    {
        var rules = RulesFile.Read(context.Data);
        Validate(rules);
        context.Content<EmbarkationRulesDef>().Register(rules);
        context.RegisterService<IEmbarkRule>("rule", new EmbarkationRules());
        context.RegisterService<IUnitAppearanceService>("boats", new EmbarkedAppearance());
    }

    /// <summary>The checks the content references do not make: the row's id, a technology, a terrain and boat art named at all,
    /// and no category both admitted and excluded. Unknown ids fail the load's reference validation.</summary>
    internal static void Validate(EmbarkationRulesDef rules)
    {
        if (rules.Id != EmbarkationRules.RulesId) throw new InvalidDataException($"Embarkation rules must have the id {EmbarkationRules.RulesId}, not '{rules.Id}'");
        if (string.IsNullOrWhiteSpace(rules.Tech)) throw new InvalidDataException("Embarkation rules name no technology");
        if (rules.Terrains.IsEmpty) throw new InvalidDataException("Embarkation rules name no terrain to embark onto");
        if (string.IsNullOrWhiteSpace(rules.BoatArt)) throw new InvalidDataException("Embarkation rules name no boat art");
        if (rules.Categories.Intersect(rules.ExcludedCategories).FirstOrDefault() is { } both)
            throw new InvalidDataException($"Embarkation rules both admit and exclude the category {both}");
    }
}
