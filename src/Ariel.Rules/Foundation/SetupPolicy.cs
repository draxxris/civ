using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Rules.Foundation;

internal sealed class SetupPolicy : ISetupPolicy
{
    private static readonly string[] Handicaps = ["settler", "chieftain", "warlord", "noble", "prince", "monarch", "emperor", "immortal", "deity"];

    public string? Default(SetupField field) => field switch
    {
        SetupField.WorldSize => "foundation:worldsize_standard",
        SetupField.GameSpeed => "foundation:gamespeed_normal",
        SetupField.Handicap => "foundation:handicap_noble",
        SetupField.StartingEra => "foundation:era_ancient",
        _ => null,
    };

    // A mod may replace any of these catalogs; the default is then taken from what it loaded instead.
    public string? Default(ContentDb content, SetupField field) => field switch
    {
        SetupField.StartingEra => content.TryGet<EraDef>(Default(field)!, out var named) && !named.Hidden ? named.Id
            : content.Get<EraDef>().All.Where(e => !e.Hidden).OrderBy(e => e.StartPercent)
                .ThenBy(e => e.Id, StringComparer.Ordinal).FirstOrDefault()?.Id,
        SetupField.GameSpeed => Named(content.Get<GameSpeedDef>(), field,
            speeds => speeds.MinBy(s => Math.Abs(s.GrowthPercent - 100))),
        SetupField.Handicap => Named(content.Get<HandicapDef>(), field, levels => levels.ElementAtOrDefault(levels.Count() / 2)),
        SetupField.WorldSize => Named(content.Get<WorldSizeDef>(), field, sizes => sizes.FirstOrDefault()),
        _ => Default(field),
    };

    private string? Named<T>(Registry<T> loaded, SetupField field, Func<IEnumerable<T>, T?> otherwise) where T : ContentDef
    {
        string named = Default(field)!;
        return loaded.Contains(named) ? named : otherwise(loaded.All)?.Id;
    }

    public int? SortOrder(SetupField field, string id) => field == SetupField.Handicap
        ? Array.IndexOf(Handicaps, id.Split('_').Last()) : null;

    public IEnumerable<SetupGameOption> GameOptions(ContentDb content)
    {
        string[] implemented =
        [
            "foundation:gameoption_assimilation",
            "foundation:gameoption_realistic_culture_spread",
            "foundation:gameoption_no_revolution",
            SimulatedStart.Option,
        ];
        foreach (string id in implemented)
        {
            if (!content.TryGet<GameOptionDef>(id, out var option)) continue;
            yield return new(option.Id, option.Name, option.Default, option.Help);
        }
        yield return new("foundation:gameoption_realistic_timescale", "Realistic Timescale", true,
            "Adjust research costs to keep technology progress near the expected era.");
    }
}
