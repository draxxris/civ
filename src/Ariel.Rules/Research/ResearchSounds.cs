using Ariel.Game;
using Ariel.Presentation;

namespace Ariel.Rules.Research;

/// <summary>A technology the local player's team learns, heard: <c>Research/art/sounds/tech_discovered</c>.</summary>
internal sealed class ResearchSounds : ISoundSource
{
    public string Id => "research:sounds";

    public string? Cue(NoticeContext context, DomainEvent e) =>
        e is TechDiscovered t && t.Team == context.Team ? "research:tech_discovered" : null;
}
