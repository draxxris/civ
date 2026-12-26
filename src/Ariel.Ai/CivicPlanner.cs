using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

internal sealed record CivicReview(CivicGoal? Goal, List<string> Adopt);

/// <summary>Picks civic changes by forecasting them and adopts them only when the gain is affordable and outweighs anarchy.</summary>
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
        var change = Changes(first: held is null);
        var goal = new CivicGoal(ctx.Turn, AiIntent.ReviewTurn(ctx), dependencies, change.Civics);
        return new(goal, change.Adopt ? change.Civics : []);
    }

    internal void Commit(CivicReview review)
    {
        if (review.Goal is not { } goal) return;
        if (review.Adopt.Count > 0 && ctx.Issue(new SetCivicsCommand { Player = ctx.PlayerId, Civics = review.Adopt }))
            goal = goal with { Dependencies = Dependencies() };
        AiIntent.Write(ctx).Civic = goal;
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

    /// <summary>Civics of one option that may be forecast, the best by <see cref="Score"/> first. A solvent empire stops
    /// at the first that pays; one losing money compares more of them, since the cheaper cabinet it needs may score
    /// poorly.</summary>
    private const int CandidatesPerOption = 2, CandidatesWhenLosing = 4;

    /// <summary>A forecast copies the game, so after its first review a player that is not losing money gets one only on
    /// its own turn in this many, staggered. A multiple of <see cref="AiIntent.MaximumAge"/>, so a scheduled review falls on it.</summary>
    private const int ForecastInterval = 2 * AiIntent.MaximumAge;

    /// <summary>Picks a cabinet by forecasting it with the game's real rules. <see cref="Score"/> only ranks the
    /// candidates; one must clear the full threshold that way before any is forecast. The options are then decided in
    /// order of promise, each on top of the picks already made: a pick must be affordable and be worth any anarchy it
    /// adds, so a revolution carries no more changes than pay for themselves.</summary>
    private (List<string> Civics, bool Adopt) Changes(bool first)
    {
        var government = ctx.Service<IGovernmentService>();
        // In anarchy or the cooldown after a revolution the rules refuse every cabinet, so no option has a change.
        if (government.ValidateRevolution(ctx.Sim, ctx.PlayerId) is not null) return ([], false);
        bool losing = (AiIntent.EconomicStatus(ctx) & (AiIntent.UnpaidGold | AiIntent.InStrike | AiIntent.Deficit)) != 0;
        if (!losing && !Due(first)) return ([], false);
        var options = new List<(int Promise, List<CivicDef> Civics)>();
        var ranked = new List<(CivicDef Civic, int Gain)>();
        bool promising = false;
        foreach (var (option, civics) in ctx.Catalog.CivicOptions)
        {
            ctx.Self.Civics.TryGetValue(option, out var held);
            int heldScore = held is null ? 0 : Score(ctx.Sim.Content.Get<CivicDef>(held));
            ranked.Clear();
            foreach (var civic in civics)
            {
                if (civic.Id == held) continue;
                int gain = Score(civic) - heldScore;
                if ((gain >= BundleThreshold || losing) && government.CanAdopt(ctx.Sim, ctx.PlayerId, [civic.Id]))
                    ranked.Add((civic, gain));
            }
            if (ranked.Count == 0) continue;
            // Highest gain first, ties by ordinal id.
            ranked.Sort(static (a, b) => a.Gain != b.Gain ? b.Gain.CompareTo(a.Gain) : StringComparer.Ordinal.Compare(a.Civic.Id, b.Civic.Id));
            promising |= ranked[0].Gain >= GainThreshold;
            options.Add((ranked[0].Gain, ranked.Take(losing ? CandidatesWhenLosing : CandidatesPerOption).Select(r => r.Civic).ToList()));
        }
        if (!promising && !losing) return ([], false);
        return Choose(government, options.OrderByDescending(o => o.Promise)
            .ThenBy(o => o.Civics[0].Id, StringComparer.Ordinal).Select(o => o.Civics), losing);
    }

    /// <summary>A player's own turn to forecast. A first review takes it at once, except in the opening rounds, when
    /// every player reviews for the first time and they would all forecast on one turn.</summary>
    private bool Due(bool first) => (ctx.Turn + ctx.PlayerId) % ForecastInterval == 0
        || first && ctx.Turn >= MinimumTurn + ForecastInterval;

    private (List<string> Civics, bool Adopt) Choose(IGovernmentService government, IEnumerable<List<CivicDef>> options,
        bool losing)
    {
        var forecaster = government.Forecaster(ctx.Sim, ctx.PlayerId);
        var now = forecaster.Forecast([], anarchy: false, detail: false).Before;
        var picked = new List<string>();
        int value = 0, turns = 0;
        foreach (var civics in options)
        {
            string? best = null;
            int bestValue = 0, bestTurns = 0, bestMargin = 0;
            foreach (var civic in civics)
            {
                List<string> cabinet = [.. picked, civic.Id];
                if (!government.CanAdopt(ctx.Sim, ctx.PlayerId, cabinet)) continue;
                var forecast = forecaster.Forecast(cabinet, anarchy: false, detail: false);
                if (!Affordable(now, forecast.After)) continue;
                int total = Strategic(cabinet) + CivicValue.Of(ctx.Sim.Content, now, forecast.After);
                int margin = total - value - BundleThreshold - GainPerAnarchyTurn * Math.Max(0, forecast.Switch.AnarchyTurns - turns);
                if (margin < 0 || best is not null && margin <= bestMargin) continue;
                (best, bestValue, bestTurns, bestMargin) = (civic.Id, total, forecast.Switch.AnarchyTurns, margin);
                // A solvent empire takes the first that pays; one losing money compares them all.
                if (!losing) break;
            }
            if (best is null) continue;
            picked.Add(best);
            (value, turns) = (bestValue, bestTurns);
        }
        if (picked.Count == 0) return ([], false);
        picked.Sort(StringComparer.Ordinal);
        return (picked, Worthwhile(forecaster.Forecast(picked, detail: false), value));
    }

    /// <summary>A cabinet is affordable if the treasury can be balanced under it by moving commerce into gold, or if it
    /// at least loses no more than the present one does.</summary>
    private static bool Affordable(CivicSnapshot now, CivicSnapshot after) =>
        after.NetGoldAtFullRate >= 0 || after.NetGoldAtFullRate >= now.NetGoldAtFullRate;

    /// <summary>Whether a cabinet's gain pays for its anarchy: the turns at a flat rate, or what they would really cost
    /// spread over <see cref="PaybackTurns"/> if that is more. The treasury must also last through the anarchy, unless
    /// the empire is losing money now and the change is its way out.</summary>
    private bool Worthwhile(CivicForecast forecast, int value)
    {
        int turns = forecast.Switch.AnarchyTurns;
        long perTurn = GainPerAnarchyTurn;
        if (forecast.Anarchy is { } anarchy)
        {
            perTurn = Math.Max(perTurn, -CivicValue.Of(ctx.Sim.Content, forecast.Before, anarchy) / PaybackTurns);
            if (forecast.Before.NetGoldAtFullRate >= 0 && ctx.Self.Treasury + turns * Math.Min(0, anarchy.NetGold) < 0) return false;
        }
        return value >= GainThreshold + perTurn * turns;
    }

    private const int PaybackTurns = 30;

    /// <summary>What a cabinet is worth beyond what its forecast measures, against the civics it replaces.</summary>
    private int Strategic(List<string> cabinet)
    {
        int gain = 0;
        foreach (var id in cabinet)
        {
            var civic = ctx.Sim.Content.Get<CivicDef>(id);
            gain += Score(civic, measured: true);
            if (ctx.Self.Civics.TryGetValue(civic.Option, out var held))
                gain -= Score(ctx.Sim.Content.Get<CivicDef>(held), measured: true);
        }
        return gain;
    }

    /// <summary>Integer estimate of a civic's worth to this leader and empire size.</summary>
    /// <remarks>The civic's open effects are weighed by the base keys this planner knows. A mod values its own keys and
    /// its civic attachments through civic valuers (<see cref="IAiValuer{TSubject}"/> of <see cref="CivicSubject"/>),
    /// whose sum is added here; without one, such an effect adds nothing and the civic competes on the rest.</remarks>
    /// <param name="measured">Leave out what a forecast measures (budget, yields, commerce, mood, free units and
    /// specialists), so it is not counted twice.</param>
    internal int Score(CivicDef c, bool measured = false)
    {
        var (cities, scale, atWar, cityCount, totalPop) = _empire ??= new(ctx);
        int score = Math.Clamp(c.AiWeight, -100, 100) + ctx.FlavorScore(c.Flavors);
        if (ctx.Leader?.FavoriteCivic == c.Id) score += 120;
        int City(string key) => (int)c.Effects.Total(ModifierScope.City, key);
        int Player(string key) => (int)c.Effects.Total(ModifierScope.Player, key);
        if (!measured)
        {
            score += scale * (City("commerce.percent.gold") * 3 + City("commerce.percent.research") * 4 + City("commerce.percent.culture") * 2);
            score += scale * (City("yield.percent.food") * 5 + City("yield.percent.production") * 5 + City("yield.percent.commerce") * 3);
            score += scale * (City("cities:happiness") * 8 + City("cities:health") * 6);
            score += c.BaseFreeUnits * 2 + c.BaseFreeMilitaryUnits * 2 + City("cities:free_specialists") * 8;
            score -= UpkeepCost(c) * cities / 25;
        }
        score += scale * (Player("cities:growth_percent") / 4) + Player("world:worker_speed_percent") / 4;
        score -= Math.Max(0, City("cities:war_weariness_percent") / 10);
        if (atWar) score += WarValue(c, scale);
        if (ctx.Strategy is { } strategy)
        {
            // Average population as a total over a count, so the weights below stay in whole numbers.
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
        return score + ctx.Adjustment(new CivicSubject(c, measured));
    }

    /// <summary>What every civic's score reads of the empire, the same for each: its city count, the scale effects are
    /// weighed at, and whether it is at war with another civilization. Read on the first score of a planner, which
    /// lives for one review.</summary>
    private readonly record struct Empire(int Cities, int Scale, bool AtWar, int CityCount, long TotalPop)
    {
        public Empire(AiContext ctx) : this(Math.Max(1, ctx.Cities.Count), ctx.AtWarWithPlayers, ctx.Cities.Count, SumPop(ctx.Cities)) { }
        private Empire(int cities, bool atWar, int cityCount, long totalPop)
            : this(cities, Math.Max(1, (cities + 1) / 2), atWar, cityCount, totalPop) { }
        private static long SumPop(IReadOnlyList<City> cities)
        {
            long sum = 0;
            for (int i = 0; i < cities.Count; i++) sum += cities[i].Population;
            return sum;
        }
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
