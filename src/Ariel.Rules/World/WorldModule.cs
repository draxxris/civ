using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Modding;

namespace Ariel.Rules.World;

/// <summary>World definitions and deterministic geography, worker and query rules.</summary>
public sealed class WorldModule : IPreparableMod
{
    private static readonly ModJsonFile<BonusClassDef[]> BonusClasses = new("data/bonus-class.json");
    private static readonly ModJsonFile<BonusDef[]> Bonuses = new("data/bonus.json");
    private static readonly ModJsonFile<BuildDef[]> Builds = new("data/build.json");
    private static readonly ModJsonFile<FeatureDef[]> Features = new("data/feature.json");
    private static readonly ModJsonFile<GoodyDef[]> Goodies = new("data/goody.json");
    private static readonly ModJsonFile<ImprovementDef[]> Improvements = new("data/improvement.json");
    private static readonly ModJsonFile<RouteDef[]> Routes = new("data/route.json");
    private static readonly ModJsonFile<TerrainDef[]> Terrains = new("data/terrain.json");
    private static readonly ModJsonFile<Ariel.Content.ModifierKeyDef[]> ModifierKeys = new("data/modifier-key.json");
    private static readonly ModJsonFile<AtlasFile> EarthAtlas = new("data/atlas/earth.json");
    private static readonly ModJsonFile<AtlasFile> EuropeAtlas = new("data/atlas/europe.json");
    public IReadOnlyList<ModJsonFile> PreparationFiles =>
        [BonusClasses, Bonuses, Builds, Features, Goodies, Improvements, Routes, Terrains, ModifierKeys, EarthAtlas, EuropeAtlas];

    /// <summary>Fewest tiles on an Earth map: a standard world (87 by 50). Smaller, New Zealand sinks, Britain joins
    /// France and Japan thins away (WorldAtlasTests).</summary>
    internal const int EarthMinimumTiles = 4000;
    /// <summary>Fewest tiles on a Europe map: a tiny world (41 by 40). Smaller, Sicily, Sardinia and the toe of Italy
    /// sink (WorldAtlasTests).</summary>
    internal const int EuropeMinimumTiles = 1500;

    public void Register(IModContext context)
    {
        ContentRegistration.Load(context, BonusClasses);
        ContentRegistration.Load(context, Bonuses);
        ContentRegistration.Load(context, Builds);
        ContentRegistration.Load(context, Features);
        ContentRegistration.Load(context, Goodies);
        ContentRegistration.Load(context, Improvements);
        ContentRegistration.Load(context, Routes);
        ContentRegistration.Load(context, Terrains);
        ContentRegistration.Load(context, ModifierKeys);
        var water = new WaterService();
        var yields = new PlotYieldService(water);
        var network = new ResourceNetwork();
        var visibility = new VisibilityService();
        var workers = new WorkerBuildService(water);
        context.MapGenerators.Register(new WorldGenerator("world:continents", "Continental", new ContinentalShape()));
        context.MapGenerators.Register(new WorldGenerator("world:inland_sea", "Inland Sea",
            new SilhouetteShape(LandLayouts.InlandSea)));
        context.MapGenerators.Register(new WorldGenerator("world:king_of_the_hill", "King of the Hill",
            new SilhouetteShape(LandLayouts.Wheel)));
        // Broad flat land: a few hills and no peaks.
        context.MapGenerators.Register(new WorldGenerator("world:great_plains", "Great Plains",
            new SilhouetteShape(LandLayouts.Plains, new ReliefProfile(6, 0))));
        // Real geography (tools/atlas), with historical starts (HistoricalStarts). Earth is a globe cropped short of its
        // poles, capped with ice, two parts wide to one high; Europe with North Africa is a region cut from a larger
        // world, about as wide as it is high.
        context.MapGenerators.Register(new WorldGenerator("world:earth", "Earth",
            new AtlasShape(new Atlas(EarthAtlas.Read(context.Data)), PolarCaps.Capped(4), wrap: true, aspectPercent: 200,
                minimumTiles: EarthMinimumTiles)));
        context.MapGenerators.Register(new WorldGenerator("world:europe", "Europe",
            new AtlasShape(new Atlas(EuropeAtlas.Read(context.Data)), PolarCaps.Open, wrap: false, aspectPercent: 118,
                minimumTiles: EuropeMinimumTiles)));
        context.RegisterService<Ariel.Game.ISetupPolicy>("setup_policy", new SetupPolicy());
        context.RegisterService<Ariel.Game.ITileAppearanceService>("tile_appearance", new TileAppearanceService());
        context.RegisterService<Ariel.Game.IWaterService>("water", water);
        context.RegisterService<Ariel.Game.IMapGeometry>("cliffs", new CliffRules());
        context.RegisterService<Ariel.Game.IPlotYieldService>("plot_yields", yields);
        context.RegisterService<Ariel.Game.IResourceNetwork>("resource_network", network);
        context.RegisterService<Ariel.Game.ICityConnectionService>("city_connections", network);
        context.RegisterService<Ariel.Game.IStartingPositionService>("starts", new StartingPositions(water));
        context.RegisterService<Ariel.Game.IVisibilityService>("visibility", visibility);
        context.RegisterService<Ariel.Game.IWorkerBuildService>("workers", workers);
        context.RegisterService<Ariel.Game.ITerrainChanges>("terrain_changes", new TerrainChanges());
        context.RegisterService<Ariel.Game.IPlotClearance>("plot_clearance", new PlotClearance());
        context.RegisterService<Ariel.Content.IRequirementEvaluator>("bonus_requirements", new BonusEvaluator());
        context.RegisterStateComponent<WorkerOrder>("worker_order");
        context.RegisterStateDomain("sight", "Plots/*/Visible", "Plots/*/RevealedSnapshots");
        context.RegisterStateDomain("revealed", "Plots/*/Revealed");
        context.RegisterStateDomain("worker_orders", "Units/*/Extensions/world:worker_order");
        context.RegisterPrivateStateDomain("plot_work", "Plots/*/BuildProgress", "Plots/*/ImprovementTurns");
        context.RegisterCommand<Ariel.Game.StartBuildCommand>("start_build");
        context.RegisterCommand<Ariel.Game.CancelBuildCommand>("cancel_build");
        context.TurnSystems.Register(workers);
        context.TurnSystems.Register(new ImprovementTurnSystem());
        context.TurnSystems.Register(visibility);
        context.Subscribe<Ariel.Game.CityFounded>("city_sight", (sim, e) =>
        {
            CliffRules.EnsureAccess(sim.State, sim.Content, sim.State.Grid.TileAt(e.Position));
            visibility.Recompute(sim);
        });
        context.Subscribe<Ariel.Game.TechDiscovered>("resource_reveal", ResourceTurnRules.RevealResources);
        // A city's tile carries its owner's best researched route, free.
        var cityRoutes = new CityRoutes(visibility);
        context.Subscribe<Ariel.Game.CityFounded>("city_route", cityRoutes.Founded);
        context.Subscribe<Ariel.Game.CityCaptured>("city_route_capture", (sim, e) => cityRoutes.ChangedHands(sim, e.City));
        context.Subscribe<Ariel.Game.CitySeceded>("city_route_secession", (sim, e) => cityRoutes.ChangedHands(sim, e.City));
        context.Subscribe<Ariel.Game.TechDiscovered>("city_route_tech", cityRoutes.Discovered);
        // Refresh at the mutation, not only at turn end: later map events can be out of sight.
        context.Subscribe<Ariel.Game.FeatureChanged>("feature_sight", (sim, _) => visibility.Recompute(sim));
        context.Subscribe<Ariel.Game.TerrainChanged>("terrain_sight", (sim, _) => visibility.Recompute(sim));
        ContentRegistration.Evaluator<FeatureDef>(context, "feature");
        ContentRegistration.Evaluator<TerrainDef>(context, "terrain");
        ContentRegistration.Evaluator<ImprovementDef>(context, "improvement");
        ContentRegistration.Evaluator<RouteDef>(context, "route");
        ContentRegistration.Evaluator<BuildDef>(context, "build");
    }
}
