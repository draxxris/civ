using Ariel.Content;
using Ariel.Game;

namespace Ariel.Mods.Revolution;

public enum CityStabilityStatus { Stable, Warning, Mutiny, Rebellion }

/// <summary>Explicit stability lifecycle phase of a city managed through <see cref="RevolutionCityState"/>.</summary>
public enum RevolutionPhase { Calm, Warning, Mutiny, InRevolt }

/// <summary>Saved city instability. Queries must not attach this component. The unrest a rebellion or an incited
/// revolt leaves (<c>revolution:unrest</c>) and the cooldown before the next rebellion
/// (<c>revolution:rebellion_cooldown</c>) are timers in the base game's store (<see cref="GameRules.Timers"/>).</summary>
public sealed class RevolutionCityState
{
    private int _instabilityIndex;
    private int _lastUpdatedTurn;
    private int _revoltTurns;

    public int InstabilityIndex
    {
        get => _instabilityIndex;
        set => _instabilityIndex = Math.Max(0, value);
    }

    public int LastUpdatedTurn
    {
        get => _lastUpdatedTurn;
        set => _lastUpdatedTurn = Math.Max(0, value);
    }

    /// <summary>Turn ends the city has spent in revolt without calming down in between; see
    /// <c>RevolutionRulesDef.SecessionTurns</c>.</summary>
    public int RevoltTurns
    {
        get => _revoltTurns;
        set => _revoltTurns = Math.Max(0, value);
    }

    /// <summary>Last owner observed for this city state, so any ownership transfer outside capture/secession
    /// still resets instability and revolt counters.</summary>
    public int? TrackedOwner { get; set; }

    public CityStabilityStatus StabilityStatus(int warningThreshold, int mutinyThreshold, int rebellionThreshold,
        bool hasCooldown, bool hasUnrest)
    {
        if (_instabilityIndex >= rebellionThreshold) return hasCooldown ? CityStabilityStatus.Mutiny : CityStabilityStatus.Rebellion;
        if (_instabilityIndex >= mutinyThreshold) return CityStabilityStatus.Mutiny;
        if (_instabilityIndex >= warningThreshold || hasUnrest) return CityStabilityStatus.Warning;
        return CityStabilityStatus.Stable;
    }

    public RevolutionPhase Phase(int warningThreshold, int mutinyThreshold, bool hasUnrest)
    {
        if (_revoltTurns > 0 || hasUnrest) return RevolutionPhase.InRevolt;
        if (_instabilityIndex >= mutinyThreshold) return RevolutionPhase.Mutiny;
        return _instabilityIndex >= warningThreshold ? RevolutionPhase.Warning : RevolutionPhase.Calm;
    }

    public void RecordInstabilityChange(long delta, int turn)
    {
        _instabilityIndex = (int)Math.Clamp(_instabilityIndex + delta, 0, int.MaxValue);
        _lastUpdatedTurn = Math.Max(0, turn);
    }

    /// <summary>Discard the pressure above the threshold and release some more.</summary>
    public void TriggerRebellion(int threshold, int release)
    {
        _instabilityIndex = Math.Max(0, Math.Min(_instabilityIndex, threshold) - release);
    }

    public void Suppress(int reduction)
    {
        _instabilityIndex = Math.Max(0, _instabilityIndex - reduction);
    }

    /// <summary>Active player suppression: reduces instability and clears accumulated revolt turns once the city
    /// is brought below the mutiny threshold.</summary>
    public void ApplySuppression(int reduction, int mutinyThreshold)
    {
        Suppress(reduction);
        if (_instabilityIndex < mutinyThreshold) _revoltTurns = 0;
    }

    public void Incite(int additionalInstability)
    {
        _instabilityIndex = (int)Math.Clamp(_instabilityIndex + additionalInstability, 0, int.MaxValue);
    }

    /// <summary>Advances or clears the secession revolt counter according to unified phase hysteresis.</summary>
    public void AdvanceRevolt(int warningThreshold, int mutinyThreshold, bool hasUnrest, bool canSecede)
    {
        if (!canSecede)
        {
            _revoltTurns = 0;
            return;
        }
        if (_instabilityIndex >= mutinyThreshold || hasUnrest) _revoltTurns++;
        else if (_instabilityIndex < warningThreshold) _revoltTurns = 0;
    }

    /// <summary>Resets all instability and revolt progress for a new city owner.</summary>
    public void ResetForNewOwner(int newOwner)
    {
        _instabilityIndex = 0;
        _lastUpdatedTurn = 0;
        _revoltTurns = 0;
        TrackedOwner = newOwner;
    }
}

public sealed record CityStabilityDescription(int City, int InstabilityIndex, CityStabilityStatus Status,
    int ChangePerTurn, int CooldownTurns, int UnrestTurns, long SuppressionGold, Ledger Ledger)
{
    /// <summary>Turn ends in revolt left before the city breaks away as a new nation, or null while it is not
    /// counting towards that or cannot break away.</summary>
    public int? SecessionTurns { get; init; }
}

/// <summary>City stability queries and rebellion suppression. The service also answers the base game's question how
/// restless a city is (<see cref="ICityUnrest"/>): unrest is the instability index.</summary>
public interface IRevolutionService : ICityUnrest
{
    CityStabilityDescription DescribeCityStability(Simulation sim, int cityId);
    string? ValidateSuppression(Simulation sim, int player, int cityId, int? garrison);
    void Suppress(Simulation sim, int player, int cityId, int? garrison);
    /// <summary>Outside agents start a revolt: raises instability and unrest without spawning units directly.
    /// A city already in disorder is left alone. Returns false when the city cannot be incited.</summary>
    bool Incite(Simulation sim, int cityId);
    /// <summary>Own cities at or above the warning tier, lowest id first. Reads saved instability only, so a caller
    /// never pays for a wellbeing ledger just to count them.</summary>
    IReadOnlyList<int> CitiesAtRisk(Simulation sim, int player);
}

/// <summary>Pay gold, or consume the remaining movement of an owned military garrison.</summary>
public sealed class SuppressRebellionCommand : GameCommand
{
    public int CityId { get; init; }
    public int? Garrison { get; init; }
    public override string? Validate(Simulation sim) => Revolution.Service(sim).ValidateSuppression(sim, Player, CityId, Garrison);
    public override void Apply(Simulation sim) => Revolution.Service(sim).Suppress(sim, Player, CityId, Garrison);
}

internal static class Revolution
{
    internal static IRevolutionService Service(Simulation sim) => sim.Service<IRevolutionService>()
        ?? throw new InvalidOperationException("the Revolution mod is not loaded");
}

/// <summary>RebelPlayer is the barbarian or rebel player that owns the spawned units, or -1 when no legal tile
/// existed and no faction had to be created.</summary>
public sealed record CityRebellionTriggered(int City, int Player, int RebelPlayer,
    IReadOnlyList<int> Units, int InstabilityReleased) : DomainEvent;
public sealed record CityRebellionSuppressed(int City, int Player, int? Garrison, long Gold, int Reduction) : DomainEvent;
