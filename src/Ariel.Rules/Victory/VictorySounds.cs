using Ariel.Game;
using Ariel.Presentation;

namespace Ariel.Rules.Victory;

/// <summary>The end of the game, heard by everyone: <c>Victory/art/sounds/victory</c> for the winning team,
/// <c>defeat</c> for the rest.</summary>
internal sealed class VictorySounds : ISoundSource
{
    public string Id => "victory:sounds";

    public string? Cue(NoticeContext context, DomainEvent e) =>
        e is VictoryAchieved v ? v.Team == context.Team ? "victory:victory" : "victory:defeat" : null;
}
