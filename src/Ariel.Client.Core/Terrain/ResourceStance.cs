namespace Ariel.Client.Terrain;

/// <summary>
/// What an improvement makes of the resource on its tile, as its model's scene extras say. <see cref="Usual"/> leaves the
/// resource to find its own place beside the improvement (<see cref="BonusSpot.Place"/>).
/// </summary>
public sealed record ResourceStance
{
    public static readonly ResourceStance Usual = new();

    /// <summary>The resource is not drawn: the improvement shows it some other way.</summary>
    public bool Hidden { get; init; }

    /// <summary>The radius, drawn, the resource may fill round the tile centre while the improvement stands there; 0 when it
    /// has to make way.</summary>
    public double Room { get; init; }

    /// <summary>True when the two are made for each other: the resource stays on the centre whatever the ground there, since it
    /// would run into the improvement anywhere else, and is drawn as large as its <see cref="Room"/>.</summary>
    public bool Fixed { get; init; }

    /// <summary>The radius round the centre its standing parts are pushed out of (<see cref="PushOut"/>); 0 for none. Such a
    /// resource turns with the improvement, so its parts lie where the improvement's model leaves room for them.</summary>
    public double Ring { get; init; }

    /// <summary>True when the improvement fills its tile but for one of the two back corners (a camp whose lodge and fire lie to one side):
    /// the resource takes the better of those, whatever the ground there, since it would stand in the improvement anywhere else.</summary>
    public bool Behind { get; init; }

    /// <summary>The kinds of its moving effects that are left out (bubbles where a building stands).</summary>
    public IReadOnlySet<string> Without { get; init; } = new HashSet<string>();

    /// <summary>Where a standing part goes whose middle lies (x, z) from the centre and which reaches
    /// <paramref name="half"/> round it: straight outwards until it is clear of <see cref="Ring"/>, or nowhere when it
    /// already is.</summary>
    public (double X, double Z) PushOut(double x, double z, double half)
    {
        double away = Math.Sqrt(x * x + z * z), least = Ring + half;
        if (Ring <= 0 || away >= least) return (x, z);
        // A part right on the centre has no way out of its own; any will do.
        return away < 1e-6 ? (least, 0) : (x * least / away, z * least / away);
    }
}

/// <summary>An improvement's stance to every resource: the usual one, and those it names.</summary>
public sealed class ResourceStances(ResourceStance usual, IReadOnlyDictionary<string, ResourceStance> named)
{
    public static readonly ResourceStances None = new(ResourceStance.Usual, new Dictionary<string, ResourceStance>());

    /// <summary>The stance to a resource, by content id.</summary>
    public ResourceStance To(string bonus) => named.GetValueOrDefault(bonus, usual);
}
