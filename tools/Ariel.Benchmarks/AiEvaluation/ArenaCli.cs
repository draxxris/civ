using System.Diagnostics;
using System.Text;
using System.Text.Json;
using Ariel.Ai;
using Ariel.Composition;
using Ariel.Content;
using Ariel.Game;
using Ariel.Modding;
using Ariel.Mods.Espionage;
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
        var mapOpts = new SortedDictionary<string, string>(ParseOptions(EvaluationConfig.Argument(args, "--map-opt")), StringComparer.Ordinal);
        string output = EvaluationConfig.Argument(args, "--output")
            ?? Path.Combine("/var/tmp/ariel/ai-arena", DateTime.UtcNow.ToString("yyyyMMddTHHmmss") + "-" + Guid.NewGuid().ToString("N")[..6]);

        if (players < 2 || players % 2 != 0)
        {
            Console.Error.WriteLine($"--players must be an even number >= 2 (got {players}).");
            return 1;
        }

        Directory.CreateDirectory(output);
        // Each side plays under an AI id of its own, so everything that tells the sides apart (variant options, the
        // yield boost) reads the simulation's own state: a seat's Player.Ai. Nothing depends on the thread a match runs on.
        string seatA = SeatOf(aiA, ArenaMod.SideA), seatB = SeatOf(aiB, ArenaMod.SideB);
        var sources = GameContent.Staged(hostRoot, optionalMods).ToList();
        sources.Add(new ModSource
        {
            Manifest = new ModManifest { Id = ArenaMod.Id, Name = "Arena", Version = "1.0.0" },
            Instance = new ArenaMod(optsA, optsB, boostA, seatA),
            Root = "",
        });
        var content = ModLoader.Build(sources);

        if (!ValidSeat(content, aiA, optsA, "--ai-a") || !ValidSeat(content, aiB, optsB, "--ai-b")) return 1;
        if (seatA == seatB && boostA > 0)
        {
            Console.Error.WriteLine("--boost-a needs the two sides to play under different AI ids.");
            return 1;
        }

        var matchSpecs = seeds.SelectMany(seed => new[] { (Seed: seed, Swapped: false), (Seed: seed, Swapped: true) }).ToArray();
        var matchResults = new MatchResult[matchSpecs.Length];
        var totalClock = Stopwatch.StartNew();

        int parallelism = Math.Min(4, Environment.ProcessorCount);
        Parallel.For(0, matchSpecs.Length, new ParallelOptions { MaxDegreeOfParallelism = parallelism }, i =>
        {
            var spec = matchSpecs[i];
            matchResults[i] = RunMatch(content, spec.Seed, spec.Swapped, seatA, seatB, diagWar, players, world, turns, mapOpts);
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

    /// <summary>The AI id a side's seats play under: the shipped standard AI becomes the arena's own variant of it, so
    /// each side has an id of its own and carries its options; any other registered AI plays as itself, without options.</summary>
    private static string SeatOf(string ai, string variant) => ai == "ai:standard" ? variant : ai;

    private static bool ValidSeat(ContentDb content, string ai, Dictionary<string, string> options, string flag)
    {
        if (!content.PlayerAIs.TryGet(ai, out _))
        {
            Console.Error.WriteLine($"Unknown {flag} '{ai}'. Available: {string.Join(", ", content.PlayerAIs.All.Select(a => a.Id))}");
            return false;
        }
        if (ai == "ai:standard" || options.Count == 0) return true;
        Console.Error.WriteLine($"{flag} '{ai}' takes no options; options apply to ai:standard only.");
        return false;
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

    private static MatchResult RunMatch(ContentDb content, ulong seed, bool swapped, string seatA, string seatB, bool diagWar, int players, string world, int turns, SortedDictionary<string, string> mapOpts)
    {
        var clock = Stopwatch.StartNew();
        var sim = GameFactory.CreateAi(content, seed, players, world, mapOptions: mapOpts);
        for (int i = 0; i < players; i++)
        {
            bool isA = swapped ? (i % 2 == 1) : (i % 2 == 0);
            sim.State.PlayerById(i).Ai = isA ? seatA : seatB;
        }

        var settledResearch = new long[players];
        int capturesA = 0, capturesB = 0, natCapA = 0, natCapB = 0, barbCap = 0, autoRazed = 0, spyOkA = 0, spyOkB = 0;
        int warsDeclared = 0, peaceSigned = 0, warTurns = 0, bombards = 0, combats = 0, razed = 0;
        for (int t = 0; t < turns; t++)
        {
            int settlingTurn = sim.State.Turn;
            // The rollover moves this turn's events into PreviousTurn before the new turn's AI moves: the part after
            // what was already counted is the turn systems' events, then Published holds the AI's.
            int counted = sim.Events.Published.Count;
            sim.AdvanceTurn();
            var turnEvents = sim.Events.PreviousTurn.Skip(counted).Concat(sim.Events.Published);
            if (diagWar)
            {
                for (int p = 0; p < players; p++)
                    if (sim.TeamOf(p).Wars.Any(wt => sim.State.TeamById(wt).Members.Any(m => m >= 0 && m < players)))
                        warTurns++;
            }
            foreach (var ev in turnEvents)
            {
                if (ev is CityCaptured cap)
                {
                    if (cap.AutoRazed) autoRazed++;
                    if (cap.Player >= 0 && cap.Player < players)
                    {
                        bool capIsA = swapped ? (cap.Player % 2 == 1) : (cap.Player % 2 == 0);
                        bool fromNation = cap.PreviousOwner >= 0 && cap.PreviousOwner < players;
                        if (capIsA) { capturesA++; if (fromNation) natCapA++; }
                        else { capturesB++; if (fromNation) natCapB++; }
                        if (!fromNation) barbCap++;
                    }
                }
                else if (ev is EspionageMissionResult { Success: true, Player: var sp } && sp >= 0 && sp < players)
                {
                    bool spIsA = swapped ? (sp % 2 == 1) : (sp % 2 == 0);
                    if (spIsA) spyOkA++;
                    else spyOkB++;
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
            int aiRazed = Math.Max(0, razed - autoRazed);
            Console.WriteLine($"[diag-war] seed={seed} swapped={swapped}: wars={warsDeclared} peace={peaceSigned} warTurns={warTurns} bombards={bombards} combats={combats} natCapA={natCapA} natCapB={natCapB} barbCap={barbCap} autoRazed={autoRazed} aiRazed={aiRazed} spiesA={sideA.Spies} spiesB={sideB.Spies} spyOkA={spyOkA} spyOkB={spyOkB} | {string.Join(" ", areas)}");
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

    /// <summary>The arena's own mod: a standard-AI variant per side, carrying that side's options, and the optional
    /// yield boost for side A's seats.</summary>
    private sealed class ArenaMod(Dictionary<string, string> optionsA, Dictionary<string, string> optionsB, int boostA, string seatA) : IMod
    {
        public const string Id = "arena", SideA = "arena:a", SideB = "arena:b";

        public void Register(IModContext context)
        {
            context.PlayerAIs.Register(new StandardAi(SideA, optionsA));
            context.PlayerAIs.Register(new StandardAi(SideB, optionsB));
            if (boostA > 0) context.RegisterService<IModifierSource>("yield_boost", new ArenaBoostSource(boostA, seatA));
        }
    }

    /// <summary>Side A's yield handicap. Which seats are side A comes from the state (their AI id), so the
    /// contribution depends only on the context and the state, as a modifier source must.</summary>
    private sealed class ArenaBoostSource(int percent, string seatA) : IModifierSource
    {
        public bool ContributesTo(ModifierScope scope) => scope == ModifierScope.City;
        public void Contribute(ModifierContext context, ModifierSink sink)
        {
            if (context.Scope != ModifierScope.City || context.Player < 0) return;
            if (context.Sim.State.PlayerById(context.Player).Ai != seatA) return;
            sink.AddYield("arena:yield_boost", new YieldVector(percent, percent, percent), percent: true);
        }
    }
}
