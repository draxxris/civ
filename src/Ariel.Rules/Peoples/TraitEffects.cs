using System.Runtime.CompilerServices;
using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Peoples;

internal sealed class PeoplesService : IPeoplesService
{
    public S.LeaderDef? Leader(Simulation sim, int player) => sim.Content.TryGet<S.LeaderDef>(sim.State.PlayerById(player).Leader, out var def) ? def : null;
    public S.CivilizationDef? Civilization(Simulation sim, int player) => sim.Content.TryGet<S.CivilizationDef>(sim.State.PlayerById(player).Civilization, out var def) ? def : null;
    /// <summary>The leader's traits in id order. They follow the leader's definition and the content's trait
    /// definitions alone, and every calculation of every scope asks them, so each database resolves each leader's list
    /// once (<see cref="TraitsOf"/>) and shares it.</summary>
    public IReadOnlyList<S.TraitDef> Traits(Simulation sim, int player) =>
        Leader(sim, player) is { } leader ? TraitsOf(sim.Content, leader) : [];
    private static S.TraitDef[] TraitsOf(ContentDb content, S.LeaderDef leader)
    {
        var table = LeaderTraits.GetOrCreateValue(content);
        return table.TryGetValue(leader, out var traits) ? traits : table.GetValue(leader, ResolveTraits(content));
    }
    private static ConditionalWeakTable<S.LeaderDef, S.TraitDef[]>.CreateValueCallback ResolveTraits(ContentDb content) =>
        leader => leader.Traits.Where(t => t.Value).OrderBy(t => t.Key, StringComparer.Ordinal).Select(t => content.Get<S.TraitDef>(t.Key)).ToArray();
    // Per database, since the lists hold that database's trait definitions; the miss path is a method of its own, so
    // the hit path allocates no closure.
    private static readonly ConditionalWeakTable<ContentDb, ConditionalWeakTable<S.LeaderDef, S.TraitDef[]>> LeaderTraits = new();

    public int EnsureFaction(Simulation sim, S.FactionDef faction) =>
        PlayerRules.FactionPlayer(sim, faction) ?? AddPlayer(sim, new(faction.Target, faction.Leader));

    public (string Civilization, string Leader)? DrawNation(Simulation sim, IEnumerable<string?> preferred)
    {
        var taken = sim.State.Players.Select(p => p.Civilization).ToHashSet(StringComparer.Ordinal);
        var leaders = sim.State.Players.Select(p => p.Leader).ToHashSet(StringComparer.Ordinal);
        string[] Free(S.CivilizationDef c) => c.Leaders.Where(l => l.Value && !leaders.Contains(l.Key)
            && sim.Content.TryGet<S.LeaderDef>(l.Key, out _)).Select(l => l.Key).Order(StringComparer.Ordinal).ToArray();
        var free = sim.Content.Get<S.CivilizationDef>().All
            .Where(c => c.Playable && c.AiPlayable && !taken.Contains(c.Id) && Free(c).Length > 0)
            .OrderBy(c => c.Id, StringComparer.Ordinal).ToArray();
        if (free.Length == 0) return null;
        var civilization = preferred.Select(id => free.FirstOrDefault(c => c.Id == id)).FirstOrDefault(c => c is not null)
            ?? free[sim.Rng.Next(free.Length)];
        var choices = Free(civilization);
        return (civilization.Id, choices[sim.Rng.Next(choices.Length)]);
    }

    public int AddPlayer(Simulation sim, NewPlayer spec)
    {
        var civilization = sim.Content.Get<S.CivilizationDef>(spec.Civilization);
        _ = sim.Content.Get<S.LeaderDef>(spec.Leader);
        if (spec.Ai is not null) _ = sim.Content.PlayerAIs.Get(spec.Ai);
        bool nation = sim.Content.Attachment<S.FactionDef>(civilization.Id) is null;
        int playerId = sim.State.Players.Max(p => p.Id) + 1;
        int teamId = spec.Team ?? sim.State.Teams.Max(t => t.Id) + 1;
        if (spec.Team is null) sim.State.AddTeam(new Team { Id = teamId });
        var player = new Player
        {
            Id = playerId, TeamId = teamId, Civilization = civilization.Id, Leader = spec.Leader, Ai = spec.Ai,
            Name = spec.Name ?? civilization.ShortDescription, Treasury = spec.Treasury, EndedTurn = !nation,
        };
        if (nation) PlayerRoster.StartingCivics(sim.Content, civilization, player.Civics);
        sim.State.AddPlayer(player);
        var team = sim.State.TeamById(teamId);
        if (nation) PlayerRoster.AddTechs(team, civilization.StartingTechs);
        if (spec.Techs is not null) team.Techs.UnionWith(spec.Techs.Order(StringComparer.Ordinal));
        foreach (var other in sim.State.Teams.Where(t => t.Id != teamId).OrderBy(t => t.Id).ToArray())
            if (PlayerRules.TeamAlwaysAtWar(sim, teamId) || PlayerRules.TeamAlwaysAtWar(sim, other.Id))
                sim.State.SetWar(teamId, other.Id, true);
        sim.Events.Publish(new PlayerJoined(playerId, teamId));
        return playerId;
    }
}

internal sealed class TraitEffects(IPeoplesService peoples) : IModifierSource, IPlotStateReader
{
    /// <summary>Trait effects follow traits, buildings, civics, resources and plots, never a turn's tallies, units, sight
    /// or worker orders. A unit's own calculation reads only the unit's type, which its kept key pins.</summary>
    public IReadOnlyList<string>? UnreadDomains(ContentDb content) => CityStateDomains.UnreadThroughBuildings(CityStateDomains.NeverReadByBuildings, content);
    /// <summary>A plot's trait changes and yield thresholds follow the player's leader and the plot's improvement
    /// alone.</summary>
    public IReadOnlyList<string>? UnreadForPlots(ContentDb content) => WorldStateDomains.NeverReadByPlotYields;
    public void Contribute(ModifierContext context, ModifierSink sink)
    {
        foreach (var trait in peoples.Traits(context.Sim, context.Player))
        {
            if (context.Scope == ModifierScope.City && context.City is { } city) City(context.Sim, city, trait, sink);
            if (context.Scope == ModifierScope.Player) Player(context.Sim, trait, sink);
            if (context.Scope == ModifierScope.Plot && context.Plot is { } tile) Plot(context.Sim, context.ProposedPlot ?? context.Sim.State.Plots[tile.Value], trait, sink);
            if (context.Scope == ModifierScope.Unit && context.Unit is { } unit) Unit(context.Sim, unit, trait, sink);
        }
    }
    private static void Player(Simulation sim, S.TraitDef t, ModifierSink sink)
    {
        sink.Add(t.Id, "economy:upkeep_percent", t.UpkeepModifier);
        sink.Add(t.Id, "military:general_rate_percent", t.GreatGeneralRateModifier);
        sink.Add(t.Id, "military:domestic_general_rate_percent", t.DomesticGreatGeneralRateModifier);
        if (t.MaximumAnarchyTurns >= 0)
            sink.Add(t.Id, "government:anarchy_cap_delta", t.MaximumAnarchyTurns - sim.Content.Get<S.RuleConstantsDef>().All.Single().Values.MaximumAnarchyTurns);
    }
    private static void City(Simulation sim, City city, S.TraitDef t, ModifierSink sink)
    {
        sink.AddYield(t.Id, t.YieldChanges);
        sink.AddCommerce(t.Id, t.CommerceChanges);
        sink.AddCommerce(t.Id, t.CommerceModifiers, true);
        sink.Add(t.Id, "cities:happiness", t.Happiness);
        sink.Add(t.Id, "cities:health", t.Health);
        sink.Add(t.Id, "cities:great_people_percent", t.GreatPeopleRateModifier);
        sink.Add(t.Id, "cities:world_wonder_production_percent", t.WorldWonderProductionPercent);
        sink.Add(t.Id, "cities:team_wonder_production_percent", t.TeamWonderProductionPercent);
        sink.Add(t.Id, "cities:national_wonder_production_percent", t.NationalWonderProductionPercent);
        sink.Add(t.Id, "cities:extra_culture_level", t.ExtraCultureLevel ? 1 : 0);
        // Production traits live on the produced definition, not on TraitDef.
        sink.Add(t.Id, "cities:trait:" + t.Id, 1);
        foreach (var id in city.Buildings.Order(StringComparer.Ordinal))
        {
            var b = sim.Content.Get<S.BuildingDef>(id);
            if (b.ObsoleteTech is not null && sim.KnowsTech(city.Owner, b.ObsoleteTech)) continue;
            if (b.RequiresActiveCivics && !sim.Content.Requirements.EvaluateKind(b.Requirements, new(sim, city.Owner, city), "civic").Success) continue;
            sink.Add(t.Id + ":" + id, "cities:happiness", b.TraitHappinessChanges.GetValueOrDefault(t.Id));
        }
        BonusHappiness(sim, city, t, sink);
    }
    private static void BonusHappiness(Simulation sim, City city, S.TraitDef t, ModifierSink sink)
    {
        if (t.BonusHappinessChanges.Count == 0) return;
        foreach (var pair in t.BonusHappinessChanges.OrderBy(p => p.Key, StringComparer.Ordinal))
            if (ResourceAccess.Count(sim, city.Owner, city.Id, pair.Key) > 0)
                sink.Add(t.Id + ":" + pair.Key, "cities:happiness", pair.Value);
    }
private static void Plot(Simulation sim, Plot plot, S.TraitDef t, ModifierSink sink)
    {
        if (plot.Improvement is { } improvement)
            sink.AddYield(t.Id, sim.Content.Get<S.ImprovementDef>(improvement).TraitYieldChanges.GetValueOrDefault(t.Id));
        // Thresholds are tested after all flat plot contributions. World resolves the smallest positive threshold.
        sink.Add(t.Id, "world:extra_food_threshold", t.ExtraYieldThresholds.Food);
        sink.Add(t.Id, "world:extra_production_threshold", t.ExtraYieldThresholds.Production);
        sink.Add(t.Id, "world:extra_commerce_threshold", t.ExtraYieldThresholds.Commerce);
    }
    private static void Unit(Simulation sim, Unit unit, S.TraitDef t, ModifierSink sink)
    {
        sink.Add(t.Id, "military:level_experience_percent", t.ExperienceThresholdPercent);
        if (t.CombatTypePromotions.IsEmpty) return;
        string combat = sim.Content.Get<S.UnitDef>(unit.Type).CombatType ?? "";
        if (FreePromotionKeys(t).TryGetValue(combat, out var keys))
            foreach (var key in keys) sink.Add(t.Id, key, 1);
    }
    /// <summary>The free promotion keys the trait grants each combat type, in promotion id order. Every unit calculation
    /// asks them, and they follow the trait's definition alone, so each definition's are built once.</summary>
    private static IReadOnlyDictionary<string, string[]> FreePromotionKeys(S.TraitDef t) => PromotionKeys.GetValue(t, static t =>
        t.CombatTypePromotions.OrderBy(p => p.Key, StringComparer.Ordinal)
            .SelectMany(grant => grant.Value.Distinct(StringComparer.Ordinal).Select(combat => (Combat: combat, Key: "military:free_promotion:" + grant.Key)))
            .GroupBy(x => x.Combat, StringComparer.Ordinal)
            .ToDictionary(g => g.Key, g => g.Select(x => x.Key).ToArray(), StringComparer.Ordinal));
    private static readonly ConditionalWeakTable<S.TraitDef, IReadOnlyDictionary<string, string[]>> PromotionKeys = new();
}
