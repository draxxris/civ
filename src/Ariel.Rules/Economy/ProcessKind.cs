using Ariel.Content;
using Ariel.Content.Schema;
using Ariel.Game;

namespace Ariel.Rules.Economy;

internal sealed class ProcessKind(ICityProcessService processes) : IProductionKind
{
    public string Id => "economy:process";
    public string Label => "Processes";
    public bool IsContinuous => true;
    public string Summary(ContentDb content, ContentDef definition) => Cities.ProcessSummary.Of(content, (ProcessDef)definition);
    public IEnumerable<ContentDef> Candidates(ContentDb content) => content.Get<ProcessDef>().All;
    public ContentDef Definition(ContentDb content, string id) => content.Get<ProcessDef>(id);
    public long BaseCost(ContentDef definition) => 0;
    public bool IsVisible(RequirementResult eligibility) => true;
    public RequirementResult Validate(Simulation sim, int city, string id) => processes.Validate(sim, city, id);
    public IReadOnlyList<RequirementResult> ValidateBatch(Simulation sim, int city, IReadOnlyList<string> ids) =>
        ids.Select(id => Validate(sim, city, id)).ToArray();
    public CityProductionResult Calculate(Simulation sim, int city, string id) =>
        sim.Rules().CityProduction.Calculate(sim, city, Id, id);
}
