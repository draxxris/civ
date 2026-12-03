namespace Ariel.Client.Terrain;

/// <summary>Which piece of a modern building kit stands at a height: the lobby, one storey of a shaft section, the
/// ledge where a section steps back from the one below, or the crown on the roof.</summary>
public enum StackPartKind { Base, Floor, Step, Crown }

/// <summary>One piece of a stacked building. <see cref="Section"/> is the shaft section it belongs to (0 is the widest,
/// at the bottom), and <see cref="Y"/> its foot above the building's ground line, in world units.</summary>
public readonly record struct StackPiece(StackPartKind Kind, int Section, double Y);

/// <summary>
/// Stacks a modern building from a kit of storey-high pieces, so a tower of any height keeps every window the size it
/// was modelled at: a lobby one storey high, then one floor piece per storey, then the crown on the roof. A kit may have
/// several shaft sections, each narrower than the one below; a tall building steps back into them near its top, with a
/// ledge at each setback. A short one uses only as many sections as its height allows, and its crown is the one made
/// for the section it ends in. The lobby and floors fill exactly <c>floors</c> storeys, the building's height; the
/// crown stands above it.
/// </summary>
public static class TowerStack
{
    /// <summary>Shaft storeys needed for each section above the first.</summary>
    public const int FloorsPerSetback = 8;

    /// <summary>The share of the shaft each upper section takes, and the fewest storeys it takes.</summary>
    public const double UpperShare = 0.16;
    public const int UpperMinimum = 2;

    /// <summary>How many sections a building of <paramref name="floors"/> storeys uses, out of the kit's
    /// <paramref name="sections"/>.</summary>
    public static int SectionsUsed(int floors, int sections)
    {
        int shaft = Math.Max(0, floors - 1);
        return Math.Clamp(1 + shaft / FloorsPerSetback, 1, Math.Max(1, sections));
    }

    public static IReadOnlyList<StackPiece> Plan(int floors, double storey, int sections)
    {
        floors = Math.Max(1, floors);
        int shaft = floors - 1, used = SectionsUsed(floors, sections);
        int upper = Math.Max(UpperMinimum, (int)Math.Round(shaft * UpperShare));
        var counts = new int[used];
        for (int k = 1; k < used; k++) counts[k] = upper;
        counts[0] = shaft - upper * (used - 1);
        var pieces = new List<StackPiece>(floors + used + 1) { new(StackPartKind.Base, 0, 0) };
        int level = 1;
        for (int k = 0; k < used; k++)
        {
            if (k > 0) pieces.Add(new StackPiece(StackPartKind.Step, k, level * storey));
            for (int i = 0; i < counts[k]; i++, level++) pieces.Add(new StackPiece(StackPartKind.Floor, k, level * storey));
        }
        pieces.Add(new StackPiece(StackPartKind.Crown, used - 1, floors * storey));
        return pieces;
    }
}
