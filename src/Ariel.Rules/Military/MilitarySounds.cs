using Ariel.Game;
using Ariel.Presentation;

namespace Ariel.Rules.Military;

/// <summary>Cities won, lost and razed, and goodies found, heard by the local player: files under
/// <c>Military/art/sounds</c> (docs/AUDIO.md). Unit sounds play as the map replays moves and fights instead.</summary>
internal sealed class MilitarySounds : ISoundSource
{
    public string Id => "military:sounds";

    public string? Cue(NoticeContext context, DomainEvent e) => e switch
    {
        CityCaptured c when c.Player == context.Player => "military:city_captured",
        CityCaptured c when c.PreviousOwner == context.Player => "military:city_lost",
        CityRazed r when r.Player == context.Player || r.CapturedFrom == context.Player => "military:city_razed",
        GoodyReceived g when context.WasMine(g.Unit) => "military:goody",
        _ => null,
    };
}
