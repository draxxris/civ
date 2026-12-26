using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Rules.Foundation;

namespace Ariel.Game;

/// <summary>The base game as the kernel and everyone else sees it. It answers the kernel's <see cref="IRuleset"/>
/// questions and holds every base service as a field, resolved once when content freezes. Rules, mods and the client
/// reach a service through <see cref="GameRulesAccess.Rules(Simulation)"/> instead of searching the service registry
/// on each call. The registry stays the source of truth: a base module registers its services there, and the seams
/// that many mods implement (modifier sources, requirement evaluators, production kinds) are still read from it.</summary>
public sealed class GameRules : IRuleset
{
    private const string ExploreAiSuffix = ":unitai_explore";
    private readonly NewGameSetup _setup = new();

    internal GameRules() { }
    /// <summary>Turn-to-date conversion.</summary>
    public IGameCalendar Calendar { get; private set; } = null!;
    /// <summary>Cliff and height rules of the map.</summary>
    public IMapGeometry MapGeometry { get; private set; } = null!;
    /// <summary>Start plot scoring and assignment.</summary>
    public IStartingPositionService StartingPositions { get; private set; } = null!;
    /// <summary>Sight, fog memory and unit visibility.</summary>
    public IVisibilityService Visibility { get; private set; } = null!;
    /// <summary>Plot yield calculation.</summary>
    public IPlotYieldService PlotYields { get; private set; } = null!;
    /// <summary>Fresh water and irrigation queries.</summary>
    public IWaterService Water { get; private set; } = null!;
    /// <summary>Plot changes after the map exists, with the map kept consistent.</summary>
    public ITerrainChanges TerrainChanges { get; private set; } = null!;
    /// <summary>Taking a route or improvement off a plot, for pillage, bombing and dismantling.</summary>
    public IPlotClearance PlotClearance { get; private set; } = null!;
    /// <summary>Worker builds and their validation.</summary>
    public IWorkerBuildService WorkerBuilds { get; private set; } = null!;
    /// <summary>Resources connected to a city.</summary>
    public IResourceNetwork Resources { get; private set; } = null!;
    /// <summary>City-to-city trade network connections.</summary>
    public ICityConnectionService CityConnections { get; private set; } = null!;
    /// <summary>Research targets, progress and discovery.</summary>
    public IResearchService Research { get; private set; } = null!;
    /// <summary>Commerce rates, income and upkeep.</summary>
    public IPlayerEconomyService Economy { get; private set; } = null!;
    /// <summary>The loaded commerce types and their behaviour.</summary>
    public CommerceRoster Commerce { get; private set; } = null!;
    /// <summary>Research output a player's economy supplies.</summary>
    public IPlayerResearchSource ResearchSource { get; private set; } = null!;
    /// <summary>Culture a city's commerce supplies.</summary>
    public ICityCultureSource CityCultureSource { get; private set; } = null!;
    /// <summary>Production-to-commerce processes.</summary>
    public ICityProcessService Processes { get; private set; } = null!;
    /// <summary>Hurrying production.</summary>
    public ICityHurryService Hurry { get; private set; } = null!;
    /// <summary>Buildings a city runs.</summary>
    public ICityBuildingService CityBuildings { get; private set; } = null!;
    /// <summary>City capture, razing and transfer.</summary>
    public ICityCaptureService CityCapture { get; private set; } = null!;
    /// <summary>Validated city orders.</summary>
    public ICityCommandService CityCommands { get; private set; } = null!;
    /// <summary>Drafting units from cities.</summary>
    public ICityConscriptService Conscription { get; private set; } = null!;
    /// <summary>City culture and borders.</summary>
    public ICityCultureService CityCulture { get; private set; } = null!;
    /// <summary>City food and growth.</summary>
    public ICityGrowthService CityGrowth { get; private set; } = null!;
    /// <summary>City maintenance costs.</summary>
    public ICityMaintenanceService CityMaintenance { get; private set; } = null!;
    /// <summary>City production queues and eligibility.</summary>
    public ICityProductionService CityProduction { get; private set; } = null!;
    /// <summary>City-scoped requirement leaves.</summary>
    public ICityRequirementService CityRequirements { get; private set; } = null!;
    /// <summary>City health and happiness.</summary>
    public ICityWellbeingService CityWellbeing { get; private set; } = null!;
    /// <summary>Citizen and specialist assignment.</summary>
    public ICityWorkService CityWork { get; private set; } = null!;
    /// <summary>City yields and commerce.</summary>
    public ICityYieldService CityYields { get; private set; } = null!;
    /// <summary>Everything that lasts for a while: timers of registered kinds, with their modifiers, expiry and holders.</summary>
    public ITimers Timers { get; private set; } = null!;
    /// <summary>Unit lifecycle, cargo, promotion and upkeep.</summary>
    public IUnitService Units { get; private set; } = null!;
    /// <summary>Unit movement rules.</summary>
    public IMovementService Movement { get; private set; } = null!;
    /// <summary>Unit pathfinding.</summary>
    public IPathfindingService Paths { get; private set; } = null!;
    /// <summary>Combat between units, city defences and the combat record.</summary>
    public ICombatService Combat { get; private set; } = null!;
    /// <summary>Civics and anarchy.</summary>
    public IGovernmentService Government { get; private set; } = null!;
    /// <summary>Civilizations, leaders and traits.</summary>
    public IPeoplesService Peoples { get; private set; } = null!;
    /// <summary>Contact, war and peace, border passage and what players remember of each other.</summary>
    public IRelationsService Relations { get; private set; } = null!;

    /// <summary>Attitudes, agreements and deals between players, and the resources and gold the deals exchange.</summary>
    public IDiplomacyService Diplomacy { get; private set; } = null!;
    /// <summary>Players' scores.</summary>
    public IPlayerScores Scores { get; private set; } = null!;
    /// <summary>The victories that are on, the saved outcome and the check that decides it.</summary>
    public IVictoryService Victory { get; private set; } = null!;

    // Seams one feature answers. Null when no loaded mod answers them; rules then apply the base game's default.
    /// <summary>How a computer leader would answer a deal, answered by the computer player, or null without one.</summary>
    public IDealAppraiser? DealAppraiser { get; private set; }
    /// <summary>Where the computer player would put cities, or null without one: then no game starts with cities.</summary>
    public ICitySiteSurvey? CitySites { get; private set; }
    /// <summary>Whether this game's nations began with cities (a simulated start), so play starts past its opening.</summary>
    public bool StartsWithCities(Simulation sim) => SimulatedStart.Wanted(sim);
    /// <summary>Interception by the feature that flies aircraft, or null without one: then no aircraft can be trained
    /// and no unit stands on intercept.</summary>
    public IAirOperations? AirOperations { get; private set; }
    /// <summary>Whether two cities trade, answered by the feature that runs trade routes, or null without one.</summary>
    public ICityTradeLinks? TradeLinks { get; private set; }
    /// <summary>How restless a city is, answered by the feature that tracks unrest, or null without one.</summary>
    public ICityUnrest? CityUnrest { get; private set; }
    /// <summary>Leaders that emerge from general points, answered by the feature that has them, or null without one.</summary>
    public ICombatLeaders? CombatLeaders { get; private set; }

    /// <summary>Missions: what a unit does to the city it stands in, for every feature that registers a kind.</summary>
    public IMissionService Missions { get; private set; } = null!;
    /// <summary>Every registered kind of mission, base and mod, in registration order.</summary>
    public IReadOnlyList<IMission> MissionKinds { get; private set; } = [];
    /// <summary>Every way to win, base and mod, in registration order; each <see cref="VictoryDef"/> names one.</summary>
    public IReadOnlyList<IVictoryCondition> VictoryConditions { get; private set; } = [];
    /// <summary>Every feature's unit orders, base and mod, in registration order.</summary>
    public IReadOnlyList<IUnitActionSource> UnitActions { get; private set; } = [];
    /// <summary>Recurring costs features charge beside Economy's own.</summary>
    public IReadOnlyList<IRecurringCost> RecurringCosts { get; private set; } = [];
    /// <summary>Ways to shed costs in debt, asked before Economy disbands units.</summary>
    public IReadOnlyList<IDeficitRelief> DeficitReliefs { get; private set; } = [];
    /// <summary>The recurring cost a worker build would add, by source.</summary>
    public IReadOnlyList<IBuildUpkeep> BuildUpkeep { get; private set; } = [];
    /// <summary>Every kind of fire that can support an assault, base and mod, in registration order.</summary>
    public IReadOnlyList<ISupportFire> SupportFire { get; private set; } = [];
    /// <summary>Every mod's terms of trade between teams (embargoes, free trade), in registration order. Rules ask
    /// <see cref="Relations"/>, which combines them.</summary>
    public IReadOnlyList<ITradeTerms> TradeTerms { get; private set; } = [];
    /// <summary>Every mod's limits on which civics a player may run (a council's forced civics), in registration order.
    /// <see cref="Government"/> asks them when a player changes civics.</summary>
    public IReadOnlyList<ICivicRestrictions> CivicRestrictions { get; private set; } = [];
    /// <summary>Everything that weighs a city as a new capital, base and mod, in registration order.</summary>
    public IReadOnlyList<ICapitalWeight> CapitalWeights { get; private set; } = [];
    /// <summary>Every source of empire-wide free buildings besides constructed ones, in registration order.</summary>
    public IReadOnlyList<IFreeBuildingGrants> FreeBuildingGrants { get; private set; } = [];
    /// <summary>Every mod's rules for buildings that found something (a religion's wonder, a corporation's
    /// headquarters), in registration order.</summary>
    public IReadOnlyList<IBuildingFounder> Founders { get; private set; } = [];
    /// <summary>Every mod's reasons a city may not train a unit, in registration order.</summary>
    public IReadOnlyList<IUnitTrainingRule> TrainingRules { get; private set; } = [];
    /// <summary>Every mod's reasons a city may not construct a building, in registration order.</summary>
    public IReadOnlyList<IBuildingRule> BuildingRules { get; private set; } = [];
    /// <summary>Every mod's reasons the computer player keeps a conquered city, in registration order.</summary>
    public IReadOnlyList<IRazeProtection> RazeProtections { get; private set; } = [];
    /// <summary>Every mod's further reasons for one leader's attitude toward another player, in registration order.</summary>
    public IReadOnlyList<IAttitudeSource> AttitudeSources { get; private set; } = [];
    /// <summary>Everything that keeps units off plots they could otherwise enter, in registration order.</summary>
    public IReadOnlyList<IMovementBarrier> MovementBarriers { get; private set; } = [];
    /// <summary>Everything that lets units embark onto plots their domain forbids, in registration order.</summary>
    public IReadOnlyList<IEmbarkRule> EmbarkRules { get; private set; } = [];
    /// <inheritdoc/>
    public void Bind(ContentDb content)
    {
        var services = content.Services;
        Missions = services.Get<IMissionService>().Single();
        MissionKinds = services.Get<IMission>();
        VictoryConditions = services.Get<IVictoryCondition>();
        foreach (var victory in content.Get<VictoryDef>().All)
            if (!VictoryConditions.Any(c => c.Id == victory.Rule))
                throw new InvalidDataException($"Victory '{victory.Id}' names the unregistered victory condition '{victory.Rule}'.");
        UnitActions = services.Get<IUnitActionSource>();
        RecurringCosts = services.Get<IRecurringCost>();
        DeficitReliefs = services.Get<IDeficitRelief>();
        BuildUpkeep = services.Get<IBuildUpkeep>();
        SupportFire = services.Get<ISupportFire>();
        CapitalWeights = services.Get<ICapitalWeight>();
        TradeTerms = services.Get<ITradeTerms>();
        CivicRestrictions = services.Get<ICivicRestrictions>();
        FreeBuildingGrants = services.Get<IFreeBuildingGrants>();
        MovementBarriers = services.Get<IMovementBarrier>();
        EmbarkRules = services.Get<IEmbarkRule>();
        Founders = services.Get<IBuildingFounder>();
        TrainingRules = services.Get<IUnitTrainingRule>();
        BuildingRules = services.Get<IBuildingRule>();
        RazeProtections = services.Get<IRazeProtection>();
        AttitudeSources = services.Get<IAttitudeSource>();
        Calendar = services.Get<IGameCalendar>().Single();
        MapGeometry = services.Get<IMapGeometry>().Single();
        StartingPositions = services.Get<IStartingPositionService>().Single();
        Visibility = services.Get<IVisibilityService>().Single();
        PlotYields = services.Get<IPlotYieldService>().Single();
        Water = services.Get<IWaterService>().Single();
        TerrainChanges = services.Get<ITerrainChanges>().Single();
        PlotClearance = services.Get<IPlotClearance>().Single();
        WorkerBuilds = services.Get<IWorkerBuildService>().Single();
        Resources = services.Get<IResourceNetwork>().Single();
        CityConnections = services.Get<ICityConnectionService>().Single();
        Research = services.Get<IResearchService>().Single();
        Economy = services.Get<IPlayerEconomyService>().Single();
        Commerce = new CommerceRoster(content);
        ResearchSource = services.Get<IPlayerResearchSource>().Single();
        CityCultureSource = services.Get<ICityCultureSource>().Single();
        Processes = services.Get<ICityProcessService>().Single();
        Hurry = services.Get<ICityHurryService>().Single();
        CityBuildings = services.Get<ICityBuildingService>().Single();
        CityCapture = services.Get<ICityCaptureService>().Single();
        CityCommands = services.Get<ICityCommandService>().Single();
        Conscription = services.Get<ICityConscriptService>().Single();
        CityCulture = services.Get<ICityCultureService>().Single();
        CityGrowth = services.Get<ICityGrowthService>().Single();
        CityMaintenance = services.Get<ICityMaintenanceService>().Single();
        CityProduction = services.Get<ICityProductionService>().Single();
        CityRequirements = services.Get<ICityRequirementService>().Single();
        CityWellbeing = services.Get<ICityWellbeingService>().Single();
        CityWork = services.Get<ICityWorkService>().Single();
        CityYields = services.Get<ICityYieldService>().Single();
        Timers = services.Get<ITimers>().Single();
        Units = services.Get<IUnitService>().Single();
        Movement = services.Get<IMovementService>().Single();
        Paths = services.Get<IPathfindingService>().Single();
        Combat = services.Get<ICombatService>().Single();
        Government = services.Get<IGovernmentService>().Single();
        Peoples = services.Get<IPeoplesService>().Single();
        Relations = services.Get<IRelationsService>().Single();
        Diplomacy = services.Get<IDiplomacyService>().Single();
        Scores = services.Get<IPlayerScores>().Single();
        Victory = services.Get<IVictoryService>().Single();
        DealAppraiser = services.Get<IDealAppraiser>().SingleOrDefault();
        CitySites = services.Get<ICitySiteSurvey>().SingleOrDefault();
        AirOperations = services.Get<IAirOperations>().SingleOrDefault();
        TradeLinks = services.Get<ICityTradeLinks>().SingleOrDefault();
        CityUnrest = services.Get<ICityUnrest>().SingleOrDefault();
        CombatLeaders = services.Get<ICombatLeaders>().SingleOrDefault();
        var problems = services.Get<IContentCheck>().SelectMany(check => check.Problems(content)).ToArray();
        if (problems.Length > 0) throw new InvalidDataException("Content check failed:\n" + string.Join("\n", problems));
    }

    /// <inheritdoc/>
    public MapSpec ResolveMap(ContentDb content, SimulationSettings settings)
    {
        if (settings.WorldSize is null)
            throw new ArgumentException("The base game sizes its map from a world size: set SimulationSettings.WorldSize.", nameof(settings));
        return _setup.ResolveMap(content, settings);
    }
    /// <inheritdoc/>
    public void CreatePlayers(Simulation sim) => _setup.CreatePlayers(sim);
    /// <inheritdoc/>
    public void Complete(Simulation sim) => _setup.Complete(sim);
    /// <inheritdoc/>
    public void CompleteScenario(Simulation sim) => Visibility.Recompute(sim);

    /// <inheritdoc/>
    public void Validate(Simulation sim)
    {
        var content = sim.Content;
        foreach (var plot in sim.State.Plots)
        {
            _ = content.Get<TerrainDef>(plot.Terrain);
            if (plot.Feature is { } feature) _ = content.Get<FeatureDef>(feature);
            if (plot.Bonus is { } bonus) _ = content.Get<BonusDef>(bonus);
            if (plot.Improvement is { } improvement) _ = content.Get<ImprovementDef>(improvement);
            if (plot.Route is { } route) _ = content.Get<RouteDef>(route);
        }
        foreach (var player in sim.State.Players)
        {
            if (player.Civilization.Length > 0) _ = content.Get<CivilizationDef>(player.Civilization);
            if (player.Leader.Length > 0) _ = content.Get<LeaderDef>(player.Leader);
            foreach (var (category, civic) in player.Civics)
            {
                _ = content.Get<CivicOptionDef>(category);
                _ = content.Get<CivicDef>(civic);
            }
        }
        foreach (var team in sim.State.Teams)
        {
            foreach (var tech in team.Techs) _ = content.Get<TechDef>(tech);
            if (team.Researching is { } researching) _ = content.Get<TechDef>(researching);
        }
        foreach (var city in sim.State.Cities)
        {
            foreach (var building in city.Buildings) _ = content.Get<BuildingDef>(building);
            foreach (var specialist in city.Specialists.Keys) _ = content.Get<SpecialistDef>(specialist);
        }
        foreach (var unit in sim.State.Units)
        {
            _ = content.Get<UnitDef>(unit.Type);
            foreach (var promotion in unit.Promotions) _ = content.Get<PromotionDef>(promotion);
        }
    }

    /// <inheritdoc/>
    public bool OptionDefault(ContentDb content, string option) =>
        content.TryGet<GameOptionDef>(option, out var definition) && definition.Default;

    /// <inheritdoc/>
    public bool IsScout(Simulation sim, Unit unit) => sim.Content.TryGet<UnitDef>(unit.Type, out var def)
        && (def.CanFoundCity || def.UnitAiTypes.Any(p => p.Value && p.Key.EndsWith(ExploreAiSuffix, StringComparison.Ordinal)));
}

/// <summary>Typed access to the base game from a simulation or its content.</summary>
public static class GameRulesAccess
{
    /// <summary>The base game's services for this simulation's content.</summary>
    public static GameRules Rules(this Simulation sim) => (GameRules)sim.Content.Ruleset;
    /// <summary>The base game's services for frozen content.</summary>
    public static GameRules Rules(this ContentDb content) => (GameRules)content.Ruleset;
}
