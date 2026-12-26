namespace Ariel.Game;

public sealed class MoveUnitPathCommand : GameCommand
{
    public int Unit { get; init; }
    public TileId[] Path { get; init; } = [];
    /// <summary>A plain move writes only units, sight and worker orders (<see cref="UnitStateDomains.MoveWrites"/>);
    /// the movement rules widen the window before anything more (<see cref="IMovementService.Move(Simulation, int, IReadOnlyList{TileId})"/>).</summary>
    public override IReadOnlyList<string>? WriteDomains => UnitStateDomains.MoveWrites;
    public override string? Validate(Simulation sim) => sim.Rules().Movement.ValidatePath(sim, Player, Unit, Path);
    public override void Apply(Simulation sim) => sim.Rules().Movement.Move(sim, Unit, Path);
}
public sealed class LoadUnitCommand : GameCommand
{
    public int Unit { get; init; }
    public int Transport { get; init; }
    public override string? Validate(Simulation sim) => sim.Rules().Units.ValidateLoad(sim, Player, Unit, Transport);
    public override void Apply(Simulation sim) => sim.Rules().Units.Load(sim, Unit, Transport);
}
public sealed class UnloadUnitCommand : GameCommand
{
    public int Unit { get; init; }
    public TileId? Destination { get; init; }
    public override string? Validate(Simulation sim)
    {
        if (Destination is { } to && (to.Value < 0 || to.Value >= sim.State.Grid.Count)) return "Off map";
        return sim.Rules().Units.ValidateUnload(sim, Player, Unit, Destination is { } tile ? sim.State.Grid.HexOf(tile) : null);
    }
    public override void Apply(Simulation sim) =>
        sim.Rules().Units.Unload(sim, Unit, Destination is { } tile ? sim.State.Grid.HexOf(tile) : null);
}
/// <summary>Shared command transport for independent unit actions.</summary>
public abstract class MilitaryUnitCommand : GameCommand
{
    public int Unit { get; init; }
    protected abstract UnitAction Action { get; }
    protected abstract string Argument { get; }
    public override string? Validate(Simulation sim) => sim.Rules().Units.Validate(sim, Player, Unit, Action, Argument);
    public override void Apply(Simulation sim) => sim.Rules().Units.Execute(sim, Unit, Action, Argument);
}
public sealed class PromoteMilitaryUnitCommand : MilitaryUnitCommand
{
    public string Promotion { get; init; } = "";
    /// <summary>A promotion writes the unit (its promotions, level and health) and sight, which it recomputes; a first
    /// reveal or contact that sight finds widens as after a move.</summary>
    public override IReadOnlyList<string>? WriteDomains => UnitStateDomains.UnitsAndSight;
    protected override UnitAction Action => UnitAction.Promote;
    protected override string Argument => Promotion;
}
public sealed class SetUnitActivityCommand : MilitaryUnitCommand
{
    public UnitActivity Activity { get; init; }
    /// <summary>An activity is Military unit state and clears any active worker order. Starting or ending a blockade
    /// widens first (the blockade contract on <see cref="UnitStateDomains.Units"/>).</summary>
    public override IReadOnlyList<string>? WriteDomains => UnitStateDomains.UnitsAndWorkerOrders;
    protected override UnitAction Action => UnitAction.Activity;
    protected override string Argument => Activity.ToString();
}
public sealed class PillageCommand : MilitaryUnitCommand
{
    protected override UnitAction Action => UnitAction.Pillage;
    protected override string Argument => "";
}
public sealed class UpgradeUnitCommand : MilitaryUnitCommand
{
    public string Target { get; init; } = "";
    /// <summary>The unit, sight, the treasury and the unit list's order (<see cref="UnitStateDomains.UpgradeWrites"/>);
    /// upgrading a blockading unit widens first.</summary>
    public override IReadOnlyList<string>? WriteDomains => UnitStateDomains.UpgradeWrites;
    protected override UnitAction Action => UnitAction.Upgrade;
    protected override string Argument => Target;
}
public sealed class DisbandUnitCommand : MilitaryUnitCommand
{
    protected override UnitAction Action => UnitAction.Disband;
    protected override string Argument => "";
}
public sealed class RazeCityCommand : GameCommand
{
    public int City { get; init; }
    public override string? Validate(Simulation sim) => sim.Rules().CityCapture.ValidateRaze(sim, City, Player);
    public override void Apply(Simulation sim) => sim.Rules().CityCapture.Raze(sim, City);
}
