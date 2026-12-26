using ContentDb = Ariel.Content.ContentDb;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Rules.Foundation;

/// <summary>New-game setup for <see cref="GameRules"/>, using CvPlayer::initFreeUnits class grants and role selection.</summary>
internal sealed class NewGameSetup
{
    public MapSpec ResolveMap(ContentDb content, SimulationSettings settings)
    {
        var world = content.Get<WorldSizeDef>(settings.WorldSize!);
        var scale = content.Get<HexOverridesDef>("foundation:hex_overrides").SourceGridScale;
        _ = content.Get<GameSpeedDef>(settings.GameSpeed);
        _ = content.Get<HandicapDef>(settings.Handicap);
        _ = content.Get<EraDef>(settings.StartingEra);
        var sized = new MapSpec(checked(world.GridWidth * scale), checked(world.GridHeight * scale), true);
        // The generator frames the map: a regional one spans its own latitudes and does not wrap.
        return content.MapGenerators.TryGet(settings.MapGenerator, out var generator) ? generator.Frame(sized) : sized;
    }

    public void CreatePlayers(Simulation sim)
    {
        var settings = sim.Settings;
        if (settings.Leaders.Length != settings.PlayerCount) throw new ArgumentException("Select a leader for each player");
        for (int id = 0; id < settings.PlayerCount; id++) CreatePlayer(sim, id);
    }

    private static void CreatePlayer(Simulation sim, int id)
    {
        var settings = sim.Settings;
        var leader = sim.Content.Get<LeaderDef>(settings.Leaders[id]);
        var civ = Civilization(sim.Content, settings, id, leader.Id);
        int teamId = id < settings.PlayerTeams.Length ? settings.PlayerTeams[id] : id;
        if (teamId < 0) throw new ArgumentException("Team ids must be nonnegative");
        var team = sim.State.Teams.FirstOrDefault(t => t.Id == teamId);
        if (team is null) { team = new() { Id = teamId }; sim.State.Teams.Add(team); }
        team.Members.Add(id);
        AddTechs(team, civ.StartingTechs);
        Peoples.PlayerRoster.AddEarlierTechs(sim.Content, team, settings.StartingEra);
        var handicap = sim.Content.Get<HandicapDef>(settings.Handicap);
        AddTechs(team, handicap.StartingTechs);
        string? ai = id < settings.PlayerAis.Length ? settings.PlayerAis[id] : null;
        if (ai is not null) { _ = sim.Content.PlayerAIs.Get(ai); AddTechs(team, handicap.AiStartingTechs); }
        var player = new Player
        {
            Id = id, TeamId = teamId, Civilization = civ.Id, Leader = leader.Id, Name = civ.Name, Ai = ai,
            Treasury = handicap.Gold + sim.Content.Get<EraDef>(settings.StartingEra).StartingGold,
        };
        Peoples.PlayerRoster.StartingCivics(sim.Content, civ, player.Civics);
        sim.State.Players.Add(player);
    }

    private static CivilizationDef Civilization(ContentDb db, SimulationSettings settings, int id, string leader)
    {
        var choices = db.Get<CivilizationDef>().All.Where(c => c.Playable && c.Leaders.GetValueOrDefault(leader)).ToArray();
        if (id < settings.Civilizations.Length)
            return choices.SingleOrDefault(c => c.Id == settings.Civilizations[id])
                ?? throw new ArgumentException("Leader does not belong to the selected playable civilization");
        return choices.Length == 1 ? choices[0] : throw new ArgumentException("Select a civilization for a leader with multiple civilizations");
    }

    private static void AddTechs(Team team, IReadOnlyDictionary<string, bool> grants) => Peoples.PlayerRoster.AddTechs(team, grants);

    public void Complete(Simulation sim)
    {
        var starts = sim.Rules().StartingPositions;
        var positions = starts.Select(sim, sim.State.Players.Count);
        starts.Normalize(sim, positions);
        var cities = SimulatedStart.Wanted(sim) ? SimulatedStart.Found(sim, positions) : null;
        foreach (var player in sim.State.Players.OrderBy(p => p.Id))
        {
            if (cities?[player.Id] is { Count: > 0 } own) StartInCities(sim, player, own);
            else GrantUnits(sim, player, positions[player.Id], settlers: true);
        }
        if (sim.Content.Get<EraDef>(sim.Settings.StartingEra).NoGoodies)
            foreach (var plot in sim.State.Plots)
                if (plot.Improvement is { } id && sim.Content.Get<ImprovementDef>(id).Goody) plot.Improvement = null;
        if (cities is not null) SimulatedStart.Show(sim);
        sim.Rules().Visibility.Recompute(sim);
    }

    /// <summary>A nation given cities starts its units in its capital, without the settlers meant to found them, and has
    /// its era's defenders in each city. Its ships start in its first city on the coast; with none, it has no ships.</summary>
    private static void StartInCities(Simulation sim, Player player, IReadOnlyList<TileId> cities)
    {
        var port = cities.Where(c => Cities.CityData.Coastal(sim, c)).Select(c => (TileId?)c).FirstOrDefault();
        GrantUnits(sim, player, cities[0], settlers: false, type => IsShip(sim, type) ? port : cities[0]);
        int defenders = sim.Content.Get<EraDef>(sim.Settings.StartingEra).SimulatedStartDefenders;
        foreach (var city in cities) GrantRole(sim, player, city, RoleUnits.CityDefense, defenders);
    }

    private static bool IsShip(Simulation sim, string unit) =>
        sim.Content.Get<Ariel.Content.Schema.UnitDef>(unit).Domain == "military:domain_sea";

    private static void GrantUnits(Simulation sim, Player player, TileId tile, bool settlers, Func<string, TileId?>? place = null)
    {
        player.StartingPlot = tile;
        var civ = sim.Content.Get<CivilizationDef>(player.Civilization);
        var era = sim.Content.Get<EraDef>(sim.Settings.StartingEra);
        var handicap = sim.Content.Get<HandicapDef>(sim.Settings.Handicap);
        int multiplier = era.StartingUnitMultiplier + (player.Ai is null ? 0 : handicap.AiStartingUnitMultiplier);
        foreach (var grant in civ.StartingUnits.OrderBy(p => p.Key, StringComparer.Ordinal))
        {
            string? type = civ.UnitOverrides.GetValueOrDefault(grant.Key, grant.Key);
            if (type is not null && (settlers || !sim.Content.Get<Ariel.Content.Schema.UnitDef>(type).CanFoundCity))
            {
                if (place is null) AddUnits(sim, player.Id, tile, type, grant.Value * multiplier);
                else if (place(type) is { } at) AddUnits(sim, player.Id, at, type, grant.Value * multiplier);
            }
        }
        GrantRole(sim, player, tile, RoleUnits.CityDefense, era.StartingDefenseUnits + handicap.StartingDefenseUnits + (player.Ai is null ? 0 : handicap.AiStartingDefenseUnits));
        GrantRole(sim, player, tile, "military:unitai_worker", era.StartingWorkerUnits + handicap.StartingWorkerUnits + (player.Ai is null ? 0 : handicap.AiStartingWorkerUnits));
        GrantRole(sim, player, tile, "military:unitai_explore", era.StartingExploreUnits + handicap.StartingExploreUnits + (player.Ai is null ? 0 : handicap.AiStartingExploreUnits));
    }

    private static void GrantRole(Simulation sim, Player player, TileId tile, string role, int count)
    {
        if (count <= 0) return;
        if (RoleUnits.Best(sim, player.Id, role) is { } candidate) AddUnits(sim, player.Id, tile, candidate.Id, count);
    }

    private static void AddUnits(Simulation sim, int owner, TileId tile, string type, int count)
    {
        var definition = sim.Content.Get<Ariel.Content.Schema.UnitDef>(type);
        for (int i = 0; i < count; i++)
            sim.State.AddUnit(new() { Id = sim.State.NextUnitId++, Owner = owner, Type = type,
                Position = sim.State.Grid.HexOf(tile), MovesLeft = definition.Moves });
    }
}
