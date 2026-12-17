using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Optional per-player policy overrides registered by evaluation harnesses (such as the AI arena)
/// to A/B test a single subsystem decision on identical AIs without altering shipped defaults.</summary>
public interface IAiPolicyOverride
{
    string? Option(Simulation sim, int playerId, string key);
}
