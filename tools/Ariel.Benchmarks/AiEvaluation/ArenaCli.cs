using System.Diagnostics;
using System.Text;
using System.Text.Json;
using Ariel.Ai;
using Ariel.Composition;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Mods.Tests;

namespace Ariel.Benchmarks.AiEvaluation;

public static class ArenaCli
{
    private static readonly JsonSerializerOptions Json = new() { WriteIndented = true };

    public static int Run(string[] args, string hostRoot)
    {
        if (args.Contains("--help"))
        {
            Console.WriteLine("Mirror-seat AI arena (Jack vs Jill): --ai-a ai:standard --ai-b ai:standard [--opt-a k=v,...] [--opt-b k=v,...] [--personality-a aggressive] [--personality-b scientific] [--mods Espionage,...] [--boost-a 20] [--gp-a bulb] [--gp-b settle] --seeds 1,2 --turns 100 --players 4 --world small [--output DIR]");
            return 0;
        }

        string aiA = EvaluationConfig.Argument(args, "--ai-a") ?? "ai:standard";
        string aiB = EvaluationConfig.Argument(args, "--ai-b") ?? "ai:standard";
        int boostA = int.Parse(EvaluationConfig.Argument(args, "--boost-a") ?? "0");
        string[] optionalMods = (EvaluationConfig.Argument(args, "--mods") ?? "")
            .Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries);
        var optsA = ParseOptions(EvaluationConfig.Argument(args, "--opt-a"));
        var optsB = ParseOptions(EvaluationConfig.Argument(args, "--opt-b"));
        if (EvaluationConfig.Argument(args, "--gp-a") is { } gpA) optsA["great_people:strategy"] = gpA;
        if (EvaluationConfig.Argument(args, "--gp-b") is { } gpB) optsB["great_people:strategy"] = gpB;
        if (EvaluationConfig.Argument(args, "--personality-a") is { } persA) optsA["ai:personality"] = persA;
        if (EvaluationConfig.Argument(args, "--personality-b") is { } persB) optsB["ai:personality"] = persB;
        bool diagWar = args.Contains("--diag-war");
        ulong[] seeds = ParseSeeds(EvaluationConfig.Argument(args, "--seeds") ?? "1,2");
        int turns = int.Parse(EvaluationConfig.Argument(args, "--turns") ?? "100");
        int players = int.Parse(EvaluationConfig.Argument(args, "--players") ?? "4");
        string worldArg = EvaluationConfig.Argument(args, "--world") ?? "small";
        string world = worldArg.Contains(':') ? worldArg : "foundation:worldsize_" + worldArg;
        string output = EvaluationConfig.Argument(args, "--output")
            ?? Path.Combine("/var/tmp/ariel/ai-arena", DateTime.UtcNow.ToString("yyyyMMddTHHmmss") + "-" + Guid.NewGuid().ToString("N")[..6]);

        if (players < 2 || players % 2 != 0)
        {
            Console.Error.WriteLine($"--players must be an even number >= 2 (got {players}).");
            return 1;
        }

        Directory.CreateDirectory(output);
        var sources = GameContent.Staged(hostRoot, optionalMods).ToList();
        ArenaBoostSource? boostSource = boostA > 0 ? new ArenaBoostSource(boostA) : null;
        if (boostSource is not null)
            sources.Add(new ModSource
            {
                Manifest = new ModManifest { Id = "arena_boost", Name = "Arena Boost", Version = "1.0.0" },
                Instance = new ArenaBoostMod(boostSource),
                Root = "",
            });
        ArenaPolicyOverride? policy = (optsA.Count > 0 || optsB.Count > 0) ? new ArenaPolicyOverride(optsA, optsB) : null;
        if (policy is not null)
            sources.Add(new ModSource
            {
                Manifest = new ModManifest { Id = "arena_policy", Name = "Arena Policy", Version = "1.0.0" },
                Instance = new ArenaPolicyMod(policy),
                Root = "",
            });
        var content = ModLoader.Build(sources);

        if (!content.PlayerAIs.All.Any(a => a.Id == aiA))
        {
            Console.Error.WriteLine($"Unknown --ai-a '{aiA}'. Available: {string.Join(", ", content.PlayerAIs.All.Select(a => a.Id))}");
            return 1;
        }
        if (!content.PlayerAIs.All.Any(a => a.Id == aiB))
        {
            Console.Error.WriteLine($"Unknown --ai-b '{aiB}'. Available: {string.Join(", ", content.PlayerAIs.All.Select(a => a.Id))}");
            return 1;
        }

        var matchSpecs = seeds.SelectMany(seed => new[] { (Seed: seed, Swapped: false), (Seed: seed, Swapped: true) }).ToArray();
        var matchResults = new MatchResult[matchSpecs.Length];
        var totalClock = Stopwatch.StartNew();

        int parallelism = Math.Min(4, Environment.ProcessorCount);
        Parallel.For(0, matchSpecs.Length, new ParallelOptions { MaxDegreeOfParallelism = parallelism }, i =>
        {
            var spec = matchSpecs[i];
            matchResults[i] = RunMatch(content, spec.Seed, spec.Swapped, aiA, aiB, boostSource, policy, diagWar, players, world, turns);
        });
        var results = matchResults.ToList();

        totalClock.Stop();
        string labelA = FormatLabel(aiA, optsA);
        string labelB = FormatLabel(aiB, optsB);
        var summary = Summarize(labelA, labelB, boostA, seeds, turns, players, world, results, totalClock.Elapsed.TotalSeconds);
        File.WriteAllText(Path.Combine(output, "arena.json"), JsonSerializer.Serialize(summary, Json));
        string report = FormatReport(summary);
        File.WriteAllText(Path.Combine(output, "report.md"), report);
        Console.WriteLine(report);
        Console.WriteLine($"Arena output: {output}");
        return 0;
    }

    private static ulong[] ParseSeeds(string raw) =>
        raw.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries)
            .Select(ulong.Parse).ToArray();

    private static Dictionary<string, string> ParseOptions(string? raw)
    {
        var map = new Dictionary<string, string>(StringComparer.Ordinal);
        if (string.IsNullOrWhiteSpace(raw)) return map;
        foreach (var pair in raw.Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries))
        {
            int eq = pair.IndexOf('=');
            if (eq > 0 && eq < pair.Length - 1)
                map[pair[..eq].Trim()] = pair[(eq + 1)..].Trim();
            else
                map[pair] = "true";
        }
        return map;
    }

    private static string FormatLabel(string ai, Dictionary<string, string> opts) =>
        opts.Count == 0 ? ai : $"{ai} [{string.Join(", ", opts.OrderBy(p => p.Key, StringComparer.Ordinal).Select(p => $"{p.Key}={p.Value}"))}]";

    private static MatchResult RunMatch(ContentDb content, ulong seed, bool swapped, string aiA, string aiB, ArenaBoostSource? boost, ArenaPolicyOverride? policy, bool diagWar, int players, string world, int turns)
    {
        if (boost is not null) boost.SetSwapped(swapped);
        if (policy is not null) policy.SetSwapped(swapped);
        var clock = Stopwatch.StartNew();
        var sim = GameFactory.CreateAi(content, seed, players, world);
        for (int i = 0; i < players; i++)
        {
            bool isA = swapped ? (i % 2 == 1) : (i % 2 == 0);
            sim.State.PlayerById(i).Ai = isA ? aiA : aiB;
        }

        var settledResearch = new long[players];
        int capturesA = 0, capturesB = 0, spyOkA = 0, spyOkB = 0;
        int warsDeclared = 0, peaceSigned = 0, warTurns = 0, bombards = 0, combats = 0, razed = 0;
        for (int t = 0; t < turns; t++)
        {
            int settlingTurn = sim.State.Turn;
            sim.AdvanceTurn();
            if (diagWar)
            {
                for (int p = 0; p < players; p++)
                    if (sim.TeamOf(p).Wars.Any(wt => sim.State.TeamById(wt).Members.Any(m => m >= 0 && m < players)))
                        warTurns++;
            }
            foreach (var ev in sim.Events.Published)
            {
                if (ev is CityCaptured cap && cap.Player >= 0 && cap.Player < players)
                {
                    bool capIsA = swapped ? (cap.Player % 2 == 1) : (cap.Player % 2 == 0);
                    if (capIsA) capturesA++;
                    else capturesB++;
                }
                else if (ev.GetType().Name == "EspionageMissionResult")
                {
                    var et = ev.GetType();
                    if ((bool)(et.GetProperty("Success")?.GetValue(ev) ?? false))
                    {
                        int sp = (int)(et.GetProperty("Player")?.GetValue(ev) ?? -1);
                        if (sp >= 0 && sp < players)
                        {
                            bool spIsA = swapped ? (sp % 2 == 1) : (sp % 2 == 0);
                            if (spIsA) spyOkA++;
                            else spyOkB++;
                        }
                    }
                }
                else if (diagWar)
                {
                    if (ev is WarDeclared wd && wd.AggressorTeam < players && wd.DefenderTeam < players) warsDeclared++;
                    else if (ev is PeaceSigned ps && ps.FirstTeam < players && ps.SecondTeam < players) peaceSigned++;
                    else if (ev is CityBombarded) bombards++;
                    else if (ev is CombatResolved) combats++;
                    else if (ev is CityRazed) razed++;
                }
            }
            for (int p = 0; p < players; p++)
            {
                var econ = sim.State.PlayerById(p).Extensions.TryGet<EconomyPlayerState>(sim.Content);
                if (econ?.SettledTurn == settlingTurn)
                    settledResearch[p] += econ.SettledCommerceHundredths.Research;
            }
        }
        var sideA = AggregateSide(sim, swapped, wantA: true, settledResearch, capturesA, spyOkA);
        var sideB = AggregateSide(sim, swapped, wantA: false, settledResearch, capturesB, spyOkB);
        if (diagWar)
        {
            var areas = Enumerable.Range(0, players)
                .Select(p => $"P{p}:areas=[{string.Join(",", sim.State.Cities.Where(c => c.Owner == p).Select(c => sim.State.PlotAt(c.Position).AreaId).Distinct())}]");
            Console.WriteLine($"[diag-war] seed={seed} swapped={swapped}: wars={warsDeclared} peace={peaceSigned} warTurns={warTurns} bombards={bombards} combats={combats} capA={capturesA} capB={capturesB} razed={razed} spiesA={sideA.Spies} spiesB={sideB.Spies} spyOkA={spyOkA} spyOkB={spyOkB} | {string.Join(" ", areas)}");
        }
        clock.Stop();

        string winner = sideA.CompositeScore > sideB.CompositeScore ? "A"
            : sideB.CompositeScore > sideA.CompositeScore ? "B" : "Draw";

        return new MatchResult(seed, swapped, sim.State.Turn, clock.Elapsed.TotalSeconds, winner, sideA, sideB);
    }

    private static SideStats AggregateSide(Simulation sim, bool swapped, bool wantA, long[] settledResearch, int captures, int spyMissionsOk)
    {
        long cities = 0, pop = 0, techs = 0, buildings = 0, units = 0, spies = 0, prod = 0, researchTotal = 0, alive = 0;
        var yields = sim.Rules().CityYields;
        foreach (var p in sim.State.Players)
        {
            if (p.Id < 0 || p.Id >= settledResearch.Length) continue;
            bool isA = swapped ? (p.Id % 2 == 1) : (p.Id % 2 == 0);
            if (isA != wantA) continue;
            var pCities = sim.State.Cities.Where(c => c.Owner == p.Id).ToArray();
            if (pCities.Length > 0) alive++;
            cities += pCities.Length;
            pop += pCities.Sum(c => c.Population);
            buildings += pCities.Sum(c => c.Buildings.Count);
            foreach (var c in pCities) prod += yields.Calculate(sim, c.Id).Yields.Production;
            techs += sim.State.TeamById(p.TeamId).Techs.Count;
            foreach (var u in sim.State.Units.Where(u => u.Owner == p.Id))
            {
                units++;
                if (sim.Content.TryGet<Ariel.Content.Schema.UnitDef>(u.Type, out var def)
                    && def.UnitAiTypes.ContainsKey("military:unitai_spy"))
                    spies++;
            }
            researchTotal += settledResearch[p.Id];
        }
        // Composite score: balanced proxy for empire strength when games end before formal victory.
        long score = cities * 100 + pop * 25 + techs * 40 + buildings * 10 + prod * 5 + (researchTotal / 100) + captures * 150;
        return new SideStats(alive, cities, pop, techs, buildings, units, spies, spyMissionsOk, prod, researchTotal / 100, captures, score);
    }

    private static ArenaSummary Summarize(string aiA, string aiB, int boostA, ulong[] seeds, int turns, int players, string world,
        List<MatchResult> matches, double elapsedSeconds)
    {
        int winsA = matches.Count(m => m.Winner == "A");
        int winsB = matches.Count(m => m.Winner == "B");
        int draws = matches.Count(m => m.Winner == "Draw");
        var seedDeltas = matches.GroupBy(m => m.Seed)
            .Select(g => g.Average(m => (double)(m.SideB.CompositeScore - m.SideA.CompositeScore)))
            .ToArray();
        double meanDelta = seedDeltas.Length > 0 ? seedDeltas.Average() : 0;
        double variance = seedDeltas.Length > 1
            ? seedDeltas.Sum(d => (d - meanDelta) * (d - meanDelta)) / (seedDeltas.Length - 1) : 0;
        double stdErr = seedDeltas.Length > 1 ? Math.Sqrt(variance / seedDeltas.Length) : 0;
        double tStat = stdErr > 1e-6 ? meanDelta / stdErr : 0;
        int seedsPositive = seedDeltas.Count(d => d > 0);
        return new ArenaSummary(aiA, aiB, boostA, seeds, turns, players, world, elapsedSeconds, winsA, winsB, draws,
            meanDelta, stdErr, tStat, seedsPositive,
            Average(matches.Select(m => m.SideA)), Average(matches.Select(m => m.SideB)), matches);
    }

    private static SideAverages Average(IEnumerable<SideStats> items)
    {
        var list = items.ToArray();
        double n = Math.Max(1, list.Length);
        return new SideAverages(
            list.Sum(x => x.Alive) / n,
            list.Sum(x => x.Cities) / n,
            list.Sum(x => x.Population) / n,
            list.Sum(x => x.Techs) / n,
            list.Sum(x => x.Buildings) / n,
            list.Sum(x => x.Units) / n,
            list.Sum(x => x.Spies) / n,
            list.Sum(x => x.SpyMissionsOk) / n,
            list.Sum(x => x.Production) / n,
            list.Sum(x => x.SettledResearch) / n,
            list.Sum(x => x.Captures) / n,
            list.Sum(x => x.CompositeScore) / n);
    }

    private static string FormatReport(ArenaSummary s)
    {
        var sb = new StringBuilder();
        string boostTag = s.BoostA > 0 ? $" (+{s.BoostA}% yields)" : "";
        sb.AppendLine($"# Mirror-Seat AI Arena: `{s.AiA}`{boostTag} (A) vs `{s.AiB}` (B)");
        sb.AppendLine($"Seeds: `{string.Join(",", s.Seeds)}` | Turns: {s.Turns} | Players: {s.Players} | World: {s.World} | Elapsed: {s.ElapsedSeconds:F1}s");
        double pct = s.AvgA.CompositeScore > 0 ? (s.AvgB.CompositeScore - s.AvgA.CompositeScore) * 100.0 / s.AvgA.CompositeScore : 0;
        sb.AppendLine($"**Record (A-B-Draw): {s.WinsA}-{s.WinsB}-{s.Draws}** (out of {s.Matches.Count} paired games) | **Score Delta: {pct:+0.0;-0.0;0.0}%**");
        sb.AppendLine($"**Paired Seed Stats ({s.Seeds.Length} seeds):** Mean Delta `{s.MeanSeedDelta:+0.0;-0.0;0.0} ± {s.SeedStdErr:0.0}` (t = `{s.TStat:+0.00;-0.00;0.00}`) | Seeds Positive: `{s.SeedsPositive}/{s.Seeds.Length}`");
        sb.AppendLine();
        sb.AppendLine("| Metric | A (`" + s.AiA + "`) | B (`" + s.AiB + "`) | Delta (B - A) |");
        sb.AppendLine("|---|---:|---:|---:|");
        Row(sb, "Composite Score", s.AvgA.CompositeScore, s.AvgB.CompositeScore);
        Row(sb, "Cities", s.AvgA.Cities, s.AvgB.Cities);
        Row(sb, "Population", s.AvgA.Population, s.AvgB.Population);
        Row(sb, "Techs", s.AvgA.Techs, s.AvgB.Techs);
        Row(sb, "Buildings", s.AvgA.Buildings, s.AvgB.Buildings);
        Row(sb, "Production/turn", s.AvgA.Production, s.AvgB.Production);
        Row(sb, "Total Research", s.AvgA.SettledResearch, s.AvgB.SettledResearch);
        Row(sb, "Units", s.AvgA.Units, s.AvgB.Units);
        Row(sb, "Spies", s.AvgA.Spies, s.AvgB.Spies);
        Row(sb, "Spy Missions OK", s.AvgA.SpyMissionsOk, s.AvgB.SpyMissionsOk);
        Row(sb, "City Captures", s.AvgA.Captures, s.AvgB.Captures);
        Row(sb, "Alive Players", s.AvgA.Alive, s.AvgB.Alive);
        return sb.ToString();
    }

    private static void Row(StringBuilder sb, string label, double a, double b) =>
        sb.AppendLine($"| {label} | {a:F1} | {b:F1} | {b - a:+0.0;-0.0;0.0} |");

    private sealed record SideStats(long Alive, long Cities, long Population, long Techs, long Buildings, long Units,
        long Spies, long SpyMissionsOk, long Production, long SettledResearch, long Captures, long CompositeScore);
    private sealed record SideAverages(double Alive, double Cities, double Population, double Techs, double Buildings,
        double Units, double Spies, double SpyMissionsOk, double Production, double SettledResearch, double Captures, double CompositeScore);
    private sealed record MatchResult(ulong Seed, bool Swapped, int FinalTurn, double ElapsedSeconds, string Winner,
        SideStats SideA, SideStats SideB);
    private sealed record ArenaSummary(string AiA, string AiB, int BoostA, ulong[] Seeds, int Turns, int Players, string World,
        double ElapsedSeconds, int WinsA, int WinsB, int Draws, double MeanSeedDelta, double SeedStdErr, double TStat, int SeedsPositive,
        SideAverages AvgA, SideAverages AvgB, List<MatchResult> Matches);

    private sealed class ArenaBoostMod(ArenaBoostSource source) : IMod
    {
        public void Register(IModContext context) =>
            context.RegisterService<IModifierSource>("yield_boost", source);
    }

    private sealed class ArenaBoostSource(int percent) : IModifierSource
    {
        private readonly AsyncLocal<bool> _swapped = new();
        public void SetSwapped(bool swapped) => _swapped.Value = swapped;
        public bool ContributesTo(ModifierScope scope) => scope == ModifierScope.City;
        public void Contribute(ModifierContext context, ModifierSink sink)
        {
            if (context.Scope != ModifierScope.City || context.Player < 0) return;
            bool isA = _swapped.Value ? (context.Player % 2 == 1) : (context.Player % 2 == 0);
            if (!isA) return;
            sink.AddYield("arena_boost:yield_boost", new YieldVector(percent, percent, percent), percent: true);
        }
    }

    private sealed class ArenaPolicyMod(ArenaPolicyOverride policy) : IMod
    {
        public void Register(IModContext context) =>
            context.RegisterService<IAiPolicyOverride>("policy_override", policy);
    }

    private sealed class ArenaPolicyOverride(Dictionary<string, string> optsA, Dictionary<string, string> optsB) : IAiPolicyOverride
    {
        private readonly AsyncLocal<bool> _swapped = new();
        public void SetSwapped(bool swapped) => _swapped.Value = swapped;
        public string? Option(Simulation sim, int playerId, string key)
        {
            if (playerId < 0) return null;
            bool isA = _swapped.Value ? (playerId % 2 == 1) : (playerId % 2 == 0);
            var map = isA ? optsA : optsB;
            return map.TryGetValue(key, out var value) ? value : null;
        }
    }
}
