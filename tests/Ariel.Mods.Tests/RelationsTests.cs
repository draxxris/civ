using Ariel.Composition;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;
using Ariel.Modding;
using Xunit;

namespace Ariel.Mods.Tests;

/// <summary>Relations are the base game's: contact, war and peace, and the memory ledger work without the Diplomacy
/// mod, and any mod can add a kind of memory that fades on the base schedule and that attitudes weigh by data.</summary>
public sealed class RelationsTests
{
    private const string Insult = "memory_probe:insult";
    private static string Root(string folder, string name) => Path.Combine(AppContext.BaseDirectory, folder, name);
    private static string Rules => Path.Combine(AppContext.BaseDirectory, GameContent.RulesFolder);

    /// <summary>The base game (diplomacy included) and the memory probe, and no feature mod at all.</summary>
    private static readonly Lazy<ContentDb> BaseWithProbe = new(() =>
        GameContent.Build(Rules, ModLoader.FromDirectories([Root("test-mods", "MemoryKind")])));

    private static void Apply(Simulation sim, GameCommand command) => Assert.True(sim.TryApply(command, out var error), error);
    private static void Reject(Simulation sim, GameCommand command, string reason)
    {
        ulong before = sim.ComputeHash();
        Assert.False(sim.TryApply(command, out var error));
        Assert.Contains(reason, error!);
        Assert.Equal(before, sim.ComputeHash());
    }
    private static GameCommand Command(Simulation sim, string type, int player, int target) =>
        new CommandCodec(sim.Content).Decode($"{{\"type\":\"{type}\",\"data\":{{\"player\":{player},\"target\":{target}}}}}");
    /// <summary>The relations turn system: contact from current sight, then memories fade.</summary>
    private static void EndTurn(Simulation sim)
    {
        sim.State.Turn++;
        sim.Content.TurnSystems.All.Single(s => s.Id == "relations:turn").Run(sim);
    }

    [Fact]
    public void Contact_war_and_peace_work_with_the_base_game_alone()
    {
        var sim = GameFactory.Scenario(BaseWithProbe.Value);
        var relations = sim.Rules().Relations;
        int a = sim.TeamOf(0).Id, b = sim.TeamOf(1).Id;

        Reject(sim, new DeclareWarCommand { Player = 0, Target = 1 }, "teams have not met");
        sim.State.Plots[41].Owner = 1;
        sim.State.Plots[41].Visible.Add(a);
        relations.DiscoverContacts(sim);
        Assert.True(relations.HasMet(sim, a, b));

        // Without open borders signed, foreign territory is closed at peace.
        var scout = new Unit { Id = sim.State.NextUnitId++, Owner = 0, Type = "military:warrior", Position = sim.State.Grid.HexOf(new(40)) };
        sim.State.AddUnit(scout); sim.Rules().Units.Initialize(sim, scout.Id);
        Assert.False(relations.MayEnter(sim, a, b));
        Assert.Equal("Closed borders", sim.Rules().Movement.CanEnter(sim, scout.Id, new(40), new(41)));

        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        Assert.Contains(b, sim.TeamOf(0).Wars); Assert.Contains(a, sim.TeamOf(1).Wars);
        Assert.Contains(sim.Events.Published, e => e is WarDeclared { AggressorTeam: var x, DefenderTeam: var y, Offensive: true } && x == a && y == b);
        Assert.Equal(1, relations.Memories(sim, 1, 0).GetValueOrDefault(BaseMemories.DeclaredWar));
        Assert.Empty(relations.Memories(sim, 0, 1));
        Assert.Equal(1, relations.Relation(sim, a, b)!.OffensiveWarsBy(a));

        Reject(sim, new ProposeDealCommand { Player = 1, Target = 0, Items = [new(1, TradeItemKind.PeaceTreaty)] }, "war is too recent");
        sim.State.Turn += RelationRules.MinimumWarTurns;
        Apply(sim, new ProposeDealCommand { Player = 1, Target = 0, Items = [new(1, TradeItemKind.PeaceTreaty)] });
        Apply(sim, new ExecuteDealCommand { Player = 0, Deal = sim.Rules().Diplomacy.Deals(sim).Last().Id });
        Assert.Empty(sim.TeamOf(0).Wars);
        Assert.Equal(RelationPhase.BindingPeace, relations.Phase(sim, a, b));
        Reject(sim, new DeclareWarCommand { Player = 0, Target = 1 }, "peace treaty is too recent");
        sim.State.Turn += RelationRules.PeaceCooldownTurns;
        Assert.Equal(RelationPhase.Peace, relations.Phase(sim, a, b));
        Apply(sim, new DeclareWarCommand { Player = 0, Target = 1 });
        Assert.Equal(RelationPhase.War, relations.Phase(sim, a, b));
        Assert.Null(relations.Relation(sim, a, b)!.TreatyStarted);

        var restored = SaveGame.Load(sim.Content, SaveGame.Save(sim));
        Assert.Equal(sim.ComputeHash(), restored.ComputeHash());
        Assert.Equal(2, restored.Rules().Relations.Memories(restored, 1, 0)[BaseMemories.DeclaredWar]);
    }

    [Fact]
    public void There_is_exactly_one_way_to_declare_war_and_no_unilateral_make_peace_command()
    {
        var content = BaseWithProbe.Value;
        var wars = content.CommandTypes.All.Where(c => c.Type == typeof(DeclareWarCommand)
            || c.Id.EndsWith(":declare_war", StringComparison.Ordinal) || c.Id.EndsWith(":make_peace", StringComparison.Ordinal))
            .Select(c => c.Id).Order(StringComparer.Ordinal);
        Assert.Equal(["relations:declare_war"], wars);
        var sim = GameFactory.Scenario(content);
        Assert.Throws<KeyNotFoundException>(() => Command(sim, "ai:declare_war", 0, 1));
        Assert.Throws<KeyNotFoundException>(() => Command(sim, "diplomacy:declare_war", 0, 1));
        Assert.Throws<KeyNotFoundException>(() => Command(sim, "relations:make_peace", 0, 1));
    }

    [Fact]
    public void Always_at_war_faction_syncs_team_wars_and_team_relation_without_marking_met()
    {
        var sim = GameFactory.Scenario(new LoadedMods().Content);
        var relations = sim.Rules().Relations;
        int barb = GameFactory.EnsureBarbarian(sim);
        int barbTeam = sim.TeamOf(barb).Id, team0 = sim.TeamOf(0).Id;
        Assert.Contains(team0, sim.TeamOf(barb).Wars);
        Assert.True(relations.Relation(sim, team0, barbTeam)?.AtWar);
        Assert.Equal(RelationPhase.War, relations.Phase(sim, team0, barbTeam));
        Assert.False(relations.HasMet(sim, team0, barbTeam));
    }

    [Fact]
    public void Strongly_typed_relational_maps_sort_numerically_and_roundtrip_canonical_json()
    {
        var state = new RelationsState();
        state.Relations[TeamPair.Of(10, 2)] = new() { First = 2, Second = 10 };
        state.Relations[TeamPair.Of(2, 3)] = new() { First = 2, Second = 3 };
        state.Relations[TeamPair.Of(1, 20)] = new() { First = 1, Second = 20 };
        Assert.Equal([TeamPair.Of(1, 20), TeamPair.Of(2, 3), TeamPair.Of(2, 10)], state.Relations.Keys.ToArray());

        var json = CanonicalJson.Serialize(state);
        var loaded = System.Text.Json.JsonSerializer.Deserialize<RelationsState>(json)!;
        Assert.Equal(state.Relations.Keys.ToArray(), loaded.Relations.Keys.ToArray());
        Assert.Equal(json, CanonicalJson.Serialize(loaded));
    }

    [Fact]
    public void A_mod_records_its_own_memory_kind_which_fades_on_the_base_schedule()
    {
        var sim = GameFactory.Scenario(BaseWithProbe.Value);
        var relations = sim.Rules().Relations;
        var kind = sim.Content.Get<MemoryKindDef>(Insult);
        Assert.Equal("insult", kind.LeaderKey);

        var insult = Command(sim, "memory_probe:insult", 0, 1);
        Apply(sim, insult); Apply(sim, insult);
        Assert.Equal(2, relations.Memories(sim, 1, 0)[Insult]);
        Assert.Empty(relations.Memories(sim, 0, 1));

        // A decay of one is a certain roll: one count fades every turn, and only once a turn.
        EndTurn(sim);
        Assert.Equal(1, relations.Memories(sim, 1, 0)[Insult]);
        sim.Content.TurnSystems.All.Single(s => s.Id == "relations:turn").Run(sim);
        Assert.Equal(1, relations.Memories(sim, 1, 0)[Insult]);
        EndTurn(sim);
        Assert.False(relations.Memories(sim, 1, 0).ContainsKey(Insult));

        Assert.Throws<InvalidOperationException>(() => relations.Remember(sim, 1, 0, "memory_probe:unregistered"));
    }

    [Fact]
    public void A_mods_memory_moves_attitude_by_its_data_weight()
    {
        var sim = GameFactory.Scenario(BaseWithProbe.Value);
        var diplomacy = sim.Rules().Diplomacy;
        long Weighed() => diplomacy.GetAttitude(sim, 1, 0).Ledger.Lines.Where(l => l.Source == "diplomacy:memory:" + Insult).Sum(l => l.Amount);
        int before = diplomacy.GetAttitude(sim, 1, 0).Score;
        Assert.Equal(0, Weighed());

        // The leader's table does not name the kind, so its own weight applies: -300% per count.
        Assert.False(sim.Content.Get<LeaderDef>(sim.State.PlayerById(1).Leader).MemoryAttitudePercents.ContainsKey("insult"));
        var insult = Command(sim, "memory_probe:insult", 0, 1);
        Apply(sim, insult); Apply(sim, insult);
        Assert.Equal(-6, Weighed());
        Assert.Equal(before - 6, diplomacy.GetAttitude(sim, 1, 0).Score);
        Assert.Equal(sim.Rules().Relations.DispositionToward(sim, 1, 0), diplomacy.GetAttitude(sim, 1, 0).Tier);

        EndTurn(sim);
        Assert.Equal(-3, Weighed());
    }
}
