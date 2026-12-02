using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Where a unit could go on its own, as planners filter candidate targets before asking the pathfinder: its
/// own landmass (<see cref="Area"/>, the <see cref="Plot.AreaId"/> it stands on), or any plot when some
/// <see cref="IEmbarkRule"/> lets it embark (<see cref="Embarks"/>). It is a cheap filter, not an answer: a target it
/// keeps may still have no path, and the planner handles that as it handles any failed search. Build it once per unit
/// with <see cref="AiContext.Reach"/> and test many plots against it.</summary>
public readonly record struct UnitReach(int Area, bool Embarks)
{
    /// <summary>Whether a target on <paramref name="plot"/> is worth a path search for this unit.</summary>
    public bool Reaches(Plot plot) => Reaches(plot.AreaId);

    /// <summary>Whether a target on the landmass (or body of water) <paramref name="area"/> is worth a path search.</summary>
    public bool Reaches(int area) => Embarks || area == Area;
}
