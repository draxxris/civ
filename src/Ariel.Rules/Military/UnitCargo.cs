using Ariel.Game;
using S = Ariel.Content.Schema;

namespace Ariel.Rules.Military;

internal sealed partial class UnitService
{
    public UnitCarriage Carriage(Simulation sim, int unit) => MilitaryData.Carriage(sim, sim.State.UnitById(unit));
    public int CargoCapacity(Simulation sim, int transport)
    {
        var unit = sim.State.UnitById(transport);
        var def = MilitaryData.Definition(sim, unit);
        return Math.Max(def.Cargo, def.TotalCargo) + MilitaryData.Effect(MilitaryData.Effects(sim, unit), "cargo");
    }
    public IReadOnlyList<int> CargoUnits(Simulation sim, int transport) => sim.State.Units
        .Where(u => u.Health > 0 && MilitaryData.Read(sim, u).TransportId == transport).OrderBy(u => u.Id).Select(u => u.Id).ToArray();

    public string? ValidateLoad(Simulation sim, int player, int unit, int transport)
    {
        var cargo = sim.State.FindUnit(unit);
        if (cargo is null || cargo.Owner != player) return "Not your unit";
        return LoadError(sim, cargo, sim.State.FindUnit(transport), cargo.Position);
    }
    // The destination is explicit so movement queries can check boarding without moving the unit.
    internal static string? LoadError(Simulation sim, Unit unit, Unit? transport, Hex destination)
    {
        if (transport is null || transport.Health <= 0) return "Transport does not exist";
        if (unit.Health <= 0 || unit.MovesLeft <= 0) return "Unit cannot load";
        return LoadInvariantError(sim, unit, transport, destination);
    }
    /// <summary>Structural boarding invariants independent of remaining moves (used by <see cref="Load"/>, including
    /// auto-boarding after a step that spent the unit's last move).</summary>
    internal static string? LoadInvariantError(Simulation sim, Unit unit, Unit? transport, Hex destination)
    {
        if (transport is null || transport.Health <= 0) return "Transport does not exist";
        if (unit.Health <= 0) return "Unit cannot load";
        if (unit.Id == transport.Id) return "Unit cannot carry itself";
        if (!MilitaryData.Friendly(sim, unit.Owner, transport.Owner)) return "Transport is not on your team";
        if (transport.Position != destination) return "Transport is on another plot";
        return CargoCompatibility(sim, unit, transport);
    }
    /// <summary>The first of <paramref name="candidates"/>, in the order given, that <paramref name="unit"/> may board at
    /// <paramref name="destination"/>: the first whose <see cref="LoadError"/> is null. A step onto a plot asks this of
    /// every unit standing there, and on water most of them are warships with no room, so only whether a candidate
    /// refuses matters here, not which refusal it gives. <see cref="MayLoad"/> therefore runs the same checks cheapest
    /// first, and whether the unit itself carries cargo, a scan of every unit, once for all candidates.</summary>
    internal static Unit? FirstBoardable(Simulation sim, Unit unit, IEnumerable<Unit> candidates, Hex destination)
    {
        bool? carrying = null;
        foreach (var transport in candidates)
            if (MayLoad(sim, unit, transport, destination, ref carrying)) return transport;
        return null;
    }
    /// <summary>Whether <see cref="LoadError"/> is null, with its checks reordered: those that read only the two units
    /// and their definitions first, then the transport's capacity, which no cargo can fit when it is not positive, and
    /// only then the two scans for cargo. <paramref name="carrying"/> holds whether <paramref name="unit"/> carries
    /// cargo once a call has needed it. Every check reads and none writes, so the order cannot change the answer.</summary>
    private static bool MayLoad(Simulation sim, Unit unit, Unit transport, Hex destination, ref bool? carrying)
    {
        if (transport.Health <= 0 || unit.Health <= 0 || unit.MovesLeft <= 0 || unit.Id == transport.Id) return false;
        if (transport.Position != destination || !MilitaryData.Friendly(sim, unit.Owner, transport.Owner)) return false;
        if (CargoKindError(MilitaryData.Definition(sim, transport), MilitaryData.Definition(sim, unit)) is not null) return false;
        if (MilitaryData.Read(sim, unit).TransportId == transport.Id || MilitaryData.Read(sim, transport).TransportId is not null) return false;
        var units = sim.Rules().Units;
        int capacity = units.CargoCapacity(sim, transport.Id);
        if (capacity <= 0) return false;
        carrying ??= units.CargoUnits(sim, unit.Id).Count > 0;
        return !carrying.Value && capacity > units.CargoUnits(sim, transport.Id).Count;
    }
    /// <summary>Why a transport of type <paramref name="def"/> cannot carry a unit of type <paramref name="cargo"/> at all:
    /// another domain or none of its categories; null when it can.</summary>
    internal static string? CargoKindError(S.UnitDef def, S.UnitDef cargo)
    {
        if (def.CargoDomain is { } domain && domain != cargo.Domain) return "Transport cannot carry this domain";
        if (!def.CargoCategories.IsEmpty && !cargo.Categories.Intersect(def.CargoCategories, StringComparer.Ordinal).Any()) return "Transport cannot carry this category";
        return null;
    }
    private static string? CargoCompatibility(Simulation sim, Unit unit, Unit transport)
    {
        if (MilitaryData.Read(sim, unit).TransportId == transport.Id) return "Unit is already aboard";
        var units = sim.Rules().Units;
        if (units.CargoUnits(sim, unit.Id).Count > 0) return "Unit is carrying cargo";
        if (MilitaryData.Read(sim, transport).TransportId is not null) return "Transport is itself cargo";
        if (units.CargoCapacity(sim, transport.Id) <= units.CargoUnits(sim, transport.Id).Count) return "Transport is full";
        return CargoKindError(MilitaryData.Definition(sim, transport), MilitaryData.Definition(sim, unit));
    }
    public void Load(Simulation sim, int unit, int transport)
    {
        var cargo = sim.State.UnitById(unit);
        var carrier = sim.State.FindUnit(transport);
        if (LoadInvariantError(sim, cargo, carrier, cargo.Position) is { } error)
            throw new InvalidOperationException(error);
        sim.Rules().WorkerBuilds?.Cancel(sim, cargo.Owner, cargo.Id);
        MilitaryData.Edit(sim, cargo).Board(transport);
        MilitaryData.Sight(sim);
    }
    public string? ValidateUnload(Simulation sim, int player, int unitId, Hex? destination = null)
    {
        var unit = sim.State.FindUnit(unitId);
        if (unit is null || unit.Owner != player) return "Not your unit";
        if (MilitaryData.Read(sim, unit).TransportId is null) return "Unit is not cargo";
        if (unit.MovesLeft <= 0) return "No moves left";
        if (!sim.State.Grid.TryTile(destination ?? unit.Position, out var to)) return "Off map";
        var target = sim.State.Grid.HexOf(to);
        if (sim.State.Grid.Distance(unit.Position, target) > 1) return "Destination is too far away";
        return UnloadError(sim, unit, to);
    }
    /// <summary>Whether cargo could stand on <paramref name="to"/>, its transport's plot or a neighbour, after leaving
    /// the transport; moves left are the caller's concern. Water counts where an <see cref="IEmbarkRule"/> lets the unit
    /// embark (<see cref="MovementService.TerrainEntry(Simulation, Unit, S.UnitDef, TileId, Ariel.Content.ModifierSink)"/>): cargo unloaded there stands embarked.</summary>
    private static string? UnloadError(Simulation sim, Unit unit, TileId to)
    {
        if (sim.State.Grid.HexOf(to) == unit.Position) return UnloadLocation(sim, unit);
        var error = MovementService.TerrainEntry(sim, unit, MilitaryData.Definition(sim, unit), to, MilitaryData.Effects(sim, unit));
        if (error is not null) return error;
        return sim.Rules().Movement.CanEnter(sim, unit.Id, sim.State.Grid.TileAt(unit.Position), to);
    }
    public void Destroy(Simulation sim, int unit) => MilitaryData.RemoveUnit(sim, unit);

    public string? ValidateRebase(Simulation sim, int unit, Hex target)
    {
        var aircraft = sim.State.UnitById(unit);
        return AirBaseError(sim, aircraft, target) is { } error && CarrierAt(sim, aircraft, target) is null ? error : null;
    }

    public void Rebase(Simulation sim, int unit, Hex target)
    {
        var aircraft = sim.State.UnitById(unit);
        var carrier = AirBaseError(sim, aircraft, target) is null ? null : CarrierAt(sim, aircraft, target);
        sim.Rules().WorkerBuilds?.Cancel(sim, aircraft.Owner, aircraft.Id);
        var state = MilitaryData.Edit(sim, aircraft);
        if (carrier is not null) state.Board(carrier.Id);
        else state.Disembark();
        MilitaryData.MoveUnit(sim, unit, target);
    }

    public void Extract(Simulation sim, int unitId, Hex destination)
    {
        var unit = sim.State.UnitById(unitId);
        sim.Rules().WorkerBuilds?.Cancel(sim, unit.Owner, unit.Id);
        var state = MilitaryData.Edit(sim, unit);
        state.Disembark();
        state.Moved = true;
        MilitaryData.MoveUnit(sim, unitId, destination);
        unit.MovesLeft = 0;
    }

    public IReadOnlyList<string> ValidateCargoInvariants(Simulation sim)
    {
        var violations = new List<string>();
        var grid = sim.State.Grid;
        var counts = new Dictionary<int, int>();
        foreach (var unit in sim.State.Units)
        {
            if (MilitaryData.Read(sim, unit).TransportId is not { } transportId) continue;
            if (transportId == unit.Id)
            {
                violations.Add($"Unit {unit.Id} references itself as transport");
                continue;
            }
            var transport = sim.State.FindUnit(transportId);
            if (transport is null || transport.Health <= 0)
            {
                violations.Add($"Unit {unit.Id} references missing or dead transport {transportId}");
                continue;
            }
            if (MilitaryData.Read(sim, transport).TransportId is not null)
                violations.Add($"Unit {unit.Id} is nested cargo aboard transport {transportId}");
            if (grid.TileAt(unit.Position) != grid.TileAt(transport.Position))
                violations.Add($"Cargo unit {unit.Id} is not co-located with transport {transportId}");
            if (!MilitaryData.Friendly(sim, unit.Owner, transport.Owner))
                violations.Add($"Cargo unit {unit.Id} is aboard non-friendly transport {transportId}");
            if (CargoKindError(MilitaryData.Definition(sim, transport), MilitaryData.Definition(sim, unit)) is { } kindError)
                violations.Add($"Cargo unit {unit.Id} incompatible with transport {transportId}: {kindError}");
            counts[transportId] = counts.GetValueOrDefault(transportId) + 1;
        }
        foreach (var (transportId, count) in counts)
        {
            int capacity = CargoCapacity(sim, transportId);
            if (count > capacity)
                violations.Add($"Transport {transportId} carries {count} units exceeding capacity {capacity}");
        }
        return violations;
    }

    private static Unit? CarrierAt(Simulation sim, Unit unit, Hex target) => FirstBoardable(sim, unit, sim.State.UnitsAt(target).OrderBy(u => u.Id), target);

    public IReadOnlyList<int> Disband(Simulation sim, int transport)
    {
        var carrier = sim.State.UnitById(transport);
        var lost = new List<int>();
        var here = sim.State.Grid.TileAt(carrier.Position);
        foreach (int id in CargoUnits(sim, transport))
        {
            var cargo = sim.State.UnitById(id);
            // Its own plot first (an aircraft carrier in port, an airship over land), then the neighbours in grid order
            // (a ship beside a coast), so every peer picks the same place. A plot the cargo's domain allows comes before
            // one an embark rule lets it float on, so a land unit beside a coast goes ashore rather than embark.
            var definition = MilitaryData.Definition(sim, cargo);
            bool aircraft = definition.Domain == "military:domain_air";
            TileId? landing = null, embarking = null;
            foreach (var tile in sim.State.Grid.Neighbors(here).Prepend(here))
                if (UnloadError(sim, cargo, tile) is null
                    && (!aircraft || AirBaseError(sim, cargo, sim.State.Grid.HexOf(tile)) is null))
                {
                    if (!MovementService.OffDomain(sim, cargo, definition, tile)) { landing = tile; break; }
                    embarking ??= tile;
                }
            if ((landing ?? embarking) is { } to) Unload(sim, id, sim.State.Grid.HexOf(to));
            else { sim.State.RemoveUnit(id); lost.Add(id); }
        }
        sim.State.RemoveUnit(transport);
        lost.Add(transport);
        MilitaryData.Sight(sim);
        return lost;
    }
    private static string? UnloadLocation(Simulation sim, Unit unit)
    {
        var def = MilitaryData.Definition(sim, unit);
        if (def.Domain != "military:domain_air")
            return MovementService.TerrainEntry(sim, unit, def, sim.State.Grid.TileAt(unit.Position), MilitaryData.Effects(sim, unit));
        return AirBaseError(sim, unit, unit.Position);
    }
    internal static string? AirBaseError(Simulation sim, Unit unit, Hex target)
    {
        if (AirBaseCapacity(sim, unit, target) is not { } capacity) return "Aircraft need a friendly base";
        if (MilitaryData.Definition(sim, unit).AirUnitCap <= 0) return null;
        int used = sim.State.UnitsAt(target).Where(u => u.Id != unit.Id && MilitaryData.Friendly(sim, unit.Owner, u.Owner)
            && MilitaryData.Read(sim, u).TransportId is null && MilitaryData.Definition(sim, u).Domain == "military:domain_air")
            .Sum(u => MilitaryData.Definition(sim, u).AirUnitCap);
        return used >= capacity ? "Air base is full" : null;
    }
    private static int? AirBaseCapacity(Simulation sim, Unit unit, Hex target)
    {
        int capacity = MilitaryData.Raw(sim, "CITY_AIR_UNIT_CAPACITY", 4);
        if (sim.State.CityAt(target) is { } city)
            return MilitaryData.Friendly(sim, unit.Owner, city.Owner) ? capacity + MilitaryData.Buildings(sim, city).Sum(b => b.AirUnitCapacity) : null;
        var plot = sim.State.PlotAt(target);
        return MilitaryData.Friendly(sim, unit.Owner, plot.Owner)
            && plot.ActiveImprovement is { } id && sim.Content.Get<S.ImprovementDef>(id).ActsAsCity ? capacity : null;
    }
    public void Unload(Simulation sim, int unitId, Hex? destination = null)
    {
        var unit = sim.State.UnitById(unitId);
        var target = sim.State.Grid.Normalize(destination ?? unit.Position);
        sim.Rules().WorkerBuilds?.Cancel(sim, unit.Owner, unit.Id);
        var state = MilitaryData.Edit(sim, unit);
        state.Disembark();
        if (target != unit.Position)
        {
            sim.State.MoveUnit(unit.Id, target); unit.MovesLeft = 0; state.Moved = true;
        }
        MilitaryData.Sight(sim);
    }
}
