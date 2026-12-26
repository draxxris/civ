using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Answers <see cref="ICitySiteSurvey"/> with the <see cref="SitePlanner"/> the computer player settles by, for
/// a human player's nation as for a computer's.</summary>
internal sealed class CitySiteSurvey : ICitySiteSurvey
{
    public TileId? Best(Simulation sim, int player, IReadOnlyList<TileId> candidates) =>
        Planner(sim, player).Best(candidates)?.Tile;

    public TileId? Next(Simulation sim, int player, Func<TileId, bool> allowed) =>
        Planner(sim, player).Sites.FirstOrDefault(site => allowed(site.Tile))?.Tile;

    private static SitePlanner Planner(Simulation sim, int player) => new(new AiContext(sim, player), surveying: true);
}
