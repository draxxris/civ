using System.Collections.Immutable;

namespace Ariel.Content.Schema;

/// <summary>Unit content. All authoritative numbers are integers.</summary>
[ContentLeafKind("unit"), ContentLeafKind("unit-class")]
public sealed class UnitDef : GameContentDef
{
    [ContentReference(typeof(BonusDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> BonusProductionModifiers { get; init; } = ImmutableDictionary<string, int>.Empty;
    [ContentReference(typeof(BuildingDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, bool> ConstructibleBuildings { get; init; } = ImmutableDictionary<string, bool>.Empty;
    [ContentReference(typeof(BuildDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, bool> Builds { get; init; } = ImmutableDictionary<string, bool>.Empty;
    [ContentReference(typeof(UnitDef), ReferencePart.Values)]
    public string? Capture { get; init; } = null;
    [ContentReference(typeof(UnitCombatDef), ReferencePart.Values)]
    public string? CombatType { get; init; } = null;
    [ContentReference(typeof(DomainDef), ReferencePart.Values)]
    public string? Domain { get; init; } = null;
    [ContentReference(typeof(DomainDef), ReferencePart.Values)]
    public string? CargoDomain { get; init; } = null;
    [ContentReference(typeof(DomainDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> DomainMods { get; init; } = ImmutableDictionary<string, int>.Empty;
    [ContentReference(typeof(FeatureDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> FeatureAttacks { get; init; } = ImmutableDictionary<string, int>.Empty;
    [ContentReference(typeof(FeatureDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> FeatureDefenses { get; init; } = ImmutableDictionary<string, int>.Empty;
    [ContentReference(typeof(FeatureDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, bool> FeatureImpassables { get; init; } = ImmutableDictionary<string, bool>.Empty;
    [ContentReference(typeof(UnitDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> FlankingStrikes { get; init; } = ImmutableDictionary<string, int>.Empty;
    public ImmutableDictionary<string, int> Flavors { get; init; } = ImmutableDictionary<string, int>.Empty;
    [ContentReference(typeof(TechDef), ReferencePart.Values)]
    public string? ForceObsoleteTech { get; init; } = null;
    [ContentReference(typeof(PromotionDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, bool> FreePromotions { get; init; } = ImmutableDictionary<string, bool>.Empty;
    [ContentReference(typeof(InvisibilityDef), ReferencePart.Values)]
    public string? Invisibility { get; init; } = null;
    [ContentReference(typeof(TraitDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> TraitProductionModifiers { get; init; } = ImmutableDictionary<string, int>.Empty;
    [ContentReference(typeof(InvisibilityDef), ReferencePart.Values)]
    public ImmutableArray<string> VisibleInvisibilityTypes { get; init; } = [];
    [ContentReference(typeof(UnitCategoryDef), ReferencePart.Values)]
    public ImmutableArray<string> Categories { get; init; } = [];
    [ContentReference(typeof(UnitCategoryDef), ReferencePart.Values)]
    public ImmutableArray<string> CargoCategories { get; init; } = [];
    [ContentReference(typeof(TerrainDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> TerrainAttacks { get; init; } = ImmutableDictionary<string, int>.Empty;
    [ContentReference(typeof(TerrainDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, bool> TerrainImpassables { get; init; } = ImmutableDictionary<string, bool>.Empty;
    [ContentReference(typeof(TerrainDef), ReferencePart.Keys)]
    [ContentReference(typeof(TechDef), ReferencePart.Values)]
    public ImmutableDictionary<string, string?> TerrainPassableTechs { get; init; } = ImmutableDictionary<string, string?>.Empty;
    [ContentReference(typeof(UnitAiDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, bool> UnitAiTypes { get; init; } = ImmutableDictionary<string, bool>.Empty;
    [ContentReference(typeof(UnitDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> UnitAttackModifiers { get; init; } = ImmutableDictionary<string, int>.Empty;
    [ContentReference(typeof(UnitDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> UnitDefenseModifiers { get; init; } = ImmutableDictionary<string, int>.Empty;
    [ContentReference(typeof(UnitDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, bool> Upgrades { get; init; } = ImmutableDictionary<string, bool>.Empty;
    [ContentReference(typeof(UnitCombatDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> CollateralImmuneCombatTypes { get; init; } = ImmutableDictionary<string, int>.Empty;
    [ContentReference(typeof(UnitCombatDef), ReferencePart.Keys)]
    public ImmutableDictionary<string, int> CombatTypeModifiers { get; init; } = ImmutableDictionary<string, int>.Empty;
    public bool AlwaysHostile { get; init; } = false;
    public bool Animal { get; init; } = false;
    public bool CanMoveAllTerrain { get; init; } = false;
    public bool CanMoveImpassable { get; init; } = false;
    public bool FirstStrikeImmune { get; init; } = false;
    public bool FlatMovementCost { get; init; } = false;
    public bool FoodProduction { get; init; } = false;
    public bool CanFoundCity { get; init; } = false;
    public bool GoldenAge { get; init; } = false;
    public bool HiddenNationality { get; init; } = false;
    public bool IgnoreBuildingDefense { get; init; } = false;
    public bool IgnoreTerrainCost { get; init; } = false;
    public bool Invisible { get; init; } = false;
    public bool MilitaryHappiness { get; init; } = false;
    public bool MilitaryProduction { get; init; } = false;
    public bool MilitarySupport { get; init; } = false;
    public bool NoBadGoodies { get; init; } = false;
    public bool NoCapture { get; init; } = false;
    public bool NoDefensiveBonus { get; init; } = false;
    public bool NoRevealMap { get; init; } = false;
    public bool NukeImmune { get; init; } = false;
    public bool OnlyDefensive { get; init; } = false;
    public bool Pillage { get; init; } = false;
    public bool RivalTerritory { get; init; } = false;
    public bool Suicide { get; init; } = false;
    public int AdvancedStartCost { get; init; } = 0;
    public int AdvancedStartCostIncrease { get; init; } = 0;
    public int AirCombat { get; init; } = 0;
    public int AirUnitCap { get; init; } = 0;
    public int AnimalCombat { get; init; } = 0;
    public int BaseTrade { get; init; } = 0;
    public int BombardRate { get; init; } = 0;
    public int Cargo { get; init; } = 0;
    public int ChanceFirstStrikes { get; init; } = 0;
    public int CityAttack { get; init; } = 0;
    public int CityDefense { get; init; } = 0;
    public int CollateralDamage { get; init; } = 0;
    public int CollateralDamageLimit { get; init; } = 0;
    public int CollateralDamageMaxUnits { get; init; } = 0;
    public int Strength { get; init; } = 0;
    public int CombatLimit { get; init; } = 0;
    public int Conscription { get; init; } = 0;
    public int Cost { get; init; } = 0;
    public int BombRange { get; init; } = 0;
    public int ExtraCost { get; init; } = 0;
    public int FirstStrikes { get; init; } = 0;
    public int HillsAttack { get; init; } = 0;
    public int HillsDefense { get; init; } = 0;
    public int HurryCostModifier { get; init; } = 0;
    public int InterceptionPercent { get; init; } = 0;
    /// <summary>How large the unit's model is drawn, in percent of the usual size, which fits every model to one tile alike.</summary>
    public int ModelSize { get; init; } = 100;
    /// <summary>How far the unit's model is moved along its own length, in percent of a tile's width (positive toward the bow),
    /// to seat a model whose hull sits off the middle of its picture. It turns with the unit, and is not scaled by
    /// <see cref="ModelSize"/>. Kept within ±<see cref="MaxModelShift"/>.</summary>
    public int ModelShift { get; init; } = 0;
    /// <summary>The most a model may be shifted either way (<see cref="ModelShift"/>), in percent of a tile's width.</summary>
    public const int MaxModelShift = 50;
    /// <summary>How far the unit's model sits below the surface it stands on, in percent of a tile's width: the draught of a
    /// hull modelled down to its keel, so the water meets its side. Not scaled by <see cref="ModelSize"/>. From 0 to
    /// <see cref="MaxModelDraft"/>.</summary>
    public int ModelDraft { get; init; } = 0;
    /// <summary>The deepest a model may sit (<see cref="ModelDraft"/>), in percent of a tile's width.</summary>
    public const int MaxModelDraft = 25;
    /// <summary>How the unit's model meets the ground on screen; null for its domain's way
    /// (<see cref="DomainDef.ModelFooting"/>).</summary>
    public UnitFooting? ModelFooting { get; init; } = null;

    /// <summary>How high a hovering model flies above its authored height, in percent of a tile's width; null takes the
    /// domain's (<see cref="DomainDef.ModelAltitude"/>). Grounded models ignore it.</summary>
    public int? ModelAltitude { get; init; } = null;

    /// <summary>The percentage of the ground's slope that a hovering model or a walker's body tips by; null takes the
    /// domain's (<see cref="DomainDef.ModelLean"/>). Vehicles settle flat on the slope whatever this says.</summary>
    public int? ModelLean { get; init; } = null;
    /// <summary>How the unit's model moves as a ship on screen: it bobs, leaves a wake under way, rows any oars it has, fights
    /// and sinks in the ways named here. Null for a unit drawn without any of it.</summary>
    public ShipAnimation? ShipAnimation { get; init; } = null;
    /// <summary>What the unit's model is drawn firing when it strikes a blow, from the model's <c>muzzle*</c> nodes or, without
    /// any, from an estimated point. None for a unit that fights by touch, or that a ship or siege animation already covers.</summary>
    public UnitWeapon ModelWeapon { get; init; } = UnitWeapon.None;
    public int Moves { get; init; } = 0;
    public int NukeRange { get; init; } = 0;
    public int TotalCargo { get; init; } = 0;
    public int TradeMultiplier { get; init; } = 0;
    public int WithdrawalPercent { get; init; } = 0;
    public int WorkRate { get; init; } = 0;
    public int AttackExperience { get; init; } = 0;
    public int DefenseExperience { get; init; } = 0;
    [ContentReference(typeof(UnitDef))]
    public string DefaultUnit { get; init; } = "";
    public ClassLimits Limits { get; init; } = new();
    [ContentReference(typeof(UnitAiDef))]
    public string? DefaultUnitAi { get; init; }
}

/// <summary>The ways a ship's model moves (<see cref="UnitDef.ShipAnimation"/>). Presentation only: no rule reads it.</summary>
public sealed record ShipAnimation
{
    public ShipAttack Attack { get; init; } = ShipAttack.None;
    public ShipSinking Sinking { get; init; } = ShipSinking.Capsize;
}

/// <summary>What a unit's model fires on screen (<see cref="UnitDef.ModelWeapon"/>). Presentation only: no rule reads it.</summary>
[System.Text.Json.Serialization.JsonConverter(typeof(Ariel.Content.CamelCaseEnumConverter<UnitWeapon>))]
public enum UnitWeapon
{
    None,
    Arrows,
    /// <summary>One flash and a cloud of powder smoke.</summary>
    Musket,
    /// <summary>A short burst of tracers.</summary>
    Rifle,
    /// <summary>A long stream of tracers.</summary>
    MachineGun,
    /// <summary>A flat, fast shell.</summary>
    Cannon,
    /// <summary>A lobbed shell.</summary>
    Artillery,
    Missile,
    /// <summary>Bombs dropped from under the model.</summary>
    Bomb,
    /// <summary>A charge at the muzzle, then a bolt.</summary>
    Plasma,
}

/// <summary>How a unit's model meets the ground.</summary>
[System.Text.Json.Serialization.JsonConverter(typeof(Ariel.Content.CamelCaseEnumConverter<UnitFooting>))]
public enum UnitFooting
{
    /// <summary>It stands on the ground, its base a hair below the surface.</summary>
    Ground,
    /// <summary>Its model carries its own flat ground plate, which rests on the surface.</summary>
    Surface,
    /// <summary>It flies or floats over the ground, at the height the model was made at.</summary>
    Hover,
}

/// <summary>How a ship strikes. Each gun or archer is an empty model node named <c>muzzle*</c>.</summary>
[System.Text.Json.Serialization.JsonConverter(typeof(Ariel.Content.CamelCaseEnumConverter<ShipAttack>))]
public enum ShipAttack
{
    /// <summary>Unarmed: it moves, idles and sinks, and shows no blow of its own.</summary>
    None,
    /// <summary>Turns side-on and looses a volley of arrows from the near side, arcing onto the enemy.</summary>
    Arrows,
    /// <summary>Turns side-on and fires the guns of the near side: flashes, white smoke and a roll away from the shot.</summary>
    Broadside,
    /// <summary>Fires shells. <c>turret_N</c> nodes train on the enemy and fire from the muzzles under them; muzzles outside a
    /// turret are fixed, on the sides of the hull or in the bows.</summary>
    Guns,
    /// <summary>Guns as above that charge with a glow and throw fast rods.</summary>
    Railgun,
    /// <summary>Sends torpedoes from the bow, running under the surface to the enemy.</summary>
    Torpedo,
}

/// <summary>How a sunk ship goes down.</summary>
[System.Text.Json.Serialization.JsonConverter(typeof(Ariel.Content.CamelCaseEnumConverter<ShipSinking>))]
public enum ShipSinking
{
    /// <summary>Rolls onto its side and sinks.</summary>
    Capsize,
    /// <summary>One end rises as the ship slides under.</summary>
    Founder,
    /// <summary>A submarine: it settles level and goes under in a burst of bubbles.</summary>
    Dive,
}
