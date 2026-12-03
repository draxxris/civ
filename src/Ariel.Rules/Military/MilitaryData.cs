using System.Globalization;
using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Military;

internal static class MilitaryData
{
    internal static S.UnitDef Definition(Simulation sim, Unit unit) => sim.Content.Get<S.UnitDef>(unit.Type);
    internal static S.RuleConstants Constants(Simulation sim) => sim.Content.Get<S.RuleConstantsDef>().All.Single().Values;
    internal static int Raw(Simulation sim, string key, int fallback) =>
        sim.Content.Get<S.RuleConstantsDef>().All.Single().Raw.TryGetValue(key, out var value)
        && int.TryParse(value, NumberStyles.Integer, CultureInfo.InvariantCulture, out var number) ? number : fallback;
    internal static MilitaryUnitState Read(Simulation sim, Unit unit) => unit.Extensions.Get<MilitaryUnitState>(sim.Content) ?? new();
    internal static MilitaryUnitState Edit(Simulation sim, Unit unit)
    {
        var state = unit.Extensions.Get<MilitaryUnitState>(sim.Content);
        if (state is not null) return state;
        state = new(); unit.Extensions.Set(sim.Content, state); return state;
    }
    /// <summary>How the unit stands on its plot (<see cref="UnitCarriage"/>): cargo while aboard a transport, embarked
    /// when a land or sea unit stands on its own where its domain forbids, native otherwise.</summary>
    internal static UnitCarriage Carriage(Simulation sim, Unit unit)
    {
        if (Read(sim, unit).TransportId is not null) return UnitCarriage.Cargo;
        return MovementService.OffDomain(sim, unit, Definition(sim, unit), sim.State.Grid.TileAt(unit.Position))
            ? UnitCarriage.Embarked : UnitCarriage.Native;
    }
    /// <summary>Whether the unit brings combat strength to its plot: its type has strength, and it is not an embarked
    /// unit an <see cref="IEmbarkRule"/> leaves defenceless. Who defends, which plots are walls, and which units an
    /// entering enemy captures all ask this.</summary>
    internal static bool HasCombatStrength(Simulation sim, Unit unit) => Definition(sim, unit).Strength > 0 && !Defenceless(sim, unit);
    /// <summary>Whether the unit stands embarked and some <see cref="IEmbarkRule"/> says it has no combat strength
    /// there (<see cref="IEmbarkRule.Defenceless"/>). Never true, and asks nothing, without embark rules.</summary>
    internal static bool Defenceless(Simulation sim, Unit unit)
    {
        var rules = sim.Rules().EmbarkRules;
        if (rules.Count == 0 || Carriage(sim, unit) != UnitCarriage.Embarked) return false;
        for (int i = 0; i < rules.Count; i++)
            if (rules[i].Defenceless(sim, unit)) return true;
        return false;
    }
    internal static MilitaryPlayerState Player(Simulation sim, int player) => sim.State.PlayerById(player).Extensions.Get<MilitaryPlayerState>(sim.Content) ?? new();
    internal static MilitaryPlayerState EditPlayer(Simulation sim, int player)
    {
        var state = sim.State.PlayerById(player).Extensions.Get<MilitaryPlayerState>(sim.Content);
        if (state is not null) return state;
        state = new(); sim.State.PlayerById(player).Extensions.Set(sim.Content, state); return state;
    }
    internal static bool VisibleEnemy(Simulation sim, int player, Unit other) => Enemy(sim, player, other.Owner)
        && sim.Rules().Visibility.IsUnitVisible(sim, other.Id, sim.TeamOf(player).Id);
    internal static bool Enemy(Simulation sim, int player, int other) => sim.TeamOf(player).Wars.Contains(sim.TeamOf(other).Id);
    internal static bool Friendly(Simulation sim, int player, int? other) => other is { } owner && sim.TeamOf(player).Id == sim.TeamOf(owner).Id;
    internal static IEnumerable<S.PromotionDef> Promotions(Simulation sim, Unit unit) => unit.Promotions.Select(sim.Content.Get<S.PromotionDef>);
    internal static IEnumerable<S.TechDef> Techs(Simulation sim, int player) => sim.TeamOf(player).Techs.Select(sim.Content.Get<S.TechDef>);
    internal static ModifierSink Effects(Simulation sim, Unit unit) => ModifierSink.Collect(new(sim, ModifierScope.Unit, unit.Owner,
        sim.State.CityAt(unit.Position), sim.State.Grid.TileAt(unit.Position), unit, sim.TeamOf(unit.Owner)));
    internal static int Effect(ModifierSink sink, string key) => checked((int)sink.Total("military:" + key));
    internal static void Sight(Simulation sim)
    {
        sim.Rules().Visibility.Recompute(sim);
        sim.Rules().Relations.DiscoverContacts(sim);
    }
    internal static void RemoveUnit(Simulation sim, int unit)
    {
        foreach (int cargo in sim.Rules().Units.CargoUnits(sim, unit)) sim.State.RemoveUnit(cargo);
        sim.State.RemoveUnit(unit);
    }
    /// <summary>Move a unit and its cargo, telling presentation where each went from.</summary>
    internal static void MoveUnit(Simulation sim, int unit, Hex target)
    {
        foreach (int cargo in sim.Rules().Units.CargoUnits(sim, unit)) Relocate(sim, cargo, target);
        Relocate(sim, unit, target);
    }
    private static void Relocate(Simulation sim, int id, Hex target)
    {
        var unit = sim.State.FindUnit(id)!;
        var from = unit.Position;
        sim.State.MoveUnit(id, target);
        sim.Events.Publish(new UnitMoved(id, unit.Owner, from, unit.Position));
    }
    internal static bool CrossesCliff(Simulation sim, TileId from, TileId to) => sim.State.HasCliff(from, to);
    internal static bool CrossesRiver(Simulation sim, TileId from, TileId to) => sim.State.HasRiver(from, to);
    /// <summary>The city's buildings that still work for combat, healing and cargo: not obsolete, and with their civics
    /// active where they need them, in ordinal order. Combat previews ask it of the same cities again and again, so a
    /// read epoch keeps one answer per city.</summary>
    internal static IReadOnlyList<S.BuildingDef> Buildings(Simulation sim, City city) =>
        WorkingBuildings.GetOrAdd(sim, city.Id, city, static (sim, _, city) => BuildingsUncached(sim, city));
    private static readonly ReadEpochMemo<int, S.BuildingDef[]> WorkingBuildings = new();
    private static S.BuildingDef[] BuildingsUncached(Simulation sim, City city) => city.Buildings.Order(StringComparer.Ordinal)
        .Select(sim.Content.Get<S.BuildingDef>).Where(b => b.ObsoleteTech is null || !sim.KnowsTech(city.Owner, b.ObsoleteTech))
        .Where(b => !b.RequiresActiveCivics || sim.Content.Requirements.EvaluateKind(b.Requirements, new(sim, city.Owner, city, sim.State.Grid.TileAt(city.Position)), "civic").Success)
        .ToArray();
}

/// <summary>Promotions remain data, never permanently baked into the unit's base definition.
/// <para>Every unit calculation adds its promotions' lines, and a promotion's lines depend on its definition alone,
/// so each definition's lines are built once (<see cref="LinesOf"/>): their keys are not concatenated again for every
/// unit and promotion.</para></summary>
internal sealed class PromotionEffects : IModifierSource
{
    /// <summary>Only unit calculations.</summary>
    public bool ContributesTo(ModifierScope scope) => scope == ModifierScope.Unit;
    public void Contribute(ModifierContext context, ModifierSink sink)
    {
        if (context.Scope != ModifierScope.Unit || context.Unit is not { } unit) return;
        foreach (var p in MilitaryData.Promotions(context.Sim, unit))
            foreach (var (key, amount) in LinesOf(p)) sink.Add(p.Id, key, amount);
    }
    /// <summary>The promotion's non-zero lines in contribution order: the numbers, then each map in key order. The
    /// sink drops a zero line, so these are exactly the lines adding every field would make.</summary>
    private static (string Key, long Amount)[] LinesOf(S.PromotionDef p) => Lines.GetValue(p, static p =>
    {
        var lines = new List<(string, long)>();
        AddNumbers(p, lines);
        AddMap("terrain_attack:", p.TerrainAttacks, lines);
        AddMap("terrain_defense:", p.TerrainDefenses, lines);
        AddMap("feature_attack:", p.FeatureAttacks, lines);
        AddMap("feature_defense:", p.FeatureDefenses, lines);
        AddMap("combat_type:", p.CombatTypeModifiers, lines);
        AddMap("domain:", p.DomainMods, lines);
        return lines.ToArray();
    });
    private static readonly System.Runtime.CompilerServices.ConditionalWeakTable<S.PromotionDef, (string Key, long Amount)[]> Lines = new();
    private static void AddNumbers(S.PromotionDef p, List<(string, long)> lines)
    {
        var values = new (string Key, int Value)[] {
            ("combat_percent", p.CombatPercent), ("city_attack", p.CityAttack), ("city_defense", p.CityDefense),
            ("hills_attack", p.HillsAttack), ("hills_defense", p.HillsDefense), ("moves", p.MovesChange),
            ("move_discount", p.MoveDiscountChange), ("first_strikes", p.FirstStrikesChange), ("chance_first_strikes", p.ChanceFirstStrikesChange),
            ("withdrawal", p.WithdrawalChange), ("collateral_percent", p.CollateralDamageChange), ("collateral_protection", p.CollateralDamageProtection),
            ("friendly_heal", p.FriendlyHealChange), ("neutral_heal", p.NeutralHealChange), ("enemy_heal", p.EnemyHealChange),
            ("same_tile_heal", p.SameTileHealChange), ("adjacent_heal", p.AdjacentTileHealChange), ("upgrade_discount", p.UpgradeDiscount),
            ("experience_percent", p.ExperiencePercent), ("kamikaze", p.KamikazePercent), ("pillage_percent", p.PillageChange),
            ("bombard_rate", p.BombardRateChange), ("cargo", p.CargoChange),
            ("air_range", p.AirRangeChange), ("intercept", p.InterceptChange), ("evasion", p.EvasionChange),
            ("first_strike_immune", p.ImmuneToFirstStrikes ? 1 : 0), ("river_attack", p.RiverAttack ? 1 : 0),
            ("amphibious", p.Amphibious ? 1 : 0), ("blitz", p.Blitz ? 1 : 0), ("always_heal", p.AlwaysHeal ? 1 : 0),
            ("enemy_route", p.EnemyRoute ? 1 : 0), ("move_peaks", p.CanMovePeaks ? 1 : 0), ("zone_control", p.ZoneOfControl ? 1 : 0) };
        foreach (var (key, value) in values) if (value != 0) lines.Add(("military:" + key, value));
    }
    private static void AddMap(string prefix, IReadOnlyDictionary<string, int> map, List<(string, long)> lines)
    {
        foreach (var pair in map.OrderBy(p => p.Key, StringComparer.Ordinal))
            if (pair.Value != 0) lines.Add(("military:" + prefix + pair.Key, pair.Value));
    }
}
