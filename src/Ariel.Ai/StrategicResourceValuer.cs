using System.Collections.Concurrent;
using System.Runtime.CompilerServices;
using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Data-driven strategic resource ranking (<see cref="IAiValuer{ResourceSubject}"/>). Scores missing strategic
/// resources (Iron, Copper, Horses, Oil, etc.) from the actual combat/siege units they unlock for the empire's current
/// or near-future techs, respecting OR-alternatives (e.g. Horses matter far more without Camels/Elephants, and
/// obsolete resources naturally drop to zero). Feeds settling, worker priorities, and diplomacy simultaneously.</summary>
internal sealed class StrategicResourceValuer : IAiValuer<ResourceSubject>
{
    private static readonly ConditionalWeakTable<ContentDb, UnitBonusIndex> IndexCache = new();

    public string Id => "ai:strategic_resources";

    private sealed class SegmentState(HashSet<string> held, int bestCurrent, bool hasMounted)
    {
        public readonly HashSet<string> Held = held;
        public readonly int BestCurrent = bestCurrent;
        public readonly bool HasMounted = hasMounted;
        public readonly ConcurrentDictionary<string, int> Scores = new(StringComparer.Ordinal);
    }

    public int Adjust(AiContext ctx, in ResourceSubject subject)
    {
        if (subject.Held > 0) return 0;
        var bonus = subject.Resource;
        if (bonus.RevealTech is { } reveal && !ctx.Team.Techs.Contains(reveal)) return 0;
        if (bonus.ObsoleteTech is { } obsolete && ctx.Team.Techs.Contains(obsolete)) return 0;

        var index = IndexCache.GetValue(ctx.Sim.Content, static db => new UnitBonusIndex(db));
        if (!index.ByBonus.TryGetValue(bonus.Id, out var candidates) || candidates.Length == 0) return 0;

        var state = ctx.Derived("ai:strategic_resources:state", () => BuildState(ctx, index));
        if (state.Scores.TryGetValue(bonus.Id, out int cached)) return cached;

        int score = ScoreBonus(ctx, bonus.Id, candidates, state);
        state.Scores.TryAdd(bonus.Id, score);
        return score;
    }

    private static SegmentState BuildState(AiContext ctx, UnitBonusIndex index)
    {
        var held = HeldBonuses(ctx);
        int bestCurrent = BestCurrentStrength(ctx, index, held, out bool hasMounted);
        return new SegmentState(held, bestCurrent, hasMounted);
    }

    private static int ScoreBonus(AiContext ctx, string bonusId, UnitEntry[] candidates, SegmentState state)
    {
        var held = state.Held;
        int bestCurrent = state.BestCurrent;
        bool hasMounted = state.HasMounted;

        int bestScore = 0;
        int unlockedCount = 0;
        foreach (var entry in candidates)
        {
            if (entry.ForceObsoleteTech is { } obs && ctx.Team.Techs.Contains(obs)) continue;
            int techScale = TechReadinessPercent(ctx, entry.RequiredTechs);
            if (techScale == 0) continue;
            if (!BonusUnlocksUnit(entry.BonusClauses, bonusId, held)) continue;

            int gain = Math.Max(0, entry.Strength - bestCurrent);
            int score = gain * 22;
            if (entry.Strength >= Math.Max(4, bestCurrent)) score += 35;
            // Mounted/cavalry units are especially valuable when the empire lacks any alternative
            // mounted arm (such as Camels or War Elephants).
            if (entry.IsMounted && entry.Strength >= 4 && !hasMounted) score += 55;
            if (entry.BombardRate > 0 && bestCurrent < entry.Strength + 2) score += 25;

            score = score * techScale / 100;
            if (score <= 0) continue;
            unlockedCount++;
            if (score > bestScore) bestScore = score;
        }

        if (bestScore == 0) return 0;
        if (unlockedCount >= 2) bestScore += 15;
        return Math.Clamp(bestScore, 0, 200);
    }

    private static HashSet<string> HeldBonuses(AiContext ctx)
    {
        var held = new HashSet<string>(StringComparer.Ordinal);
        if (ctx.Cities.Count == 0) return held;
        foreach (var (id, count) in ctx.HeldResources)
            if (count > 0) held.Add(id);
        return held;
    }

    private static int BestCurrentStrength(AiContext ctx, UnitBonusIndex index, HashSet<string> held, out bool hasMounted)
    {
        int best = 0;
        hasMounted = false;
        foreach (var entry in index.AllCombatUnits)
        {
            if (entry.ForceObsoleteTech is { } obs && ctx.Team.Techs.Contains(obs)) continue;
            if (!AllTechsMet(ctx, entry.RequiredTechs)) continue;
            if (!AllBonusClausesMet(entry.BonusClauses, held)) continue;
            if (entry.Strength > best) best = entry.Strength;
            if (entry.IsMounted && entry.Strength >= 4) hasMounted = true;
        }
        return best;
    }

    private static bool AllTechsMet(AiContext ctx, string[] techs)
    {
        foreach (var t in techs)
            if (!ctx.Team.Techs.Contains(t)) return false;
        return true;
    }

    /// <summary>100 when all tech prereqs are researched, 50 when at most one tech is missing and immediately
    /// researchable, 0 otherwise.</summary>
    private static int TechReadinessPercent(AiContext ctx, string[] techs)
    {
        string? missing = null;
        foreach (var t in techs)
        {
            if (ctx.Team.Techs.Contains(t)) continue;
            if (missing is not null) return 0;
            missing = t;
        }
        if (missing is null) return 100;
        var research = ctx.Sim.Rules().Research;
        return research is not null && research.CanResearch(ctx.Sim, ctx.Team.Id, missing) ? 50 : 0;
    }

    private static bool AllBonusClausesMet(BonusClause[] clauses, HashSet<string> held)
    {
        foreach (var clause in clauses)
            if (!ClauseMet(clause, held)) return false;
        return true;
    }

    private static bool ClauseMet(BonusClause clause, HashSet<string> held)
    {
        foreach (var b in clause.AnyOf)
            if (held.Contains(b)) return true;
        return false;
    }

    /// <summary>True when <paramref name="bonusId"/> satisfies at least one currently unmet clause of the unit,
    /// and every other clause is already satisfied (or also satisfied by <paramref name="bonusId"/>).</summary>
    private static bool BonusUnlocksUnit(BonusClause[] clauses, string bonusId, HashSet<string> held)
    {
        bool helped = false;
        foreach (var clause in clauses)
        {
            if (ClauseMet(clause, held)) continue;
            if (!clause.AnyOf.Contains(bonusId, StringComparer.Ordinal)) return false;
            helped = true;
        }
        return helped;
    }

    private readonly record struct BonusClause(string[] AnyOf);

    private sealed record UnitEntry(
        string Id, int Strength, bool IsMounted, int BombardRate, string? ForceObsoleteTech,
        string[] RequiredTechs, BonusClause[] BonusClauses);

    private sealed class UnitBonusIndex
    {
        public UnitEntry[] AllCombatUnits { get; }
        public Dictionary<string, UnitEntry[]> ByBonus { get; }

        public UnitBonusIndex(ContentDb db)
        {
            var entries = new List<UnitEntry>();
            var byBonus = new Dictionary<string, List<UnitEntry>>(StringComparer.Ordinal);
            foreach (var u in db.Get<UnitDef>().All)
            {
                if (u.Animal || u.Cost <= 0 || (u.Strength <= 0 && u.BombardRate <= 0)) continue;
                var techs = new List<string>();
                var clauses = new List<BonusClause>();
                ExtractRequirements(u.Requirements, techs, clauses);
                bool isMounted = string.Equals(u.CombatType, "military:unitcombat_mounted", StringComparison.Ordinal)
                    || (u.Moves >= 2 && u.Strength >= 4);
                var entry = new UnitEntry(u.Id, u.Strength, isMounted, u.BombardRate, u.ForceObsoleteTech,
                    techs.Distinct(StringComparer.Ordinal).ToArray(), clauses.ToArray());
                entries.Add(entry);
                foreach (var b in clauses.SelectMany(c => c.AnyOf).Distinct(StringComparer.Ordinal))
                {
                    if (!byBonus.TryGetValue(b, out var list)) byBonus[b] = list = [];
                    list.Add(entry);
                }
            }
            AllCombatUnits = entries.ToArray();
            ByBonus = byBonus.ToDictionary(kv => kv.Key, kv => kv.Value.ToArray(), StringComparer.Ordinal);
        }

        private static void ExtractRequirements(Requirement? req, List<string> techs, List<BonusClause> clauses)
        {
            switch (req)
            {
                case Requirement.All all:
                    foreach (var item in all.Items) ExtractRequirements(item, techs, clauses);
                    break;
                case Requirement.Any any:
                    var bonusLeaves = any.Items.OfType<Requirement.Leaf>()
                        .Where(l => l.Kind == "bonus").Select(l => l.Id).Distinct(StringComparer.Ordinal).ToArray();
                    if (bonusLeaves.Length > 0) clauses.Add(new(bonusLeaves));
                    break;
                case Requirement.Leaf { Kind: "tech" } tech:
                    techs.Add(tech.Id);
                    break;
                case Requirement.Leaf { Kind: "bonus" } bonus:
                    clauses.Add(new([bonus.Id]));
                    break;
            }
        }
    }
}
