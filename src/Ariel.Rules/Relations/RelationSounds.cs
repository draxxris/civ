using Ariel.Game;
using Ariel.Presentation;

namespace Ariel.Rules.Relations;

/// <summary>Contact, war and peace involving the local player's team, heard: files under
/// <c>Relations/art/sounds</c> (docs/AUDIO.md).</summary>
internal sealed class RelationSounds : ISoundSource
{
    public string Id => "relations:sounds";

    public string? Cue(NoticeContext context, DomainEvent e) => e switch
    {
        TeamsMet m when m.FirstTeam == context.Team || m.SecondTeam == context.Team => "relations:first_contact",
        WarDeclared w when w.DefenderTeam == context.Team => "relations:war_declared_on_us",
        WarDeclared w when w.AggressorTeam == context.Team => "relations:war_declared",
        PeaceSigned p when p.FirstTeam == context.Team || p.SecondTeam == context.Team => "relations:peace_signed",
        _ => null,
    };
}
