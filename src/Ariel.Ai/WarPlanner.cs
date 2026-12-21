using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Chooses wars by what can be won, prepares the army at the border before declaring, and ends wars by how
/// they are going rather than by how long they have lasted. Run by <see cref="StrategyPlanner"/> between gathering
/// the advice and choosing the posture, so the posture every later planner reads already reflects this turn's
/// preparation, declaration or peace.</summary>
internal sealed class WarPlanner(AiContext ctx, ArmyPlan army)
{
    private const int CheckInterval = 5, MinimumTurn = 45;
    internal const int PreparationTurns = 5, MaximumPreparationTurns = 20, StagedSoldiers = 5, StagingRadius = 3;
    internal const int LongWarTurns = 40, WinningScore = 150, LosingScore = -150;
    internal const int OverseasPowerSurcharge = 45, OverseasRange = 26;
    private bool _warDiscouraged;

    /// <param name="warDiscouraged">An advisor's reason to avoid war this turn (<see cref="StrategicAdvice.WarDiscouraged"/>):
    /// no new preparation starts, and one under way ends.</param>
    public void Plan(bool warDiscouraged)
    {
        _warDiscouraged = warDiscouraged;
        // A peace proposal sent this turn also blocks new wars this turn, so one turn never offers peace and war.
        if (MakePeace()) return;
        if (AiIntent.Read(ctx).War is { } preparation) { Prepare(preparation); return; }
        if (ctx.Turn < MinimumTurn || (ctx.Turn + ctx.PlayerId) % CheckInterval != 0 || ctx.AtWarWithPlayers) return;
        if (_warDiscouraged) return;
        if (army.Soldiers < 5 + ctx.Cities.Count) return;
        var target = ChooseTarget();
        if (target is { } victim && Roll(victim)) ctx.Issue(new PrepareWarCommand { Player = ctx.PlayerId, Target = victim });
    }

    /// <summary>Keep building and moving the army until enough soldiers stand at the border city, then declare. Give up
    /// when the target is no longer a good choice or preparation has taken too long.</summary>
    private void Prepare(WarPreparation preparation)
    {
        int age = ctx.Turn - preparation.StartedTurn;
        // An advisor's reason to avoid war (unrest, a council session) ends the preparation, as the posture does.
        bool still = !ctx.AtWarWithPlayers && !_warDiscouraged
            && Candidate(preparation.Target) && Favourable(preparation.Target);
        if (!still || age > MaximumPreparationTurns)
        {
            ctx.Issue(new PrepareWarCommand { Player = ctx.PlayerId });
            return;
        }
        if (age < PreparationTurns || Staged(preparation.Target) < StagedSoldiers) return;
        if (ctx.Issue(new DeclareWarCommand { Player = ctx.PlayerId, Target = preparation.Target }))
            ctx.Issue(new PrepareWarCommand { Player = ctx.PlayerId });
    }

    /// <summary>The own city closest to the target's nearest known city: where the army gathers before a declaration.
    /// For an overseas-only target, stages at the closest coastal port.</summary>
    public City? BorderCity(int target)
    {
        var (shared, overseas) = Known(target);
        if (shared.Count > 0)
            return ctx.Cities.OrderBy(c => shared.Min(t => ctx.Grid.Distance(c.Position, t.Position))).ThenBy(c => c.Id).FirstOrDefault();
        if (overseas.Count == 0) return null;
        return ctx.Cities.Where(ctx.Targets.PortAccess)
            .OrderBy(c => overseas.Min(t => ctx.Grid.Distance(c.Position, t.Position))).ThenBy(c => c.Id).FirstOrDefault();
    }

    /// <summary>The forward tile where the assault stack gathers before declaring war: on a shared landmass, the
    /// passable own or neutral tile closest to the target's nearest known city (preferring our own territory and
    /// defensive terrain); overseas, the closest coastal port.</summary>
    public Hex? StagingHex(int target)
    {
        if (BorderCity(target) is not { } border) return null;
        var (shared, _) = Known(target);
        if (shared.Count == 0) return border.Position;
        var enemy = shared.OrderBy(c => ctx.Grid.Distance(border.Position, c.Position)).ThenBy(c => c.Id).First();
        var borderPlot = ctx.Sim.State.PlotAt(border.Position);
        int distToEnemy = ctx.Grid.Distance(border.Position, enemy.Position);
        if (distToEnemy <= 2) return border.Position;
        int searchRadius = Math.Min(6, distToEnemy - 1);
        TileId? best = null;
        int bestDist = int.MaxValue;
        bool bestOwn = false;
        int bestDef = int.MinValue;
        foreach (var tile in ctx.Grid.Range(ctx.Tile(border.Position), searchRadius))
        {
            var plot = ctx.Sim.State.Plots[tile.Value];
            if (plot.AreaId != borderPlot.AreaId) continue;
            if (plot.Owner is { } owner && owner != ctx.PlayerId) continue;
            var terrain = ctx.Sim.Content.Get<TerrainDef>(plot.Terrain);
            if (terrain.IsWater || terrain.Impassable || plot.Kind == PlotKind.Peak) continue;
            if (plot.Feature is { } feat && ctx.Sim.Content.Get<FeatureDef>(feat).Impassable) continue;
            var hex = ctx.Grid.HexOf(tile);
            int d = ctx.Grid.Distance(hex, enemy.Position);
            if (d >= distToEnemy) continue;
            bool own = plot.Owner == ctx.PlayerId;
            int def = (plot.Feature is { } f ? ctx.Sim.Content.Get<FeatureDef>(f).DefensePercent : terrain.DefensePercent)
                + (plot.Kind == PlotKind.Hills ? ctx.Sim.Content.Get<RuleConstantsDef>().All.Single().Values.HillsExtraDefense : 0);
            if (best is null || d < bestDist
                || (d == bestDist && own && !bestOwn)
                || (d == bestDist && own == bestOwn && def > bestDef)
                || (d == bestDist && own == bestOwn && def == bestDef && tile.Value < best.Value.Value))
            {
                best = tile; bestDist = d; bestOwn = own; bestDef = def;
            }
        }
        return best is { } chosen ? ctx.Grid.HexOf(chosen) : border.Position;
    }

    /// <summary>Soldiers within reach of the staging tile, beyond the border city's garrison when the staging tile
    /// overlaps it.</summary>
    public int Staged(int target)
    {
        if (StagingHex(target) is not { } stage) return 0;
        int count = ctx.Units.Count(u => ctx.Role(u) is UnitRole.Melee or UnitRole.Siege && u.Health > 0
            && ctx.Grid.Distance(u.Position, stage) <= StagingRadius);
        if (BorderCity(target) is { } border && ctx.Grid.Distance(border.Position, stage) <= StagingRadius)
            count -= army.DesiredGarrisonAt(border.Position, CityView.ThreatOf(ctx, border));
        return count;
    }

    /// <summary>Higher MaxWarRand means a more reluctant leader. Overwhelming advantage increases the urgency.</summary>
    private bool Roll(int target)
    {
        long theirs = Math.Max(1, AiContext.Power(ctx.Sim, target));
        long ours = AiContext.Power(ctx.Sim, ctx.PlayerId);
        int advantage = (int)Math.Clamp(ours / theirs, 1, 8);
        int warRand = ctx.Personality.EffectiveWarRand(ctx.Leader?.MaxWarRand ?? 100);
        int delay = Math.Max(2, warRand / (8 * advantage));
        // If we have siege units ready and a decisive power or tech advantage, commit without waiting on peace-weight RNG.
        int techLead = ctx.Team.Techs.Count - ctx.Sim.TeamOf(target).Techs.Count;
        int surcharge = IsOverseasOnly(target) ? OverseasPowerSurcharge : 0;
        if (ctx.CountUnits(UnitRole.Siege) >= 2 && ours * 100 >= theirs * (165 + surcharge)) return true;
        if (techLead >= 5 && ctx.CountUnits(UnitRole.Siege) >= 1 && ours * 100 >= theirs * (130 + surcharge)) return true;
        return ctx.Sim.Rng.Next(delay) == 0;
    }

    /// <summary>The power advantage (percent) this leader wants before any war, from its love of peace and aggression.</summary>
    private int Need => 125 + 6 * ctx.Personality.EffectivePeaceWeight(ctx.Leader?.BasePeaceWeight ?? 3) + ctx.Personality.WarPowerShift;

    private long Ratio(int player) => AiContext.Power(ctx.Sim, ctx.PlayerId) * 100 / Math.Max(1, AiContext.Power(ctx.Sim, player));

    /// <summary>Still strong enough, with a little slack so preparation does not flicker on and off.</summary>
    private bool Favourable(int player) => AttitudeNeed(player) is { } shift
        && Ratio(player) >= Need + shift + AllyShift(player) + (IsOverseasOnly(player) ? OverseasPowerSurcharge : 0) - 20;

    /// <summary>Among rivals weak enough to attack, the one whose nearby cities are worth the most.</summary>
    public int? ChooseTarget()
    {
        int? best = null; long bestScore = long.MinValue;
        int ourQuality = TopFieldedStrength(ctx.PlayerId);
        foreach (var other in ctx.Sim.State.Players.Where(p => Candidate(p.Id)).OrderBy(p => p.Id))
        {
            if (AttitudeNeed(other.Id) is not { } shift) continue;
            long ratio = Ratio(other.Id);
            long techShift = -Math.Min(35, Math.Max(0, ctx.Team.Techs.Count - ctx.Sim.TeamOf(other.Id).Techs.Count - 4) * 5);
            // Penalize attacking rivals that have actually fielded stronger combat units (not merely unlocked techs
            // without the strategic resources to build them).
            int theirQuality = TopFieldedStrength(other.Id);
            long qualityShift = theirQuality > ourQuality && ourQuality > 0
                ? Math.Min(45, (long)(theirQuality - ourQuality) * 100 / ourQuality / 2) : 0;
            long overseasShift = IsOverseasOnly(other.Id) ? OverseasPowerSurcharge : 0;
            long need = Need + shift + AllyShift(other.Id) + techShift + qualityShift + overseasShift;
            if (ratio < need) continue;
            long score = TargetValue(other.Id) + Math.Min(300, ratio - need) / 2;
            if (score <= bestScore) continue;
            best = other.Id; bestScore = score;
        }
        return best;
    }

    /// <summary>Average base strength of a player's top four living combat units (hundredths), measuring fielded
    /// military quality rather than paper tech unlocks.</summary>
    private int TopFieldedStrength(int player)
    {
        var top = ctx.Sim.State.Units
            .Where(u => u.Owner == player && u.Health > 0)
            .Select(u => ctx.Def(u).Strength)
            .Where(s => s > 0)
            .OrderByDescending(s => s)
            .Take(4)
            .ToArray();
        return top.Length == 0 ? 0 : top.Sum() * 100 / top.Length;
    }

    /// <summary>What the target's three nearest known cities are worth (<see cref="CitySubject"/>): population,
    /// wonders, resources in reach and what valuers add, less their distance.</summary>
    public long TargetValue(int player) =>
        KnownCities(player).Select(c => (City: c, Distance: ctx.Cities.Min(own => ctx.Grid.Distance(own.Position, c.Position))))
            .OrderBy(x => x.Distance).ThenBy(x => x.City.Id).Take(3)
            .Sum(x => CityValue(x.City) - 6L * x.Distance);

    private long CityValue(City city)
    {
        long value = 10L * city.Population;
        value += 25L * city.Buildings.Count(b => CityBuildingRules.IsWonder(ctx.Sim.Content.Get<BuildingDef>(b)));
        value += 8L * ctx.Grid.Range(ctx.Tile(city.Position), 2).Count(t => ctx.Sim.State.Plots[t.Value].Bonus is not null
            && ctx.Sim.State.Plots[t.Value].Revealed.Contains(ctx.Team.Id));
        return value + ctx.Adjustment(new CitySubject(city));
    }

    /// <summary>A rival already at war with one of our allies or with a player this leader is Friendly with is a target
    /// worth joining against: the bar drops by 30 points.</summary>
    public int AllyShift(int player)
    {
        var relations = ctx.Sim.Rules().Relations;
        int theirTeam = ctx.Sim.State.PlayerById(player).TeamId;
        bool allyAtWar = ctx.Sim.State.Players.Any(p => p.TeamId != ctx.Self.TeamId && p.TeamId != theirTeam
            && PlayerRules.IsNation(ctx.Sim, p.Id) && ctx.Sim.State.TeamById(p.TeamId).Wars.Contains(theirTeam)
            && (relations.Allied(ctx.Sim, ctx.Self.TeamId, p.TeamId)
                || relations.DispositionToward(ctx.Sim, ctx.PlayerId, p.Id) == Disposition.Friendly));
        return allyAtWar ? -30 : 0;
    }

    /// <summary>Extra power advantage (percent) wanted before attacking a player, from how this leader regards it:
    /// a grudge lowers the bar, goodwill raises it, and a friend or an ally is never attacked.</summary>
    public int? AttitudeNeed(int player)
    {
        var relations = ctx.Sim.Rules().Relations;
        if (relations.Allied(ctx.Sim, ctx.Self.TeamId, ctx.Sim.State.PlayerById(player).TeamId)) return null;
        return relations.DispositionToward(ctx.Sim, ctx.PlayerId, player) switch
        {
            Disposition.Furious => -40,
            Disposition.Annoyed => -20,
            Disposition.Pleased => ctx.Personality.PleasedWarPenalty,
            Disposition.Friendly => null,
            _ => 0,
        };
    }

    /// <summary>The player's revealed cities on a landmass we share, or beachhead cities overseas when we have
    /// lift capacity and naval parity.</summary>
    private IEnumerable<City> KnownCities(int player)
    {
        var (shared, overseas) = Known(player);
        return shared.Count > 0 ? shared : overseas;
    }

    private HashSet<int>? _ownAreas;
    private readonly Dictionary<int, (List<City> Shared, List<City> Overseas)> _known = [];

    /// <summary>The player's revealed cities on our landmasses and, beyond them, its revealed beachhead cities
    /// overseas. Worked out once per player for this planner: nothing it issues moves a city.</summary>
    private (List<City> Shared, List<City> Overseas) Known(int player)
    {
        if (_known.TryGetValue(player, out var known)) return known;
        _ownAreas ??= ctx.Cities.Select(c => ctx.Sim.State.PlotAt(c.Position).AreaId).ToHashSet();
        List<City> shared = [], overseas = [];
        foreach (var city in ctx.Sim.State.Cities)
        {
            if (city.Owner != player) continue;
            var plot = ctx.Sim.State.PlotAt(city.Position);
            if (!plot.Revealed.Contains(ctx.Team.Id)) continue;
            if (_ownAreas.Contains(plot.AreaId)) shared.Add(city);
            else if (ctx.Targets.Beaches(city).Any()) overseas.Add(city);
        }
        return _known[player] = (shared, overseas);
    }

    private bool IsOverseasOnly(int player) => Known(player) is { Shared.Count: 0, Overseas.Count: > 0 };

    /// <summary>Overseas invasions are risky: require cross-water lift (embarkation or >= 2 transports + escort from a
    /// coastal port) and naval combat parity against the target before considering an overseas war.</summary>
    public bool CanProjectOverseas(int target)
    {
        bool embarkLift = ctx.Sim.Rules().EmbarkRules.Count > 0
            && ctx.Units.Count(u => ctx.Alive(u) && u.Health > 0 && ctx.Role(u) is UnitRole.Melee or UnitRole.Siege && ctx.CanEmbark(u)) >= 4;
        bool fleetLift = ctx.Cities.Any(ctx.Targets.PortAccess)
            && ctx.CountUnits(UnitRole.NavalTransport) >= 2
            && ctx.CountUnits(UnitRole.NavalCombat) >= 1;
        if (!embarkLift && !fleetLift) return false;
        long ourNavy = NavalCombatStrength(ctx.PlayerId);
        long theirNavy = NavalCombatStrength(target);
        return ourNavy >= theirNavy;
    }

    private long NavalCombatStrength(int player) => ctx.Sim.State.Units
        .Where(u => u.Owner == player && u.Health > 0 && ctx.Role(u) == UnitRole.NavalCombat)
        .Sum(u => (long)ctx.Def(u).Strength * u.Health / 100);

    private bool Candidate(int player)
    {
        if (player == ctx.PlayerId || !PlayerRules.IsNation(ctx.Sim, player) || ctx.Sim.State.PlayerById(player).TeamId == ctx.Self.TeamId) return false;
        if (ctx.Cities.Count == 0) return false;
        var (shared, overseas) = Known(player);
        if (shared.Count > 0)
            return shared.Min(c => ctx.Cities.Min(own => ctx.Grid.Distance(own.Position, c.Position))) <= 22;
        if (!CanProjectOverseas(player)) return false;
        var ports = ctx.Cities.Where(ctx.Targets.PortAccess).ToList();
        if (ports.Count == 0) return false;
        return overseas.Count > 0 && overseas.Min(c => ports.Min(p => ctx.Grid.Distance(p.Position, c.Position))) <= OverseasRange;
    }

    /// <summary>Propose a bilateral peace treaty when the war is being lost (in power or in results), or when a long
    /// war has stopped paying: after <see cref="LongWarTurns"/> turns only a war whose score keeps growing goes on.
    /// Returns true when a peace proposal was sent.</summary>
    private bool MakePeace()
    {
        bool proposed = false;
        var diplomacy = ctx.Sim.Rules().Diplomacy;
        var relations = ctx.Sim.Rules().Relations;
        foreach (var teamId in ctx.Team.Wars.ToList())
        {
            var enemies = ctx.Sim.State.TeamById(teamId).Members.Where(m => PlayerRules.IsNation(ctx.Sim, m)).ToList();
            if (enemies.Count == 0) continue;
            if (!ctx.WantsPeace(teamId)) continue;
            int target = enemies[0];
            if (relations.ValidatePeace(ctx.Sim, ctx.PlayerId, target) is not null) continue;
            if (diplomacy.Deals(ctx.Sim).Any(d => d.Proposer == ctx.PlayerId && d.Recipient == target
                && d.Items.Any(i => i.Kind == TradeItemKind.PeaceTreaty)
                && (d.Status == DiplomaticDealStatus.Proposed || ctx.Turn - d.ProposedTurn < 10))) continue;
            if (ctx.Issue(new ProposeDealCommand { Player = ctx.PlayerId, Target = target, Items = [new(ctx.PlayerId, TradeItemKind.PeaceTreaty)] }))
                proposed = true;
        }
        return proposed;
    }

    /// <summary>Whether a war with this balance of power, score, length and attrition should end.</summary>
    public static bool WantsPeace(long mine, long theirs, int score, int length, int attrition = 0)
    {
        bool outgunned = mine * 100 < theirs * 85;
        bool beaten = score <= LosingScore;
        // The longer the war, the more it must be paying to go on. A side clearly stronger and not losing presses its
        // advantage for longer before a stall counts, but a stall still ends even its war.
        bool pressing = mine * 100 >= theirs * PressAdvantagePercent && score >= PressAdvantageScore;
        int patience = pressing ? 2 * LongWarTurns : LongWarTurns;
        bool stalled = length > patience && score < (long)WinningScore * length / patience;
        bool exhausted = (attrition >= 120 && score < WinningScore) || attrition >= 220;
        return outgunned || beaten || stalled || exhausted;
    }

    /// <summary>Power (percent of the enemy's) and least war score at which a side presses its advantage: it waits
    /// twice <see cref="LongWarTurns"/> before a stalled war counts against it.</summary>
    internal const int PressAdvantagePercent = 130, PressAdvantageScore = -50;
}
