using Ariel.Game;

namespace Ariel.Rules.Cities;

/// <summary>Huts on dirt up to the medieval era, Victorian houses for the renaissance (dirt) and industrial
/// (cobblestone) eras, and modern buildings on concrete from the modern era on.</summary>
internal sealed class CityAppearanceService : ICityAppearanceService
{
    private static readonly IReadOnlyDictionary<string, CityAppearance> Eras = new Dictionary<string, CityAppearance>(StringComparer.Ordinal)
    {
        ["foundation:era_ancient"] = new(CityStyle.Huts, CityGround.Dirt, CityLandmark.Campfire),
        ["foundation:era_classical"] = new(CityStyle.Huts, CityGround.Dirt, CityLandmark.Well),
        ["foundation:era_medieval"] = new(CityStyle.Huts, CityGround.Dirt, CityLandmark.Well),
        ["foundation:era_renaissance"] = new(CityStyle.Victorian, CityGround.Dirt, CityLandmark.Well),
        ["foundation:era_industrial"] = new(CityStyle.Victorian, CityGround.Cobblestone, CityLandmark.GasLamps),
        ["foundation:era_modern"] = new(CityStyle.Modern, CityGround.Concrete, CityLandmark.StreetLamps),
        ["foundation:era_transhuman"] = new(CityStyle.Modern, CityGround.Concrete, CityLandmark.StreetLamps),
        ["foundation:era_future"] = new(CityStyle.Modern, CityGround.Concrete, CityLandmark.StreetLamps),
    };

    public CityAppearance? Era(string era) => Eras.GetValueOrDefault(era);
}
