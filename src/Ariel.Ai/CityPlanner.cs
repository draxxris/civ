using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Ai;

/// <summary>Production choice for every city: emergencies, expansion, then flavor-weighted value.</summary>
internal sealed class CityPlanner(AiContext ctx, SitePlanner sites, ArmyPlan army)
{
    private readonly BuildingWorth _worth = new(ctx);
    private const int ParallelCities = 3, ParallelBuildings = 8;
    private readonly Lazy<AiOptions> _options = new(() => new AiOptions(ctx), LazyThreadSafetyMode.ExecutionAndPublication);
    private int _settlersQueued, _workersQueued, _wondersQueued, _soldiersQueued;
    public IReadOnlyList<CityView> Views { get; private set; } = [];
    private Dictionary<int, CityFocus> _focus = new();
    private readonly Dictionary<int, int> _desiredGarrison = new();
    private int? _gpFarmCityId, _topCommerceCityId;
    private readonly HashSet<int> _topProductionCities = new();
    private readonly HashSet<int> _topCultureCities = new();
    private readonly HashSet<int> _warHubs = new();
    private readonly OperationalWar _ops = new(ctx);
    private string? _dominantEnemyCombat;
    private CityFocus FocusOf(CityView v) => _focus.GetValueOrDefault(v.City.Id);
    private int DesiredGarrison(CityView v)
    {
        if (!_desiredGarrison.TryGetValue(v.City.Id, out int wanted))
            _desiredGarrison[v.City.Id] = wanted = army.DesiredGarrison(v);
        return wanted;
    }
    public AiOptions Options => _options.Value;

    public void Plan()
    {
        AnnexMaturePuppets();
        Views = ParallelScoring.Select(ctx.Sim, ctx.Cities, ParallelCities, ctx.ViewOf);
        bool favorGold = ctx.Weight("gold") > ctx.Weight("science");
        _focus = Views.ToDictionary(v => v.City.Id, v => CityFocusRules.Focus(v, Views, favorGold));
        _dominantEnemyCombat = _ops.DominantEnemyCombatType();
        UpdateSpecialCities();
        _warHubs.Clear();
        _warHubs.UnionWith(_ops.WarHubs(Views));
        CountQueued();
        _desiredGarrison.Clear();
        // Precompute desired garrisons before SetCityProductionCommand resets the segment and pressure grid.
        foreach (var view in Views)
            if (!IsPuppet(view.City)) _desiredGarrison[view.City.Id] = army.DesiredGarrison(view);
        foreach (var view in Views.OrderByDescending(v => v.Population).ThenBy(v => v.City.Id))
        {
            if (!IsPuppet(view.City) && NeedsChoice(view)) Choose(view);
        }
    }

    private void AnnexMaturePuppets()
    {
        var candidates = ctx.Cities.Where(IsMaturePuppet).OrderBy(city => city.Id).ToArray();
        if (candidates.Length == 0 || !EconomyCanAnnex()) return;
        foreach (var city in candidates)
            ctx.Issue(new ResolveCityConquestCommand { Player = ctx.PlayerId, CityId = city.Id, Option = CityConquestOption.Annex });
    }

    private bool IsMaturePuppet(City city) =>
        city.Extensions.Get<CityRuleState>(ctx.Sim.Content) is { IsPuppet: true, OccupationTurns: 0 };

    private bool EconomyCanAnnex()
    {
        if (ctx.Self.Treasury < EconomyPlanner.Reserve(ctx.Cities.Count)) return false;
        return ctx.Service<IPlayerEconomyService>().Calculate(ctx.Sim, ctx.PlayerId).NetGold >= 0;
    }

    // These counters reserve this pass's production choices, including replaced heads, as before.
    // Exact all-queue role counts live in the context segment and reset after each accepted command.
    private void CountQueued()
    {
        foreach (var city in ctx.Cities)
        {
            if (city.ProductionQueue.FirstOrDefault() is not { Kind: "cities:unit" } head) { CountWonder(city); continue; }
            var role = ctx.Catalog.Roles.GetValueOrDefault(head.ContentId);
            if (role == UnitRole.Settler) _settlersQueued++;
            else if (role == UnitRole.Worker) _workersQueued++;
            else if (role is UnitRole.Melee or UnitRole.Siege) _soldiersQueued++;
        }
    }

    private void CountWonder(City city)
    {
        if (city.ProductionQueue.FirstOrDefault() is { Kind: "cities:building" } head
            && CityBuildingRules.IsWonder(ctx.Sim.Content.Get<BuildingDef>(head.ContentId))) _wondersQueued++;
    }

    private bool IsPuppet(City city) => city.Extensions.Get<CityRuleState>(ctx.Sim.Content)?.IsPuppet == true;

    private bool NeedsChoice(CityView v)
    {
        if (v.City.ProductionQueue.Count == 0) return true;
        var head = v.City.ProductionQueue[0];
        if (head.Kind == "economy:process") return true;
        if (!ctx.CanProduce(v.City.Id, head.Kind, head.ContentId)) return true;
        if (head.Kind != "cities:unit") return v.Garrison < DesiredGarrison(v) || NeedsEscort() || ReadyToColonize(v, head);
        var role = ctx.Catalog.Roles.GetValueOrDefault(head.ContentId);
        if (v.Garrison < DesiredGarrison(v) && role != UnitRole.Melee) return true;
        return role == UnitRole.Settler && !SettlerStillWanted(v);
    }

    private bool ReadyToColonize(CityView view, ProductionOrder head) => ctx.Cities.Count < 3 && CanExpand(view)
        && head.Kind == "cities:building"
        && !CityBuildingRules.IsWonder(ctx.Sim.Content.Get<BuildingDef>(head.ContentId))
        && head.Progress * 2 < ctx.Sim.Content.Get<BuildingDef>(head.ContentId).Cost;

    private bool SettlerStillWanted(CityView v) => sites.WantsMoreCities(ctx.CountUnits(UnitRole.Settler), 0) && v.Population >= 2;

    private void Choose(CityView v)
    {
        foreach (var (kind, id) in Candidates(v))
            if (ctx.Issue(new SetCityProductionCommand { Player = ctx.PlayerId, CityId = v.City.Id, Kind = kind, ContentId = id })) { Note(kind, id); return; }
    }

    private void Note(string kind, string id)
    {
        if (kind == "cities:building") { if (CityBuildingRules.IsWonder(ctx.Sim.Content.Get<BuildingDef>(id))) _wondersQueued++; return; }
        if (kind != "cities:unit") return;
        var role = ctx.Catalog.Roles.GetValueOrDefault(id);
        if (role == UnitRole.Settler) _settlersQueued++;
        else if (role == UnitRole.Worker) _workersQueued++;
        else if (role is UnitRole.Melee or UnitRole.Siege) _soldiersQueued++;
    }

    private IEnumerable<(string Kind, string Id)> Candidates(CityView v)
    {
        foreach (var unit in Emergency(v)) yield return unit;
        foreach (var unit in Expansion(v)) yield return unit;
        foreach (var scored in Scored(v)) yield return scored;
        foreach (var process in Processes()) yield return ("economy:process", process);
    }

    private IEnumerable<(string, string)> Emergency(CityView v)
    {
        int garrisonWanted = DesiredGarrison(v);
        if (NeedsEscort() && v.City.Id == ctx.Cities.Min(c => c.Id)) garrisonWanted++;
        if (v.Garrison >= garrisonWanted) yield break;
        // Even a warrior is better than leaving a city empty. City-defense types receive a preference, not a gate.
        if (Options.Best(v.City, UnitRole.Melee, u => AiOptions.DefenderQuality(u) + (v.Threat > 0 ? u.Strength * 30 + OperationalWar.CounterBonus(u, _dominantEnemyCombat) : 0) + (AiOptions.Defends(u) ? 30 : 0)) is { } defender)
            yield return ("cities:unit", defender.Id);
    }

    private bool NeedsEscort() => ctx.CountUnits(UnitRole.Settler) > 0
        && army.Soldiers + _soldiersQueued <= Views.Sum(army.DesiredGarrison);

    private IEnumerable<(string, string)> Expansion(CityView v)
    {
        if (CanExpand(v) && Options.Best(v.City, UnitRole.Settler, u => -u.Cost) is { } settler)
            yield return ("cities:unit", settler.Id);
        int workers = ctx.CountUnits(UnitRole.Worker) + _workersQueued;
        if (v.Population >= 2 && workers < (ctx.Cities.Count * 3 + 3) / 4
            && Options.Best(v.City, UnitRole.Worker, u => -u.Cost) is { } worker) yield return ("cities:unit", worker.Id);
        if (NeedsExplorer(v) && Options.Best(v.City, UnitRole.Explorer, u => -u.Cost) is { } scout)
            yield return ("cities:unit", scout.Id);
    }



    private bool CanExpand(CityView v) => v.Threat == 0 && v.Population >= 2
        && ctx.Strategy?.Posture is not StrategicPosture.Defend
        && sites.WantsMoreCities(ctx.CountUnits(UnitRole.Settler), _settlersQueued);

    private bool NeedsExplorer(CityView v) => ctx.Turn < 40 && ctx.CountUnits(UnitRole.Explorer) == 0
        && v.City.Id == ctx.Cities[0].Id;

    private IEnumerable<(string, string)> Scored(CityView v)
    {
        var options = new List<(string Kind, string Id, long Score)>();
        var buildings = Options.Buildings;
        if (buildings.Count >= ParallelBuildings) ctx.Service<ICityProductionService>().WarmEligibility(ctx.Sim);
        var rated = ParallelScoring.Select(ctx.Sim, buildings, ParallelBuildings, b => Rate(b, v));
        for (int i = 0; i < buildings.Count; i++)
            if (rated[i] is { } score) options.Add(("cities:building", buildings[i].Id, score));
        if (army.Soldiers + _soldiersQueued < army.Want(Views) && v.Production >= 2) options.AddRange(ArmyOptions(v));
        options.AddRange(StrategicOptions(v));
        options.AddRange(Wished(v));
        return options.OrderByDescending(o => o.Score).ThenBy(o => o.Id, StringComparer.Ordinal).Select(o => (o.Kind, o.Id));
    }

    /// <summary>What mods wish this city to produce (<see cref="IProductionWishes"/>), kept when plausible and legal.</summary>
    private IEnumerable<(string, string, long)> Wished(CityView v)
    {
        var profiler = ctx.Sim.Profiler;
        foreach (var source in ctx.Catalog.Wishes)
        {
            // Timed per step of the source's own enumeration, so the plausibility checks between steps stay out of it.
            using var wishes = source.Wishes(ctx, v.City).GetEnumerator();
            while (true)
            {
                bool more;
                using (profiler.Measure(ProfileKind.AiSeam, source)) more = wishes.MoveNext();
                if (!more) break;
                var wish = wishes.Current;
                if (Options.IsPlausible(wish.Kind, wish.ContentId) && ctx.CanProduce(v.City.Id, wish.Kind, wish.ContentId))
                    yield return (wish.Kind, wish.ContentId, wish.Score);
            }
        }
    }

    private int CountRole(UnitRole role) => ctx.CountUnits(role) + ctx.CountQueued(role);

    private IEnumerable<(string, string, long)> StrategicOptions(CityView view)
    {
        var targets = ctx.Targets;
        bool war = ctx.Team.Wars.Count > 0 || ctx.Strategy?.Posture == StrategicPosture.PrepareWar;
        if (targets.Coastal(view.City))
            foreach (var option in NavalOptions(view, targets, war)) yield return option;
        if (!war) yield break;
        if (_warHubs.Contains(view.City.Id))
        {
            var quota = _ops.Quota(Views.Sum(DesiredGarrison));
            if (quota.NeedsSiege
                && Options.Best(view.City, UnitRole.Siege, u => AiOptions.Quality(u) + u.BombardRate + u.BombRange * 10) is { } opSiege)
                yield return ("cities:unit", opSiege.Id, 600);
            if (quota.NeedsAttackers
                && Options.Best(view.City, UnitRole.Melee, u => AiOptions.Quality(u) + OperationalWar.CounterBonus(u, _dominantEnemyCombat), AiOptions.Attacks) is { } opAttacker)
                yield return ("cities:unit", opAttacker.Id, 550);
        }
        int land = ctx.CountUnits(UnitRole.Melee) + ctx.CountUnits(UnitRole.Siege);
        if (CountRole(UnitRole.Siege) < Math.Max(1, land / 4)
            && Options.Best(view.City, UnitRole.Siege, u => AiOptions.Quality(u) + u.BombardRate + u.BombRange * 10) is { } siege)
            yield return ("cities:unit", siege.Id, 340);
        int wantMedics = Math.Clamp(land / 8, 1, 3);
        if (land >= 6 && CountRole(UnitRole.Medic) < wantMedics
            && Options.Best(view.City, UnitRole.Medic, MedicQuality) is { } medic)
            yield return ("cities:unit", medic.Id, 320);
    }

    private int MedicQuality(UnitDef u)
    {
        int heal = 0;
        foreach (var (promoId, enabled) in u.FreePromotions)
        {
            if (!enabled || !ctx.Sim.Content.TryGet<PromotionDef>(promoId, out var p)) continue;
            heal += p.SameTileHealChange + p.AdjacentTileHealChange;
        }
        return heal * 10 + u.Moves * 25 - u.Cost / 20;
    }

    private IEnumerable<(string, string, long)> NavalOptions(CityView view, CampaignTargets targets, bool war)
    {
        int land = ctx.CountUnits(UnitRole.Melee) + ctx.CountUnits(UnitRole.Siege);
        bool embarkActive = ctx.Sim.Rules().EmbarkRules.Count > 0
            && ctx.Units.Any(u => ctx.Role(u) is UnitRole.Melee or UnitRole.Siege && ctx.CanEmbark(u));
        bool overseas = targets.OverseasTarget(targets.Area(view.City.Position)) is not null
            || ctx.Cities.Select(c => targets.Area(c.Position)).Distinct().Count() > 1;
        bool hasOverseasRival = !overseas && !war && !embarkActive && ctx.Cities.Count >= 3
            && (ctx.Personality.Aggression >= 65 || ctx.Weight("military") >= 6)
            && ctx.Sim.State.Cities.Any(c => c.Owner != ctx.PlayerId && PlayerRules.IsNation(ctx.Sim, c.Owner)
                && ctx.Sim.State.PlayerById(c.Owner).TeamId != ctx.Self.TeamId
                && ctx.Sim.State.PlotAt(c.Position).Revealed.Contains(ctx.Team.Id)
                && targets.Area(c.Position) != targets.Area(view.City.Position));
        bool needTransport = war && !embarkActive && CountRole(UnitRole.NavalTransport) < Math.Max(1, land / 4) && overseas;
        bool needPeacetimeFleet = hasOverseasRival && CountRole(UnitRole.NavalTransport) < 2;
        bool needColonyTransport = !embarkActive && CountRole(UnitRole.NavalTransport) == 0 && sites.HasOverseasSite();
        if ((needTransport || needPeacetimeFleet || needColonyTransport)
            && Options.Best(view.City, UnitRole.NavalTransport, u => Math.Max(u.Cargo, u.TotalCargo) * 100 - u.Cost,
                u => u.CargoDomain is null or "military:domain_land") is { } transport)
            yield return ("cities:unit", transport.Id, needTransport ? 390 : needPeacetimeFleet ? 270 : 260);
        int escorts = CountRole(UnitRole.NavalCombat) + CountRole(UnitRole.NavalExplorer);
        int wantEscorts = embarkActive && overseas ? Math.Max(2, land / 5) : Math.Max(1, CountRole(UnitRole.NavalTransport));
        bool needPeacetimeEscort = hasOverseasRival && CountRole(UnitRole.NavalTransport) > 0 && CountRole(UnitRole.NavalCombat) == 0;
        if ((war && escorts < wantEscorts || needPeacetimeEscort)
            && Options.Best(view.City, UnitRole.NavalCombat, AiOptions.Quality) is { } ship)
            yield return ("cities:unit", ship.Id, needTransport || embarkActive ? 380 : war ? 300 : 260);
        foreach (var option in NavalExploration(view, targets, escorts)) yield return option;
    }

    private IEnumerable<(string, string, long)> NavalExploration(CityView view, CampaignTargets targets, int escorts)
    {
        if (escorts != 0) yield break;
        if (!ctx.Grid.Tiles.Any(t => targets.Water(t) && !ctx.Sim.State.Plots[t.Value].Revealed.Contains(ctx.Team.Id))) yield break;
        if (Options.Best(view.City, UnitRole.NavalExplorer, u => u.Moves * 20 + u.Strength) is { } explorer)
            yield return ("cities:unit", explorer.Id, 170);
    }

    private IEnumerable<(string, string, long)> ArmyOptions(CityView v)
    {
        int shortage = army.Want(Views) - army.Soldiers - _soldiersQueued;
        long strategyShift = ctx.Strategy?.Posture switch
        {
            StrategicPosture.PrepareWar => 100,
            StrategicPosture.TotalWar or StrategicPosture.Defend => 140,
            StrategicPosture.Stabilize => -15,
            _ => 0,
        };
        // Safe interior non-hub cities ease off military mobilization once the empire's army quota is nearly met,
        // so War Hubs build the strike force while interior cities keep developing science and economy.
        bool safeInterior = v.Threat == 0 && !_warHubs.Contains(v.City.Id) && Views.Count >= 4 && shortage <= 2;
        if (safeInterior && strategyShift > 0) strategyShift /= 2;
        long drive = 80 + Math.Min(4, shortage) * 40 + (ctx.Leader?.BuildUnitProbability ?? 25)
            + (ctx.Personality.Aggression - 50) / 2 + (ctx.AtWarWithPlayers ? 50 : 0) + strategyShift;
        if (FocusOf(v) == CityFocus.Military) drive += 40;
        if (Options.Best(v.City, UnitRole.Melee, u => AiOptions.Quality(u) + OperationalWar.CounterBonus(u, _dominantEnemyCombat), AiOptions.Attacks) is { } attacker) yield return ("cities:unit", attacker.Id, drive);
        if (ctx.CountUnits(UnitRole.Siege) < 1 + ctx.Cities.Count / 3 && Options.Best(v.City, UnitRole.Siege, AiOptions.Quality) is { } siege)
            yield return ("cities:unit", siege.Id, drive + (ctx.Team.Wars.Count > 0 && army.Soldiers >= 5 ? 20 : -5));
    }

    private void UpdateSpecialCities()
    {
        _gpFarmCityId = null;
        _topCommerceCityId = null;
        _topProductionCities.Clear();
        _topCultureCities.Clear();
        if (Views.Count < 3) return;
        var active = Views.Where(v => !IsPuppet(v.City)).ToList();
        if (active.Count < 3) return;
        _gpFarmCityId = ctx.Strategy?.GreatPersonFarm;
        _topCommerceCityId = active.OrderByDescending(v => v.Commerce).ThenBy(v => v.City.Id)
            .Select(v => (int?)v.City.Id).FirstOrDefault();
        foreach (var v in active.OrderByDescending(v => v.Production).ThenBy(v => v.City.Id).Take(2))
            _topProductionCities.Add(v.City.Id);
        if (ctx.Strategy?.VictoryGoal == "victory:culture")
        {
            var cultureSvc = ctx.Sim.Rules().CityCulture;
            foreach (var v in active.OrderByDescending(v => cultureSvc.LevelIndex(ctx.Sim, v.City.Id))
                .ThenByDescending(v => v.Commerce).ThenBy(v => v.City.Id).Take(3))
                _topCultureCities.Add(v.City.Id);
        }
    }

    private long? Rate(BuildingDef b, CityView v)
    {
        bool wonder = CityBuildingRules.IsWonder(b);
        if (wonder && !WonderAffordable(b, v)) return null;
        if (!ctx.CanProduce(v.City.Id, "cities:building", b.Id)) return null;
        int value = _worth.Value(b, v) + (int)ctx.Personality.BuildingBonus(b) + ctx.Adjustment(new BuildingSubject(b, v.City));
        if (wonder) value += 30 + (ctx.Leader?.WonderConstructRand ?? 0) / 2;
        if (value < 14) return null;
        value = value * FocusPercent(b, v) / 100;
        value = value * StrategyBuildingPercent(b, v) / 100;
        value = value * NationalWonderPercent(b, v) / 100;
        if (_topCultureCities.Contains(v.City.Id) && (b.CommerceModifiers.Culture > 0 || b.CommerceChanges.Culture > 0))
            value = value * 150 / 100;
        return value * 1000L / BuildCost(b.Cost, v);
    }

    /// <summary>Boost National Wonders (player-limited, non-world) in the city where their multiplier compounds best.</summary>
    private int NationalWonderPercent(BuildingDef b, CityView v)
    {
        if (b.Limits.Player != 1 || b.Limits.World >= 0 || Views.Count < 3) return 100;
        if (b.GreatPeopleRateModifier > 0 && _gpFarmCityId == v.City.Id) return 140;
        if ((b.CommerceModifiers.Research > 0 || b.CommerceModifiers.Gold > 0) && _topCommerceCityId == v.City.Id) return 135;
        if ((b.YieldModifiers.Production > 0 || b.MilitaryProductionModifier > 0) && _topProductionCities.Contains(v.City.Id)) return 135;
        return 100;
    }

    private int StrategyBuildingPercent(BuildingDef b, CityView v)
    {
        if (ctx.Strategy is not { } strategy) return 100;
        bool coreEcon = b.CommerceModifiers.Research > 0 || b.CommerceChanges.Research > 0
            || b.YieldChanges.Food > 0 || b.YieldModifiers.Food > 0
            || b.YieldChanges.Production > 0 || b.YieldModifiers.Production > 0
            || b.CommerceModifiers.Gold > 0;
        bool safeInterior = v.Threat == 0 && !_warHubs.Contains(v.City.Id) && Views.Count >= 4;
        return strategy.Posture switch
        {
            StrategicPosture.Develop when coreEcon => 125,
            StrategicPosture.Stabilize when b.CommerceModifiers.Gold > 0 || b.CommerceChanges.Gold > 0
                || b.YieldModifiers.Commerce > 0 => 135,
            var p when p.IsMilitary() && (b.Experience > 0 || b.DefensePercent > 0) => 125,
            var p when p.IsFighting() && safeInterior && coreEcon => 100,
            var p when p.IsFighting() => 80,
            _ => 100,
        };
    }

    internal const int SlowBuildTurns = 15;

    /// <summary>Cost plus a surcharge for builds that tie a weak city up for many turns. Items finishing within
    /// <see cref="SlowBuildTurns"/> turns keep the plain cost; each turn past that adds a share of the cost.</summary>
    public static long BuildCost(int cost, CityView v)
    {
        long turns = (cost + v.Production - 1) / v.Production;
        return cost + 60 + cost * Math.Max(0, turns - SlowBuildTurns) / SlowBuildTurns;
    }

    /// <summary>Percentage applied to a building's value for this city's specialization.</summary>
    private int FocusPercent(BuildingDef b, CityView v) => FocusOf(v) switch
    {
        CityFocus.Science when b.CommerceModifiers.Research > 0 || b.CommerceChanges.Research > 0 => 125,
        CityFocus.Commerce when b.CommerceModifiers.Gold > 0 || b.CommerceChanges.Gold > 0 || b.YieldModifiers.Commerce > 0 => 125,
        CityFocus.Production when CityBuildingRules.IsWonder(b) || b.YieldModifiers.Production > 0 => 120,
        CityFocus.Military when b.Experience > 0 || b.DefensePercent > 0 => 130,
        _ => 100,
    };

    private bool WonderAffordable(BuildingDef b, CityView v) =>
        _wondersQueued < (ctx.Cities.Count + 1) / 2 && v.Production * 40 >= b.Cost && v.Population >= 4;

    private IEnumerable<string> Processes()
    {
        bool poor = ctx.Self.Treasury < EconomyPlanner.Reserve(ctx.Cities.Count);
        yield return poor ? "economy:process_wealth" : "economy:process_research";
        yield return "economy:process_wealth";
        yield return "economy:process_culture";
        yield return "economy:process_idle";
    }
}
