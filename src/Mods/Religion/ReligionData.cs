using System.Collections.Immutable;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Mods.Religion;

internal static class ReligionData
{
    /// <summary>The unit AI role that marks a unit as a missionary, kept in one place: a rename must not silently
    /// disable validation in a second file.</summary>
    internal const string MissionaryUnitAi = "military:unitai_missionary";
    internal static ReligionGameState Game(Simulation sim) => sim.State.Extensions.Get<ReligionGameState>(sim.Content) ?? new();
    internal static ReligionGameState EditGame(Simulation sim)
    {
        var state = sim.State.Extensions.Get<ReligionGameState>(sim.Content);
        if (state is not null) return state;
        state = new(); sim.State.Extensions.Set(sim.Content, state); return state;
    }
    internal static ReligionPlayerState Player(Simulation sim, int player) => sim.State.PlayerById(player).Extensions.Get<ReligionPlayerState>(sim.Content) ?? new();
    internal static ReligionPlayerState EditPlayer(Simulation sim, int player)
    {
        var owner = sim.State.PlayerById(player);
        var state = owner.Extensions.Get<ReligionPlayerState>(sim.Content);
        if (state is not null) return state;
        state = new(); owner.Extensions.Set(sim.Content, state); return state;
    }
    internal static IReadOnlyList<string> Present(Simulation sim, City city) => city.Extensions.Get<ReligionCityState>(sim.Content)?.Religions.ToArray() ?? [];
    internal static int Count(Simulation sim, City city) => city.Extensions.Get<ReligionCityState>(sim.Content)?.Religions.Count ?? 0;
    internal static bool Has(Simulation sim, City city, string religion) => city.Extensions.Get<ReligionCityState>(sim.Content)?.Religions.Contains(religion) == true;
    internal static void Add(Simulation sim, City city, string religion)
    {
        var state = city.Extensions.Get<ReligionCityState>(sim.Content);
        if (state is null) { state = new(); city.Extensions.Set(sim.Content, state); }
        if (state.Religions.Add(religion)) sim.Events.Publish(new ReligionSpread(religion, city.Id));
    }
    internal static void Remove(Simulation sim, City city, string religion, string reason)
    {
        if (city.Extensions.Get<ReligionCityState>(sim.Content)?.Religions.Remove(religion) == true)
            sim.Events.Publish(new ReligionRemoved(religion, city.Id, reason));
    }
    /// <summary>Buildings whose religion presence requirements <paramref name="removed"/> no longer satisfies, which
    /// is what the production validator would now reject for religion reasons. Wonders are included, as in the source
    /// rules.</summary>
    internal static BuildingDef[] InvalidatedBuildings(Simulation sim, City city, IReadOnlyList<string> removed)
    {
        var remaining = Present(sim, city).Where(r => !removed.Contains(r, StringComparer.Ordinal)).ToArray();
        return city.Buildings.Order(StringComparer.Ordinal).Select(sim.Content.Get<BuildingDef>)
            .Where(b => !ReligionSupported(sim.Content, b, remaining)).ToArray();
    }
    /// <summary>Only religion requirements can be broken by a faith leaving; lost resources never destroy buildings,
    /// so every other branch counts as satisfied here. Religion alternatives are honoured: one surviving faith keeps
    /// a building whose requirement is "this religion or that one".</summary>
    private static bool ReligionSupported(ContentDb content, BuildingDef building, IReadOnlyList<string> remaining)
    {
        // Being free from the state religion only relaxes state matching; the faith itself must still be present.
        if (Building(content, building.Id).Religion is { } faith && !remaining.Contains(faith, StringComparer.Ordinal)) return false;
        return ReligionSupported(building.Requirements ?? new Ariel.Content.Requirement.All([]), remaining);
    }
    private static bool ReligionSupported(Ariel.Content.Requirement requirement, IReadOnlyList<string> remaining) => requirement switch
    {
        // Only presence leaves can be broken by a faith leaving the city. State-religion (1), holy-city (2) and
        // unknown parameters describe player choices or other states, which the source rules do not purge for either
        // (CvCity.cpp:20736-20744 selects buildings by getPrereqReligion, the presence requirement).
        Ariel.Content.Requirement.Leaf leaf => leaf.Kind != "religion" || leaf.Param is not (null or 0)
            || remaining.Contains(leaf.Id, StringComparer.Ordinal),
        Ariel.Content.Requirement.All all => all.Items.All(item => ReligionSupported(item, remaining)),
        Ariel.Content.Requirement.Any any => any.Items.Any(item => ReligionSupported(item, remaining)),
        Ariel.Content.Requirement.Not not => !ReligionSupported(not.Item, remaining),
        _ => true,
    };
    internal static int? HolyCity(Simulation sim, string religion)
    {
        var founding = Game(sim).Founded.GetValueOrDefault(religion);
        return founding is not null && sim.State.FindCity(founding.HolyCity) is not null ? founding.HolyCity : null;
    }
    private static readonly CivicReligionDef NoRules = new();
    /// <summary>The player's civics in ordinal id order, each with what it means to religion (its
    /// <see cref="CivicReligionDef"/> attachment, or no effect at all without one).</summary>
    internal static IEnumerable<HeldCivic> Civics(Simulation sim, int player) => sim.State.PlayerById(player).Civics.Values
        .Order(StringComparer.Ordinal).Select(id => new HeldCivic(id, sim.Content.Attachment<CivicReligionDef>(id) ?? NoRules));
    internal static string? StateReligion(Simulation sim, int player) => RequiresStateReligion(sim, player) ? Player(sim, player).LastStateReligion : null;
    // Whether any civic the player holds requires a state religion. The order of the civics does not matter here, so
    // they are not sorted: every religion and unit calculation asks this.
    private static bool RequiresStateReligion(Simulation sim, int player)
    {
        foreach (var id in sim.State.PlayerById(player).Civics.Values)
            if ((sim.Content.Attachment<CivicReligionDef>(id) ?? NoRules).RequiresStateReligion) return true;
        return false;
    }
    /// <summary>Buildings the city actually runs, empire grants, replacement and power included.</summary>
    internal static IReadOnlyList<BuildingDef> Active(Simulation sim, City city) => CityBuildingRules.Running(sim, city);
    /// <summary>What a building means to religion.</summary>
    internal static BuildingReligionDef Building(ContentDb content, string building) =>
        content.Attachment<BuildingReligionDef>(building) ?? BuildingReligionDef.None;
    /// <summary>What a unit means to religion.</summary>
    internal static UnitReligionDef Unit(ContentDb content, string unit) => content.Attachment<UnitReligionDef>(unit) ?? UnitReligionDef.None;
    /// <summary>The faiths a unit spreads, with each mission's chance.</summary>
    internal static ImmutableDictionary<string, int> Spreads(ContentDb content, string unit) => Unit(content, unit).ReligionSpreads;
    /// <summary>Whether the unit performs inquisitions.</summary>
    internal static bool IsInquisitor(ContentDb content, string unit) => Unit(content, unit).Inquisitor;
    /// <summary>The religion rule constants, each at its default when the row leaves it out.</summary>
    internal static RuleConstantsReligionDef Rules(Simulation sim) =>
        sim.Content.Attachment<RuleConstantsReligionDef>(sim.Content.Get<RuleConstantsDef>().All.Single().Id) ?? RuleConstantsReligionDef.None;
    internal static bool BlocksSpread(Simulation sim, City city, string religion) => religion != StateReligion(sim, city.Owner) && Civics(sim, city.Owner).Any(c => c.Rules.NoNonStateReligionSpread);
}

/// <summary>A civic the player holds and what it means to religion.</summary>
internal sealed record HeldCivic(string Id, CivicReligionDef Rules);
