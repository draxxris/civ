using System.Collections.Immutable;

namespace Ariel.Content.Schema;

/// <summary>Domain content. All authoritative numbers are integers.</summary>
public sealed class DomainDef : GameContentDef
{
    /// <summary>How the models of the domain's units meet the ground on screen, unless a unit says otherwise
    /// (<see cref="UnitDef.ModelFooting"/>).</summary>
    public UnitFooting ModelFooting { get; init; } = UnitFooting.Ground;
}
