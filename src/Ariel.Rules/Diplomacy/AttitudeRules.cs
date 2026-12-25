using Ariel.Content;
using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Diplomacy;

internal sealed partial class DiplomacyService
{
    private static S.LeaderDef? Leader(Simulation sim, int player) => sim.Content.TryGet<S.LeaderDef>(sim.State.PlayerById(player).Leader, out var leader) ? leader : null;
    private static int Growth(int turns, int divisor, int limit) => AttitudeGrowth.Of(turns, divisor, limit);
    private static bool FavoriteCivic(Simulation sim, int from, int toward, S.LeaderDef leader) => leader.FavoriteCivic is { } civic &&
        sim.State.PlayerById(from).Civics.Values.Contains(civic) && sim.State.PlayerById(toward).Civics.Values.Contains(civic);
    private static readonly ReadEpochMemo<int, HashSet<long>> CloseBorderPairs = new();
    private static readonly ReadEpochMemo<(int From, int Toward), AttitudeResult> Attitudes = new();
    private static readonly ReadEpochMemo<(int From, int Toward), Disposition> AttitudeTiers = new();

    private static long TeamPairKey(int a, int b) => a < b ? ((long)a << 32) | (uint)b : ((long)b << 32) | (uint)a;

    private static HashSet<long> BuildCloseBorderPairs(Simulation sim)
    {
        var pairs = new HashSet<long>();
        var plots = sim.State.Plots;
        var grid = sim.State.Grid;
        for (int i = 0; i < plots.Length; i++)
        {
            if (plots[i].Owner is not { } owner) continue;
            int teamA = sim.TeamOf(owner).Id;
            foreach (var n in grid.Neighbors(new TileId(i)))
            {
                if (plots[n.Value].Owner is not { } other) continue;
                int teamB = sim.TeamOf(other).Id;
                if (teamA != teamB) pairs.Add(TeamPairKey(teamA, teamB));
            }
        }
        return pairs;
    }

    private static bool CloseBorders(Simulation sim, int teamA, int teamB)
    {
        if (teamA == teamB) return false;
        return CloseBorderPairs.GetOrAdd(sim, 0, 0, static (s, _, _) => BuildCloseBorderPairs(s))
            .Contains(TeamPairKey(teamA, teamB));
    }

    public AttitudeResult GetAttitude(Simulation sim, int fromPlayer, int towardPlayer) =>
        Attitudes.GetOrAdd(sim, (fromPlayer, towardPlayer), this, static (s, key, self) => self.ComputeAttitude(s, key.From, key.Toward));

    public Disposition GetAttitudeTier(Simulation sim, int fromPlayer, int towardPlayer) =>
        AttitudeTiers.GetOrAdd(sim, (fromPlayer, towardPlayer), this, static (s, key, self) => self.ComputeAttitudeTier(s, key.From, key.Toward));

    private Disposition ComputeAttitudeTier(Simulation sim, int fromPlayer, int towardPlayer)
    {
        var leader = Leader(sim, fromPlayer);
        if (leader is null) return Disposition.Cautious;
        long total = leader.BaseAttitude;
        if (Leader(sim, towardPlayer) is { } other)
        {
            total += 4 - Math.Abs(leader.BasePeaceWeight - other.BasePeaceWeight);
            total += Math.Min(leader.WarmongerRespect, other.WarmongerRespect);
        }
        var sources = sim.Rules().AttitudeSources;
        if (sources.Count > 0)
        {
            Action<string, long> add = (_, amount) => total += amount;
            for (int i = 0; i < sources.Count; i++)
                sources[i].Add(sim, fromPlayer, towardPlayer, leader, add);
        }
        int a = sim.TeamOf(fromPlayer).Id, b = sim.TeamOf(towardPlayer).Id;
        var history = Read(sim).GetHistory(fromPlayer, towardPlayer);
        if (FavoriteCivic(sim, fromPlayer, towardPlayer, leader))
            total += leader.FavoriteCivicAttitudeChange + Growth(history?.FavoriteCivicTurns ?? 0, leader.FavoriteCivicAttitudeDivisor, leader.FavoriteCivicAttitudeChangeLimit);
        if (a != b && CloseBorders(sim, a, b)) total += leader.CloseBordersAttitudeChange;
        var relation = Relations(sim).Relation(sim, a, b);
        if (relation is not null)
        {
            if (sim.State.TeamById(a).Wars.Contains(b))
                total += -3 + Growth(sim.State.Turn - (relation.WarStarted ?? sim.State.Turn), leader.AtWarAttitudeDivisor, leader.AtWarAttitudeChangeLimit);
            else
                total += Growth(sim.State.Turn - relation.PeaceStarted, leader.AtPeaceAttitudeDivisor, leader.AtPeaceAttitudeChangeLimit);
            total += -3L * relation.OffensiveWarsBy(b);
            var agreement = Agreement(sim, a, b);
            if (HasOpenBorders(sim, a, b)) total += Growth(sim.State.Turn - agreement!.OpenBordersStarted!.Value, leader.OpenBordersAttitudeDivisor, leader.OpenBordersAttitudeChangeLimit);
            if (HasDefensivePact(sim, a, b)) total += Growth(sim.State.Turn - agreement!.DefensivePactStarted!.Value, leader.DefensivePactAttitudeDivisor, leader.DefensivePactAttitudeChangeLimit);
        }
        int tradeTurns = ActiveTradeTurns(sim, fromPlayer, towardPlayer);
        total += Growth(tradeTurns, leader.BonusTradeAttitudeDivisor, leader.BonusTradeAttitudeChangeLimit);
        total += CivicScore(sim, fromPlayer, towardPlayer);
        foreach (var memory in Relations(sim).Memories(sim, fromPlayer, towardPlayer))
            total += (long)memory.Value * MemoryPercent(sim, leader, memory.Key) / 100;
        return Tier(checked((int)total));
    }

    private static int ActiveTradeTurns(Simulation sim, int fromPlayer, int towardPlayer)
    {
        int tradeTurns = 0;
        bool hasTrade = false;
        foreach (var d in ActiveDealList(sim))
        {
            if ((d.Proposer == fromPlayer && d.Recipient == towardPlayer || d.Proposer == towardPlayer && d.Recipient == fromPlayer)
                && Live(sim, d))
            {
                int turns = sim.State.Turn - d.StartedTurn;
                if (!hasTrade || turns > tradeTurns) { tradeTurns = turns; hasTrade = true; }
            }
        }
        return tradeTurns;
    }

    private static long CivicScore(Simulation sim, int from, int toward)
    {
        long total = 0;
        var theirs = sim.State.PlayerById(toward).Civics.Values;
        foreach (var id in sim.State.PlayerById(from).Civics.Values)
        {
            if (sim.Content.Attachment<S.CivicDiplomacyDef>(id) is not { } civic) continue;
            total += civic.GlobalRelationsChange;
            if (civic.AttitudeChanges.Count == 0) continue;
            foreach (var theirCivic in theirs)
                if (civic.AttitudeChanges.TryGetValue(theirCivic, out var change))
                    total += change.Change;
        }
        return total;
    }

    private AttitudeResult ComputeAttitude(Simulation sim, int fromPlayer, int towardPlayer)
    {
        var sink = new ModifierSink();
        var leader = Leader(sim, fromPlayer);
        if (leader is null) return new(0, Disposition.Cautious, sink.Ledger);
        int a = sim.TeamOf(fromPlayer).Id, b = sim.TeamOf(towardPlayer).Id;
        var relation = Relations(sim).Relation(sim, a, b);
        var history = Read(sim).GetHistory(fromPlayer, towardPlayer) ?? new();
        void Add(string reason, long amount) => sink.Add("diplomacy:" + reason, "diplomacy:attitude", amount);
        Add("base", leader.BaseAttitude);
        AddPersonality(leader, Leader(sim, towardPlayer), Add);
        foreach (var source in sim.Rules().AttitudeSources)
            source.Add(sim, fromPlayer, towardPlayer, leader, (reason, amount) => sink.Add(reason, "diplomacy:attitude", amount));
        if (FavoriteCivic(sim, fromPlayer, towardPlayer, leader))
            Add("favorite_civic", leader.FavoriteCivicAttitudeChange + Growth(history.FavoriteCivicTurns, leader.FavoriteCivicAttitudeDivisor, leader.FavoriteCivicAttitudeChangeLimit));
        if (a != b && CloseBorders(sim, a, b)) Add("close_borders", leader.CloseBordersAttitudeChange);
        AddRelations(sim, a, b, leader, relation, Add);
        int tradeTurns = ActiveTradeTurns(sim, fromPlayer, towardPlayer);
        Add("active_deals", Growth(tradeTurns, leader.BonusTradeAttitudeDivisor, leader.BonusTradeAttitudeChangeLimit));
        AddCivics(sim, fromPlayer, towardPlayer, Add);
        foreach (var memory in Relations(sim).Memories(sim, fromPlayer, towardPlayer))
            Add("memory:" + memory.Key, (long)memory.Value * MemoryPercent(sim, leader, memory.Key) / 100);
        int score = checked((int)sink.Ledger.Total("diplomacy:attitude"));
        return new(score, Tier(score), sink.Ledger);
    }
    /// <summary>Attitude per remembered count: the leader's own weight for the kind, else the kind's default.</summary>
    private static int MemoryPercent(Simulation sim, S.LeaderDef leader, string kind)
    {
        var def = sim.Content.Get<S.MemoryKindDef>(kind);
        return leader.MemoryAttitudePercents.TryGetValue(def.LeaderKey, out int percent) ? percent : def.AttitudePercent;
    }
    private static Disposition Tier(int score) => score switch
    {
        <= -10 => Disposition.Furious, <= -3 => Disposition.Annoyed,
        >= 10 => Disposition.Friendly, >= 3 => Disposition.Pleased, _ => Disposition.Cautious,
    };
    private static void AddPersonality(S.LeaderDef leader, S.LeaderDef? other, Action<string, long> add)
    {
        if (other is null) return;
        add("peace_weight", 4 - Math.Abs(leader.BasePeaceWeight - other.BasePeaceWeight));
        add("warmonger_respect", Math.Min(leader.WarmongerRespect, other.WarmongerRespect));
    }
    private void AddRelations(Simulation sim, int a, int b, S.LeaderDef leader, TeamRelation? relation, Action<string, long> add)
    {
        if (relation is null) return;
        bool war = sim.State.TeamById(a).Wars.Contains(b);
        if (war) add("war", -3 + Growth(sim.State.Turn - (relation.WarStarted ?? sim.State.Turn), leader.AtWarAttitudeDivisor, leader.AtWarAttitudeChangeLimit));
        else add("years_of_peace", Growth(sim.State.Turn - relation.PeaceStarted, leader.AtPeaceAttitudeDivisor, leader.AtPeaceAttitudeChangeLimit));
        int offensiveWars = relation.OffensiveWarsBy(b);
        add("war_history", -3L * offensiveWars);
        var agreement = Agreement(sim, a, b);
        if (HasOpenBorders(sim, a, b)) add("open_borders", Growth(sim.State.Turn - agreement!.OpenBordersStarted!.Value, leader.OpenBordersAttitudeDivisor, leader.OpenBordersAttitudeChangeLimit));
        if (HasDefensivePact(sim, a, b)) add("defensive_pact", Growth(sim.State.Turn - agreement!.DefensivePactStarted!.Value, leader.DefensivePactAttitudeDivisor, leader.DefensivePactAttitudeChangeLimit));
    }
    private static void AddCivics(Simulation sim, int from, int toward, Action<string, long> add)
    {
        var theirs = sim.State.PlayerById(toward).Civics.Values.ToHashSet(StringComparer.Ordinal);
        foreach (var id in sim.State.PlayerById(from).Civics.Values.Order(StringComparer.Ordinal))
        {
            if (sim.Content.Attachment<S.CivicDiplomacyDef>(id) is not { } civic) continue;
            add("civic:" + id, civic.GlobalRelationsChange);
            foreach (var effect in civic.AttitudeChanges.OrderBy(p => p.Key, StringComparer.Ordinal))
                if (theirs.Contains(effect.Key)) add("civic_pair:" + id + ":" + effect.Key, effect.Value.Change);
        }
    }
    internal void UpdateHistory(Simulation sim)
    {
        var state = Edit(sim);
        if (state.LastHistoryTurn == sim.State.Turn) return;
        foreach (var from in sim.State.Players.OrderBy(p => p.Id))
            foreach (var toward in sim.State.Players.Where(p => p.TeamId != from.TeamId).OrderBy(p => p.Id))
            {
                if (!HasMet(sim, from.TeamId, toward.TeamId)) continue;
                var history = state.GetOrCreateHistory(from.Id, toward.Id);
                var leader = Leader(sim, from.Id);
                history.FavoriteCivicTurns = leader is not null && FavoriteCivic(sim, from.Id, toward.Id, leader) ? history.FavoriteCivicTurns + 1 : 0;
            }
        state.LastHistoryTurn = sim.State.Turn;
    }
}
