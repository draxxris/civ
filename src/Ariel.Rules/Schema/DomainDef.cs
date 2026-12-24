using System.Collections.Immutable;

namespace Ariel.Content.Schema;

/// <summary>Domain content. All authoritative numbers are integers.</summary>
public sealed class DomainDef : GameContentDef
{
    /// <summary>How the models of the domain's units meet the ground on screen, unless a unit says otherwise
    /// (<see cref="UnitDef.ModelFooting"/>).</summary>
    public UnitFooting ModelFooting { get; init; } = UnitFooting.Ground;

    /// <summary>How high its units' models fly, in percent of a tile's width (<see cref="UnitDef.ModelAltitude"/>).</summary>
    public int ModelAltitude { get; init; } = 0;

    /// <summary>The percentage of a slope its units' hovering models or walking bodies tip by (<see cref="UnitDef.ModelLean"/>).
    /// </summary>
    public int ModelLean { get; init; } = 0;

    /// <summary>How its units' models move in the air (<see cref="UnitDef.ModelMotion"/>).</summary>
    public AirMotion? ModelMotion { get; init; } = null;
}
