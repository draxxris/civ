using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Presentation;

namespace Ariel.Rules.Cities;

/// <summary>The local player's cities and eras, heard: files under <c>Cities/art/sounds</c> (docs/AUDIO.md).</summary>
internal sealed class CitySounds : ISoundSource
{
    public string Id => "cities:sounds";

    public string? Cue(NoticeContext context, DomainEvent e) => e switch
    {
        EraEntered era when era.Player == context.Player => "cities:era_entered",
        CityFounded c when c.Player == context.Player => "cities:city_founded",
        CityGrew g when context.OwnsCity(g.City) => "cities:city_grew",
        BuildingCompleted b when context.OwnsCity(b.City) =>
            context.Sim.Content.TryGet<BuildingDef>(b.Building, out var building) && CityBuildingRules.IsWonder(building)
                ? "cities:wonder_completed" : "cities:building_completed",
        CitySeceded s when s.PreviousOwner == context.Player => "cities:city_seceded",
        _ => null,
    };
}
