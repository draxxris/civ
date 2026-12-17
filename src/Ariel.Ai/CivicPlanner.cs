using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

internal sealed record CivicReview(CivicGoal? Goal, List<string> Adopt);

/// <summary>Evaluates civic changes with a flavor/effect estimate and adopts them only when the gain outweighs anarchy.</summary>
internal sealed class CivicPlanner(AiContext ctx)
{
    private const int MinimumTurn = 25, GainThreshold = 45, GainPerAnarchyTurn = 60;

    public void Plan()
    {
        if (ctx.Turn >= MinimumTurn && ctx.Cities.Count > 0)
            ctx.Issue(new ReviewCivicGoalCommand { Player = ctx.PlayerId });
    }

    // Command validation computes a detached decision, including live adoption legality and cost.
    internal CivicReview Evaluate()
    {
        if (ctx.Turn < MinimumTurn || ctx.Cities.Count == 0) return new(null, []);
        string dependencies = Dependencies();
        var held = AiIntent.Read(ctx).Civic;
        if (held is not null && held.Dependencies == dependencies
            && AiIntent.Reusable(ctx, held.EvaluatedTurn, held.ReviewTurn)) return new(held, []);
        var change = Changes();
        var goal = new CivicGoal(ctx.Turn, AiIntent.ReviewTurn(ctx), dependencies, change.Civics);
        return new(goal, CanAdopt(change) ? change.Civics : []);
    }

    internal void Commit(CivicReview review)
    {
        if (review.Goal is not { } goal) return;
        if (review.Adopt.Count > 0 && ctx.Issue(new SetCivicsCommand { Player = ctx.PlayerId, Civics = review.Adopt }))
            goal = goal with { Dependencies = Dependencies() };
        AiIntent.Write(ctx).Civic = goal;
    }

    private bool CanAdopt((List<string> Civics, int Gain) change)
    {
        if (change.Civics.Count == 0) return false;
        var government = ctx.Service<IGovernmentService>();
        if (!government.CanAdopt(ctx.Sim, ctx.PlayerId, change.Civics)) return false;
        var cost = government.Calculate(ctx.Sim, ctx.PlayerId, change.Civics);
        return change.Gain >= GainPerAnarchyTurn * cost.AnarchyTurns + GainThreshold;
    }

    private string Dependencies()
    {
        var timers = ctx.Self.Extensions.Get<GovernmentPlayerState>(ctx.Sim.Content);
        var age = ctx.Self.Extensions.Get<CityPlayerState>(ctx.Sim.Content);
        return CanonicalJson.Digest(new
        {
            ctx.Self.Leader, ctx.Self.Civilization, ctx.Self.Civics, ctx.Team.Techs, ctx.Team.Wars,
            Cities = ctx.Cities.OrderBy(c => c.Id).Select(c => new { c.Id, c.Position, c.Buildings }),
            Anarchy = timers?.AnarchyTurns > 0, Cooldown = timers?.RevolutionTimer > 0,
            age?.CurrentEra, age?.GoldenAge, Economy = AiIntent.EconomicStatus(ctx),
            Posture = ctx.Strategy?.Posture,
        });
    }

    internal const int BundleThreshold = 15;

    /// <summary>Best civic per option, then bundled into one revolution: once one option clears the full threshold,
    /// smaller gains in other options ride along, because the anarchy is paid only once. A set the rules reject loses its
    /// weakest change until it passes. A civic a feature rules out for this empire (a valuer's large negative) never
    /// clears the threshold.</summary>
    private (List<string> Civics, int Gain) Changes()
    {
        var government = ctx.Service<IGovernmentService>();
        // In anarchy or the cooldown after a revolution the rules refuse every cabinet, so no option has a change.
        if (government.ValidateRevolution(ctx.Sim, ctx.PlayerId) is not null) return ([], 0);
        var options = new List<(string Civic, int Gain)>();
        var ranked = new List<(CivicDef Civic, int Score)>();
        foreach (var (option, civics) in ctx.Catalog.CivicOptions)
        {
            ctx.Self.Civics.TryGetValue(option, out var held);
            int heldScore = held is null ? 0 : Score(ctx.Sim.Content.Get<CivicDef>(held));
            ranked.Clear();
            foreach (var civic in civics)
            {
                if (civic.Id == held) continue;
                int score = Score(civic);
                if (score - heldScore >= BundleThreshold) ranked.Add((civic, score));
            }
            // Highest score first, ties by ordinal id; the first the rules accept on its own is the option's best.
            ranked.Sort(static (a, b) => a.Score != b.Score ? b.Score.CompareTo(a.Score) : StringComparer.Ordinal.Compare(a.Civic.Id, b.Civic.Id));
            foreach (var (civic, score) in ranked)
            {
                if (!government.CanAdopt(ctx.Sim, ctx.PlayerId, [civic.Id])) continue;
                options.Add((civic.Id, score - heldScore));
                break;
            }
        }
        if (!options.Any(o => o.Gain >= GainThreshold)) return ([], 0);
        var picked = options.OrderByDescending(o => o.Gain).ThenBy(o => o.Civic, StringComparer.Ordinal).ToList();
        while (picked.Count > 1 && !government.CanAdopt(ctx.Sim, ctx.PlayerId, picked.Select(p => p.Civic).ToList()))
            picked.RemoveAt(picked.Count - 1);
        if (!picked.Any(o => o.Gain >= GainThreshold)) return ([], 0);
        return (picked.Select(p => p.Civic).OrderBy(c => c, StringComparer.Ordinal).ToList(), picked.Sum(p => p.Gain));
    }

    /// <summary>Integer estimate of a civic's worth to this leader and empire size.</summary>
    /// <remarks>The civic's open effects are weighed by the base keys this planner knows. A mod values its own keys and
    /// its civic attachments through civic valuers (<see cref="IAiValuer{TSubject}"/> of <see cref="CivicSubject"/>),
    /// whose sum is added here; without one, such an effect adds nothing and the civic competes on the rest.</remarks>
    internal int Score(CivicDef c)
    {
        var (cities, scale, atWar) = _empire ??= new(ctx);
        int score = Math.Clamp(c.AiWeight, -100, 100) + ctx.FlavorScore(c.Flavors);
        if (ctx.Leader?.FavoriteCivic == c.Id) score += 120;
        int City(string key) => (int)c.Effects.Total(ModifierScope.City, key);
        int Player(string key) => (int)c.Effects.Total(ModifierScope.Player, key);
        score += scale * (City("commerce.percent.gold") * 3 + City("commerce.percent.research") * 4 + City("commerce.percent.culture") * 2);
        score += scale * (City("yield.percent.food") * 5 + City("yield.percent.production") * 5 + City("yield.percent.commerce") * 3);
        score += scale * (City("cities:happiness") * 8 + City("cities:health") * 6 + Player("cities:growth_percent") / 4);
        score += c.BaseFreeUnits * 2 + c.BaseFreeMilitaryUnits * 2 + City("cities:free_specialists") * 8 + Player("world:worker_speed_percent") / 4;
        score -= UpkeepCost(c) * cities / 25 + Math.Max(0, City("cities:war_weariness_percent") / 10);
        if (atWar) score += WarValue(c, scale);
        if (ctx.Strategy is { } strategy)
        {
            // Average population as a total over a count, so the weights below stay in whole numbers.
            int cityCount = ctx.Cities.Count;
            long totalPop = ctx.Cities.Sum(city => (long)city.Population);
            if (c.Hurrys.GetValueOrDefault("cities:hurry_population"))
            {
                // Slavery shines early when cities are small and hammer-poor, then decays to 0 as cities mature.
                // In percent: 100 at an average of 4 or less, 0 at 8 or more; a quarter of that from turn 180.
                long decayPercent = cityCount == 0 ? 100 : Math.Clamp((8L * cityCount - totalPop) * 100 / (4L * cityCount), 0, 100);
                if (ctx.Turn >= 180) decayPercent /= 4;
                int baseWeight = strategy.Posture == StrategicPosture.Expand || strategy.Posture.IsMilitary() ? 32 : 16;
                score += (int)(scale * baseWeight * decayPercent / 100);
            }
            if (c.Hurrys.GetValueOrDefault("cities:hurry_gold"))
            {
                // Gold-hurrying becomes increasingly valuable in mid/late game as commerce and tech-sale gold grow.
                bool midOrLate = ctx.Turn >= 110 || (cityCount > 0 && 2 * totalPop >= 11L * cityCount); // average >= 5.5
                int goldWeight = strategy.Posture.IsMilitary()
                    ? 36 : midOrLate ? 26 : 12;
                score += scale * goldWeight;
            }
            if (!atWar && strategy.Posture == StrategicPosture.PrepareWar)
                score += WarValue(c, scale) / 2;
        }
        return score + ctx.Adjustment(new CivicSubject(c));
    }

    /// <summary>What every civic's score reads of the empire, the same for each: its city count, the scale effects are
    /// weighed at, and whether it is at war with another civilization. Read on the first score of a planner, which
    /// lives for one review.</summary>
    private readonly record struct Empire(int Cities, int Scale, bool AtWar)
    {
        public Empire(AiContext ctx) : this(Math.Max(1, ctx.Cities.Count), ctx.AtWarWithPlayers) { }
        private Empire(int cities, bool atWar) : this(cities, Math.Max(1, (cities + 1) / 2), atWar) { }
    }
    private Empire? _empire;

    /// <summary>Extra worth during a war with another civilization: cheap armies, veteran units, less weariness.
    /// Wars are part of the review dependencies, so entering or leaving one triggers a fresh evaluation.</summary>
    public static int WarValue(CivicDef c, int scale)
    {
        int Get(ModifierScope scope, string key) => (int)c.Effects.Total(scope, key);
        return c.BaseFreeMilitaryUnits * 4 + Get(ModifierScope.Unit, "military:initial_experience") * 10
            + Get(ModifierScope.Unit, "military:city_defense") / 2 + c.HappyPerMilitaryUnit * 6 * scale
            - Get(ModifierScope.City, "cities:war_weariness_percent") / 5 + Get(ModifierScope.City, "cities:combat_production_percent") / 5
            + Get(ModifierScope.Player, "military:general_rate_percent") / 10;
    }

    private int UpkeepCost(CivicDef c) => c.Upkeep is { } id ? ctx.Sim.Content.Get<UpkeepDef>(id).CityPercent / 2 : 0;
}
