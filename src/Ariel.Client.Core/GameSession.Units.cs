using Ariel.Game;
using Schema = Ariel.Content.Schema;

namespace Ariel.Client;

/// <summary>Odds of the combat a move would start, as shown before committing.</summary>
public sealed record AttackPreview(int DefenderId, string DefenderName, int WinPercent, int DamageToAttacker, int DamageToDefender);

/// <summary>
/// What a right click would do: the route, per-step arrival turns (1 is this turn), and the fight at its end if any.
/// StepTurns aligns with Path and uses the pathfinder's estimates.
/// </summary>
public sealed record MovePreview(IReadOnlyList<Hex> Path, IReadOnlyList<int> StepTurns, AttackPreview? Attack)
{
    /// <summary>The estimated arrival turn at the destination, relative to this turn (1).</summary>
    public int Turns => StepTurns.Count == 0 ? 1 : StepTurns[^1];
    public string Summary => Attack is { } a
        ? $"Attack {a.DefenderName}: {a.WinPercent}% to win"
        : Turns <= 1 ? "Arrives this turn" : $"{Turns} turns";
}

/// <summary>One button in the unit panel. A null <see cref="Command"/> means unavailable, with the reason in <see cref="Disabled"/>.</summary>
public sealed record UnitActionInfo(string Id, string Label, GameCommand? Command, string? Disabled = null, string Tooltip = "");

public sealed record UnitPanel(
    int Id, string Name, string Stats, string Moves, int Health, string Experience, string Activity,
    IReadOnlyList<string> Promotions, IReadOnlyList<UnitActionInfo> Actions);

/// <summary>An earned promotion as the stacked-unit list draws it: the id names the art, the name is the tooltip.</summary>
public sealed record UnitRank(string Id, string Name);

/// <summary>One row of the left pane's stacked-unit list: the art id, the name, the health and the ranks earned so far.</summary>
public sealed record StackedUnit(int Id, string Type, string Name, int Health, IReadOnlyList<UnitRank> Ranks);

public sealed partial class GameSession
{
    public Schema.UnitDef DefOf(Unit unit) => Sim.Content.Get<Schema.UnitDef>(unit.Type);

    /// <summary>The id whose model and icon draw <paramref name="unit"/> on the map now: the first answer of the mods'
    /// <see cref="IUnitAppearanceService"/> (a soldier afloat drawn as a boat, say), else the unit's own type.</summary>
    public string ArtOf(Unit unit)
    {
        var providers = Sim.Content.Services.Get<IUnitAppearanceService>();
        for (int i = 0; i < providers.Count; i++)
            if (providers[i].Art(Sim, unit) is { } art) return art;
        return unit.Type;
    }
    /// <summary>Route and combat odds for sending the selected unit to a tile, or null with no unit or route.</summary>
    public MovePreview? PreviewAt(Hex hex)
    {
        var unit = Unit;
        if (unit == null || !Sim.State.Grid.TryTile(hex, out _)) return null;
        hex = Sim.State.Grid.Normalize(hex);
        var defender = Service<ICombatService>().BestDefender(Sim, unit.Id, hex);
        // A plot of visible enemies with no one to fight (civilians, defenceless embarked units, an empty city) is
        // still taken by attacking into it: a move that does not attack may not enter it.
        bool attack = defender != null || HostileWithoutDefender(hex);
        var path = Service<IPathfindingService>().FindPath(Sim, unit.Id, hex, attack);
        if (path == null || path.Steps.Count == 0) return null;
        return new(path.Steps, path.StepTurns, defender is int d ? AttackOdds(unit, d) : null);
    }

    /// <summary>Whether the plot holds a visible unit or a city of a team the local player is at war with.</summary>
    private bool HostileWithoutDefender(Hex hex)
    {
        var wars = Sim.TeamOf(LocalPlayer).Wars;
        if (Sim.State.CityAt(hex) is { } city && wars.Contains(Sim.TeamOf(city.Owner).Id)) return true;
        var visibility = Service<IVisibilityService>();
        foreach (var other in Sim.State.UnitsAt(hex))
            if (wars.Contains(Sim.TeamOf(other.Owner).Id) && visibility.IsUnitVisible(Sim, other.Id, Me.TeamId)) return true;
        return false;
    }

    private AttackPreview AttackOdds(Unit attacker, int defenderId)
    {
        var p = Service<ICombatService>().Preview(Sim, attacker.Id, defenderId);
        var defender = Sim.State.UnitById(defenderId);
        return new(defenderId, DefOf(defender).Name, (p.SuccessOdds + 5000) / 10000, p.DamageToAttacker, p.DamageToDefender);
    }

    public UnitPanel? DescribeUnit(Unit? unit)
    {
        if (unit == null) return null;
        var def = DefOf(unit);
        var state = unit.Extensions.Get<MilitaryUnitState>(Sim.Content);
        var units = Service<IUnitService>();
        string xp = $"{unit.Experience}/{units.ExperienceNeeded(Sim, unit.Id)} XP, level {state?.Level ?? 1}";
        string stats = def.Strength > 0 ? $"Strength {def.Strength}" : "Non-combat";
        var promotions = unit.Promotions.Select(p => Sim.Content.Get<Schema.PromotionDef>(p).Name).ToList();
        return new(unit.Id, def.Name, stats, MovesText(unit, units.MaximumMoves(Sim, unit.Id)), unit.Health, xp,
            (state?.Activity ?? UnitActivity.Awake).ToString(), promotions, UnitActions(unit, def));
    }

    /// <summary>
    /// The stack on the selected unit's tile: my units there in the id order <see cref="SelectAt"/> cycles through them,
    /// or nothing when the tile holds a single one, which needs no list beside its detail. A row carries the little a
    /// stack row draws rather than a whole <see cref="UnitPanel"/>, whose actions would scan the map once per unit.
    /// </summary>
    public IReadOnlyList<StackedUnit> UnitStack()
    {
        if (Unit is not { } selected) return [];
        var units = Sim.State.UnitsAt(selected.Position).Where(u => u.Owner == LocalPlayer).OrderBy(u => u.Id).ToList();
        if (units.Count < 2) return [];
        return units.Select(unit => new StackedUnit(unit.Id, unit.Type, DefOf(unit).Name, unit.Health,
            unit.Promotions.Select(p => new UnitRank(p, Sim.Content.Get<Schema.PromotionDef>(p).Name)).ToList())).ToList();
    }

    private string MovesText(Unit unit, int maximum)
    {
        double den = MoveDenominator;
        return $"{unit.MovesLeft / den:0.#}/{maximum / den:0.#}";
    }

    public IReadOnlyList<UnitActionInfo> UnitActions(Unit unit, Schema.UnitDef def)
    {
        var actions = new List<UnitActionInfo>();
        if (def.CanFoundCity) actions.Add(Action("found", "Found city", new FoundCityWithSettlerCommand { Player = LocalPlayer, Settler = unit.Id }));
        actions.AddRange(BuildActions(unit, def));
        foreach (var activity in new[] { UnitActivity.Fortify, UnitActivity.Sleep, UnitActivity.Awake, UnitActivity.Intercept, UnitActivity.Blockade })
            actions.Add(Action(activity.ToString().ToLowerInvariant(), activity == UnitActivity.Awake ? "Wake" : activity.ToString(),
                new SetUnitActivityCommand { Player = LocalPlayer, Unit = unit.Id, Activity = activity }));
        foreach (var source in Sim.Rules().UnitActions)
            foreach (var offer in source.Offers(Sim, LocalPlayer, unit))
                actions.Add(Action(offer.Id, offer.Label, offer.Command, offer.Tooltip));
        actions.AddRange(CargoActions(unit));
        actions.AddRange(PromotionActions(unit));
        return actions.Where(a => a.Command != null || a.Id == "found").ToList();
    }

    private IEnumerable<UnitActionInfo> CargoActions(Unit unit)
    {
        foreach (var transport in Sim.State.UnitsAt(unit.Position).OrderBy(u => u.Id))
            yield return Action($"load:{transport.Id}", $"Load: {DefOf(transport).Name}",
                new LoadUnitCommand { Player = LocalPlayer, Unit = unit.Id, Transport = transport.Id });
        yield return Action("unload", "Unload", new UnloadUnitCommand { Player = LocalPlayer, Unit = unit.Id });
        foreach (var tile in Sim.State.Grid.Neighbors(Sim.State.Grid.TileAt(unit.Position)).OrderBy(t => t.Value))
        {
            var target = Sim.State.Grid.HexOf(tile);
            yield return Action($"unload:{tile.Value}", $"Unload: {target}",
                new UnloadUnitCommand { Player = LocalPlayer, Unit = unit.Id, Destination = target });
        }
    }

    private UnitActionInfo Action(string id, string label, GameCommand command, string tooltip = "")
    {
        var error = command.Validate(Sim);
        return new(id, label, error == null ? command : null, error, tooltip);
    }

    private IEnumerable<UnitActionInfo> BuildActions(Unit unit, Schema.UnitDef def)
    {
        var builds = OptionalService<IWorkerBuildService>();
        if (builds == null) yield break;
        if (builds.IsWorking(Sim, unit.Id))
        {
            var cancel = Action("cancel_build", "Cancel build", new CancelBuildCommand { Player = LocalPlayer, Unit = unit.Id }, "Cancel build");
            if (cancel.Command is not null) yield return cancel;
        }
        if (unit.MovesLeft <= 0) yield break;
        var tile = Sim.State.Grid.TileAt(unit.Position);
        foreach (var id in def.Builds.Where(b => b.Value).Select(b => b.Key).Order(StringComparer.Ordinal))
        {
            var build = Sim.Content.Get<Schema.BuildDef>(id);
            if (builds.Validate(Sim, LocalPlayer, unit.Id, id) != null) continue;
            int work = builds.RequiredWork(Sim, tile, id);
            long upkeep = Sim.Rules().BuildUpkeep.Sum(source => source.PerTurnHundredths(Sim, LocalPlayer, tile, id));
            string price = upkeep == 0 ? "" : FormattableString.Invariant($", {upkeep / 100m:+0.00;-0.00} {Currency.Plural} per turn");
            yield return new("build:" + id, BuildLabel(build, Sim.State.Plots[tile.Value]),
                new StartBuildCommand { Player = LocalPlayer, Unit = unit.Id, Build = id }, null, $"{work} work{price}");
        }
    }

    /// <summary>A build's button text. A build that dismantles or repairs a part names the part it would work on, since one
    /// build serves every route or every improvement.</summary>
    private string BuildLabel(Schema.BuildDef build, Plot plot)
    {
        if ((build.Dismantles ?? build.Repairs) is not { } part) return build.Name;
        string? name = part == PlotPart.Route
            ? plot.Route is { } route ? Sim.Content.Get<Schema.RouteDef>(route).Name : null
            : plot.Improvement is { } improvement ? Sim.Content.Get<Schema.ImprovementDef>(improvement).Name : null;
        return name is null ? build.Name : $"{build.Name}: {name}";
    }

    private IEnumerable<UnitActionInfo> PromotionActions(Unit unit)
    {
        foreach (var promotion in Sim.Content.Get<Schema.PromotionDef>().All.OrderBy(p => p.Id, StringComparer.Ordinal))
        {
            var command = new PromoteMilitaryUnitCommand { Player = LocalPlayer, Unit = unit.Id, Promotion = promotion.Id };
            if (command.Validate(Sim) == null) yield return new("promote:" + promotion.Id, "Promote: " + promotion.Name, command, null, promotion.Help);
        }
    }

    /// <summary>Run one of the actions from <see cref="UnitActions"/> by id; the unit stays selected unless it was consumed.</summary>
    public void RunAction(string actionId)
    {
        var unit = Unit;
        if (unit == null) return;
        var action = UnitActions(unit, DefOf(unit)).FirstOrDefault(a => a.Id == actionId);
        if (action?.Command == null) { SetMessage(action?.Disabled is { } why ? $"Can't do that: {why}" : "Unavailable"); return; }
        _gotos.Remove(unit.Id);
        if (Submit(action.Command) && !actionId.StartsWith("promote:", StringComparison.Ordinal) && actionId != "found") SelectNextUnit();
    }
}
