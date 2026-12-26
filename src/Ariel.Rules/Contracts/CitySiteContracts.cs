namespace Ariel.Game;

/// <summary>The computer player's judgement of city sites with the whole map known, answered by the <c>ai</c> module and
/// asked by a simulated start. Neither question changes state or uses the game's random stream.</summary>
public interface ICitySiteSurvey
{
    /// <summary>The best of <paramref name="candidates"/> for the player's next city, however good, or null when there is
    /// none: how a capital is chosen.</summary>
    TileId? Best(Simulation sim, int player, IReadOnlyList<TileId> candidates);
    /// <summary>Where the computer player would put the player's next city among the sites
    /// <paramref name="allowed"/> accepts, or null when it sees none worth founding.</summary>
    TileId? Next(Simulation sim, int player, Func<TileId, bool> allowed);
}
