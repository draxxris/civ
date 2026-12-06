using Ariel.Content;
using S = Ariel.Content.Schema;

namespace Ariel.Mods.Infrastructure;

/// <summary>What a route costs to keep up on one of its owner's plots, attached to the base route (see "Content
/// attachments" in docs/DESIGN.md). A route without a row costs nothing and never decays.</summary>
public sealed class RouteInfrastructureDef : ContentAttachment<S.RouteDef>
{
    /// <summary>Gold per plot per turn, in hundredths, before the game speed and <c>infrastructure:upkeep_percent</c>.</summary>
    public int UpkeepHundredths { get; init; }
}

/// <summary>What an improvement costs to keep up on one of its owner's plots: the defensive works (forts, bunkers, the
/// sea fort). An improvement without a row costs nothing and never decays.</summary>
public sealed class ImprovementInfrastructureDef : ContentAttachment<S.ImprovementDef>
{
    /// <summary>Gold per plot per turn, in hundredths, before the game speed and <c>infrastructure:upkeep_percent</c>.</summary>
    public int UpkeepHundredths { get; init; }
}
