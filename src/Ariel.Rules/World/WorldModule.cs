using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Modding;

namespace Ariel.Rules.World;

/// <summary>World definitions and deterministic geography, worker and query rules.</summary>
public sealed class WorldModule : IPreparableMod
{
    /// <summary>Continental's setup option: how many large landmasses the world is built from.</summary>
    internal static readonly IntegerMapOption ContinentCount = new("continents", "Continents", min: 2, max: 7, @default: 3,
        help: "How many large landmasses the world is built from.");
    /// <summary>Continental's setup option: the fewest water tiles across the narrowest strait between two continents.
    /// Early ships may sail only on coast (water next to land), so at three or more no chain of coast joins two
    /// continents and they meet only once ships can cross the ocean.</summary>
    internal static readonly IntegerMapOption ContinentDistance = new("continent_distance", "Continent spacing",
        min: 1, max: 10, @default: 4,
        help: "Minimum distance between continents: the fewest water tiles between any two. At 3 or more, early ships "
            + "that must keep to the coast cannot sail from one continent to another.");
    private static readonly ModJsonFile<BonusClassDef[]> BonusClasses = new("data/bonus-class.json");
    private static readonly ModJsonFile<BonusDef[]> Bonuses = new("data/bonus.json");
    private static readonly ModJsonFile<BuildDef[]> Builds = new("data/build.json");
    private static readonly ModJsonFile<FeatureDef[]> Features = new("data/feature.json");
    private static readonly ModJsonFile<GoodyDef[]> Goodies = new("data/goody.json");
    private static readonly ModJsonFile<ImprovementDef[]> Improvements = new("data/improvement.json");
    private static readonly ModJsonFile<RouteDef[]> Routes = new("data/route.json");
    private static readonly ModJsonFile<TerrainDef[]> Terrains = new("data/terrain.json");
    private static readonly ModJsonFile<Ariel.Content.ModifierKeyDef[]> ModifierKeys = new("data/modifier-key.json");
    public IReadOnlyList<ModJsonFile> PreparationFiles =>
        [BonusClasses, Bonuses, Builds, Features, Goodies, Improvements, Routes, Terrains, ModifierKeys];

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
        context.MapGenerators.Register(new ContinentsGenerator(options: [ContinentCount, ContinentDistance]));
        context.MapGenerators.Register(new ContinentsGenerator("world:inland_sea", "Inland Sea", WorldLayout.InlandSea));
        context.MapGenerators.Register(new ContinentsGenerator("world:king_of_the_hill", "King of the Hill", WorldLayout.KingOfTheHill));
        context.MapGenerators.Register(new ContinentsGenerator("world:new_world", "New World", WorldLayout.NewWorld));
        context.MapGenerators.Register(new ContinentsGenerator("world:twin_continents", "Twin Continents", WorldLayout.TwinContinents));
        context.MapGenerators.Register(new ContinentsGenerator("world:great_plains", "Great Plains", WorldLayout.GreatPlains));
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
