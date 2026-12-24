using Ariel.Game;

namespace Ariel.Client;

/// <summary>Finds the places of news that arrived since the last look: fights and cities won, lost, founded or razed.
/// Growth and construction are not worth a flash.</summary>
public sealed class MinimapPings
{
    private Simulation? _sim;
    private TurnNotification? _last;

    /// <summary>Adds the tile of each new event to <paramref name="into"/>. The first look at a game adds nothing.</summary>
    public void Collect(GameSession session, MinimapModel model, List<int> into)
    {
        var notes = session.Notifications;
        bool first = !ReferenceEquals(session.Sim, _sim);
        var last = _last;
        _sim = session.Sim;
        _last = notes.Count > 0 ? notes[^1] : null;
        if (first) return;
        for (int i = notes.Count - 1; i >= 0 && !ReferenceEquals(notes[i], last); i--)
        {
            var note = notes[i];
            if (note.Kind is not ("combat" or "city")) continue;
            if (note.Where is { } hex)
            {
                if (session.Sim.State.Grid.TryTile(hex, out var tile)) into.Add(tile.Value);
            }
            else if (note.City is { } city)
                foreach (var known in model.Cities)
                    if (known.Id == city) { into.Add(known.Tile); break; }
        }
    }
}
