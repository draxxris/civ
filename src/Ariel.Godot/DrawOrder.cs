namespace Ariel.Client;

/// <summary>
/// The order the engine draws blended layers in (their render priority), lowest first; within one priority it sorts
/// them by depth. Kept in one place, so a layer added to the ground never lands among the map's overlays: everything on
/// the ground draws first, then the icons, units and orders the player reads, then the labels and nameplates.
/// </summary>
internal static class DrawOrder
{
    /// <summary>Water and ground cover, under everything else drawn on the ground.</summary>
    public const int Water = -1, GroundCover = -1;
    /// <summary>The patches under buildings outside a city's walls, which stay under a road beside them.</summary>
    public const int CityUnderRoutes = 0;
    /// <summary>Route ribbons, waterfalls and spring bubbles.</summary>
    public const int Routes = 1, Falls = 1;
    /// <summary>Mist and feature haze, and a city's ground, which covers the routes that reach it.</summary>
    public const int Mist = 2, CityGround = 2;
    /// <summary>Straw over a city's earth, then its streets, lanes and open spaces, then the contact shadows of its
    /// buildings.</summary>
    public const int CityStraw = 3, CityStreets = 4, ContactShadows = 5;
    /// <summary>The map's overlays: improvement icons, unit tokens and their icons, the selection, a planned path and
    /// its destination.</summary>
    public const int LandIcons = 6, Tokens = 7, TokenIcons = 8, Selection = 8, Path = 9, Destination = 10;
    /// <summary>Map labels and unit badges, then a city's nameplate: its plate, badge and text.</summary>
    public const int Labels = 11, NameplatePlate = 12, NameplateBadge = 13, NameplateText = 14;
}
