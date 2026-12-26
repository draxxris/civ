using Ariel.Game;

namespace Ariel.Client;

/// <summary>Finds the places of news that arrived since the last look: fights and cities won, lost, founded or razed.
/// Growth and construction are not worth a flash.</summary>
public sealed class MinimapPings
{
    private Simulation? _sim;
    private long _lastSeenSequence;

    /// <summary>Adds the tile of each new event to <paramref name="into"/>. The first look at a game adds nothing.</summary>
    public void Collect(GameSession session, MinimapModel model, List<int> into)
    {
        var notes = session.Notifications;
        bool first = !ReferenceEquals(session.Sim, _sim);
        long lastSeen = _lastSeenSequence;
        _sim = session.Sim;
        if (notes.Count > 0) _lastSeenSequence = notes[^1].SequenceId;
        else if (first) _lastSeenSequence = 0;
        if (first) return;
        for (int i = notes.Count - 1; i >= 0 && notes[i].SequenceId > lastSeen; i--)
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
