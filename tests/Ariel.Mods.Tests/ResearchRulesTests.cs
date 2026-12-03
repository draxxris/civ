using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Mods.Espionage;
using S = Ariel.Content.Schema;
using Xunit;

namespace Ariel.Mods.Tests;

public sealed class ResearchRulesTests
{
    private const string Agriculture = "research:agriculture";
    private static readonly Lazy<ContentDb> Content = new(() => BuildContent());
    private static readonly Lazy<ContentDb> CustomContent = new(() => BuildContent(new CustomRules()));
    private static readonly Lazy<ContentDb> MissingEraContent = new(() => BuildContent(new MissingEra()));
    private static T Service<T>(Simulation sim) where T : class => sim.Content.Services.Get<T>().Single();
    private static ContentDb BuildContent(IMod? custom = null)
    {
        var loaded = new LoadedMods();
        var optional = new[] { "Espionage" }.Select(name =>
            ModLoader.FromDirectory(Path.Combine(AppContext.BaseDirectory, "optional-mods", name)));
        var sources = loaded.Sources.Concat(optional);
        if (custom is not null) sources = sources.Append(new ModSource { Manifest = new() { Id = "probe", Version = "1",
            Dependencies = ["foundation", "research"], References = ["foundation", "research"] }, Root = loaded.Root, Instance = custom });
        return ModLoader.Build(sources);
    }
    private static Simulation Scenario(int players = 2, string speed = "normal", string era = "foundation:era_ancient", ContentDb? content = null)
    {
        var settings = GameFactory.Settings() with { PlayerCount = players,
            Leaders = Enumerable.Repeat("peoples:leader_julius_caesar", players).ToArray(),
            GameSpeed = speed.Contains(':') ? speed : "foundation:gamespeed_" + speed, StartingEra = era };
        var sim = Simulation.CreateScenario(content ?? Content.Value, settings, new(12, 8, true),
            Enumerable.Range(0, 96).Select(_ => new Plot { Terrain = "world:grass" }).ToArray());
        GameFactory.NeutralPolitics(sim);
        foreach (var team in sim.State.Teams) team.Techs.Clear();
        for (int p = 0; p < players; p++) sim.State.AddCity(new City { Id = sim.State.NextCityId++, Owner = p,
            Position = sim.State.Grid.HexOf(new TileId(10 + 12 * p)), Population = p == 0 ? 1000 : 1 });
        return sim;
    }

    // Owner: rules constants. The shipped realistic-timescale option must stay on.
    [Fact]
    public void Realistic_timescale_stays_on_by_default()
    {
        var option = SetupPolicies.GameOptions(Content.Value).Single(o => o.Id == "foundation:gameoption_realistic_timescale");
        Assert.True(option.Default);
    }

    // Owner: rate query. Literal vectors use high-precision independent powers. Existing tests cover
    // only the fallback. These catch stacked bonuses, non-strict prevalence boundaries and wrong weights.
    [Theory]
    [InlineData(2, 1, 2, "peace", 104)]
    [InlineData(2, 1, 2, "war", 107)]
    [InlineData(2, 1, 2, "open", 114)]
    [InlineData(4, 1, 2, "peace", 100)]
    [InlineData(3, 1, 2, "peace", 103)]
    [InlineData(3, 2, 3, "peace", 107)]
    [InlineData(4, 3, 4, "peace", 126)]
    [InlineData(5, 2, 3, "peace", 105)]
    [InlineData(5, 2, 5, "peace", 107)]
    public void Diffusion_uses_living_contact_prevalence_and_relationship_weights(int players, int holders, int met, string relation, int expected)
    {
        var sim = Scenario(players);
        var diplomacy = Service<IDiplomacyService>(sim);
        for (int p = 1; p < met; p++) sim.Rules().Relations.EstablishContact(sim, 0, p);
        for (int p = 1; p <= holders; p++) sim.TeamOf(p).Techs.Add(Agriculture);
        if (relation == "war") sim.State.SetWar(0, 1, true);
        if (relation == "open") diplomacy.SignAgreement(sim, 0, 1, DiplomaticAgreement.OpenBorders);
        var before = SaveGame.Save(sim);
        Assert.Equal(expected, Service<IResearchService>(sim).RateModifier(sim, 0, Agriculture));
        Assert.Equal(before, SaveGame.Save(sim));
    }

    // Public rate-query contract: self-held repeatable knowledge has one half-unit of weight.
    // Existing vectors have only rival holders and miss diplomacy's self-open-borders shortcut.
    // Independent exponents 0.5 and 4.5 give bonuses 4 and 26; no production test seam is needed.
    [Theory]
    [InlineData(2, 0, 104)]
    [InlineData(4, 2, 126)]
    public void Self_held_repeatable_technology_uses_neutral_diffusion_weight(int players, int rivalHolders, int expected)
    {
        const string tech = "research:future_tech";
        var sim = Scenario(players);
        sim.TeamOf(0).Techs.Add(tech);
        var diplomacy = Service<IDiplomacyService>(sim);
        for (int p = 1; p < players; p++) sim.Rules().Relations.EstablishContact(sim, 0, p);
        for (int p = 1; p <= rivalHolders; p++) sim.TeamOf(p).Techs.Add(tech);
        Assert.Equal(expected, Service<IResearchService>(sim).RateModifier(sim, 0, tech));
    }

    // Lifecycle risk: a dead team must not dilute the eligible denominator or supply holder exposure.
    // Team 2 is contacted and holds the technology before it loses its last city.
    [Fact]
    public void Diffusion_excludes_dead_teams_from_denominator_and_holder_exposure()
    {
        var sim = Scenario(3);
        var diplomacy = Service<IDiplomacyService>(sim);
        for (int p = 1; p < 3; p++) { sim.Rules().Relations.EstablishContact(sim, 0, p); sim.TeamOf(p).Techs.Add(Agriculture); }
        sim.State.RemoveCity(sim.State.Cities.Single(c => c.Owner == 2).Id);
        sim.Settings.GameOptions["foundation:gameoption_no_tech_diffusion"] = true;
        Assert.Equal(125, Service<IResearchService>(sim).RateModifier(sim, 0, Agriculture));
        sim.Settings.GameOptions["foundation:gameoption_no_tech_diffusion"] = false;
        Assert.Equal(104, Service<IResearchService>(sim).RateModifier(sim, 0, Agriculture));
    }

    // Barbarian civs and their cities stay out of the denominator, the contacted set, and holder exposure
    // even when they keep a city, hold the technology, and were contacted before they turned barbarian.
    [Fact]
    public void Diffusion_excludes_barbarian_teams_from_denominator_and_holder_exposure()
    {
        var sim = Scenario(4);
        var diplomacy = Service<IDiplomacyService>(sim);
        for (int p = 1; p < 4; p++) { sim.Rules().Relations.EstablishContact(sim, 0, p); sim.TeamOf(p).Techs.Add(Agriculture); }
        GameFactory.MakeBarbarian(sim, 3);
        Assert.Contains(sim.State.Cities, c => c.Owner == 3);
        sim.Settings.GameOptions["foundation:gameoption_no_tech_diffusion"] = true;
        Assert.Equal(133, Service<IResearchService>(sim).RateModifier(sim, 0, Agriculture));
        sim.Settings.GameOptions["foundation:gameoption_no_tech_diffusion"] = false;
        Assert.Equal(107, Service<IResearchService>(sim).RateModifier(sim, 0, Agriculture));
    }

    // Welfare owns era-weighted technology score and the existing total-score contract, not raw tech
    // counts. One ancient tech versus ancient + modern gives 14%, not 50%. Zero total stays finite.
    [Theory]
    [InlineData(false, 364)]
    [InlineData(true, 104)]
    public void Welfare_uses_era_weighted_technology_and_total_scores_with_a_neutral_zero_guard(bool zero, int expected)
    {
        var sim = Scenario();
        sim.State.Cities.Single(c => c.Owner == 0).Population = zero ? 0 : 10;
        sim.State.Cities.Single(c => c.Owner == 1).Population = 40;
        if (!zero) sim.TeamOf(0).Techs.Add("research:fishing");
        sim.TeamOf(1).Techs.UnionWith([Agriculture, "research:advanced_flight"]);
        sim.Rules().Relations.EstablishContact(sim, 0, 1);
        // Deficit 75 - floor(100/7) = 61; round(100*.98^61)=29; floor(71*88/24)=260.
        Assert.Equal(expected, Service<IResearchService>(sim).RateModifier(sim, 0, Agriculture));
    }

    // Contribution boundary owns completion, not cost previews or advancing the timeline. Theft pricing
    // and direct grants must consume that same effective cost; this is distinct from numeric previews.
    [Fact]
    public void Cost_changes_leave_progress_untouched_until_contribution_and_theft_uses_effective_cost()
    {
        var sim = Scenario(); var research = Service<IResearchService>(sim);
        Assert.True(sim.TryApply(new SetTeamResearchCommand { Player = 0, Tech = Agriculture }, out var error), error);
        research.Contribute(sim, 0, 40);
        sim.State.Turn = 101;
        var before = SaveGame.Save(sim);
        Assert.Equal(21, research.CalculateCost(sim, 0, Agriculture).Cost);
        Assert.Equal(40, sim.TeamOf(0).ResearchProgress);
        Assert.DoesNotContain(Agriculture, sim.TeamOf(0).Techs);
        Assert.Equal(42, Service<IEspionageService>(sim).MissionCost(sim, 0, sim.State.Cities.Single(c => c.Owner == 1).Id, EspionageMissionKind.StealTech, Agriculture));
        Assert.Equal(before, SaveGame.Save(sim));
        research.Contribute(sim, 0, 0);
        Assert.Contains(Agriculture, sim.TeamOf(0).Techs);
        Assert.Equal(19, sim.TeamOf(0).Extensions.Get<ResearchTeamState>(sim.Content)!.Overflow);
        research.AddProgress(sim, 0, "research:fishing", long.MaxValue);
        Assert.Contains("research:fishing", sim.TeamOf(0).Techs);
    }

    // Owner: the cost pass. Pricing every technology from one read of the team's factors must give exactly what
    // pricing each alone gives, for a human and a computer team, across eras, speeds, turns and known technologies.
    [Theory]
    [InlineData("normal", "foundation:era_ancient", 1, 0)]
    [InlineData("quick", "foundation:era_ancient", 140, 25)]
    [InlineData("marathon", "foundation:era_medieval", 60, 60)]
    [InlineData("normal", "foundation:era_industrial", 300, 120)]
    public void Pricing_and_eligibility_of_every_technology_match_the_single_answers(string speed, string era, int turn, int known)
    {
        var sim = Scenario(players: 3, speed: speed, era: era);
        sim.State.Turn = turn;
        sim.State.PlayerById(1).Ai = "ai:standard";
        var techs = sim.Content.Get<S.TechDef>().All.OrderBy(t => t.Id, StringComparer.Ordinal).ToArray();
        sim.TeamOf(0).Techs.UnionWith(techs.Take(known).Select(t => t.Id));
        sim.TeamOf(1).Techs.UnionWith(techs.Skip(known / 2).Take(known).Select(t => t.Id));
        var research = Service<IResearchService>(sim);
        foreach (var team in new[] { sim.TeamOf(0).Id, sim.TeamOf(1).Id })
        {
            var costs = research.Costs(sim, team);
            foreach (var tech in techs) Assert.Equal(research.CalculateCost(sim, team, tech.Id).Cost, costs.Cost(tech.Id));
        }
        // The bare eligibility answers agree with the explained ones, selectable or not.
        foreach (int player in new[] { 0, 1 })
            foreach (var tech in techs)
            {
                Assert.Equal(research.ValidateSelection(sim, player, tech.Id).Success, research.CanSelect(sim, player, tech.Id));
                Assert.Equal(research.Validate(sim, player, tech.Id).Success, research.CanResearch(sim, player, tech.Id));
            }
    }

    // Owner: requirement dispatch. The short-circuiting answer equals the full evaluation's success for every
    // combinator, empty ones included.
    [Fact]
    public void Passing_requirements_agrees_with_their_evaluation()
    {
        var sim = Scenario();
        sim.TeamOf(0).Techs.Add(Agriculture);
        Requirement known = new Requirement.Leaf("tech", Agriculture), unknown = new Requirement.Leaf("tech", "research:fishing");
        Requirement[] leaves = [known, unknown];
        var expressions = new List<Requirement?> { null, new Requirement.All([]), new Requirement.Any([]) };
        foreach (var a in leaves)
        {
            expressions.Add(a);
            expressions.Add(new Requirement.Not(a));
            foreach (var b in leaves)
            {
                expressions.Add(new Requirement.All([a, b]));
                expressions.Add(new Requirement.Any([a, b]));
                expressions.Add(new Requirement.Not(new Requirement.Any([a, b])));
                expressions.Add(new Requirement.Any([new Requirement.All([a, b]), new Requirement.Not(b)]));
            }
        }
        var requirements = sim.Content.Requirements;
        foreach (var expression in expressions)
            Assert.Equal(requirements.Evaluate(expression, new(sim, 0)).Success, requirements.Passes(expression, new(sim, 0)));
    }

    // Custom content contracts: missing inputs stay neutral with diagnostics; excessive exponents fail
    // explicitly rather than wrapping or adding a gameplay cap. No test-only production entry points.
    [Theory]
    [InlineData("probe:no_schedule", "foundation:era_ancient", "missing_schedule")]
    [InlineData("normal", "probe:empty", "sparse_technologies")]
    public void Unsupported_custom_timeline_inputs_are_neutral_and_diagnostic(string speed, string era, string reason)
    {
        var sim = Scenario(speed: speed, era: era, content: CustomContent.Value);
        var result = Service<IResearchService>(sim).CalculateCost(sim, 0, Agriculture);
        Assert.Equal(100, result.Ledger.Total("research:timeline_percent"));
        Assert.Equal(1, result.Ledger.Total("research:timeline_neutral:" + reason));
    }

    [Fact]
    public void Missing_technology_era_is_not_inferred_and_excessive_power_is_checked()
    {
        var missing = Scenario(content: MissingEraContent.Value);
        Assert.Equal(1, Service<IResearchService>(missing).CalculateCost(missing, 0, Agriculture).Ledger.Total("research:timeline_neutral:missing_technology_era"));
        var excessive = Scenario(content: CustomContent.Value);
        excessive.TeamOf(0).Techs.UnionWith(excessive.Content.Get<S.TechDef>().All.Select(t => t.Id));
        var before = SaveGame.Save(excessive);
        Assert.Throws<OverflowException>(() => Service<IResearchService>(excessive).CalculateCost(excessive, 0, Agriculture));
        Assert.Equal(before, SaveGame.Save(excessive));
    }

    [Fact]
    public void Research_queue_rejects_duplicate_non_repeatable_technologies_and_encapsulates_state()
    {
        var sim = Scenario();
        var research = Service<IResearchService>(sim);

        // Reject duplicate non-repeatable tech in queue
        var duplicateCmd = new SetTeamResearchCommand
        {
            Player = 0,
            Tech = Agriculture,
            Queue = [Agriculture]
        };
        Assert.False(sim.TryApply(duplicateCmd, out var error));
        Assert.Contains("Duplicate non-repeatable technology", error);

        // Valid queue with distinct techs succeeds
        var validCmd = new SetTeamResearchCommand
        {
            Player = 0,
            Tech = Agriculture,
            Queue = ["research:pottery"]
        };
        Assert.True(sim.TryApply(validCmd, out _));

        // ResearchTeamState lifecycle and transition methods
        var state = new ResearchTeamState();
        Assert.False(state.HasQueue);
        Assert.Empty(state.Queue);
        Assert.Null(state.CurrentTarget);

        state.Enqueue(Agriculture);
        state.Enqueue("research:pottery");
        Assert.True(state.HasQueue);
        Assert.Equal([Agriculture, "research:pottery"], state.Queue);
        Assert.Equal(Agriculture, state.CurrentTarget);

        Assert.Equal(Agriculture, state.PopQueue());
        Assert.Equal(["research:pottery"], state.Queue);
        Assert.Equal("research:pottery", state.CurrentTarget);

        Assert.True(state.RemoveFromQueue("research:pottery"));
        Assert.False(state.RemoveFromQueue("research:pottery"));
        Assert.False(state.HasQueue);
        Assert.Null(state.PopQueue());

        // Sanitization on property setter
        state.Queue = [Agriculture, "  ", null!, "research:pottery"];
        Assert.Equal([Agriculture, "research:pottery"], state.Queue);
    }

    private sealed class CustomRules : IMod
    {
        public void Register(IModContext context)
        {
            context.Content<S.GameSpeedDef>().Register(new() { Id = "probe:no_schedule", ResearchPercent = 100 });
            for (int i = 0; i < 200; i++) context.Content<S.EraDef>().Register(new() { Id = "probe:era_" + i, StartPercent = 100, ResearchPercent = 100 });
            context.Content<S.EraDef>().Register(new() { Id = "probe:empty", StartPercent = 100, ResearchPercent = 100 });
        }
    }
    private sealed class MissingEra : IMod
    {
        public void Register(IModContext context) => context.Content<S.TechDef>().Register(new() { Id = "probe:missing", Cost = 10 });
    }
}
