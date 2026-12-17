using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>High-level strategic archetype derived from a leader's traits and flavors (or overridden in the arena).</summary>
public enum PersonalityArchetype { Balanced, Aggressive, Scientific, Cultural, Economic, Expansionist }

/// <summary>Data-driven leader personality (axes 0..100, 50 = neutral) derived from <see cref="LeaderDef"/>.
/// Tilts strategic posture, research, buildings, wonders, war appetite, and city focus without breaking core survival.</summary>
public sealed record AiPersonality(
    PersonalityArchetype Archetype,
    int Aggression,
    int Science,
    int Culture,
    int Economy,
    int Expansion)
{
    public static readonly AiPersonality Balanced = new(PersonalityArchetype.Balanced, 50, 50, 50, 50, 50);

    public static AiPersonality FromLeader(LeaderDef? leader, string? overrideName = null)
    {
        if (!string.IsNullOrWhiteSpace(overrideName) && TryPreset(overrideName, out var preset))
            return preset;
        if (leader is null) return Balanced;

        int Flavor(string key) => leader.Flavors.GetValueOrDefault(key);

        int military = Flavor("military");
        int science = Flavor("science");
        int culture = Flavor("culture");
        int religion = Flavor("religion");
        int gold = Flavor("gold");
        int production = Flavor("production");
        int growth = Flavor("growth");

        int peaceScore = Math.Clamp(10 - leader.BasePeaceWeight, 0, 10);
        int unitScore = Math.Clamp((leader.BuildUnitProbability - 15) * 10 / 25, 0, 10);
        int warRandScore = leader.MaxWarRand <= 0 ? 5 : Math.Clamp((200 - leader.MaxWarRand) * 10 / 150, 0, 10);

        int aggression = Math.Clamp(15 + military * 4 + peaceScore * 2 + unitScore * 2 + warRandScore * 2, 10, 95);
        int sciAxis = Math.Clamp(30 + science * 7, 15, 95);
        int culAxis = Math.Clamp(20 + culture * 6 + religion * 3 + Math.Min(50, leader.WonderConstructRand) * 2 / 5, 15, 95);
        int econAxis = Math.Clamp(30 + gold * 5 + production * 4, 15, 95);
        int expAxis = Math.Clamp(30 + growth * 6 + production * 2, 15, 95);

        var archetype = DominantArchetype(aggression, sciAxis, culAxis, econAxis, expAxis);
        return new(archetype, aggression, sciAxis, culAxis, econAxis, expAxis);
    }

    private static bool TryPreset(string name, out AiPersonality preset)
    {
        preset = name.Trim().ToLowerInvariant() switch
        {
            "aggressive" or "military" or "warmonger" => new(PersonalityArchetype.Aggressive, 90, 40, 25, 45, 55),
            "scientific" or "science" or "tech" => new(PersonalityArchetype.Scientific, 25, 92, 45, 60, 50),
            "cultural" or "culture" or "wonder" => new(PersonalityArchetype.Cultural, 25, 50, 92, 50, 45),
            "economic" or "economy" or "commercial" => new(PersonalityArchetype.Economic, 40, 60, 45, 90, 55),
            "expansionist" or "expansion" or "growth" => new(PersonalityArchetype.Expansionist, 55, 45, 35, 50, 90),
            "balanced" or "neutral" => Balanced,
            _ => null!,
        };
        return preset is not null;
    }

    private static PersonalityArchetype DominantArchetype(int aggression, int science, int culture, int economy, int expansion)
    {
        int best = 60;
        var pick = PersonalityArchetype.Balanced;
        void Check(int score, PersonalityArchetype kind)
        {
            if (score > best) { best = score; pick = kind; }
        }
        Check(aggression, PersonalityArchetype.Aggressive);
        Check(science, PersonalityArchetype.Scientific);
        Check(culture, PersonalityArchetype.Cultural);
        Check(economy, PersonalityArchetype.Economic);
        Check(expansion, PersonalityArchetype.Expansionist);
        return pick;
    }

    /// <summary>Additive war power-ratio shift (percent): negative makes the leader declare war more readily.</summary>
    public int WarPowerShift => (50 - Aggression) * 3 / 8;

    /// <summary>Multiplier (percent, 85..125) applied to <see cref="ArmyPlan.FieldTarget"/>.</summary>
    public int ArmyTargetPercent => Math.Clamp(100 + (Aggression - 50) * 5 / 8, 85, 125);

    /// <summary>Score bonus applied to a tech in <see cref="ResearchPlanner"/> based on flavor alignment.</summary>
    public long TechBonus(TechDef tech)
    {
        long bonus = 0;
        if (tech.Flavors.TryGetValue("military", out int mil)) bonus += mil * (Aggression - 40) * 2 / 5;
        if (tech.Flavors.TryGetValue("science", out int sci)) bonus += sci * (Science - 40) * 2 / 5;
        if (tech.Flavors.TryGetValue("culture", out int cul)) bonus += cul * (Culture - 40) * 2 / 5;
        if (tech.Flavors.TryGetValue("religion", out int rel)) bonus += rel * (Culture - 45) / 4;
        if (tech.Flavors.TryGetValue("gold", out int gld)) bonus += gld * (Economy - 40) / 3;
        if (tech.Flavors.TryGetValue("production", out int prd)) bonus += prd * (Economy - 45) / 4;
        if (tech.Flavors.TryGetValue("growth", out int grw)) bonus += grw * (Expansion - 40) / 3;
        return Math.Clamp(bonus, -30, 120);
    }

    /// <summary>Score bonus applied to a building or wonder in <see cref="CityPlanner"/>.</summary>
    public long BuildingBonus(BuildingDef b)
    {
        long bonus = 0;
        bool isWonder = b.Limits.World >= 0 || b.Limits.Player == 1;
        if (Science > 55)
        {
            long sciSignal = b.CommerceModifiers.Research + b.CommerceChanges.Research * 3
                + (b.SpecialistSlots.GetValueOrDefault("foundation:specialist_scientist") > 0 ? 15 : 0);
            if (sciSignal > 0) bonus += sciSignal * (Science - 50) / 25;
        }
        if (Culture > 55)
        {
            long culSignal = b.CommerceModifiers.Culture + b.CommerceChanges.Culture * 3 + (isWonder ? 25 : 0);
            if (culSignal > 0) bonus += culSignal * (Culture - 50) / 25;
        }
        if (Aggression > 55)
        {
            long xp = b.Experience + b.GlobalExperience
                + b.DomainFreeExperiences.Values.Sum()
                + Math.Min(6, b.UnitCombatFreeExperiences.Values.Sum());
            long milSignal = xp * 5 + b.MilitaryProductionModifier + b.YieldModifiers.Production;
            if (milSignal > 0) bonus += milSignal * (Aggression - 50) / 25;
        }
        if (Economy > 55)
        {
            long econSignal = b.CommerceModifiers.Gold + b.CommerceChanges.Gold * 3 + b.YieldModifiers.Production;
            if (econSignal > 0) bonus += econSignal * (Economy - 50) / 25;
        }
        return Math.Clamp(bonus, 0, 90);
    }

    /// <summary>Below this many cities the empire stays in <see cref="StrategicPosture.Expand"/>
    /// (<see cref="StrategyStateMachine"/>): three for a balanced leader, one more or fewer as expansion outweighs or
    /// trails the leader's strongest peaceful interest, between two and five.</summary>
    public int ExpandCityLimit => Math.Clamp(3 + (Expansion - Math.Max(Science, Math.Max(Culture, Economy))) / 30, 2, 5);

    /// <summary>Preferred victory goal based on the leader's archetype.</summary>
    public string PreferredVictory => Archetype switch
    {
        PersonalityArchetype.Aggressive => "victory:domination",
        PersonalityArchetype.Scientific => "victory:science",
        PersonalityArchetype.Cultural => "victory:culture",
        _ => "victory:science",
    };
}
