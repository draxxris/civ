using System.Collections.Immutable;
using Ariel.Content;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Embarkation;

/// <summary>Which land units may embark onto water on their own, from when, and how they fare afloat. One row,
/// <c>embarkation:rules</c> in <c>data/embarkation.json</c>; the load checks its ids (content references) and
/// <see cref="EmbarkationMod"/> its numbers.</summary>
public sealed class EmbarkationRulesDef : ContentDef
{
    /// <summary>The technology a unit's team must know before the unit may embark.</summary>
    [ContentReference(typeof(S.TechDef), ReferencePart.Values)]
    public string Tech { get; init; } = "";
    /// <summary>The water terrains a unit may embark onto, such as the coast; on any other water (the open ocean) only
    /// ships go.</summary>
    [ContentReference(typeof(S.TerrainDef), ReferencePart.Values)]
    public ImmutableArray<string> Terrains { get; init; } = [];
    /// <summary>When not empty, only unit types in at least one of these categories may embark.</summary>
    [ContentReference(typeof(S.UnitCategoryDef), ReferencePart.Values)]
    public ImmutableArray<string> Categories { get; init; } = [];
    /// <summary>Unit types in any of these categories never embark.</summary>
    [ContentReference(typeof(S.UnitCategoryDef), ReferencePart.Values)]
    public ImmutableArray<string> ExcludedCategories { get; init; } = [];
    /// <summary>Whether animals may embark.</summary>
    public bool Animals { get; init; } = false;
    /// <summary>Whether a land unit afloat has no combat strength, as a civilian has none: it never defends, and an
    /// enemy that enters its plot destroys it without a fight or a capture.</summary>
    public bool Defenceless { get; init; } = true;
    /// <summary>The unit whose model and icon draw an embarked unit.</summary>
    [ContentReference(typeof(S.UnitDef), ReferencePart.Values)]
    public string BoatArt { get; init; } = "";
}
